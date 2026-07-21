# -*- coding: utf-8 -*-
"""
操作面板 - 右上区域：导出设置 + 清理设置（Tab 切换）
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QCheckBox, QGroupBox, QSpinBox,
    QTabWidget, QFileDialog,
)
from PyQt5.QtCore import Qt, pyqtSignal

from config import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_WARNING, COLOR_ERROR, COLOR_BG_LIGHT,
    RESOURCE_TYPES, DEFAULT_RECYCLE_DAYS,
)
from utils.helpers import format_size
from ui.widgets import ConfirmDialog, RecycleDialog


class ExportTab(QWidget):
    """导出 Tab"""

    export_requested = pyqtSignal(dict)  # {file_types, export_dir, start_date, end_date}

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)

        # 文件类型选择
        type_group = QGroupBox("选择导出类型")
        type_layout = QHBoxLayout(type_group)

        self._check_image = QCheckBox("图片 (Image)")
        self._check_image.setChecked(True)
        type_layout.addWidget(self._check_image)

        self._check_video = QCheckBox("视频 (Video)")
        self._check_video.setChecked(True)
        type_layout.addWidget(self._check_video)

        self._check_file = QCheckBox("文件 (File)")
        self._check_file.setChecked(True)
        type_layout.addWidget(self._check_file)

        type_layout.addStretch()
        layout.addWidget(type_group)

        # 导出目录
        dir_layout = QHBoxLayout()
        dir_layout.addWidget(QLabel("导出到:"))
        self._export_dir_edit = QLineEdit()
        self._export_dir_edit.setPlaceholderText("选择导出目标目录...")
        dir_layout.addWidget(self._export_dir_edit)

        browse_btn = QPushButton("浏览")
        browse_btn.setFixedWidth(60)
        browse_btn.clicked.connect(self._on_browse_export)
        dir_layout.addWidget(browse_btn)
        layout.addLayout(dir_layout)

        # 导出按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self._export_btn = QPushButton("开始导出")
        self._export_btn.setMinimumWidth(120)
        self._export_btn.setMinimumHeight(36)
        self._export_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLOR_SUCCESS};
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 24px;
                font-weight: bold;
                font-size: 14px;
            }}
            QPushButton:hover {{ background-color: #27ae60; }}
            QPushButton:disabled {{ background-color: #aaa; }}
        """)
        self._export_btn.clicked.connect(self._on_export)
        btn_layout.addWidget(self._export_btn)
        layout.addLayout(btn_layout)

        layout.addStretch()

    def _on_browse_export(self):
        path = QFileDialog.getExistingDirectory(self, "选择导出目录", self._export_dir_edit.text())
        if path:
            self._export_dir_edit.setText(path)

    def _on_export(self):
        file_types = []
        if self._check_image.isChecked():
            file_types.append("image")
        if self._check_video.isChecked():
            file_types.append("video")
        if self._check_file.isChecked():
            file_types.append("file")

        export_dir = self._export_dir_edit.text().strip()
        if not export_dir:
            ConfirmDialog.info(self, "提示", "请先选择导出目录")
            return
        if not file_types:
            ConfirmDialog.info(self, "提示", "请至少选择一种文件类型")
            return

        self.export_requested.emit({
            "file_types": file_types,
            "export_dir": export_dir,
        })

    def get_export_dir(self) -> str:
        return self._export_dir_edit.text().strip()

    def set_export_dir(self, path: str):
        self._export_dir_edit.setText(path)


