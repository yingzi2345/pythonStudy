# -*- coding: utf-8 -*-
"""
微信缓存清理工具 V1.0 - 启动入口
微信本地缓存批量导出与安全清理桌面工具
"""

import sys
import os

# 确保项目根目录在 sys.path 中（打包环境兼容）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt5.QtWidgets import QApplication
from ui.main_window import MainWindow
from config import APP_NAME


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)

    # 全局样式
    app.setStyleSheet("""
        QMainWindow {
            background-color: #f5f6fa;
        }
        QMenuBar {
            background-color: #ffffff;
            border-bottom: 1px solid #dcdfe6;
        }
        QMenuBar::item:selected {
            background-color: #ecf5ff;
        }
    """)

    window = MainWindow()
    window.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
