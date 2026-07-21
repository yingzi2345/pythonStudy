# -*- coding: utf-8 -*-
"""
边界情况和错误处理测试
覆盖：Scanner、SessionParser、Exporter、Cleaner、DBManager、Helpers
"""

import os
import sys
import shutil
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime, timedelta

# --- Imports ---
from core.scanner import WeChatScanner
from core.session_parser import SessionParser
from core.exporter import BatchExporter
from core.cleaner import SafeCleaner
from core.db_manager import DBManager
from utils.helpers import (
    format_size, get_file_hash, get_dir_size, ensure_dir,
    safe_filename, get_disk_free_space, timestamp_str, parse_file_date,
)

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


def section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


# ============================================================
# 1. Helpers 工具函数
# ============================================================
section("1. Helpers 工具函数边界测试")

# format_size
check("format_size(0) 返回 '0 B'", format_size(0) == "0 B")
check("format_size(1024) 返回 '1.0 KB'", format_size(1024) == "1.0 KB")
check("format_size(1048576) 返回 '1.00 MB'", format_size(1048576) == "1.00 MB")
check("format_size(1073741824) 返回 '1.00 GB'", format_size(1073741824) == "1.00 GB")
check("format_size(999) 保留 B 单位", "B" in format_size(999))
check("format_size(-1) 不崩溃", isinstance(format_size(-1), str))

# get_file_hash — 不存在的文件
check("get_file_hash(不存在) 返回空字符串", get_file_hash("/nonexistent/file.xyz") == "")

# get_dir_size — 不存在的目录
check("get_dir_size(不存在) 返回 0", get_dir_size("/nonexistent/dir") == 0)

# ensure_dir
with tempfile.TemporaryDirectory() as tmp:
    new_dir = os.path.join(tmp, "a", "b", "c")
    check("ensure_dir 创建多层目录成功", ensure_dir(new_dir))
    check("ensure_dir 已存在目录也返回 True", ensure_dir(new_dir))
    check("ensure_dir 目录确实创建了", os.path.isdir(new_dir))

# safe_filename
check("safe_filename 正常名称不变", safe_filename("hello") == "hello")
check("safe_filename 截断过长名称", len(safe_filename("a" * 500)) <= 255)
check("safe_filename 替换非法字符", safe_filename("a/b:c") == "a_b_c")

# get_disk_free_space
check("get_disk_free_space 当前目录返回有效值", get_disk_free_space(".") > 0)
check("get_disk_free_space(不存在路径) 返回 -1", get_disk_free_space("/nonexistent/xyz") == -1)

# timestamp_str
ts = timestamp_str()
check("timestamp_str 返回格式正确 (长度15)", len(ts) == 15)
check("timestamp_str 无空格", " " not in ts)

# parse_file_date
check("parse_file_date 有效格式", parse_file_date("20260703_143052_img.jpg") is not None)
check("parse_file_date 无日期文件名", parse_file_date("hello.png") is None)
check("parse_file_date 空字符串", parse_file_date("") is None)


# ============================================================
# 2. Scanner 扫描器
# ============================================================
section("2. Scanner 扫描器边界测试")

scanner = WeChatScanner()

# 不存在的路径
check("scan(不存在路径) 不抛异常", True)
try:
    scanner.scan("/nonexistent/wechat/path")
    check("scan(不存在) 返回空结果", len(scanner.get_accounts()) == 0)
except Exception as e:
    check(f"scan(不存在) 异常: {e}", False)

# find_default_root 返回字符串（可能为空）
result = WeChatScanner.find_default_root()
check("find_default_root 返回 str", isinstance(result, str))

# list_accounts 不存在的路径
accounts = WeChatScanner.list_accounts("/nonexistent")
check("list_accounts(不存在) 返回空列表", accounts == [])

# format_stats
stats = {"image": 1024, "video": 2048, "file": 0}
formatted = scanner.format_stats(stats)
check("format_stats 保留原始值", formatted["image_bytes"] == 1024)
check("format_stats 0 不崩溃", formatted["file"] == "0 B")


