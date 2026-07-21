# -*- coding: utf-8 -*-
"""
扫描面板 - 左上区域：缓存目录选择 + 扫描控制 + 饼图结果展示
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QComboBox, QGroupBox, QFileDialog, QGridLayout,
)
from PyQt5.QtCore import Qt, pyqtSignal, QThread
from PyQt5.QtGui import QFont

from config import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_WARNING, COLOR_BG_LIGHT,
    DEFAULT_WECHAT_ROOT,
)
from utils.helpers import format_size
from core.scanner import WeChatScanner
from ui.widgets import PieChart


class ScanWorker(QThread):
    """后台扫描线程"""
    progress = pyqtSignal(int, int, str, str)  # idx, total, account, message
    finished = pyqtSignal(dict)                 # stats

    def __init__(self, root: str):
        super().__init__()
        self.root = root

    def run(self):
        scanner = WeChatScanner()
        scanner.scan(self.root, progress_callback=self._on_progress)
        self.finished.emit(scanner)

    def _on_progress(self, idx, total, account, message):
        self.progress.emit(idx, total, account, message)


class ScanPanel(QWidget):
    """扫描面板"""

    scan_completed = pyqtSignal(object)  # WeChatScanner 实例
    account_changed = pyqtSignal(str)
    scan_progress = pyqtSignal(int, int, str, str)    # wxid

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scanner = None
        self._worker = None
        self._current_account = None
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)

        # 标题
        title = QLabel("缓存扫描")
        title.setStyleSheet(f"font-weight: bold; color: {COLOR_PRIMARY}; font-size: 13px;")
        layout.addWidget(title)

        # 缓存目录选择
        dir_layout = QHBoxLayout()
        dir_layout.addWidget(QLabel("缓存目录:"))
        self._dir_edit = QLineEdit()
        self._dir_edit.setPlaceholderText("选择或输入 WeChat Files 目录路径...")
        self._dir_edit.setText(DEFAULT_WECHAT_ROOT if os.path.exists(DEFAULT_WECHAT_ROOT) else "")
        dir_layout.addWidget(self._dir_edit)

        browse_btn = QPushButton("浏览")
        browse_btn.setFixedWidth(60)
        browse_btn.clicked.connect(self._on_browse)
        dir_layout.addWidget(browse_btn)

        scan_btn = QPushButton("扫描")
        scan_btn.setFixedWidth(60)
        scan_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLOR_PRIMARY};
                color: white;
                border: none;
                border-radius: 4px;
                padding: 4px 12px;
                font-weight: bold;
            }}
            QPushButton:hover {{ background-color: #2980b9; }}
            QPushButton:disabled {{ background-color: #aaa; }}
        """)
        scan_btn.clicked.connect(self._on_scan)
        self._scan_btn = scan_btn
        dir_layout.addWidget(scan_btn)
        layout.addLayout(dir_layout)

        # 账号选择
        account_layout = QHBoxLayout()
        account_layout.addWidget(QLabel("账号:"))
        self._account_combo = QComboBox()
        self._account_combo.setMinimumWidth(200)
        self._account_combo.currentTextChanged.connect(self._on_account_changed)
        account_layout.addWidget(self._account_combo)
        account_layout.addStretch()
        layout.addLayout(account_layout)

        # 饼图 + 统计
        stats_group = QGroupBox("空间占用概览")
        stats_layout = QHBoxLayout(stats_group)

        self._pie = PieChart()
        stats_layout.addWidget(self._pie)

        # 数值统计
        detail_layout = QGridLayout()
        detail_layout.setVerticalSpacing(6)
        detail_layout.setHorizontalSpacing(16)

        self._label_image = QLabel("图片: --")
        self._label_image.setStyleSheet(f"color: #e74c3c; font-size: 13px;")
        detail_layout.addWidget(self._label_image, 0, 0)

        self._label_video = QLabel("视频: --")
        self._label_video.setStyleSheet(f"color: #3498db; font-size: 13px;")
        detail_layout.addWidget(self._label_video, 1, 0)

        self._label_file = QLabel("文件: --")
        self._label_file.setStyleSheet(f"color: #f39c12; font-size: 13px;")
        detail_layout.addWidget(self._label_file, 2, 0)

        self._label_attach = QLabel("附件: --")
        self._label_attach.setStyleSheet(f"color: #9b59b6; font-size: 13px;")
        detail_layout.addWidget(self._label_attach, 3, 0)

        self._label_total = QLabel("总计: --")
        self._label_total.setStyleSheet(f"font-weight: bold; color: #333; font-size: 14px;")
        detail_layout.addWidget(self._label_total, 4, 0)

        stats_layout.addLayout(detail_layout)
        layout.addWidget(stats_group)

        layout.addStretch()

    # ========== 事件 ==========

    def _on_browse(self):
        path = QFileDialog.getExistingDirectory(self, "选择 WeChat Files 目录", self._dir_edit.text())
        if path:
            self._dir_edit.setText(path)

    def _on_scan(self):
        root = self._dir_edit.text().strip()
        if not root:
            return

        self._scan_btn.setEnabled(False)
        self._scan_btn.setText("扫描中...")

        # 启动后台线程
        self._worker = ScanWorker(root)
        self._worker.progress.connect(self._on_scan_progress)
        self._worker.finished.connect(self._on_scan_finished)
        self._worker.start()

    def _on_scan_progress(self, idx, total, account, message):
        self.scan_progress.emit(idx, total, account, message)

    def _on_scan_finished(self, scanner):
        self._scanner = scanner
        self._scan_btn.setEnabled(True)
        self._scan_btn.setText("扫描")

        # 更新账号下拉列表
        accounts = scanner.get_accounts()
        self._account_combo.clear()
        if accounts:
            self._account_combo.addItems(accounts)
            self._update_display(scanner)

        self.scan_completed.emit(scanner)

    def _on_account_changed(self, wxid: str):
        if wxid and self._scanner:
            self._current_account = wxid
            self._update_display(self._scanner)
            self.account_changed.emit(wxid)

    # ========== 显示更新 ==========

    def _update_display(self, scanner):
        wxid = self._account_combo.currentText()
        if wxid:
            # 单个账号
            stats = scanner.get_account_stats(wxid)
            self._update_labels(stats)
            self._update_pie(stats, f"{wxid}")
        else:
            # 汇总
            stats = scanner.get_total_stats()
            self._update_labels(stats)
            self._update_pie(stats, f"总计: {format_size(stats.get('_all', 0))}")

    def _update_labels(self, stats: dict):
        self._label_image.setText(f"图片: {format_size(stats.get('image', 0))}")
        self._label_video.setText(f"视频: {format_size(stats.get('video', 0))}")
        self._label_file.setText(f"文件: {format_size(stats.get('file', 0))}")
        self._label_attach.setText(f"附件: {format_size(stats.get('msgattach', 0))}")
        total = stats.get("_all", sum(v for k, v in stats.items() if not k.startswith("_") and isinstance(v, (int, float))))
        account_count = stats.get("_accounts", 1)
        label = f"总计: {format_size(total)}" + (f" ({account_count}个账号)" if account_count > 1 else "")
        self._label_total.setText(label)

    def _update_pie(self, stats: dict, center: str = ""):
        data = [
            ("图片", stats.get("image", 0), "#e74c3c"),
            ("视频", stats.get("video", 0), "#3498db"),
            ("文件", stats.get("file", 0), "#f39c12"),
            ("附件", stats.get("msgattach", 0), "#9b59b6"),
        ]
        total = sum(v for _, v, _ in data)
        if total > 0:
            self._pie.set_data(data, f"总计\n{format_size(total)}")
        else:
            self._pie.clear()

    # ========== 公开接口 ==========

    def get_scanner(self):
        return self._scanner

    def get_selected_account(self) -> str:
        return self._account_combo.currentText()

    def get_account_path(self) -> str:
        """获取选中账号的完整路径"""
        wxid = self.get_selected_account()
        if wxid:
            return os.path.join(self._dir_edit.text().strip(), wxid)
        return ""
