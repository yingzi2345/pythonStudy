"""
会话解析器 - 读取微信 MultiChat.db 获取会话列表
"""

import os
import sys
import sqlite3

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import MSG_DB_PATH


class SessionParser:
    """微信会话列表解析器"""

    def __init__(self, account_path: str):
        """
        account_path: 微信账号目录路径 (如 .../WeChat Files/wxid_alice001)
        """
        self.account_path = account_path
        self.db_path = os.path.join(account_path, MSG_DB_PATH)
        self._sessions = []     # [{usrName, nickname, chatType}]
        self._error = None

    # ========== 数据加载 ==========

    def load_sessions(self) -> list:
        """加载全部会话，返回 [{usrName, nickname, chatType, typeLabel}]"""
        self._sessions = []
        self._error = None

        if not os.path.exists(self.db_path):
            self._error = f"数据库文件不存在: {self.db_path}"
            return []

        try:
            # 使用只读 URI 模式
            uri = f"file:{self.db_path}?mode=ro"
            conn = sqlite3.connect(uri, uri=True)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            # 检查 Session 表是否存在
            cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='Session'"
            )
            if not cursor.fetchone():
                self._error = "数据库中未找到 Session 表（可能微信版本不兼容）"
                conn.close()
                return []

            # 读取全部会话
            cursor.execute(
                "SELECT usrName, nickname, chatType FROM Session ORDER BY chatType, nickname"
            )
            rows = cursor.fetchall()

            for row in rows:
                session = {
                    "usrName": row["usrName"],
                    "nickname": row["nickname"] or row["usrName"],
                    "chatType": row["chatType"],
                    "typeLabel": "群聊" if row["chatType"] == 1 else "个人",
                }
                self._sessions.append(session)

            conn.close()

        except sqlite3.OperationalError as e:
            if "locked" in str(e).lower() or "database is locked" in str(e).lower():
                self._error = "数据库被微信占用，请关闭微信后重试"
            else:
                self._error = f"数据库读取失败: {e}"
        except Exception as e:
            self._error = f"解析会话失败: {e}"

        return self._sessions

    # ========== 查询 ==========

    def get_sessions(self) -> list:
        """获取全部会话"""
        return self._sessions

    def search(self, keyword: str) -> list:
        """按昵称模糊搜索"""
        if not keyword:
            return self._sessions
        keyword_lower = keyword.lower()
        return [
            s for s in self._sessions
            if keyword_lower in s["nickname"].lower()
        ]

    def filter_by_type(self, chat_type: int) -> list:
        """按类型筛选: 0=个人, 1=群聊, None=全部"""
        if chat_type is None:
            return self._sessions
        return [s for s in self._sessions if s["chatType"] == chat_type]

    def get_session_by_id(self, usr_name: str) -> dict:
        """根据 usrName 获取会话"""
        for s in self._sessions:
            if s["usrName"] == usr_name:
                return s
        return None

    # ========== 文件映射查询 ==========

    def get_file_mappings(self, session_usr_names: list, file_types: list = None,
                          start_date: str = None, end_date: str = None) -> list:
        """
        获取指定会话的媒体文件列表。
        返回 [{file_path, file_type, created_time, session_usrName}]
        """
        if not os.path.exists(self.db_path):
            return []

        try:
            uri = f"file:{self.db_path}?mode=ro"
            conn = sqlite3.connect(uri, uri=True)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            # 检查 FileMapping 表
            cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='FileMapping'"
            )
            if not cursor.fetchone():
                conn.close()
                return []

            # 构建查询
            placeholders = ",".join(["?" for _ in session_usr_names])
            query = f"""
                SELECT file_path, file_type, created_time, session_usrName
                FROM FileMapping
                WHERE session_usrName IN ({placeholders})
            """
            params = session_usr_names.copy()

            if file_types:
                type_placeholders = ",".join(["?" for _ in file_types])
                query += f" AND file_type IN ({type_placeholders})"
                params.extend(file_types)

            if start_date:
                query += " AND created_time >= ?"
                params.append(start_date)
            if end_date:
                query += " AND created_time <= ?"
                params.append(end_date + " 23:59:59")

            query += " ORDER BY created_time DESC"

            cursor.execute(query, params)
            rows = cursor.fetchall()

            results = []
            for row in rows:
                results.append({
                    "file_path": row["file_path"],
                    "file_type": row["file_type"],
                    "created_time": row["created_time"],
                    "session_usrName": row["session_usrName"],
                })

            conn.close()
            return results

        except Exception:
            return []

    # ========== 状态 ==========

    def get_error(self) -> str:
        """获取最后一次操作的错误信息"""
        return self._error

    def is_ready(self) -> bool:
        """数据库是否可用"""
        return os.path.exists(self.db_path) and self._error is None
