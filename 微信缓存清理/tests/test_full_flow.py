# -*- coding: utf-8 -*-
"""
全流程集成测试：扫描 → 会话列表 → 导出 → 清理扫描 → 清理执行 → 恢复
使用 mock 数据模拟完整的用户操作流程
"""

import os
import sys
import shutil
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.scanner import WeChatScanner
from core.session_parser import SessionParser
from core.exporter import BatchExporter
from core.cleaner import SafeCleaner
from core.db_manager import DBManager

# ===== 测试计数 =====
passed = 0
failed = 0
errors = []


def check(description, condition):
    global passed, failed
    if condition:
        passed += 1
        print(f"  [PASS] {description}")
    else:
        failed += 1
        print(f"  [FAIL] {description}  <-- FAIL")
        errors.append(description)


def step(number, title):
    print(f"\n{'─'*50}")
    print(f"  Step {number}: {title}")
    print(f"{'─'*50}")


# ============================================================
# 准备
# ============================================================
print("=" * 60)
print("  全流程集成测试")
print("  扫描 → 会话 → 导出 → 清理 → 恢复")
print("=" * 60)

db = DBManager()

mock_root = os.path.join(
    os.path.dirname(__file__), "..", "mock", "mock_data", "WeChat Files"
)
mock_root = os.path.abspath(mock_root)

if not os.path.isdir(mock_root):
    print("\n✗ Mock 数据不存在，请先运行 python mock/generate_mock.py")
    sys.exit(1)

print(f"\nMock 数据路径: {mock_root}")

# ============================================================
# Step 1: 扫描缓存目录
# ============================================================
step(1, "扫描 WeChat Files 目录")

scanner = WeChatScanner()
scanner.scan(mock_root, progress_callback=lambda *args: None)

accounts = scanner.get_accounts()
check(f"发现账号: {len(accounts)} 个", len(accounts) >= 2)
for a in accounts:
    print(f"    - {a}")

stats = scanner.get_total_stats()
total_size = sum(v for k, v in stats.items() if k != "_accounts" and isinstance(v, (int, float)))
check(f"总计大小 > 0", total_size > 0)
check(f"含 _accounts 键", "_accounts" in stats)

formatted = scanner.format_stats(stats)
print(f"    总计: {formatted.get('_all', 'N/A')}")

errors_list = scanner.get_errors()
check("扫描无错误", len(errors_list) == 0)

# ============================================================
# Step 2: 加载会话列表
# ============================================================
step(2, "加载会话列表 (wxid_alice001)")

account_path = os.path.join(mock_root, "wxid_alice001")
check("账号目录存在", os.path.isdir(account_path))

parser = SessionParser(account_path)
check("SessionParser ready", parser.is_ready())

sessions = parser.load_sessions()
check(f"会话数 > 0", len(sessions) > 0)
for s in sessions:
    label = s.get("typeLabel", "?")
    print(f"    {s.get('nickname', '?')} ({label}) - {s.get('usrName', '?')}")

# 搜索
results_zhang = parser.search("张三")
check("搜索「张三」有结果", len(results_zhang) > 0)

# 按类型
personal = parser.filter_by_type(0)
group = parser.filter_by_type(1)
print(f"    个人会话: {len(personal)}  群聊: {len(group)}")

# ============================================================
# Step 3: 批量导出
# ============================================================
step(3, "批量导出（所有会话 → 图片+文档）")

# 清空之前的导出记录
db.reset_all()

with tempfile.TemporaryDirectory() as export_dir:
    exporter = BatchExporter(
        account_path=account_path,
        sessions=sessions,
        file_types=["image", "file"],
        export_dir=export_dir,
        db_manager=db,
    )
    result = exporter.export()

    check("导出完成", isinstance(result, dict))
    check(f"total > 0", result.get("total", 0) > 0)
    check(f"success > 0", result.get("success", 0) > 0)
    print(f"    总计: {result['total']}  成功: {result['success']}  "
          f"跳过: {result.get('skip', 0)}  失败: {result.get('fail', 0)}")

    # 检查导出目录
    contents = os.listdir(export_dir)
    check(f"导出目录有内容: {len(contents)} 个目录", len(contents) > 0)
    for d in contents:
        sub = os.path.join(export_dir, d)
        if os.path.isdir(sub):
            sub_contents = os.listdir(sub)
            print(f"    {d}/: {len(sub_contents)} 个项目")

    # 验证输出文件
    total_files = 0
    for root, _, files in os.walk(export_dir):
        total_files += len(files)
    check(f"导出文件总数 = success", total_files == result.get("success", 0))

    # ============================================================
    # Step 3b: 增量导出验证
    # ============================================================
    step("3b", "增量导出（相同参数 → 全部跳过）")

    exporter2 = BatchExporter(
        account_path=account_path,
        sessions=sessions,
        file_types=["image", "file"],
        export_dir=export_dir,
        db_manager=db,
    )
    result2 = exporter2.export()
    check(f"第二次导出 success=0 (全部跳过)", result2.get("success", 0) == 0)
    check(f"第二次导出 skip > 0", result2.get("skip", 0) > 0)
    print(f"    跳过: {result2.get('skip', 0)}  (增量导出生效)")

