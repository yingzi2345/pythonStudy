# -*- coding: utf-8 -*-
"""
主窗口 - 2x2 四象限布局，协调所有面板和后台线程
"""

import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt5.QtWidgets import (
    QMainWindow, QSplitter, QAction, QMenuBar, QMessageBox,
    QApplication, QWidget, QVBoxLayout,
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal

from config import (
    APP_NAME, APP_VERSION,
    WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT,
    WINDOW_DEFAULT_WIDTH, WINDOW_DEFAULT_HEIGHT,
    DATA_DIR, DB_PATH, RECYCLE_DIR,
)
from core.db_manager import DBManager
from core.exporter import BatchExporter
from core.cleaner import SafeCleaner
from ui.scan_panel import ScanPanel
from ui.session_panel import SessionPanel
from ui.operation_panel import OperationPanel
from ui.log_panel import LogPanel
from ui.widgets import ConfirmDialog, RecycleDialog
from utils.helpers import format_size


# ========== 后台工作线程 ==========

class ExporterWorker(QThread):
    """导出后台线程，封装 BatchExporter"""
    progress = pyqtSignal(int, int, str)
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, account_path, sessions, file_types,
                 export_dir, db_manager, start_date=None, end_date=None):
        super().__init__()
        self._account_path = account_path
        self._sessions = sessions
        self._file_types = file_types
        self._export_dir = export_dir
        self._db = db_manager
        self._start_date = start_date
        self._end_date = end_date

    def run(self):
        try:
            exporter = BatchExporter(
                account_path=self._account_path,
                sessions=self._sessions,
                file_types=self._file_types,
                export_dir=self._export_dir,
                db_manager=self._db,
                start_date=self._start_date,
                end_date=self._end_date,
                progress_callback=lambda c, t, m: self.progress.emit(c, t, m),
            )
            result = exporter.export()
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class CleanWorker(QThread):
    """清理后台线程，封装 SafeCleaner.move_to_recycle()"""
    progress = pyqtSignal(int, int, str)
    finished = pyqtSignal(int)
    error = pyqtSignal(str)

    def __init__(self, account_path, files, db_manager, recycle_dir=None):
        super().__init__()
        self._account_path = account_path
        self._files = files
        self._db = db_manager
        self._recycle_dir = recycle_dir

    def run(self):
        try:
            cleaner = SafeCleaner(
                account_path=self._account_path,
                db_manager=self._db,
                recycle_dir=self._recycle_dir,
            )
            success = cleaner.move_to_recycle(
                self._files,
                progress_callback=lambda c, t, m: self.progress.emit(c, t, m),
            )
            self.finished.emit(success)
        except Exception as e:
            self.error.emit(str(e))


# ========== 主窗口 ==========

