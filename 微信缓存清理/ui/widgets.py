# -*- coding: utf-8 -*-
"""
可复用 UI 组件：进度对话框、确认对话框、回收站管理对话框、饼图控件
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QProgressBar,
    QPushButton, QMessageBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QDialogButtonBox, QWidget, QSizePolicy,
)
from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import QPainter, QColor, QFont, QPen, QBrush

from config import COLOR_SUCCESS, COLOR_WARNING, COLOR_ERROR, COLOR_PRIMARY, COLOR_BG_LIGHT
from utils.helpers import format_size


class ProgressDialog(QDialog):
    """通用进度对话框"""

    def __init__(self, parent=None, title="正在执行", cancelable=True):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(420)
        self.setModal(True)
        self._cancelled = False

        layout = QVBoxLayout(self)

        self._label = QLabel("准备中...")
        self._label.setWordWrap(True)
        layout.addWidget(self._label)

        self._progress = QProgressBar()
        self._progress.setMinimum(0)
        self._progress.setMaximum(100)
        self._progress.setValue(0)
        layout.addWidget(self._progress)

        if cancelable:
            btn_layout = QHBoxLayout()
            btn_layout.addStretch()
            cancel_btn = QPushButton("取消")
            cancel_btn.clicked.connect(self._on_cancel)
            btn_layout.addWidget(cancel_btn)
            layout.addLayout(btn_layout)

    def set_message(self, text: str):
        self._label.setText(text)

    def set_progress(self, current: int, total: int):
        if total > 0:
            pct = int(current * 100 / total)
            self._progress.setValue(pct)
        else:
            self._progress.setValue(0)

    def _on_cancel(self):
        self._cancelled = True
        self._label.setText("正在取消...")

    @property
    def cancelled(self) -> bool:
        return self._cancelled


class ConfirmDialog:
    """通用确认对话框（静态方法）"""

    @staticmethod
    def show(parent, title: str, message: str, detail: str = None,
              icon=QMessageBox.Warning) -> bool:
        box = QMessageBox(parent)
        box.setWindowTitle(title)
        box.setIcon(icon)
        box.setText(message)
        if detail:
            box.setDetailedText(detail)
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        box.setDefaultButton(QMessageBox.No)
        box.button(QMessageBox.Yes).setText("确认")
        box.button(QMessageBox.No).setText("取消")
        return box.exec_() == QMessageBox.Yes

    @staticmethod
    def info(parent, title: str, message: str):
        box = QMessageBox(parent)
        box.setWindowTitle(title)
        box.setIcon(QMessageBox.Information)
        box.setText(message)
        box.setStandardButtons(QMessageBox.Ok)
        box.button(QMessageBox.Ok).setText("确定")
        box.exec_()


class RecycleDialog(QDialog):
    """回收站管理对话框"""

    def __init__(self, parent, recycle_files: list):
        super().__init__(parent)
        self.setWindowTitle("回收站管理")
        self.setMinimumSize(720, 450)
        self.setModal(True)
        self._files = recycle_files
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # 统计信息
        total_size = sum(f.get("original_size", 0) for f in self._files)
        info_label = QLabel(f"回收站共 {len(self._files)} 个文件，占用 {format_size(total_size)}")
        info_label.setStyleSheet(f"color: {COLOR_PRIMARY}; font-weight: bold; margin-bottom: 8px;")
        layout.addWidget(info_label)

        # 表格
        self._table = QTableWidget()
        self._table.setColumnCount(5)
        self._table.setHorizontalHeaderLabels(["ID", "原始路径", "所属会话", "大小", "删除时间"])
        self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self._table.setRowCount(len(self._files))

        for row_idx, rf in enumerate(self._files):
            self._table.setItem(row_idx, 0, QTableWidgetItem(str(rf["id"])))
            self._table.setItem(row_idx, 1, QTableWidgetItem(rf.get("original_path", "")))
            self._table.setItem(row_idx, 2, QTableWidgetItem(rf.get("session_nickname", "")))
            self._table.setItem(row_idx, 3, QTableWidgetItem(format_size(rf.get("original_size", 0))))
            self._table.setItem(row_idx, 4, QTableWidgetItem(rf.get("delete_time", "")))

        self._table.resizeColumnsToContents()
        layout.addWidget(self._table)

        # 按钮
        btn_layout = QHBoxLayout()
        restore_btn = QPushButton("恢复选中")
        restore_btn.setStyleSheet(f"background-color: {COLOR_SUCCESS}; color: white; padding: 6px 16px;")
        restore_btn.clicked.connect(self._on_restore)
        btn_layout.addWidget(restore_btn)

        purge_btn = QPushButton("清空回收站")
        purge_btn.setStyleSheet(f"background-color: {COLOR_ERROR}; color: white; padding: 6px 16px;")
        purge_btn.clicked.connect(self._on_purge)
        btn_layout.addWidget(purge_btn)

        btn_layout.addStretch()

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.close)
        btn_layout.addWidget(close_btn)

        layout.addLayout(btn_layout)

        self._restore_ids = []
        self._purge_requested = False

    def _on_restore(self):
        rows = set()
        for item in self._table.selectedItems():
            rows.add(item.row())
        self._restore_ids = [self._files[r]["id"] for r in rows]
        if self._restore_ids:
            self.accept()

    def _on_purge(self):
        reply = QMessageBox.question(
            self, "确认清空",
            f"确定要清空回收站中所有 {len(self._files)} 个文件吗？\n此操作不可恢复！",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self._purge_requested = True
            self.accept()

    @property
    def restore_ids(self) -> list:
        return self._restore_ids

    @property
    def purge_requested(self) -> bool:
        return self._purge_requested


class PieChart(QWidget):
    """简易饼图控件（QPainter 绘制）"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(180, 180)
        self._data = []           # [(label, value, color)]
        self._total = 0
        self._total_label = ""

    def set_data(self, data: list, total_label: str = ""):
        """
        data: [(label, value, color), ...]
        total_label: 中心文字
        """
        self._data = [(l, v, c) for l, v, c in data if v > 0]
        self._total = sum(v for _, v, _ in self._data)
        self._total_label = total_label
        self.update()

    def clear(self):
        self._data = []
        self._total = 0
        self._total_label = ""
        self.update()

    def paintEvent(self, event):
        if not self._data:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = self.width()
        h = self.height()
        side = min(w, h) - 40
        rect = QRectF((w - side) / 2, (h - side) / 2, side, side)

        # 绘制饼图
        start_angle = 90 * 16  # 从顶部开始 (Qt 使用 1/16度)
        for label, value, color_str in self._data:
            angle = int(value * 360 * 16 / self._total) if self._total > 0 else 0
            color = QColor(color_str)
            painter.setBrush(QBrush(color))
            painter.setPen(QPen(Qt.white, 2))
            painter.drawPie(rect, start_angle, angle)
            start_angle += angle

        # 中心文字
        painter.setPen(QPen(QColor("#333333")))
        font = QFont("Microsoft YaHei", 11)
        painter.setFont(font)
        text_rect = QRectF(rect.center().x() - side / 4, rect.center().y() - 30,
                           side / 2, 60)
        if self._total_label:
            painter.drawText(text_rect, Qt.AlignCenter, self._total_label)

        painter.end()

    def sizeHint(self):
        return self.minimumSize()
