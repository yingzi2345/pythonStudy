"""
安全清理模块 - 识别可清理文件，移到回收站，支持恢复和自动过期
"""

import os
import sys
import shutil
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import (
    FILESTORAGE_DIR, SUBDIR_IMAGE, SUBDIR_VIDEO,
    SUBDIR_FILE, SUBDIR_MSGATTACH,
    LARGE_FILE_THRESHOLD, THUMB_PREFIX,
    RECYCLE_DIR, DEFAULT_RECYCLE_DAYS,
)
from utils.helpers import get_dir_size, format_size, ensure_dir, timestamp_str


class SafeCleaner:
    """安全清理器 - 移动文件到回收站而非直接删除"""

    def __init__(self, account_path: str, db_manager,
                 recycle_dir: str = None):
        """
        account_path: 微信账号目录路径
        db_manager:   DBManager 实例
        recycle_dir:  回收站目录，默认使用 config.RECYCLE_DIR
        """
        self.account_path = account_path
        self.db = db_manager
        self.recycle_dir = recycle_dir or RECYCLE_DIR
        ensure_dir(self.recycle_dir)

    # ========== 扫描可清理文件 ==========

    def scan_cleanable(self, rules: dict = None) -> list:
        """
        扫描可清理文件，返回 [{filepath, size, reason, session_nickname}]。
        
        rules = {
            "clean_thumb": True,        # 缩略图缓存
            "clean_large": False,       # 100MB+ 大文件
            "clean_old_days": None,     # N天前的文件 (None=不启用)
            "clean_expired_preview": False,  # 失效预览图 (File 目录下与 Image/Video 不对应的缩略图)
        }
        """
        rules = rules or {}
        results = []

        fs_path = os.path.join(self.account_path, FILESTORAGE_DIR)
        if not os.path.isdir(fs_path):
            return results

        all_image_files = set()
        all_video_files = set()

        # 扫描 Image 目录
        image_dir = os.path.join(fs_path, SUBDIR_IMAGE)
        if os.path.isdir(image_dir):
            for root, dirs, files in os.walk(image_dir):
                for f in files:
                    full_path = os.path.join(root, f)
                    all_image_files.add(full_path)
                    try:
                        size = os.path.getsize(full_path)
                        mtime = os.path.getmtime(full_path)
                    except OSError:
                        continue

                    # 缩略图检测
                    if rules.get("clean_thumb") and f.startswith(THUMB_PREFIX):
                        results.append({
                            "filepath": full_path,
                            "size": size,
                            "reason": "缩略图缓存",
                            "mtime": mtime,
                            "session_nickname": self._infer_session(full_path),
                        })
                        continue

                    # 过期文件检测
                    if rules.get("clean_old_days"):
                        cutoff = (datetime.now() - timedelta(days=rules["clean_old_days"])).timestamp()
                        if mtime < cutoff:
                            results.append({
                                "filepath": full_path,
                                "size": size,
                                "reason": f"超过 {rules['clean_old_days']} 天未访问",
                                "mtime": mtime,
                                "session_nickname": self._infer_session(full_path),
                            })
                            continue

                    # 大文件检测
                    if rules.get("clean_large") and size >= LARGE_FILE_THRESHOLD:
                        results.append({
                            "filepath": full_path,
                            "size": size,
                            "reason": f"大文件 ({format_size(size)})",
                            "mtime": mtime,
                            "session_nickname": self._infer_session(full_path),
                        })

        # 扫描 Video 目录
        video_dir = os.path.join(fs_path, SUBDIR_VIDEO)
        if os.path.isdir(video_dir):
            for root, dirs, files in os.walk(video_dir):
                for f in files:
                    full_path = os.path.join(root, f)
                    all_video_files.add(full_path)
                    try:
                        size = os.path.getsize(full_path)
                        mtime = os.path.getmtime(full_path)
                    except OSError:
                        continue

                    if rules.get("clean_old_days"):
                        cutoff = (datetime.now() - timedelta(days=rules["clean_old_days"])).timestamp()
                        if mtime < cutoff:
                            results.append({
                                "filepath": full_path,
                                "size": size,
                                "reason": f"超过 {rules['clean_old_days']} 天未访问",
                                "mtime": mtime,
                                "session_nickname": self._infer_session(full_path),
                            })
                            continue

                    if rules.get("clean_large") and size >= LARGE_FILE_THRESHOLD:
                        results.append({
                            "filepath": full_path,
                            "size": size,
                            "reason": f"大文件 ({format_size(size)})",
                            "mtime": mtime,
                            "session_nickname": self._infer_session(full_path),
                        })

        # 扫描 File 目录
        file_dir = os.path.join(fs_path, SUBDIR_FILE)
        if os.path.isdir(file_dir):
            for root, dirs, files in os.walk(file_dir):
                for f in files:
                    full_path = os.path.join(root, f)
                    try:
                        size = os.path.getsize(full_path)
                        mtime = os.path.getmtime(full_path)
                    except OSError:
                        continue

                    if rules.get("clean_old_days"):
                        cutoff = (datetime.now() - timedelta(days=rules["clean_old_days"])).timestamp()
                        if mtime < cutoff:
                            results.append({
                                "filepath": full_path,
                                "size": size,
                                "reason": f"超过 {rules['clean_old_days']} 天未访问",
                                "mtime": mtime,
                                "session_nickname": self._infer_session(full_path),
                            })
                            continue

                    if rules.get("clean_large") and size >= LARGE_FILE_THRESHOLD:
                        results.append({
                            "filepath": full_path,
                            "size": size,
                            "reason": f"大文件 ({format_size(size)})",
                            "mtime": mtime,
                            "session_nickname": self._infer_session(full_path),
                        })

        # 扫描 MsgAttach 目录
        attach_dir = os.path.join(fs_path, SUBDIR_MSGATTACH)
        if os.path.isdir(attach_dir):
            for root, dirs, files in os.walk(attach_dir):
                for f in files:
                    full_path = os.path.join(root, f)
                    try:
                        size = os.path.getsize(full_path)
                        mtime = os.path.getmtime(full_path)
                    except OSError:
                        continue

                    if rules.get("clean_old_days"):
                        cutoff = (datetime.now() - timedelta(days=rules["clean_old_days"])).timestamp()
                        if mtime < cutoff:
                            results.append({
                                "filepath": full_path,
                                "size": size,
                                "reason": f"超过 {rules['clean_old_days']} 天未访问",
                                "mtime": mtime,
                                "session_nickname": self._infer_session(full_path),
                            })

        return results

    # ========== 执行清理 ==========

    def move_to_recycle(self, files: list, progress_callback=None) -> int:
        """
        将文件列表移动到回收站。
        返回成功移动的数量。
        """
        success = 0
        total = len(files)

        for idx, file_info in enumerate(files):
            if progress_callback:
                progress_callback(idx + 1, total, f"清理中 ({idx + 1}/{total})")

            if self._move_one(file_info):
                success += 1

        return success

    def _move_one(self, file_info: dict) -> bool:
        """移动单个文件到回收站"""
        src = file_info["filepath"]
        if not os.path.exists(src):
            return False

        # 安全检查：绝对不操作 Msg 目录下的 .db 文件
        src_norm = os.path.normpath(src).lower()
        if "\\msg\\" in src_norm and src_norm.endswith(".db"):
            return False

        # 仅操作 FileStorage 下的文件
        fs_dir = os.path.join(self.account_path, FILESTORAGE_DIR)
        fs_norm = os.path.normpath(fs_dir).lower()
        if not src_norm.startswith(fs_norm):
            return False

        # 构建回收站文件名：时间戳_原文件名
        basename = os.path.basename(src)
        ts = timestamp_str()
        recycle_name = f"{ts}_{basename}"
        dst = os.path.join(self.recycle_dir, recycle_name)

        # 处理重名
        counter = 1
        while os.path.exists(dst):
            name, ext = os.path.splitext(recycle_name)
            recycle_name = f"{name}_{counter}{ext}"
            dst = os.path.join(self.recycle_dir, recycle_name)
            counter += 1

        try:
            shutil.move(src, dst)
            # 记录到数据库
            self.db.add_recycle_file(
                original_path=src,
                recycle_path=dst,
                original_size=file_info.get("size", 0),
                session_nickname=file_info.get("session_nickname", ""),
            )
            return True
        except Exception:
            return False

    # ========== 恢复 ==========

    def restore(self, file_ids: list, progress_callback=None) -> dict:
        """
        从回收站恢复文件。
        返回 {success: int, fail: int, failures: [(id, error)]}
        """
        result = {"success": 0, "fail": 0, "failures": []}

        # 获取回收站记录
        all_files = self.db.get_recycle_files()
        id_set = set(file_ids)

        for rf in all_files:
            if rf["id"] not in id_set:
                continue

            recycle_path = rf["recycle_path"]
            original_path = rf["original_path"]

            if not os.path.exists(recycle_path):
                result["fail"] += 1
                result["failures"].append((rf["id"], f"回收站文件不存在: {recycle_path}"))
                continue

            # 确保原始目录存在
            orig_dir = os.path.dirname(original_path)
            if not os.path.exists(orig_dir):
                try:
                    ensure_dir(orig_dir)
                except Exception as e:
                    result["fail"] += 1
                    result["failures"].append((rf["id"], f"无法创建目录: {e}"))
                    continue

            try:
                # 如果原始路径已有文件，先改名
                if os.path.exists(original_path):
                    base, ext = os.path.splitext(original_path)
                    backup = f"{base}_restored_conflict{ext}"
                    shutil.move(recycle_path, backup)
                else:
                    shutil.move(recycle_path, original_path)

                self.db.remove_recycle_record(rf["id"])
                result["success"] += 1
            except Exception as e:
                result["fail"] += 1
                result["failures"].append((rf["id"], str(e)))

        return result

    # ========== 自动清理过期回收站 ==========

    def auto_purge(self, retention_days: int = None) -> int:
        """
        清理回收站中超过保留期的文件（物理删除）。
        返回删除数量。
        """
        if retention_days is None:
            retention_days = DEFAULT_RECYCLE_DAYS

        expired = self.db.get_expired_files(retention_days)
        count = 0

        for rf in expired:
            recycle_path = rf["recycle_path"]
            if os.path.exists(recycle_path):
                try:
                    os.remove(recycle_path)
                except OSError:
                    pass
            self.db.remove_recycle_record(rf["id"])
            count += 1

        return count

    # ========== 辅助 ==========

    def _infer_session(self, filepath: str) -> str:
        """从文件名推断会话昵称（简单推断）"""
        basename = os.path.basename(filepath)
        # 尝试提取文件名中可能的人名部分
        parts = basename.replace(".", "_").split("_")
        # 跳过时间戳、thumb 前缀、扩展名等
        known_patterns = {"thumb", "2026", "2025", "2024"}
        for part in parts:
            if part.lower() not in known_patterns and len(part) > 1:
                return part
        return "未知"

    def get_recycle_stats(self) -> dict:
        """获取回收站统计"""
        files = self.db.get_recycle_files()
        total_size = sum(f.get("original_size", 0) for f in files)
        return {
            "count": len(files),
            "total_size": total_size,
            "total_size_formatted": format_size(total_size),
        }

    def get_recycle_files(self) -> list:
        """获取回收站中所有文件记录"""
        return self.db.get_recycle_files()