class MainWindow(QMainWindow):
    """微信缓存清理工具主窗口"""

    def __init__(self):
        super().__init__()
        self._db = DBManager()
        self._exporter_worker = None
        self._clean_worker = None

        self._build_ui()
        self._build_menu()
        self._connect_signals()
        self._load_settings()

        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.resize(WINDOW_DEFAULT_WIDTH, WINDOW_DEFAULT_HEIGHT)
        self.setMinimumSize(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT)

    # ========== UI 构建 ==========

    def _build_ui(self):
        """构建 2x2 QSplitter 四象限布局"""
        central = QWidget()
        self.setCentralWidget(central)

        # 外层水平分割器
        h_splitter = QSplitter(Qt.Horizontal)

        # 左侧垂直分割器：扫描面板 + 会话面板
        left_splitter = QSplitter(Qt.Vertical)
        self._scan_panel = ScanPanel()
        self._session_panel = SessionPanel()
        left_splitter.addWidget(self._scan_panel)
        left_splitter.addWidget(self._session_panel)
        left_splitter.setStretchFactor(0, 3)
        left_splitter.setStretchFactor(1, 4)

        # 右侧垂直分割器：操作面板 + 日志面板
        right_splitter = QSplitter(Qt.Vertical)
        self._operation_panel = OperationPanel()
        self._log_panel = LogPanel()
        right_splitter.addWidget(self._operation_panel)
        right_splitter.addWidget(self._log_panel)
        right_splitter.setStretchFactor(0, 3)
        right_splitter.setStretchFactor(1, 2)

        # 组装外层分割器
        h_splitter.addWidget(left_splitter)
        h_splitter.addWidget(right_splitter)

        layout_container = QVBoxLayout(central)
        layout_container.setContentsMargins(4, 4, 4, 4)
        layout_container.addWidget(h_splitter)

    def _build_menu(self):
        """构建菜单栏"""
        menubar = self.menuBar()

        # 文件菜单
        file_menu = menubar.addMenu("文件(&F)")
        exit_action = QAction("退出(&X)", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # 工具菜单
        tool_menu = menubar.addMenu("工具(&T)")
        reset_action = QAction("重置所有数据", self)
        reset_action.triggered.connect(self._on_reset_data)
        tool_menu.addAction(reset_action)

        # 帮助菜单
        help_menu = menubar.addMenu("帮助(&H)")
        about_action = QAction("关于(&A)", self)
        about_action.triggered.connect(self._on_about)
        help_menu.addAction(about_action)

    def _load_settings(self):
        """加载保存的设置"""
        default_cache = self._db.get_config("default_cache_path", "")
        default_export = self._db.get_config("default_export_path", "")
        if default_cache:
            # 通过 scan_panel 的内部方法设置路径
            self._scan_panel._dir_edit.setText(default_cache)
        if default_export:
            self._operation_panel.set_export_dir(default_export)

    # ========== 信号连接 ==========

    def _connect_signals(self):
        # 扫描进度 → 日志
        self._scan_panel.scan_progress.connect(self._on_scan_progress)

        # 扫描完成 → 日志 + 饼图更新
        self._scan_panel.scan_completed.connect(self._on_scan_completed)

        # 账号切换 → 加载会话列表 + 重置
        self._scan_panel.account_changed.connect(self._on_account_changed)

        # 会话选择变化 → 日志
        self._session_panel.selection_changed.connect(self._on_selection_changed)

        # 导出请求 → 启动导出线程
        self._operation_panel.export_requested.connect(self._on_export_requested)

        # 清理扫描请求 → 执行清理扫描
        self._operation_panel.clean_scan_requested.connect(self._on_clean_scan_requested)

        # 清理执行请求 → 启动清理线程
        self._operation_panel.clean_execute_requested.connect(self._on_clean_execute_requested)

        # 恢复请求 → 打开回收站对话框
        self._operation_panel.restore_requested.connect(self._on_restore_requested)

        # 清空请求 → 执行自动清除
        self._operation_panel.purge_requested.connect(self._on_purge_requested)

    # ========== 扫描相关 ==========

    def _on_scan_progress(self, idx, total, account, message):
        self._log_panel.set_progress(idx, total)
        if account:
            self._log_panel.log_info(f"[{account}] {message}")
        else:
            self._log_panel.log_info(message)

    def _on_scan_completed(self, scanner):
        self._log_panel.reset_progress()

        accounts = scanner.get_accounts()
        total_stats = scanner.get_total_stats()
        stats_text = scanner.format_stats(total_stats)

        self._log_panel.log_success(f"扫描完成：发现 {len(accounts)} 个账号")
        self._log_panel.log_info(stats_text)

        # 更新饼图
        pie_data = [
            ("图片", total_stats.get("image", 0), "#3498db"),
            ("视频", total_stats.get("video", 0), "#e74c3c"),
            ("文档", total_stats.get("file", 0), "#2ecc71"),
        ]
        total_size = sum(v for _, v, _ in pie_data)
        self._scan_panel._pie.set_data(pie_data, f"总计\n{format_size(total_size)}")

        # 保存路径配置
        scan_root = self._scan_panel._dir_edit.text().strip()
        if scan_root:
            self._db.set_config("default_cache_path", scan_root)

        # 记录错误
        for err in scanner.get_errors():
            self._log_panel.log_warning(err)

    def _on_account_changed(self, wxid):
        if not wxid:
            return
        account_path = self._scan_panel.get_account_path()
        if account_path and os.path.isdir(account_path):
            self._log_panel.log_info(f"加载会话: {wxid}")
            self._session_panel.load_sessions(account_path)
            self._operation_panel.reset_clean()

    # ========== 会话相关 ==========

    def _on_selection_changed(self, sessions):
        count = len(sessions)
        if count > 0:
            names = ", ".join(s.get("nickname", s.get("usrName", ""))
                              for s in sessions[:3])
            suffix = f" 等" if count > 3 else ""
            self._log_panel.log_info(f"已选 {count} 个会话: {names}{suffix}")
        else:
            self._log_panel.log_info("取消全部选择")

    # ========== 导出 ==========

    def _on_export_requested(self, settings):
        sessions = self._session_panel.get_selected_sessions()
        if not sessions:
            ConfirmDialog.info(self, "提示", "请先在会话列表中勾选要导出的会话")
            return

        account_path = self._scan_panel.get_account_path()
        if not account_path:
            ConfirmDialog.info(self, "提示", "请先扫描并选择微信账号")
            return

        file_types = settings.get("file_types", [])
        export_dir = settings.get("export_dir", "")

        if not export_dir:
            ConfirmDialog.info(self, "提示", "请选择导出目录")
            return
        if not file_types:
            ConfirmDialog.info(self, "提示", "请至少选择一种文件类型")
            return

        # 获取日期范围
        start_date, end_date = self._session_panel.get_date_range()

        self._log_panel.log_info(
            f"开始导出: {len(sessions)} 个会话, "
            f"类型: {', '.join(file_types)}, "
            f"日期: {start_date} ~ {end_date}"
        )

        # 保存导出路径配置
        self._db.set_config("default_export_path", export_dir)

        # 启动导出线程
        self._exporter_worker = ExporterWorker(
            account_path=account_path,
            sessions=sessions,
            file_types=file_types,
            export_dir=export_dir,
            db_manager=self._db,
            start_date=start_date,
            end_date=end_date,
        )
        self._exporter_worker.progress.connect(self._on_export_progress)
        self._exporter_worker.finished.connect(self._on_export_finished)
        self._exporter_worker.error.connect(self._on_export_error)
        self._exporter_worker.start()

    def _on_export_progress(self, current, total, message):
        self._log_panel.set_progress(current, total)
        self._log_panel.log_info(message)

    def _on_export_finished(self, result):
        self._exporter_worker = None
        self._log_panel.reset_progress()

        text = BatchExporter.format_result(result)
        if result.get("error"):
            self._log_panel.log_error(text)
        else:
            for line in text.split("\n"):
                if "失败" in line or "失败详情" in line:
                    self._log_panel.log_warning(line)
                elif "成功" in line:
                    self._log_panel.log_success(line)
                elif "跳过" in line:
                    self._log_panel.log_info(line)
                else:
                    self._log_panel.log_info(line)

    def _on_export_error(self, err_msg):
        self._exporter_worker = None
        self._log_panel.reset_progress()
        self._log_panel.log_error(f"导出失败: {err_msg}")

    # ========== 清理扫描 ==========

    def _on_clean_scan_requested(self, rules):
        account_path = self._scan_panel.get_account_path()
        if not account_path:
            ConfirmDialog.info(self, "提示", "请先扫描并选择微信账号")
            return

        self._log_panel.log_info(
            f"扫描可清理文件: "
            f"缩略缓存={'是' if rules.get('clean_thumb') else '否'}, "
            f"大文件={'是' if rules.get('clean_large') else '否'}, "
            f"过期天数={rules.get('clean_old_days') or '未启用'}"
        )

        # 扫描在主线程执行（速度较快）
        try:
            cleaner = SafeCleaner(account_path=account_path, db_manager=self._db)
            files = cleaner.scan_cleanable(rules)
        except Exception as e:
            self._log_panel.log_error(f"清理扫描失败: {e}")
            return

        total_size = sum(f.get("size", 0) for f in files)
        self._log_panel.log_success(
            f"发现 {len(files)} 个可清理文件，共 {format_size(total_size)}"
        )

        # 按原因分组统计
        reasons = {}
        for f in files:
            r = f.get("reason", "未知")
            reasons[r] = reasons.get(r, 0) + 1
        for reason, count in reasons.items():
            self._log_panel.log_info(f"  {reason}: {count} 个")

        # 传递给操作面板
        self._operation_panel.set_clean_scan_result(files)

    # ========== 清理执行 ==========

    def _on_clean_execute_requested(self, files):
        account_path = self._scan_panel.get_account_path()
        if not account_path:
            ConfirmDialog.info(self, "提示", "请先扫描并选择微信账号")
            return
        if not files:
            ConfirmDialog.info(self, "提示", "没有可清理的文件")
            return

        total_size = sum(f.get("size", 0) for f in files)
        self._log_panel.log_info(
            f"开始清理 {len(files)} 个文件 ({format_size(total_size)})"
        )

        # 启动清理线程
        self._clean_worker = CleanWorker(
            account_path=account_path,
            files=files,
            db_manager=self._db,
            recycle_dir=RECYCLE_DIR,
        )
        self._clean_worker.progress.connect(self._on_clean_progress)
        self._clean_worker.finished.connect(self._on_clean_finished)
        self._clean_worker.error.connect(self._on_clean_error)
        self._clean_worker.start()

    def _on_clean_progress(self, current, total, message):
        self._log_panel.set_progress(current, total)
        self._log_panel.log_info(message)

    def _on_clean_finished(self, success_count):
        self._clean_worker = None
        self._log_panel.reset_progress()
        self._log_panel.log_success(f"清理完成：成功 {success_count} 个文件")

        # 更新回收站信息
        cleaner = SafeCleaner(
            account_path=self._scan_panel.get_account_path(),
            db_manager=self._db,
        )
        stats = cleaner.get_recycle_stats()
        self._operation_panel.update_recycle_info(
            stats["count"], stats["total_size_formatted"]
        )

        # 重置清理面板
        self._operation_panel.reset_clean()

    def _on_clean_error(self, err_msg):
        self._clean_worker = None
        self._log_panel.reset_progress()
        self._log_panel.log_error(f"清理失败: {err_msg}")

    # ========== 回收站管理 ==========

    def _on_restore_requested(self, file_ids):
        account_path = self._scan_panel.get_account_path()
        if not account_path:
            ConfirmDialog.info(self, "提示", "请先扫描并选择微信账号")
            return

        cleaner = SafeCleaner(account_path=account_path, db_manager=self._db)
        recycle_files = cleaner.get_recycle_files()

        if not recycle_files:
            ConfirmDialog.info(self, "回收站管理", "回收站为空")
            return

        dialog = RecycleDialog(self, recycle_files)
        if dialog.exec_() == RecycleDialog.Accepted:
            if dialog.purge_requested:
                self._on_purge_execute()
            elif dialog.restore_ids:
                self._on_restore_execute(dialog.restore_ids, account_path)

    def _on_restore_execute(self, file_ids, account_path):
        if not file_ids:
            return

        self._log_panel.log_info(f"恢复 {len(file_ids)} 个文件...")
        cleaner = SafeCleaner(account_path=account_path, db_manager=self._db)
        result = cleaner.restore(file_ids)

        self._log_panel.log_success(
            f"恢复完成：成功 {result['success']}，失败 {result['fail']}"
        )
        for fid, err in result.get("failures", []):
            self._log_panel.log_warning(f"  恢复失败 ID={fid}: {err}")

        # 更新回收站信息
        stats = cleaner.get_recycle_stats()
        self._operation_panel.update_recycle_info(
            stats["count"], stats["total_size_formatted"]
        )

    def _on_purge_requested(self):
        reply = QMessageBox.question(
            self, "确认清空",
            "确定要清空回收站中所有过期文件吗？\n超过保留期的文件将被物理删除，不可恢复！",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self._on_purge_execute()

    def _on_purge_execute(self):
        account_path = self._scan_panel.get_account_path()
        if not account_path:
            ConfirmDialog.info(self, "提示", "请先扫描并选择微信账号")
            return

        cleaner = SafeCleaner(account_path=account_path, db_manager=self._db)
        retention_days = self._db.get_config("recycle_retention_days", "7")
        try:
            retention_days = int(retention_days)
        except (ValueError, TypeError):
            retention_days = 7

        count = cleaner.auto_purge(retention_days=retention_days)
        self._log_panel.log_success(f"清空回收站完成：删除 {count} 个过期文件")

        # 更新回收站信息
        stats = cleaner.get_recycle_stats()
        self._operation_panel.update_recycle_info(
            stats["count"], stats["total_size_formatted"]
        )

    # ========== 菜单事件 ==========

    def _on_reset_data(self):
        ok = ConfirmDialog.show(
            self, "确认重置",
            "确定要重置所有数据吗？\n\n此操作将清空：\n"
            "  - 导出记录\n"
            "  - 回收站记录\n"
            "  - 所有配置\n\n"
            "此操作不可恢复！"
        )
        if ok:
            self._db.reset_all()
            self._log_panel.log_info("所有数据已重置")

    def _on_about(self):
        QMessageBox.about(
            self, f"关于 {APP_NAME}",
            f"<b>{APP_NAME} {APP_VERSION}</b><br><br>"
            f"微信本地缓存批量导出与安全清理工具。<br><br>"
            f"功能：<br>"
            f"  - 扫描微信缓存目录<br>"
            f"  - 按会话批量导出媒体文件<br>"
            f"  - 安全清理（支持回收站恢复）<br><br>"
            f"纯本地运行，零网络请求。"
        )

    # ========== 关闭事件 ==========

    def closeEvent(self, event):
        # 等待后台线程结束
        if self._exporter_worker and self._exporter_worker.isRunning():
            self._exporter_worker.quit()
            self._exporter_worker.wait(3000)
        if self._clean_worker and self._clean_worker.isRunning():
            self._clean_worker.quit()
            self._clean_worker.wait(3000)
        event.accept()