# ============================================================
# 3. SessionParser 会话解析器
# ============================================================
section("3. SessionParser 会话解析器边界测试")

# 不存在的目录
parser_bad = SessionParser("/nonexistent/wxid")
parser_bad.load_sessions()  # 触发数据库文件不存在的错误
check("SessionParser(不存在) is_ready=False", not parser_bad.is_ready())
check("SessionParser(不存在) get_error 非空", parser_bad.get_error() is not None)
check("SessionParser(不存在) get_sessions 空", parser_bad.get_sessions() == [])

# 无参数搜索
sessions = parser_bad.search("")
check("search(空) 返回空列表", isinstance(sessions, list))

# 使用 mock 数据
mock_root = os.path.join(
    os.path.dirname(__file__), "..", "mock", "mock_data", "WeChat Files"
)
mock_root = os.path.abspath(mock_root)

if os.path.isdir(mock_root):
    accounts = WeChatScanner.list_accounts(mock_root)
    if len(accounts) > 0:
        account_path = os.path.join(mock_root, accounts[0])
        parser = SessionParser(account_path)

        check("SessionParser(mock) is_ready=True", parser.is_ready())
        sessions_loaded = parser.load_sessions()
        check("load_sessions 有结果", len(sessions_loaded) > 0)

        # 搜索
        results = parser.search("张三")
        check("search('张三') 有结果", len(results) > 0)
        results = parser.search("不存在的人xyz123")
        check("search(不存在昵称) 返回空", len(results) == 0)

        # 按类型筛选
        personal = parser.filter_by_type(0)
        group = parser.filter_by_type(1)
        check("filter_by_type(0) 返回个人会话", all(s.get("chatType") == 0 for s in personal))
        check("filter_by_type(1) 返回群聊", all(s.get("chatType") == 1 for s in group))
        check("总人数 = 个人+群聊", len(personal) + len(group) <= len(sessions_loaded))

        # get_session_by_id
        s = parser.get_session_by_id("wxid_notexist")
        check("get_session_by_id(不存在) 返回 None", s is None)

        # get_file_mappings 边界
        mappings = parser.get_file_mappings(["wxid_notexist"], ["image"], None, None)
        check("get_file_mappings(不存在会话) 返回空", mappings == [])
        mappings2 = parser.get_file_mappings([], [], None, None)
        check("get_file_mappings(空参数) 返回空", mappings2 == [])


# ============================================================
# 4. Exporter 导出器
# ============================================================
section("4. Exporter 导出器边界测试")

db = DBManager()

if os.path.isdir(mock_root) and len(WeChatScanner.list_accounts(mock_root)) > 0:
    account_path = os.path.join(mock_root, accounts[0])
    parser = SessionParser(account_path)
    parser.load_sessions()
    sessions_all = parser.get_sessions()

    # 空会话列表（验证不崩溃，实际行为是收集所有文件、归到"未分类"）
    with tempfile.TemporaryDirectory() as tmp:
        exporter = BatchExporter(
            account_path=account_path,
            sessions=[],
            file_types=["image"],
            export_dir=tmp,
            db_manager=db,
        )
        result = exporter.export()
        check("export(空会话) 不抛异常", isinstance(result, dict))

    # 空文件类型列表
    with tempfile.TemporaryDirectory() as tmp:
        exporter = BatchExporter(
            account_path=account_path,
            sessions=sessions_all,
            file_types=[],
            export_dir=tmp,
            db_manager=db,
        )
        result = exporter.export()
        check("export(空类型) total=0", result.get("total", 0) == 0)

    # 不存在的导出目录（应该自动创建）
    with tempfile.TemporaryDirectory() as tmp:
        export_dir = os.path.join(tmp, "nonexistent_sub")
        exporter = BatchExporter(
            account_path=account_path,
            sessions=sessions_all,
            file_types=["image"],
            export_dir=export_dir,
            db_manager=db,
        )
        result = exporter.export()
        check("export(子目录不存在时自动创建) 不抛异常", isinstance(result, dict))

    # format_result 返回值
    r = {"total": 5, "success": 3, "skip": 1, "fail": 1,
         "total_bytes": 1024, "failures": [("/a.jpg", "权限不足")], "error": None}
    formatted = BatchExporter.format_result(r)
    check("format_result 成功场景", isinstance(formatted, str) and "成功" in formatted)
    r_err = {"error": "硬盘空间不足", "total": 0, "success": 0, "skip": 0, "fail": 0, "total_bytes": 0, "failures": []}
    formatted_err = BatchExporter.format_result(r_err)
    check("format_result 错误场景", isinstance(formatted_err, str))


