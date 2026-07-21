# -*- coding: utf-8 -*-
"""
日志面板 - 右下区域：日志输出窗口 + 进度条
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QProgressBar,
    QPushButton, QFileDialog, QLabel,
)
from PyQt5.QtCore import Qt, QDateTime
from PyQt5.QtGui import QTextCursor

from config import COLOR_BG_LIGHT, COLOR_PRIMARY


class LogPanel(QWidget):
    """日志 + 进度面板"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)

        # 标题栏
        title_layout = QHBoxLayout()
        title = QLabel("操作日志")
        title.setStyleSheet(f"font-weight: bold; color: {COLOR_PRIMARY}; font-size: 13px;")
        title_layout.addWidget(title)
        title_layout.addStretch()

        self._export_btn = QPushButton("导出日志")
        self._export_btn.setFixedWidth(80)
        self._export_btn.clicked.connect(self._on_export)
        title_layout.addWidget(self._export_btn)

        self._clear_btn = QPushButton("清空")
        self._clear_btn.setFixedWidth(50)
        self._clear_btn.clicked.connect(self._on_clear)
        title_layout.addWidget(self._clear_btn)

        layout.addLayout(title_layout)

        # 日志文本框
        self._log_view = QTextEdit()
        self._log_view.setReadOnly(True)
        self._log_view.setStyleSheet(f"""
            QTextEdit {{
                background-color: #1e1e1e;
                color: #d4d4d4;
                border: 1px solid #3c3c3c;
                border-radius: 4px;
                font-family: Consolas, 'Microsoft YaHei', monospace;
                font-size: 12px;
            }}
        """)
        layout.addWidget(self._log_view)

        # 进度条
        self._progress = QProgressBar()
        self._progress.setMinimum(0)
        self._progress.setMaximum(100)
        self._progress.setValue(0)
        self._progress.setTextVisible(True)
        self._progress.setFixedHeight(22)
        self._progress.setStyleSheet(f"""
            QProgressBar {{
                border: 1px solid #ccc;
                border-radius: 4px;
                text-align: center;
                background-color: {COLOR_BG_LIGHT};
            }}
            QProgressBar::chunk {{
                background-color: {COLOR_PRIMARY};
                border-radius: 3px;
            }}
        """)
        layout.addWidget(self._progress)

    # ========== 日志方法 ==========

    def log(self, message: str, level: str = "info"):
        """写入一条日志"""
        timestamp = QDateTime.currentDateTime().toString("[HH:mm:ss]")
        colors = {
            "info": "#d4d4d4",
            "success": "#2ecc71",
            "warning": "#f39c12",
            "error": "#e74c3c",
        }
        color = colors.get(level, "#d4d4d4")
        html = f'<span style="color: #888;">{timestamp}</span> '
        html += f'<span style="color: {color};">{message}</span>'
        self._log_view.append(html)
        # 滚动到底部
        self._log_view.moveCursor(QTextCursor.End)

    def log_info(self, message: str):
        self.log(message, "info")

    def log_success(self, message: str):
        self.log(message, "success")

    def log_warning(self, message: str):
        self.log(message, "warning")

    def log_error(self, message: str):
        self.log(message, "error")

    def set_progress(self, current: int, total: int):
        """更新进度条"""
        if total > 0:
            pct = int(current * 100 / total)
            self._progress.setValue(pct)
        else:
            self._progress.setValue(0)

    def reset_progress(self):
        """重置进度条"""
        self._progress.setValue(0)

    def clear_log(self):
        """清空日志"""
        self._log_view.clear()

    # ========== 事件 ==========

    def _on_export(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "导出日志", f"wechat_tool_log_{QDateTime.currentDateTime().toString('yyyyMMdd_HHmmss')}.txt",
            "文本文件 (*.txt);;所有文件 (*)"
        )
        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(self._log_view.toPlainText())
                self.log_success(f"日志已导出到: {path}")
            except Exception as e:
                self.log_error(f"日志导出失败: {e}")

    def _on_clear(self):
        self._log_view.clear()
        self.log_info("日志已清空")
