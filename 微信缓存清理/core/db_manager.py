"""
本地数据库管理器 - SQLite
管理: 软件配置、导出记录、回收站信息
"""

import os
import sys
import sqlite3
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import (
    DATA_DIR, DB_PATH, RECYCLE_DIR,
    DEFAULT_RECYCLE_DAYS,
    CONFIG_KEY_CACHE_PATH, CONFIG_KEY_EXPORT_PATH,
    CONFIG_KEY_RECYCLE_DAYS, CONFIG_KEY_LAST_SCAN,
    CONFIG_KEY_ACCOUNT_WXID,
)
from utils.helpers import ensure_dir


class DBManager:
    """本地 SQLite 数据库管理器"""

    def __init__(self, db_path: str = None):
        self.db_path = db_path or DB_PATH
        ensure_dir(os.path.dirname(self.db_path))
        self._init_db()

    def _init_db(self):
        """初始化数据库表"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # 配置表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)

        # 导出记录表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS export_record (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                file_hash TEXT NOT NULL,
                file_path TEXT,
                export_time TEXT NOT NULL,
                UNIQUE(file_hash)
            )
        """)

        # 回收站表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS recycle_file (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                original_path TEXT NOT NULL,
                recycle_path TEXT NOT NULL,
                original_size INTEGER DEFAULT 0,
                session_nickname TEXT,
                delete_time TEXT NOT NULL
            )
        """)

        # 设置默认配置项
        defaults = {
            CONFIG_KEY_CACHE_PATH: "",
            CONFIG_KEY_EXPORT_PATH: "",
            CONFIG_KEY_RECYCLE_DAYS: str(DEFAULT_RECYCLE_DAYS),
            CONFIG_KEY_LAST_SCAN: "",
            CONFIG_KEY_ACCOUNT_WXID: "",
        }
        for key, value in defaults.items():
            cursor.execute(
                "INSERT OR IGNORE INTO config (key, value) VALUES (?, ?)",
                (key, value)
            )

        conn.commit()
        conn.close()

    # ========== 配置管理 ==========

    def get_config(self, key: str, default: str = "") -> str:
        """获取配置值"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM config WHERE key = ?", (key,))
        row = cursor.fetchone()
        conn.close()
        return row[0] if row else default

    def set_config(self, key: str, value: str):
        """设置配置值"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR REPLACE INTO config (key, value) VALUES (?, ?)",
            (key, value)
        )
        conn.commit()
        conn.close()

    def get_all_config(self) -> dict:
        """获取全部配置"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT key, value FROM config")
        rows = cursor.fetchall()
        conn.close()
        return {row["key"]: row["value"] for row in rows}

    # ========== 导出记录 ==========

    def is_exported(self, file_hash: str) -> bool:
        """检查文件是否已导出"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COUNT(*) FROM export_record WHERE file_hash = ?",
            (file_hash,)
        )
        count = cursor.fetchone()[0]
        conn.close()
        return count > 0

    def add_export_record(self, session_id: str, file_hash: str, file_path: str):
        """添加导出记录"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT OR IGNORE INTO export_record (session_id, file_hash, file_path, export_time) VALUES (?, ?, ?, ?)",
                (session_id, file_hash, file_path, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            )
            conn.commit()
        except Exception:
            pass
        finally:
            conn.close()

    def get_export_count(self) -> int:
        """获取已导出文件总数"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM export_record")
        count = cursor.fetchone()[0]
        conn.close()
        return count

    # ========== 回收站管理 ==========

    def add_recycle_file(self, original_path: str, recycle_path: str,
                         original_size: int = 0, session_nickname: str = "") -> int:
        """添加回收站记录，返回记录 ID"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO recycle_file 
               (original_path, recycle_path, original_size, session_nickname, delete_time) 
               VALUES (?, ?, ?, ?, ?)""",
            (original_path, recycle_path, original_size, session_nickname,
             datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        )
        record_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return record_id

    def get_recycle_files(self) -> list:
        """获取所有回收站文件"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM recycle_file ORDER BY delete_time DESC"
        )
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]

    def get_recycle_file(self, file_id: int) -> dict:
        """获取单个回收站文件记录"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM recycle_file WHERE id = ?", (file_id,))
        row = cursor.fetchone()
        conn.close()
        return dict(row) if row else None

    def remove_recycle_record(self, file_id: int):
        """删除回收站记录（文件需自行处理）"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM recycle_file WHERE id = ?", (file_id,))
        conn.commit()
        conn.close()

    def get_recycle_total_size(self) -> int:
        """获取回收站总大小"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COALESCE(SUM(original_size), 0) FROM recycle_file")
        total = cursor.fetchone()[0]
        conn.close()
        return total

    def get_expired_files(self, retention_days: int = None) -> list:
        """获取过期回收站文件"""
        if retention_days is None:
            retention_days = int(self.get_config(CONFIG_KEY_RECYCLE_DAYS, str(DEFAULT_RECYCLE_DAYS)))

        expire_date = datetime.now() - timedelta(days=retention_days)
        expire_str = expire_date.strftime("%Y-%m-%d %H:%M:%S")

        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM recycle_file WHERE delete_time < ?",
            (expire_str,)
        )
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]

    # ========== 重置 ==========

    def reset_all(self):
        """清空全部本地数据"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM export_record")
        cursor.execute("DELETE FROM recycle_file")
        conn.commit()
        conn.close()
