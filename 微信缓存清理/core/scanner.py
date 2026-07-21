"""
缓存目录扫描器 - 自动识别微信缓存目录，统计 FileStorage 空间占用
"""

import os
import sys

# 确保项目根目录在路径中
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import (
    DEFAULT_WECHAT_ROOT, FILESTORAGE_DIR,
    SUBDIR_IMAGE, SUBDIR_VIDEO, SUBDIR_FILE, SUBDIR_MSGATTACH,
    RESOURCE_TYPES,
)
from utils.helpers import get_dir_size, format_size


class WeChatScanner:
    """微信缓存扫描器"""

    def __init__(self):
        self._accounts = []       # 账号 wxid 列表
        self._stats = {}          # {wxid: {image: bytes, video: bytes, file: bytes, msgattach: bytes}}
        self._errors = []         # 扫描中遇到的错误

    # ========== 自动查找 ==========

    @staticmethod
    def find_default_root() -> str:
        """查找默认微信缓存根目录"""
        if os.path.exists(DEFAULT_WECHAT_ROOT):
            return DEFAULT_WECHAT_ROOT
        return ""

    @staticmethod
    def list_accounts(root: str) -> list:
        """列出指定根目录下的所有微信账号文件夹"""
        if not os.path.isdir(root):
            return []
        accounts = []
        for item in os.listdir(root):
            item_path = os.path.join(root, item)
            if os.path.isdir(item_path) and item.startswith("wxid_"):
                # 检查是否有 FileStorage 子目录
                if os.path.exists(os.path.join(item_path, FILESTORAGE_DIR)):
                    accounts.append(item)
        return sorted(accounts)

    # ========== 扫描 ==========

    def scan(self, root: str, progress_callback=None):
        """
        扫描指定根目录下所有账号的缓存。
        progress_callback(account_index, account_total, current_account, message)
        """
        self._stats.clear()
        self._errors.clear()

        accounts = self.list_accounts(root)
        self._accounts = accounts

        total = len(accounts)
        for idx, account in enumerate(accounts):
            if progress_callback:
                progress_callback(idx, total, account, f"正在扫描 {account} ...")

            account_path = os.path.join(root, account)
            self._stats[account] = self._scan_account(account_path)

        if progress_callback:
            progress_callback(total, total, "", "扫描完成")

        return self._stats

    def _scan_account(self, account_path: str) -> dict:
        """扫描单个账号的 FileStorage 目录"""
        fs_path = os.path.join(account_path, FILESTORAGE_DIR)
        stats = {
            "image": 0,
            "video": 0,
            "file": 0,
            "msgattach": 0,
        }

        if not os.path.isdir(fs_path):
            self._errors.append(f"目录不存在: {fs_path}")
            return stats

        # 扫描各类资源目录
        for key, subdir in [
            ("image", SUBDIR_IMAGE),
            ("video", SUBDIR_VIDEO),
            ("file", SUBDIR_FILE),
            ("msgattach", SUBDIR_MSGATTACH),
        ]:
            dir_path = os.path.join(fs_path, subdir)
            if os.path.isdir(dir_path):
                try:
                    stats[key] = get_dir_size(dir_path)
                except Exception as e:
                    self._errors.append(f"扫描 {dir_path} 出错: {e}")

        return stats

    # ========== 查询 ==========

    def get_account_stats(self, wxid: str) -> dict:
        """获取指定账号的统计数据"""
        return self._stats.get(wxid, {})

    def get_total_stats(self) -> dict:
        """获取所有账号汇总统计"""
        total = {"image": 0, "video": 0, "file": 0, "msgattach": 0}
        for account_stats in self._stats.values():
            for key in total:
                total[key] += account_stats.get(key, 0)
        total["_all"] = sum(total.values())
        total["_accounts"] = len(self._stats)
        return total

    def get_accounts(self) -> list:
        """获取账号列表"""
        return self._accounts

    def get_errors(self) -> list:
        """获取扫描错误列表"""
        return self._errors

    # ========== 格式化输出 ==========

    def format_stats(self, stats: dict) -> dict:
        """将字节统计数据转为可读字符串"""
        return {
            "image": format_size(stats.get("image", 0)),
            "image_bytes": stats.get("image", 0),
            "video": format_size(stats.get("video", 0)),
            "video_bytes": stats.get("video", 0),
            "file": format_size(stats.get("file", 0)),
            "file_bytes": stats.get("file", 0),
            "msgattach": format_size(stats.get("msgattach", 0)),
            "msgattach_bytes": stats.get("msgattach", 0),
        }