class CleanTab(QWidget):
    """清理 Tab"""

    clean_scan_requested = pyqtSignal(dict)     # rules
    clean_execute_requested = pyqtSignal(list)   # cleanable files
    restore_requested = pyqtSignal(list)         # file_ids
    purge_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cleanable_files = []
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)

        # 清理规则
        rule_group = QGroupBox("清理规则")
        rule_layout = QVBoxLayout(rule_group)

        self._check_thumb = QCheckBox("缩略图缓存 (thumb_* 文件)")
        self._check_thumb.setChecked(True)
        rule_layout.addWidget(self._check_thumb)

        self._check_large = QCheckBox("大文件 (超过 100MB)")
        rule_layout.addWidget(self._check_large)

        old_layout = QHBoxLayout()
        self._check_old = QCheckBox("过期文件 (>")
        old_layout.addWidget(self._check_old)
        self._old_days = QSpinBox()
        self._old_days.setMinimum(1)
        self._old_days.setMaximum(365)
        self._old_days.setValue(30)
        self._old_days.setSuffix(" 天前的文件)")
        old_layout.addWidget(self._old_days)
        old_layout.addStretch()
        rule_layout.addLayout(old_layout)

        layout.addWidget(rule_group)

        # 扫描+执行按钮
        btn_layout = QHBoxLayout()
        self._scan_clean_btn = QPushButton("扫描可清理文件")
        self._scan_clean_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLOR_PRIMARY};
                color: white;
                border: none;
                border-radius: 4px;
                padding: 6px 16px;
                font-weight: bold;
            }}
            QPushButton:hover {{ background-color: #2980b9; }}
            QPushButton:disabled {{ background-color: #aaa; }}
        """)
        self._scan_clean_btn.clicked.connect(self._on_scan_clean)
        btn_layout.addWidget(self._scan_clean_btn)

        self._execute_clean_btn = QPushButton("执行清理")
        self._execute_clean_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLOR_WARNING};
                color: white;
                border: none;
                border-radius: 4px;
                padding: 6px 16px;
                font-weight: bold;
            }}
            QPushButton:hover {{ background-color: #e67e22; }}
            QPushButton:disabled {{ background-color: #aaa; }}
        """)
        self._execute_clean_btn.setEnabled(False)
        self._execute_clean_btn.clicked.connect(self._on_execute_clean)
        btn_layout.addWidget(self._execute_clean_btn)

        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        # 可清理文件预览
        self._result_label = QLabel("")
        self._result_label.setWordWrap(True)
        self._result_label.setStyleSheet(f"padding: 8px; color: #555;")
        layout.addWidget(self._result_label)

        layout.addStretch()

        # 回收站管理
        recycle_group = QGroupBox("回收站管理")
        recycle_layout = QVBoxLayout(recycle_group)

        self._recycle_info = QLabel("回收站: 0 个文件")
        recycle_layout.addWidget(self._recycle_info)

        recycle_btn_layout = QHBoxLayout()
        self._view_recycle_btn = QPushButton("查看回收站")
        self._view_recycle_btn.clicked.connect(self._on_view_recycle)
        recycle_btn_layout.addWidget(self._view_recycle_btn)

        self._auto_purge_btn = QPushButton("自动清理过期")
        self._auto_purge_btn.clicked.connect(self._on_purge_expired)
        recycle_btn_layout.addWidget(self._auto_purge_btn)
        recycle_btn_layout.addStretch()
        recycle_layout.addLayout(recycle_btn_layout)

        layout.addWidget(recycle_group)

    def _on_scan_clean(self):
        rules = {
            "clean_thumb": self._check_thumb.isChecked(),
            "clean_large": self._check_large.isChecked(),
            "clean_old_days": self._old_days.value() if self._check_old.isChecked() else None,
        }
        self.clean_scan_requested.emit(rules)

    def _on_execute_clean(self):
        if not self._cleanable_files:
            return
        total_size = sum(f["size"] for f in self._cleanable_files)
        ok = ConfirmDialog.show(
            self, "确认清理",
            f"确定要清理 {len(self._cleanable_files)} 个文件 ({format_size(total_size)}) 吗？\n\n"
            f"文件将被移动到回收站，可在回收站中恢复。"
        )
        if ok:
            self.clean_execute_requested.emit(self._cleanable_files)

    def _on_view_recycle(self):
        self.restore_requested.emit([])  # 信号到主窗口打开回收站对话框

    def _on_purge_expired(self):
        self.purge_requested.emit()

    def set_scan_result(self, files: list):
        """设置扫描结果并更新 UI"""
        self._cleanable_files = files
        total_size = sum(f["size"] for f in files)
        if files:
            self._result_label.setText(
                f"发现 {len(files)} 个可清理文件，共 {format_size(total_size)}"
            )
            self._result_label.setStyleSheet(f"padding: 8px; color: {COLOR_WARNING}; font-weight: bold;")
            self._execute_clean_btn.setEnabled(True)
        else:
            self._result_label.setText("未发现可清理文件")
            self._result_label.setStyleSheet("padding: 8px; color: #27ae60;")
            self._execute_clean_btn.setEnabled(False)

    def update_recycle_info(self, count: int, size: int):
        """更新回收站统计信息"""
        self._recycle_info.setText(f"回收站: {count} 个文件，占用 {format_size(size)}")

    def reset(self):
        """重置面板状态"""
        self._cleanable_files = []
        self._result_label.setText("")
        self._execute_clean_btn.setEnabled(False)


class OperationPanel(QWidget):
    """操作面板（Tab 容器）"""

    export_requested = pyqtSignal(dict)
    clean_scan_requested = pyqtSignal(dict)
    clean_execute_requested = pyqtSignal(list)
    restore_requested = pyqtSignal(list)
    purge_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        title = QLabel("操作")
        title.setStyleSheet(f"font-weight: bold; color: {COLOR_PRIMARY}; font-size: 13px;")
        layout.addWidget(title)

        self._tabs = QTabWidget()
        self._export_tab = ExportTab()
        self._clean_tab = CleanTab()
        self._tabs.addTab(self._export_tab, "批量导出")
        self._tabs.addTab(self._clean_tab, "缓存清理")
        layout.addWidget(self._tabs)

        # 信号转发
        self._export_tab.export_requested.connect(self.export_requested)
        self._clean_tab.clean_scan_requested.connect(self.clean_scan_requested)
        self._clean_tab.clean_execute_requested.connect(self.clean_execute_requested)
        self._clean_tab.restore_requested.connect(self.restore_requested)
        self._clean_tab.purge_requested.connect(self.purge_requested)

    # ========== 公开接口 ==========

    def get_export_settings(self) -> dict:
        return {
            "file_types": [],
            "export_dir": self._export_tab.get_export_dir(),
        }

    def set_export_dir(self, path: str):
        self._export_tab.set_export_dir(path)

    def set_clean_scan_result(self, files: list):
        self._clean_tab.set_scan_result(files)

    def update_recycle_info(self, count: int, size: int):
        self._clean_tab.update_recycle_info(count, size)

    def reset_clean(self):
        self._clean_tab.reset()
