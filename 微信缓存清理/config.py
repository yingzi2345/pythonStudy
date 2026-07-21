"""
WeChatCacheTool - 微信本地缓存批量导出清理桌面工具
全局配置文件
"""

import os
import sys

# ========== 应用信息 ==========
APP_NAME = "微信缓存清理工具"
APP_VERSION = "V1.0"
APP_AUTHOR = "QoderWork"

# ========== 路径配置 ==========
# 工具自身数据目录（存放本地数据库、回收站、日志）
if getattr(sys, 'frozen', False):
    # PyInstaller 打包后
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATA_DIR = os.path.join(BASE_DIR, "tool_data")
DB_PATH = os.path.join(DATA_DIR, "wechat_tool.db")
RECYCLE_DIR = os.path.join(DATA_DIR, "recycle_bin")
LOG_DIR = os.path.join(DATA_DIR, "logs")

# 微信默认缓存路径
DEFAULT_WECHAT_ROOT = os.path.join(os.path.expanduser("~"), "Documents", "WeChat Files")

# ========== 微信缓存子目录 ==========
FILESTORAGE_DIR = "FileStorage"
SUBDIR_IMAGE = "Image"
SUBDIR_VIDEO = "Video"
SUBDIR_FILE = "File"
SUBDIR_MSGATTACH = "MsgAttach"

# 三类资源标签
RESOURCE_TYPES = {
    "image": "图片",
    "video": "视频",
    "file": "文档",
}

RESOURCE_DIRS = {
    "image": SUBDIR_IMAGE,
    "video": SUBDIR_VIDEO,
    "file": SUBDIR_FILE,
}

# 消息数据库相对路径
MSG_DB_PATH = os.path.join("Msg", "Multi", "MultiChat.db")

# ========== 清理配置 ==========
DEFAULT_RECYCLE_DAYS = 7          # 回收站默认保留天数
LARGE_FILE_THRESHOLD = 100 * 1024 * 1024  # 大文件阈值: 100MB
THUMB_PREFIX = "thumb_"            # 缩略图文件名前缀

# ========== 配置键 ==========
CONFIG_KEY_CACHE_PATH = "default_cache_path"
CONFIG_KEY_EXPORT_PATH = "default_export_path"
CONFIG_KEY_RECYCLE_DAYS = "recycle_retention_days"
CONFIG_KEY_LAST_SCAN = "last_scan_time"
CONFIG_KEY_ACCOUNT_WXID = "current_account_wxid"

# ========== UI 配置 ==========
WINDOW_MIN_WIDTH = 1100
WINDOW_MIN_HEIGHT = 750
WINDOW_DEFAULT_WIDTH = 1200
WINDOW_DEFAULT_HEIGHT = 800

# 颜色
COLOR_SUCCESS = "#2ecc71"   # 绿色 - 成功
COLOR_WARNING = "#f39c12"   # 黄色 - 警告
COLOR_ERROR = "#e74c3c"     # 红色 - 错误
COLOR_PRIMARY = "#3498db"   # 蓝色 - 主要
COLOR_BG_LIGHT = "#f5f6fa"  # 浅灰背景