# ============================================================
# Step 4: 清理扫描
# ============================================================
step(4, "清理扫描（缩略缓存 + 大文件）")

cleaner = SafeCleaner(account_path=account_path, db_manager=db)

# 扫描缩略图
files_thumb = cleaner.scan_cleanable(rules={"clean_thumb": True})
check(f"缩略图扫描: 发现 {len(files_thumb)} 个", len(files_thumb) > 0)
for f in files_thumb[:3]:
    print(f"    thumb: {os.path.basename(f['filepath'])} ({f['reason']})")

# 扫描大文件
files_large = cleaner.scan_cleanable(rules={"clean_large": True})
print(f"    大文件: {len(files_large)} 个")

# ============================================================
# Step 5: 清理执行 → 恢复
# ============================================================
step(5, "清理执行 + 恢复")

# 使用临时回收站
with tempfile.TemporaryDirectory() as recycle_tmp:
    cleaner2 = SafeCleaner(
        account_path=account_path,
        db_manager=db,
        recycle_dir=recycle_tmp,
    )

    # 获取缩略图列表
    thumbs = cleaner2.scan_cleanable(rules={"clean_thumb": True})
    original_paths = [f["filepath"] for f in thumbs]

    check("有缩略图可清理", len(thumbs) > 0)

    if len(thumbs) > 0:
        # 执行清理
        moved = cleaner2.move_to_recycle(thumbs)
        check(f"move_to_recycle 成功: {moved}", moved == len(thumbs))

        # 源文件确实被移走了
        for fp in original_paths:
            check(f"源文件已移走: {os.path.basename(fp)}",
                  not os.path.exists(fp))

        # 回收站有记录
        recycle_files = cleaner2.get_recycle_files()
        check("回收站有记录", len(recycle_files) == moved)

        # 恢复
        restore_ids = [rf["id"] for rf in recycle_files]
        restore_result = cleaner2.restore(restore_ids)
        check(f"恢复成功: {restore_result['success']}",
              restore_result["success"] == moved)
        check(f"恢复失败: {restore_result['fail']}",
              restore_result["fail"] == 0)

        # 文件回到原位
        restored = sum(1 for fp in original_paths if os.path.exists(fp))
        check(f"文件已恢复: {restored}/{len(original_paths)}",
              restored == len(original_paths))

        # 回收站记录清空
        after = cleaner2.get_recycle_files()
        check("恢复后回收站为空", len(after) == 0)

# ============================================================
# Step 6: 多账号扫描
# ============================================================
step(6, "多账号扫描验证")

# bob002 账号
account_bob = os.path.join(mock_root, "wxid_bob002")
check("bob002 目录存在", os.path.isdir(account_bob))

parser_bob = SessionParser(account_bob)
check("bob002 parser ready", parser_bob.is_ready())
sessions_bob = parser_bob.load_sessions()
check("bob002 有会话", len(sessions_bob) > 0)
for s in sessions_bob:
    print(f"    {s.get('nickname', '?')} ({s.get('typeLabel', '?')})")

# ============================================================
# Step 7: 时间范围筛选导出
# ============================================================
step(7, "时间范围筛选导出")

from datetime import datetime, timedelta

# 模拟：只导出最近3天的文件（2026-07-01 ~ 2026-07-03）
start = datetime(2026, 7, 1)
end = datetime(2026, 7, 4)

with tempfile.TemporaryDirectory() as export_dir3:
    exporter3 = BatchExporter(
        account_path=account_path,
        sessions=sessions,
        file_types=["image"],
        export_dir=export_dir3,
        db_manager=db,
        start_date=start,
        end_date=end,
    )
    result3 = exporter3.export()
    check("时间范围导出 不抛异常", isinstance(result3, dict))
    print(f"    图片导出: total={result3['total']} success={result3['success']}")

# ============================================================
# 总结
# ============================================================
print(f"\n{'='*60}")
print(f"  全流程集成测试 总结")
print(f"{'='*60}")
print(f"  通过: {passed}/{passed + failed}")
if failed > 0:
    print(f"  失败: {failed}/{passed + failed}")
    print(f"  失败项目:")
    for e in errors:
        print(f"    - {e}")

print(f"\n{'全部通过！' if failed == 0 else '存在失败项，请检查。'}")
sys.exit(0 if failed == 0 else 1)
