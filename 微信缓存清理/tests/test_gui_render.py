# -*- coding: utf-8 -*-
"""GUI 自检脚本 - 创建窗口并截图验证"""
import sys
import os

# 确保项目根目录在 sys.path 中
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer
from ui.main_window import MainWindow
from config import WINDOW_DEFAULT_WIDTH, WINDOW_DEFAULT_HEIGHT

app = QApplication(sys.argv)
window = MainWindow()
window.resize(WINDOW_DEFAULT_WIDTH, WINDOW_DEFAULT_HEIGHT)
window.show()

# After 2 seconds, take a screenshot and verify
def verify():
    actual = window.size()
    print(f"Window actual size: {actual.width()}x{actual.height()}")
    print(f"Window minimum size: {window.minimumWidth()}x{window.minimumHeight()}")
    
    # Check if all panels exist
    panels = {
        "ScanPanel": hasattr(window, '_scan_panel') and window._scan_panel is not None,
        "SessionPanel": hasattr(window, '_session_panel') and window._session_panel is not None,
        "OperationPanel": hasattr(window, '_operation_panel') and window._operation_panel is not None,
        "LogPanel": hasattr(window, '_log_panel') and window._log_panel is not None,
    }
    for name, exists in panels.items():
        print(f"  {name}: {'OK' if exists else 'MISSING'}")
    
    # Check menu bar
    menubar = window.menuBar()
    if menubar:
        actions = [a.text() for a in menubar.actions()]
        print(f"  Menus: {actions}")
    else:
        print("  Menus: NONE")
    
    # Try to grab screenshot of the window itself
    try:
        pixmap = window.grab()
        screenshot_path = r"C:\Users\yingzi\.qoderworkcn\workspace\mr4gmy2wclevrsi7\screenshot_gui.png"
        pixmap.save(screenshot_path)
        print(f"Screenshot saved: {screenshot_path} ({pixmap.width()}x{pixmap.height()})")
    except Exception as e:
        print(f"Screenshot failed: {e}")
    
    # Verify colors and content
    if actual.width() >= 1100 and actual.height() >= 750:
        print("PASS: Window meets minimum size requirements")
    else:
        print(f"WARN: Window size ({actual.width()}x{actual.height()}) below minimum (1100x750)")
    
    app.quit()

QTimer.singleShot(3000, verify)
sys.exit(app.exec_())
