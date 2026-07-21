"""
导出增量去重验证测试
1. 清空 export_record 表
2. 首次导出 → 应有文件实际复制
3. 二次导出 → 全部跳过（SHA256 去重）
"""
import os
import sys
import sqlite3

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.db_manager import DBManager
from core.scanner import WeChatScanner
from core.session_parser import SessionParser
from core.exporter import BatchExporter
from config import DB_PATH

# UTF-8 stdout
sys.stdout.reconfigure(encoding='utf-8')

print("=" * 60)
print("导出增量去重验证测试")
print("=" * 60)

# 1. 初始化
db = DBManager()

# 2. 清空 export_record 表
conn = sqlite3.connect(db.db_path)
conn.execute("DELETE FROM export_record")
conn.commit()
conn.close()
print("[OK] 已清空导出记录")

# 验证确实清空了
assert db.get_export_count() == 0, "清空后导出记录应为0"
print(f"[OK] 导出记录数: {db.get_export_count()}")

# 3. 扫描
scanner = WeChatScanner()
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
mock_root = os.path.join(project_root, "mock", "mock_data", "WeChat Files")
stats = scanner.scan(mock_root)
accounts = scanner.get_accounts()
total = scanner.get_total_stats()
print(f"[OK] 扫描完成: {len(accounts)} 个账号, 总占用 {total['_all']} bytes")

# 4. 解析会话
account = accounts[0]
account_path = os.path.join(mock_root, account)
parser = SessionParser(account_path)
sessions = parser.load_sessions()
print(f"[OK] 账号 {account}: {len(sessions)} 个会话")

# 选张三的会话
zhangsan = [s for s in sessions if s["usrName"] == "wxid_zhangsan"]
print(f"[OK] 张三: {zhangsan[0]['nickname'] if zhangsan else 'N/A'}")

# 5. 准备导出目录
export_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_export_output")
os.makedirs(export_dir, exist_ok=True)

# 6. 第一次导出
print("\n--- 第1次导出 (应实际复制文件) ---")
exporter = BatchExporter(
    account_path=account_path,
    sessions=zhangsan,
    file_types=["image", "file"],
    export_dir=export_dir,
    start_date=None,
    end_date=None,
    db_manager=db,
)
result = exporter.export()
print(f"成功: {result.get('success', 0)}, 失败: {result.get('fail', 0)}, 跳过: {result.get('skip', 0)}")
assert result.get('success', 0) > 0, "第一次导出应有成功文件"
print(f"[OK] 第1次导出成功")

# 验证导出目录有文件
file_count = sum(1 for _ in os.walk(export_dir) for f in _[2])
print(f"[OK] 导出目录文件数: {file_count}")

# 验证导出记录已写入
export_count_1 = db.get_export_count()
print(f"[OK] 导出记录数: {export_count_1}")
assert export_count_1 > 0, "导出后应有记录"

# 7. 第二次导出
print("\n--- 第2次导出 (应全部跳过) ---")
exporter2 = BatchExporter(
    account_path=account_path,
    sessions=zhangsan,
    file_types=["image", "file"],
    export_dir=export_dir,
    start_date=None,
    end_date=None,
    db_manager=db,
)
result2 = exporter2.export()
print(f"成功: {result2.get('success', 0)}, 失败: {result2.get('fail', 0)}, 跳过: {result2.get('skip', 0)}")
assert result2.get('success', 0) == 0, "第二次导出应全部跳过"
assert result2.get('skip', 0) > 0, "第二次导出应有跳过项"
print(f"[OK] 第2次导出正确跳过所有文件（增量去重生效）")

# 验证导出记录数不变
export_count_2 = db.get_export_count()
assert export_count_2 == export_count_1, f"二次导出后记录数应不变: {export_count_1} vs {export_count_2}"
print(f"[OK] 导出记录数未变: {export_count_2}")

print("\n" + "=" * 60)
print("导出增量去重验证: 全部通过 ✓")
print("=" * 60)
