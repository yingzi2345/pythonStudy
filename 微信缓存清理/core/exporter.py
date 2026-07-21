"""
批量导出引擎 - 将指定会话的媒体文件复制到用户目录，按会话/类型分层归档
"""

import os
import sys
import shutil
import sqlite3
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import (
    FILESTORAGE_DIR, RESOURCE_TYPES,
    SUBDIR_IMAGE, SUBDIR_VIDEO, SUBDIR_FILE, SUBDIR_MSGATTACH,
)
from utils.helpers import (
    get_file_hash, get_disk_free_space, format_size,
    safe_filename, timestamp_str, ensure_dir,
)


# 文件类型 -> FileStorage 子目录映射
TYPE_TO_SUBDIR = {
    "image": SUBDIR_IMAGE,
    "video": SUBDIR_VIDEO,
    "file": SUBDIR_FILE,
    "msgattach": SUBDIR_MSGATTACH,
}


class BatchExporter:
    """批量导出引擎"""

    def __init__(self, account_path: str, sessions: list, file_types: list,
                 export_dir: str, db_manager, start_date: str = None,
                 end_date: str = None, progress_callback=None):
        """
        account_path: 微信账号目录路径
        sessions:     [{usrName, nickname, ...}] 选中的会话列表
        file_types:   ["image", "video", "file"]
        export_dir:   用户选择的导出根目录
        db_manager:   DBManager 实例 (用于增量导出去重)
        start_date:   "YYYY-MM-DD" 起始日期 (含)
        end_date:     "YYYY-MM-DD" 结束日期 (含)
        progress_callback(current, total, message): 进度回调
        """
        self.account_path = account_path
        self.sessions = sessions
        self.file_types = file_types
        self.export_dir = export_dir
        self.db = db_manager
        self.start_date = start_date
        self.end_date = end_date
        self.progress_callback = progress_callback

        # 统计数据
        self._total_files = 0
        self._success_count = 0
        self._skip_count = 0
        self._fail_count = 0
        self._total_bytes = 0
        self._failures = []   # [(file_path, error_message)]

    # ========== 主导出流程 ==========

    def export(self) -> dict:
        """
        执行导出，返回统计结果。
        """
        self._total_files = 0
        self._success_count = 0
        self._skip_count = 0
        self._fail_count = 0
        self._total_bytes = 0
        self._failures = []

        fs_path = os.path.join(self.account_path, FILESTORAGE_DIR)
        if not os.path.isdir(fs_path):
            return self._build_result()

        # 1. 收集所有待导出文件（文件路径 + 会话映射）
        file_list = self._collect_files(fs_path)
        self._total_files = len(file_list)

        if self._total_files == 0:
            return self._build_result()

        # 2. 预检：目标目录可用空间
        estimated_size = sum(f["size"] for f in file_list)
        free = get_disk_free_space(self.export_dir)
        if free > 0 and estimated_size > free:
            need = format_size(estimated_size)
            avail = format_size(free)
            return {
                "error": f"目标磁盘空间不足：需要 {need}，可用 {avail}",
                "total": self._total_files,
                "success": 0, "skip": 0, "fail": 0,
                "total_bytes": 0, "failures": [],
            }

        # 3. 逐个导出文件
        session_name_map = {s["usrName"]: s["nickname"] for s in self.sessions}

        for idx, file_info in enumerate(file_list):
            if self.progress_callback:
                self.progress_callback(
                    idx + 1, self._total_files,
                    f"导出中 ({idx + 1}/{self._total_files})"
                )

            self._export_one(file_info, session_name_map)

        return self._build_result()

    # ========== 文件收集 ==========

    def _collect_files(self, fs_path: str) -> list:
        """收集所有类型目录下匹配日期范围的媒体文件"""
        file_list = []

        for ftype in self.file_types:
            subdir = TYPE_TO_SUBDIR.get(ftype)
            if not subdir:
                continue

            type_dir = os.path.join(fs_path, subdir)
            if not os.path.isdir(type_dir):
                continue

            for root, dirs, files in os.walk(type_dir):
                for filename in files:
                    filepath = os.path.join(root, filename)
                    try:
                        stat = os.stat(filepath)
                    except OSError:
                        continue

                    file_mtime = datetime.fromtimestamp(stat.st_mtime)

                    # 日期过滤
                    if self.start_date:
                        try:
                            start_dt = self._to_datetime(self.start_date)
                            if file_mtime < start_dt:
                                continue
                        except (ValueError, TypeError):
                            pass

                    if self.end_date:
                        try:
                            end_dt = self._to_datetime(self.end_date)
                            # 包含当天结束
                            end_dt = end_dt.replace(hour=23, minute=59, second=59)
                            if file_mtime > end_dt:
                                continue
                        except (ValueError, TypeError):
                            pass

                    file_list.append({
                        "filepath": filepath,
                        "filename": filename,
                        "file_type": ftype,
                        "size": stat.st_size,
                        "mtime": file_mtime,
                    })

        return file_list

    def _export_one(self, file_info: dict, session_name_map: dict):
        """导出单个文件"""
        src = file_info["filepath"]
        filename = file_info["filename"]
        ftype = file_info["file_type"]
        fsize = file_info["size"]
        mtime = file_info["mtime"]

        # 计算哈希（增量导出去重）
        try:
            file_hash = get_file_hash(src)
        except Exception as e:
            self._fail_count += 1
            self._failures.append((src, f"哈希计算失败: {e}"))
            return

        # 增量导出检查
        if self.db.is_exported(file_hash):
            self._skip_count += 1
            return

        # 构建目标路径: export_dir/会话昵称/类别/时间戳_原文件名
        # 从文件名尝试推断会话（取文件名中下划线分隔的第二段）
        session_nickname = self._infer_nickname(filename, session_name_map)
        type_label = RESOURCE_TYPES.get(ftype, ftype)

        # 目标子目录
        dst_dir = os.path.join(self.export_dir, safe_filename(session_nickname), type_label)
        ensure_dir(dst_dir)

        # 文件名：时间戳_原文件名
        ts = mtime.strftime("%Y%m%d_%H%M%S")
        safe_name = safe_filename(filename)
        dst_name = f"{ts}_{safe_name}"
        dst = os.path.join(dst_dir, dst_name)

        # 处理重名
        counter = 1
        while os.path.exists(dst):
            name, ext = os.path.splitext(dst_name)
            dst_name = f"{name}_{counter}{ext}"
            dst = os.path.join(dst_dir, dst_name)
            counter += 1

        # 复制文件
        try:
            shutil.copy2(src, dst)
            self._success_count += 1
            self._total_bytes += fsize
            # 记录导出
            self.db.add_export_record(
                session_nickname, file_hash, dst
            )
        except Exception as e:
            self._fail_count += 1
            self._failures.append((src, str(e)))

    def _infer_nickname(self, filename: str, name_map: dict) -> str:
        """
        从文件名推断所属会话昵称。
        mock 数据文件名格式: {日期}{时间}_{会话简称}_{描述}.{ext}
        真实 WeChat 文件名各有不同，这里取首段匹配。
        """
        for usr_name, nickname in name_map.items():
            # 检查文件名是否包含 usrName 中可识别部分
            # mock 数据格式: ..._zhangsan_... 或 ..._workgroup_... 等
            parts = filename.replace(".", "_").split("_")
            for part in parts:
                if part.lower() in usr_name.lower() or part.lower() in nickname.lower():
                    return nickname
        return "未分类"

    @staticmethod
    def _to_datetime(value):
        """将字符串或 datetime 对象统一转为 datetime。
        支持: "YYYY-MM-DD" 字符串, datetime 对象, None"""
        if value is None:
            return None
        if isinstance(value, datetime):
            return value
        return datetime.strptime(value, "%Y-%m-%d")

    # ========== 结果 ==========

    def _build_result(self) -> dict:
        return {
            "total": self._total_files,
            "success": self._success_count,
            "skip": self._skip_count,
            "fail": self._fail_count,
            "total_bytes": self._total_bytes,
            "failures": self._failures,
            "error": None,
        }

    @staticmethod
    def format_result(result: dict) -> str:
        """格式化导出结果为可读字符串"""
        if result.get("error"):
            return f"导出失败: {result['error']}"

        lines = [
            f"导出完成",
            f"  总文件: {result['total']}",
            f"  成功: {result['success']}",
            f"  跳过(已存在): {result['skip']}",
            f"  失败: {result['fail']}",
            f"  总大小: {format_size(result['total_bytes'])}",
        ]
        if result["failures"]:
            lines.append(f"  失败详情:")
            for path, err in result["failures"][:5]:
                lines.append(f"    - {os.path.basename(path)}: {err}")
            if len(result["failures"]) > 5:
                lines.append(f"    ... 等 {len(result['failures']) - 5} 个")
        return "\n".join(lines)
