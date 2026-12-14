#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中层领导工作助理 — CLI 管理工具

用法:
  python cli.py init          # 初始化数据库
  python cli.py reset         # 清空所有数据（保留表结构）
  python cli.py seed          # 导入示例数据
  python cli.py web           # 启动 Web 仪表盘
  python cli.py mcp           # 启动 MCP 服务器
  python cli.py test          # 运行测试
  python cli.py consistency   # 发布前一致性校验（版本/工具/测试/表/页面）
  python cli.py meeting config        # 查看腾讯会议配置状态
  python cli.py meeting init-config   # 生成腾讯会议配置模板
  python cli.py meeting list          # 列出本地会议记录
"""

# v3.1: 禁止 .pyc 生成（避免二进制文件上传被拒）
import sys as _sys
_sys.dont_write_bytecode = True

# v2.0: 测试/导入期间禁用 .pyc 生成（避免上传/打包时混入二进制）
import os
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")

import sys
from pathlib import Path

__version__ = "3.5.0"

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def cmd_init():
    """初始化数据库"""
    from scripts.models import init_db
    init_db()
    print("✅ 数据库初始化完成")


def cmd_reset():
    """重置数据库"""
    from scripts.models import init_db, reset_db
    reset_db()
    init_db()  # 确保表结构存在
    print("✅ 数据库已重置（所有数据已清空）")


def cmd_seed():
    """导入示例数据"""
    from scripts.models import init_db
    from scripts.employee_manager import EmployeeManager
    from scripts.task_manager import TaskManager
    
    init_db()
    em = EmployeeManager()
    tm = TaskManager()
    
    # 添加示例员工
    employees = [
        ("张三", "zhangsan@company.com", "13800001111", "技术部", "高级工程师", "后端开发", "技术组"),
        ("李四", "lisi@company.com", "13800002222", "技术部", "前端工程师", "前端开发", "技术组"),
        ("王五", "wangwu@company.com", "13800003333", "产品部", "产品经理", "产品规划", "产品组"),
        ("赵六", "zhaoliu@company.com", "13800004444", "设计部", "UI设计师", "界面设计", "设计组"),
    ]
    for emp in employees:
        em.add_employee(*emp)
    
    # 添加示例任务（相对今天排期，避免 seed 后立刻全量逾期）
    from datetime import date, timedelta
    today = date.today()

    def due(days: int) -> str:
        return (today + timedelta(days=days)).isoformat()

    tm.create_task("完成Q3技术方案", "撰写Q3技术架构方案文档", 1, "high", due(7))
    tm.create_task("修复登录页面bug", "用户反馈登录页面偶发500错误", 1, "high", due(2))
    tm.create_task("优化首页加载速度", "目标: 首屏加载<2秒", 2, "normal", due(14))
    tm.create_task("完成PRD v2.0", "Q3产品需求文档更新", 3, "high", due(4))
    
    print("✅ 示例数据已导入（4名员工, 4个任务）")


def cmd_web():
    """启动 Web 服务"""
    from web_app import main
    main()


def cmd_mcp():
    """启动 MCP 服务器"""
    from mcp_server import main
    main()



def cmd_backup():
    """备份数据库"""
    from scripts.models import backup_db, init_db
    init_db()
    result = backup_db()
    if "error" in result:
        print(f"❌ 备份失败: {result['error']}")
    else:
        print(f"✅ 数据库已备份到: {result['backup_path']} ({result['size']} bytes)")


def cmd_restore():
    """恢复数据库"""
    if len(sys.argv) < 3:
        print("用法: python cli.py restore <备份文件路径>")
        return
    from scripts.models import restore_db
    path = sys.argv[2]
    result = restore_db(path)
    if "error" in result:
        print(f"❌ 恢复失败: {result['error']}")
    else:
        print(f"✅ 数据库已从 {result['restored_from']} 恢复")
        if result.get("pre_restore_backup"):
            print(f"   恢复前备份: {result['pre_restore_backup']}")


def cmd_export():
    """导出数据为 Excel"""
    export_type = sys.argv[2] if len(sys.argv) > 2 else "all"
    from scripts.models import init_db
    from scripts.export_manager import export_employees, export_tasks, export_logs, export_all
    init_db()
    if export_type == "employees":
        result = export_employees()
    elif export_type == "tasks":
        result = export_tasks()
    elif export_type == "logs":
        result = export_logs()
    elif export_type == "all":
        result = export_all()
    else:
        print(f"未知导出类型: {export_type}，支持: employees, tasks, logs, all")
        return
    if "error" in result:
        print(f"❌ 导出失败: {result['error']}")
    else:
        if "sheets" in result:
            print(f"✅ 已导出 {result['sheets']} 个工作表到: {result['file']}")
        else:
            print(f"✅ 已导出 {result['exported']} 条{result['type']}记录到: {result['file']}")


def cmd_templates():
    """列出任务模板"""
    from scripts.task_templates import list_templates
    templates = list_templates()
    print("📋 可用的任务模板:")
    print()
    for t in templates:
        print(f"  [{t['id']}] {t['name']}")
        print(f"       {t['description']}（{t['task_count']} 个任务）")
        print()


def cmd_meeting():
    """腾讯会议子命令
    用法:
      python cli.py meeting config        # 查看配置状态
      python cli.py meeting init-config   # 生成配置模板文件 data/tencent_config.json
      python cli.py meeting list          # 列出本地会议记录
    """
    from scripts.models import init_db
    from scripts.tencent_meeting import MeetingManager, CONFIG_PATH
    init_db()
    sub = sys.argv[2] if len(sys.argv) > 2 else "config"
    mgr = MeetingManager()

    if sub == "config":
        status = mgr.get_config_status()
        print(f"🔧 腾讯会议配置状态")
        print(f"   模式: {'API（真实调用）' if status['configured'] else '记录模式（无凭证降级）'}")
        print(f"   配置文件: {status['config_path']}")
        cfg = status["config"]
        print(f"   secret_id: {cfg.get('secret_id', '') or '（未配置）'}")
        print(f"   admin_userid: {cfg.get('admin_userid', '') or '（未配置）'}")
        print(f"   app_id: {cfg.get('app_id', '') or '（未配置）'}")
        print(f"   sdk_id: {cfg.get('sdk_id', '') or '（未配置）'}")
        print(f"   base_url: {cfg.get('base_url', '')}")
    elif sub == "init-config":
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        import json
        template = {
            "app_id": "",
            "secret_id": "",
            "secret_key": "",
            "sdk_id": "",
            "admin_userid": "",
            "base_url": "https://api.meeting.qq.com",
        }
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(template, f, ensure_ascii=False, indent=2)
        print(f"✅ 配置模板已生成: {CONFIG_PATH}")
        print("   请填入腾讯会议开放平台应用凭证后即可启用真实 API 模式。")
    elif sub == "list":
        meetings = mgr.list_meetings()
        if not meetings:
            print("（暂无会议记录）")
            return
        print(f"📅 会议记录（共 {len(meetings)} 条）")
        print()
        for m in meetings:
            print(f"  [#{m['id']}] {m['topic']}  类型={m['meeting_type']} 状态={m['status']}")
            print(f"       时间: {m.get('start_time', '')}  会议号: {m.get('meeting_code', '')}  模式: {m.get('config_mode', '')}")
            print()
    else:
        print(f"未知子命令: {sub}")
        print("可用: config, init-config, list")


def cmd_test():
    """运行测试（v2.0 增强：测试后自动清理 .pyc）"""
    try:
        import pytest
    except ImportError:
        print("❌ 需要安装 pytest: pip install pytest", file=sys.stderr)
        sys.exit(1)
    args = ["tests/", "-v", "--tb=short"]
    rc = pytest.main(args)
    # 测试后兜底清理 .pyc + .pytest_cache + data/*.db（防止环境变量失效 + 避免上传被拦截）
    try:
        for pyc in ROOT.rglob("*.pyc"):
            try:
                pyc.unlink()
            except OSError:
                pass
        for cache_dir in sorted(ROOT.rglob("__pycache__"), reverse=True):
            try:
                if cache_dir.is_dir() and not any(cache_dir.iterdir()):
                    cache_dir.rmdir()
            except OSError:
                pass
        # .pytest_cache 也是隐藏目录 + 含隐藏 .gitignore，上传系统常拦截
        import shutil
        for pytest_cache in ROOT.rglob(".pytest_cache"):
            try:
                shutil.rmtree(pytest_cache)
            except OSError:
                pass
        # data/ 下的 SQLite 数据库（WAL 模式可能产生 .db-wal/.db-shm）
        for ext in ("*.db", "*.db-wal", "*.db-shm", "*.sqlite", "*.sqlite3"):
            for db_file in (ROOT / "data").rglob(ext):
                try:
                    db_file.unlink()
                except OSError:
                    pass
    except Exception:
        pass
    sys.exit(rc)


def cmd_consistency():
    """发布前一致性校验（版本/工具/测试/表/页面/交付卫生）"""
    from scripts.consistency import check, format_summary
    report = check()
    print(format_summary(report))
    sys.exit(0 if report["ok"] else 1)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    
    cmd = sys.argv[1]
    commands = {
        "init": cmd_init,
        "reset": cmd_reset,
        "seed": cmd_seed,
        "web": cmd_web,
        "mcp": cmd_mcp,
        "test": cmd_test,
        "consistency": cmd_consistency,
        "backup": cmd_backup,
        "restore": cmd_restore,
        "export": cmd_export,
        "templates": cmd_templates,
        "meeting": cmd_meeting,
    }
    
    if cmd in commands:
        commands[cmd]()
    else:
        print(f"未知命令: {cmd}")
        print(f"可用命令: {', '.join(commands.keys())}")


if __name__ == "__main__":
    main()