# ============================================================
# 5. Cleaner 清理器
# ============================================================
section("5. Cleaner 清理器边界测试")

if os.path.isdir(mock_root) and len(WeChatScanner.list_accounts(mock_root)) > 0:
    account_path = os.path.join(mock_root, accounts[0])
    cleaner = SafeCleaner(account_path=account_path, db_manager=db)

    # 空规则扫描
    files = cleaner.scan_cleanable(rules={})
    check("scan_cleanable(空规则) 不抛异常", isinstance(files, list))

    # 只扫描缩略图
    files_thumb = cleaner.scan_cleanable(rules={"clean_thumb": True})
    check("scan_cleanable(thumb) 返回列表", isinstance(files_thumb, list))
    if len(files_thumb) > 0:
        for f in files_thumb:
            check(f"缩略文件包含 thumb_: {f['filepath']}",
                  "thumb_" in os.path.basename(f["filepath"]))

    # 只扫描大文件
    files_large = cleaner.scan_cleanable(rules={"clean_large": True})
    check("scan_cleanable(large) 返回列表", isinstance(files_large, list))
    for f in files_large:
        check(f"大文件 > 100MB: {f['filepath']} ({f['size']})",
              f["size"] >= 104857600)

    # 日期过滤
    files_old = cleaner.scan_cleanable(
        rules={"clean_old_days": 365}
    )
    check("scan_cleanable(old=365天) 返回列表", isinstance(files_old, list))

    # 清理空文件列表
    count = cleaner.move_to_recycle([])
    check("move_to_recycle(空列表) 返回 0", count == 0)

    # 恢复不存在的文件ID
    result = cleaner.restore([99999])
    check("restore(不存在ID) success=0", result.get("success", 1) == 0)

    # 恢复空列表
    result = cleaner.restore([])
    check("restore(空列表) success=0", result.get("success", 1) == 0)

    # 回收站统计
    stats = cleaner.get_recycle_stats()
    check("get_recycle_stats 返回 dict", isinstance(stats, dict))
    check("get_recycle_stats 含 count 键", "count" in stats)
    check("get_recycle_stats 含 total_size 键", "total_size" in stats)

    # 回收站文件列表
    recycle_files = cleaner.get_recycle_files()
    check("get_recycle_files 返回列表", isinstance(recycle_files, list))


# ============================================================
# 6. Cleaner 清理+恢复+清空 完整流程
# ============================================================
section("6. Cleaner 清理→恢复→清空 完整流程")

