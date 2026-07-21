"""
工具函数：文件大小格式化、日期处理、路径处理
"""

import os
import hashlib
from datetime import datetime


def format_size(size_bytes: int) -> str:
    """将字节数转换为可读的大小字符串 (B/KB/MB/GB)"""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.2f} MB"
    else:
        return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"


def get_file_hash(filepath: str, algorithm: str = "sha256") -> str:
    """计算文件哈希值（SHA256），用于增量导出去重"""
    h = hashlib.new(algorithm)
    try:
        with open(filepath, "rb") as f:
            while chunk := f.read(8192):
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return ""


def get_dir_size(dirpath: str) -> int:
    """递归计算目录总大小（字节）"""
    total = 0
    try:
        for dirpath_current, _, filenames in os.walk(dirpath):
            for filename in filenames:
                filepath = os.path.join(dirpath_current, filename)
                try:
                    total += os.path.getsize(filepath)
                except OSError:
                    continue
    except Exception:
        pass
    return total


def ensure_dir(dirpath: str) -> bool:
    """确保目录存在，不存在则创建，返回是否成功"""
    try:
        os.makedirs(dirpath, exist_ok=True)
        return True
    except Exception:
        return False


def safe_filename(name: str) -> str:
    """清理文件名中的非法字符"""
    illegal_chars = '<>:"/\\|?*'
    for char in illegal_chars:
        name = name.replace(char, "_")
    # 截断过长文件名（Windows 最大 255 字符）
    if len(name) > 200:
        name = name[:200]
    return name.strip()


def get_disk_free_space(path: str) -> int:
    """获取指定路径所在磁盘的剩余空间（字节）"""
    try:
        import shutil
        return shutil.disk_usage(path).free
    except Exception:
        return -1


def timestamp_str(dt: datetime = None) -> str:
    """生成时间戳字符串 yyyyMMdd_HHmmss"""
    if dt is None:
        dt = datetime.now()
    return dt.strftime("%Y%m%d_%H%M%S")


def log_timestamp() -> str:
    """生成日志用时间戳 [HH:mm:ss]"""
    return datetime.now().strftime("[%H:%M:%S]")


def parse_file_date(filename: str) -> datetime:
    """
    尝试从文件名解析日期。
    微信缓存文件名通常是时间戳格式。
    返回 datetime 对象，解析失败返回 None。
    """
    # 尝试从文件名提取 yyyyMMdd 或 yyyyMMddHHmmss 格式
    import re
    # 匹配 8 位日期: 20260703
    match = re.search(r'(\d{8})', filename)
    if match:
        date_str = match.group(1)
        try:
            return datetime.strptime(date_str, "%Y%m%d")
        except ValueError:
            pass
    return None
