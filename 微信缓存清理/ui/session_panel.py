# -*- coding: utf-8 -*-
"""
会话面板 - 左下区域：会话列表 + 搜索框 + 日期筛选
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QComboBox, QDateEdit,
    QPushButton, QCheckBox,
)
from PyQt5.QtCore import Qt, pyqtSignal, QDate

from config import COLOR_PRIMARY, COLOR_BG_LIGHT
from core.session_parser import SessionParser


class SessionPanel(QWidget):
    """会话列表面板"""

    selection_changed = pyqtSignal(list)  # [session_dict, ...]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._parser = None
        self._all_sessions = []
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)

        # 标题
        title = QLabel("会话列表")
        title.setStyleSheet(f"font-weight: bold; color: {COLOR_PRIMARY}; font-size: 13px;")
        layout.addWidget(title)

        # 搜索框
        search_layout = QHBoxLayout()
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("搜索会话昵称...")
        self._search_edit.textChanged.connect(self._on_search)
        search_layout.addWidget(self._search_edit)

        self._type_combo = QComboBox()
        self._type_combo.addItems(["全部", "个人", "群聊"])
        self._type_combo.currentIndexChanged.connect(self._on_filter)
        search_layout.addWidget(self._type_combo)

        layout.addLayout(search_layout)

        # 日期筛选
        date_layout = QHBoxLayout()
        date_layout.addWidget(QLabel("日期:"))
        self._date_start = QDateEdit()
        self._date_start.setCalendarPopup(True)
        self._date_start.setDate(QDate.currentDate().addMonths(-1))
        self._date_start.setDisplayFormat("yyyy-MM-dd")
        date_layout.addWidget(self._date_start)

        date_layout.addWidget(QLabel("至"))
        self._date_end = QDateEdit()
        self._date_end.setCalendarPopup(True)
        self._date_end.setDate(QDate.currentDate())
        self._date_end.setDisplayFormat("yyyy-MM-dd")
        date_layout.addWidget(self._date_end)

        layout.addLayout(date_layout)

        # 全选/取消
        select_layout = QHBoxLayout()
        self._select_all_btn = QPushButton("全选")
        self._select_all_btn.setFixedWidth(60)
        self._select_all_btn.clicked.connect(self._on_select_all)
        select_layout.addWidget(self._select_all_btn)

        self._deselect_all_btn = QPushButton("取消全选")
        self._deselect_all_btn.setFixedWidth(80)
        self._deselect_all_btn.clicked.connect(self._on_deselect_all)
        select_layout.addWidget(self._deselect_all_btn)

        select_layout.addStretch()
        self._count_label = QLabel("已选: 0 个会话")
        select_layout.addWidget(self._count_label)
        layout.addLayout(select_layout)

        # 会话列表
        self._list_widget = QListWidget()
        self._list_widget.setStyleSheet(f"""
            QListWidget {{
                border: 1px solid #ddd;
                border-radius: 4px;
                background-color: white;
            }}
            QListWidget::item {{
                padding: 6px 8px;
                border-bottom: 1px solid #f0f0f0;
            }}
            QListWidget::item:hover {{
                background-color: {COLOR_BG_LIGHT};
            }}
        """)
        self._list_widget.itemChanged.connect(self._on_item_changed)
        layout.addWidget(self._list_widget)

    # ========== 数据加载 ==========

    def load_sessions(self, account_path: str):
        """加载指定账号的会话列表"""
        self._list_widget.clear()
        self._search_edit.clear()

        if not account_path:
            self._count_label.setText("请先扫描并选择账号")
            return

        self._parser = SessionParser(account_path)
        self._all_sessions = self._parser.load_sessions()
        self._populate_list(self._all_sessions)

        if self._parser.get_error():
            self._count_label.setText(f"加载失败: {self._parser.get_error()}")

    def _populate_list(self, sessions: list):
        """用会话数据填充列表"""
        self._list_widget.clear()
        for session in sessions:
            text = f"{session['nickname']}  [{session['typeLabel']}]"
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, session)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            self._list_widget.addItem(item)
        self._update_count()

    # ========== 搜索和筛选 ==========

    def _on_search(self, keyword: str):
        if not self._all_sessions:
            return
        # 保留当前勾选状态
        checked = self._get_checked_sessions()
        checked_ids = {s["usrName"] for s in checked}

        filtered = self._parser.search(keyword) if self._parser else self._all_sessions
        filtered = self._apply_type_filter(filtered)

        self._list_widget.blockSignals(True)
        self._populate_list(filtered)
        # 恢复勾选
        for i in range(self._list_widget.count()):
            item = self._list_widget.item(i)
            s = item.data(Qt.UserRole)
            if s["usrName"] in checked_ids:
                item.setCheckState(Qt.Checked)
        self._list_widget.blockSignals(False)
        self._update_count()

    def _on_filter(self):
        self._on_search(self._search_edit.text())

    def _apply_type_filter(self, sessions: list) -> list:
        idx = self._type_combo.currentIndex()
        if idx == 1:  # 个人
            return [s for s in sessions if s["chatType"] == 0]
        elif idx == 2:  # 群聊
            return [s for s in sessions if s["chatType"] == 1]
        return sessions

    # ========== 选择操作 ==========

    def _on_select_all(self):
        self._list_widget.blockSignals(True)
        for i in range(self._list_widget.count()):
            self._list_widget.item(i).setCheckState(Qt.Checked)
        self._list_widget.blockSignals(False)
        self._update_count()

    def _on_deselect_all(self):
        self._list_widget.blockSignals(True)
        for i in range(self._list_widget.count()):
            self._list_widget.item(i).setCheckState(Qt.Unchecked)
        self._list_widget.blockSignals(False)
        self._update_count()

    def _on_item_changed(self, item):
        self._update_count()

    def _update_count(self):
        checked = self._get_checked_sessions()
        self._count_label.setText(f"已选: {len(checked)} 个会话")
        self.selection_changed.emit(checked)

    def _get_checked_sessions(self) -> list:
        """获取所有勾选的会话"""
        result = []
        for i in range(self._list_widget.count()):
            item = self._list_widget.item(i)
            if item.checkState() == Qt.Checked:
                result.append(item.data(Qt.UserRole))
        return result

    # ========== 公开接口 ==========

    def get_selected_sessions(self) -> list:
        """获取已勾选的会话列表"""
        return self._get_checked_sessions()

    def get_date_range(self) -> tuple:
        """获取日期范围 (start_str, end_str)"""
        start = self._date_start.date().toString("yyyy-MM-dd")
        end = self._date_end.date().toString("yyyy-MM-dd")
        return start, end

    def is_ready(self) -> bool:
        """是否已加载会话"""
        return self._parser is not None and self._parser.is_ready()