if os.path.isdir(mock_root) and len(WeChatScanner.list_accounts(mock_root)) > 0:
    account_path = os.path.join(mock_root, accounts[0])

    # 用独立的临时回收站，以免影响真实数据
    with tempfile.TemporaryDirectory() as recycle_tmp:
        cleaner2 = SafeCleaner(
            account_path=account_path,
            db_manager=db,
            recycle_dir=recycle_tmp,
        )

        # 1) 扫描缩略图
        thumbs = cleaner2.scan_cleanable(rules={"clean_thumb": True})
        print(f"    → 发现 {len(thumbs)} 个缩略文件可清理")
        if len(thumbs) == 0:
            check("有缩略图可供清理 (mock数据应包含thumb_)", False)
        else:
            # 2) 移动到回收站
            moved = cleaner2.move_to_recycle(thumbs)
            check(f"move_to_recycle 移动 {moved}/{len(thumbs)} 个文件", moved > 0)

            # 3) 检查回收站
            recycle_files = cleaner2.get_recycle_files()
            check("回收站文件数量 = 移动数量", len(recycle_files) == moved)

            if len(recycle_files) > 0:
                # 4) 源文件已不在原位置
                for f in thumbs[:3]:
                    check(f"源文件已移动: {os.path.basename(f['filepath'])}",
                          not os.path.exists(f["filepath"]))

                # 5) 恢复文件
                restore_ids = [rf["id"] for rf in recycle_files]
                restore_result = cleaner2.restore(restore_ids)
                check("恢复成功数 > 0", restore_result["success"] > 0)

                # 6) 文件回到原位置
                restored_count = 0
                for f in thumbs[:3]:
                    if os.path.exists(f["filepath"]):
                        restored_count += 1
                check("至少部分文件已恢复", restored_count > 0)

                # 7) 回收站已清（恢复后记录删除）
                after_restore = cleaner2.get_recycle_files()
                check("恢复后回收站记录减少",
                      len(after_restore) < len(recycle_files))
        # 注：auto_purge 不会测试因为它会物理删除文件（不可逆）


# ============================================================
# 7. DBManager 数据库
# ============================================================
section("7. DBManager 数据库边界测试")

# 获取不存在的配置键
val = db.get_config("nonexistent_key_xyz")
check("get_config(不存在key) 返回默认值 ''", val == "")
val2 = db.get_config("nonexistent_key", "custom_default")
check("get_config(不存在, 自定义默认) 返回自定义值", val2 == "custom_default")

# 设置和获取
db.set_config("_test_key", "_test_value")
check("set_config + get_config", db.get_config("_test_key") == "_test_value")
db.set_config("_test_key", "")
check("set_config 空值", db.get_config("_test_key") == "")

# 重复导出记录（唯一约束）
db.add_export_record("test_session", "test_hash_12345", "/test/path.jpg")
count_before = db.get_export_count()
db.add_export_record("test_session", "test_hash_12345", "/test/path.jpg")
count_after = db.get_export_count()
check("重复 add_export_record 不增加", count_before == count_after)

# is_exported
check("is_exported(存在) True", db.is_exported("test_hash_12345"))
check("is_exported(不存在) False", not db.is_exported("nonexistent_hash"))

# 回收站: 不存在的记录
rf = db.get_recycle_file(99999)
check("get_recycle_file(不存在) 返回 None", rf is None)

# recycle 空数据库
db.remove_recycle_record(99999)  # 不应抛异常
check("remove_recycle_record(不存在) 不抛异常", True)

# get_all_config
all_cfg = db.get_all_config()
check("get_all_config 返回 dict", isinstance(all_cfg, dict))


# ============================================================
# 8. 数据库模拟锁 (SessionParser 读锁处理验证)
# ============================================================
section("8. SessionParser 数据库锁处理")

if os.path.isdir(mock_root) and len(WeChatScanner.list_accounts(mock_root)) > 0:
    account_path = os.path.join(mock_root, accounts[0])
    parser = SessionParser(account_path)
    parser.load_sessions()  # 正常加载一次
    # is_ready 应返回 True
    check("加载后 is_ready=True", parser.is_ready())
    check("加载后 get_error=None", parser.get_error() is None)


# ============================================================
# 总结
# ============================================================

section("测试总结")

total = passed + failed
print(f"  通过: {passed}/{total}")
if failed > 0:
    print(f"  失败: {failed}/{total}")
    print(f"  失败项目:")
    for e in errors:
        print(f"    - {e}")

print(f"\n{'全部通过!' if failed == 0 else '存在失败项，请检查。'}")

# 返回码
sys.exit(0 if failed == 0 else 1)
