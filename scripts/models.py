# -*- coding: utf-8 -*-
"""数据库模型和连接管理 — SQLite (v3.4.0)
优化：上下文管理器、索引、WAL模式、任务依赖

v3.1 修复：默认数据库路径改到 tempdir（避免二进制文件上传被拒）。
可通过环境变量 MID_LEADER_DB_DIR 自定义路径。

v3.2 修复：list_backups 缺失 datetime 导入导致 NameError；
work_logs 新增 employee_id 列（可选，兼容旧库）支持按员工统计日志活跃度。
"""
# v3.1: 禁止 .pyc 生成（避免二进制文件上传被拒）
import sys as _sys
_sys.dont_write_bytecode = True

import sqlite3
from datetime import datetime
from pathlib import Path
from contextlib import contextmanager

from .utils import resolve_db_dir


def _resolve_db_dir() -> Path:
    """解析数据库目录（统一走 utils.resolve_db_dir，v3.4.0）。"""
    return resolve_db_dir()


_DEFAULT_DB_DIR = _resolve_db_dir()

DB_PATH = _DEFAULT_DB_DIR / "leader_assistant.db"


def get_db():
    """获取数据库连接"""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def get_db_ctx():
    """数据库连接上下文管理器 — 自动 commit/rollback/关闭
    用法:
        with get_db_ctx() as conn:
            conn.execute(...)
    """
    conn = get_db()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """初始化数据库表结构"""
    conn = get_db()
    c = conn.cursor()

    # 员工表
    c.execute("""
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            department TEXT,
            position TEXT,
            work_content TEXT,
            group_name TEXT DEFAULT '默认组',
            status TEXT DEFAULT 'active',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # 任务表
    c.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            assignee_id INTEGER,
            assigner TEXT DEFAULT '领导',
            priority TEXT DEFAULT 'normal',
            status TEXT DEFAULT 'pending',
            deadline TEXT,
            completed_at TEXT,
            blocked_by TEXT DEFAULT '[]',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (assignee_id) REFERENCES employees(id)
        )
    """)

    # v1.3: 添加 blocked_by 列（如果不存在）
    try:
        c.execute("ALTER TABLE tasks ADD COLUMN blocked_by TEXT DEFAULT '[]'")
    except sqlite3.OperationalError:
        pass  # 列已存在

    # 工作日志表
    c.execute("""
        CREATE TABLE IF NOT EXISTS work_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            log_date TEXT NOT NULL,
            content TEXT NOT NULL,
            category TEXT DEFAULT '日常',
            tags TEXT DEFAULT '[]',
            created_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # v3.2: 工作日志关联员工（可选，兼容旧库）— 支持按员工统计日志活跃度（离职预警等）
    try:
        c.execute("ALTER TABLE work_logs ADD COLUMN employee_id INTEGER")
    except sqlite3.OperationalError:
        pass  # 列已存在
    c.execute("CREATE INDEX IF NOT EXISTS idx_work_logs_emp ON work_logs(employee_id)")

    # 日历事件表
    c.execute("""
        CREATE TABLE IF NOT EXISTS calendar_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            event_date TEXT NOT NULL,
            event_time TEXT,
            event_type TEXT DEFAULT '会议',
            reminder_days INTEGER DEFAULT 1,
            is_done INTEGER DEFAULT 0,
            source TEXT DEFAULT 'manual',
            created_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # v1.5: 日历事件增强 - 关联腾讯会议 + 循环提醒 + 定时提醒
    for _col, _type in [("meeting_id", "INTEGER"), ("repeat_rule", "TEXT"),
                        ("reminder_time", "TEXT")]:
        try:
            c.execute(f"ALTER TABLE calendar_events ADD COLUMN {_col} {_type}")
        except sqlite3.OperationalError:
            pass  # 列已存在

    # 邮件记录表
    c.execute("""
        CREATE TABLE IF NOT EXISTS emails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT,
            sender TEXT,
            recipients TEXT,
            content TEXT,
            email_type TEXT DEFAULT 'incoming',
            parsed_items TEXT DEFAULT '[]',
            linked_task_ids TEXT DEFAULT '[]',
            received_at TEXT,
            created_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # 员工工作汇报表
    c.execute("""
        CREATE TABLE IF NOT EXISTS work_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER,
            report_type TEXT DEFAULT 'weekly',
            report_period TEXT,
            content TEXT,
            tasks_completed INTEGER DEFAULT 0,
            tasks_in_progress INTEGER DEFAULT 0,
            work_hours REAL DEFAULT 0,
            submitted_at TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (employee_id) REFERENCES employees(id)
        )
    """)

    # 自我进化记录表
    c.execute("""
        CREATE TABLE IF NOT EXISTS evolution_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pattern_type TEXT,
            pattern_data TEXT,
            confidence REAL DEFAULT 0.5,
            usage_count INTEGER DEFAULT 1,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # 1对1谈话记录表
    c.execute("""
        CREATE TABLE IF NOT EXISTS one_on_one (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            meeting_date TEXT NOT NULL,
            content TEXT NOT NULL,
            mood TEXT DEFAULT 'neutral',
            action_items TEXT DEFAULT '[]',
            rating INTEGER,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (employee_id) REFERENCES employees(id)
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_one_on_one_emp ON one_on_one(employee_id, meeting_date DESC)")

    # 任务依赖表
    c.execute("""
        CREATE TABLE IF NOT EXISTS task_dependencies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            blocked_by_task_id INTEGER NOT NULL,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
            FOREIGN KEY (blocked_by_task_id) REFERENCES tasks(id) ON DELETE CASCADE,
            UNIQUE(task_id, blocked_by_task_id)
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_task_deps_task ON task_dependencies(task_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_task_deps_blocker ON task_dependencies(blocked_by_task_id)")

    # ============= 性能索引 (v1.2) =============
    c.execute("CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_tasks_assignee ON tasks(assignee_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_tasks_deadline ON tasks(deadline)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_tasks_priority ON tasks(priority)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_tasks_blocked_by ON tasks(blocked_by)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_work_logs_date ON work_logs(log_date)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_work_logs_category ON work_logs(category)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_calendar_date ON calendar_events(event_date)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_calendar_done ON calendar_events(is_done)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_employees_status ON employees(status)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_employees_group ON employees(group_name)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_emails_type ON emails(email_type)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_work_reports_emp ON work_reports(employee_id, report_type)")

    # OKR目标表 (v1.2 新增)
    c.execute("""
        CREATE TABLE IF NOT EXISTS okrs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            owner_id INTEGER,
            quarter TEXT,
            year INTEGER,
            status TEXT DEFAULT 'on_track',
            progress REAL DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (owner_id) REFERENCES employees(id)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS key_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            okr_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            target_value REAL,
            current_value REAL DEFAULT 0,
            unit TEXT DEFAULT '%',
            status TEXT DEFAULT 'on_track',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (okr_id) REFERENCES okrs(id) ON DELETE CASCADE
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_okrs_quarter ON okrs(year, quarter)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_okrs_owner ON okrs(owner_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_kr_okr ON key_results(okr_id)")

    # ============= 腾讯会议集成 (v1.5) =============
    c.execute("""
        CREATE TABLE IF NOT EXISTS tencent_meetings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL,
            meeting_type TEXT DEFAULT 'work_assignment',
            start_time TEXT,
            end_time TEXT,
            duration_minutes INTEGER DEFAULT 60,
            meeting_code TEXT,
            meeting_id_remote TEXT,
            join_url TEXT,
            host_name TEXT,
            host_id INTEGER,
            status TEXT DEFAULT 'scheduled',
            attendees TEXT DEFAULT '[]',
            recording_url TEXT,
            transcript TEXT,
            minutes_md TEXT,
            minutes_doc_path TEXT,
            minutes_ppt_path TEXT,
            minutes_md_path TEXT,
            source_meeting_id INTEGER,
            config_mode TEXT DEFAULT 'manual',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS meeting_distributions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            meeting_id INTEGER NOT NULL,
            recipient_type TEXT DEFAULT 'all',
            recipient_ids TEXT DEFAULT '[]',
            document_path TEXT,
            doc_format TEXT DEFAULT 'word',
            notification_draft TEXT,
            status TEXT DEFAULT 'drafted',
            sent_at TEXT,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (meeting_id) REFERENCES tencent_meetings(id) ON DELETE CASCADE
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_tencent_meetings_type ON tencent_meetings(meeting_type, status)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_tencent_meetings_start ON tencent_meetings(start_time)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_tencent_meetings_source ON tencent_meetings(source_meeting_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_meeting_dist_meeting ON meeting_distributions(meeting_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_calendar_meeting ON calendar_events(meeting_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_calendar_repeat ON calendar_events(repeat_rule)")

    # v1.6: 会议纪要 Markdown 文件路径（默认输出改为 md，便于文本上传分享）
    try:
        c.execute("ALTER TABLE tencent_meetings ADD COLUMN minutes_md_path TEXT")
    except sqlite3.OperationalError:
        pass  # 列已存在

    # v3.3: 会议取消原因
    try:
        c.execute("ALTER TABLE tencent_meetings ADD COLUMN cancel_reason TEXT")
    except sqlite3.OperationalError:
        pass  # 列已存在

    # ============= v3.0 人员管理强化 =============
    # 团建活动表
    c.execute("""
        CREATE TABLE IF NOT EXISTS team_activities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            activity_type TEXT DEFAULT '团建',
            activity_date TEXT NOT NULL,
            budget REAL DEFAULT 0,
            location TEXT,
            participant_ids TEXT DEFAULT '[]',
            description TEXT,
            status TEXT DEFAULT 'planned',
            feedback_score REAL,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_team_activities_date ON team_activities(activity_date)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_team_activities_status ON team_activities(status)")

    # 团队士气/满意度调研表
    c.execute("""
        CREATE TABLE IF NOT EXISTS team_mood_surveys (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            survey_type TEXT DEFAULT 'mood',
            survey_date TEXT NOT NULL,
            employee_id INTEGER,
            score REAL NOT NULL,
            dimensions TEXT DEFAULT '{}',
            comment TEXT,
            is_anonymous INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (employee_id) REFERENCES employees(id)
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_mood_survey_date ON team_mood_surveys(survey_date)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_mood_survey_emp ON team_mood_surveys(employee_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_mood_survey_type ON team_mood_surveys(survey_type)")

    # 培训计划表
    c.execute("""
        CREATE TABLE IF NOT EXISTS training_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            employee_id INTEGER,
            course_name TEXT NOT NULL,
            instructor TEXT,
            start_date TEXT,
            end_date TEXT,
            status TEXT DEFAULT 'planned',
            progress REAL DEFAULT 0,
            certificate TEXT,
            cost REAL DEFAULT 0,
            notes TEXT,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (employee_id) REFERENCES employees(id)
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_training_emp ON training_plans(employee_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_training_status ON training_plans(status)")

    # 技能矩阵表（成员×技能 评级 1-5）
    c.execute("""
        CREATE TABLE IF NOT EXISTS skill_matrix (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            skill_name TEXT NOT NULL,
            level INTEGER DEFAULT 1,
            target_level INTEGER DEFAULT 3,
            assessed_at TEXT,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (employee_id) REFERENCES employees(id),
            UNIQUE(employee_id, skill_name)
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_skill_emp ON skill_matrix(employee_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_skill_name ON skill_matrix(skill_name)")

    # 人才盘点表（九宫格：绩效×潜力）
    c.execute("""
        CREATE TABLE IF NOT EXISTS talent_reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            review_period TEXT,
            performance_score REAL,
            potential_score REAL,
            grid_position TEXT,
            category TEXT,
            strengths TEXT,
            improvement_areas TEXT,
            action_plan TEXT,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (employee_id) REFERENCES employees(id)
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_talent_emp ON talent_reviews(employee_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_talent_grid ON talent_reviews(grid_position)")

    # 继任计划表
    c.execute("""
        CREATE TABLE IF NOT EXISTS succession_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            position_title TEXT NOT NULL,
            current_holder_id INTEGER,
            successor_id INTEGER,
            readiness TEXT DEFAULT 'developing',
            gap_analysis TEXT,
            development_plan TEXT,
            target_date TEXT,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (current_holder_id) REFERENCES employees(id),
            FOREIGN KEY (successor_id) REFERENCES employees(id)
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_succession_position ON succession_plans(position_title)")

    # 绩效改进计划(PIP)表
    c.execute("""
        CREATE TABLE IF NOT EXISTS pip_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT,
            status TEXT DEFAULT 'active',
            improvement_goals TEXT NOT NULL,
            success_metrics TEXT,
            checkin_frequency TEXT DEFAULT 'weekly',
            support_measures TEXT,
            manager_notes TEXT,
            outcome TEXT,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (employee_id) REFERENCES employees(id)
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_pip_emp ON pip_records(employee_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_pip_status ON pip_records(status)")

    # ============= v3.0 跨部门协作 =============
    c.execute("""
        CREATE TABLE IF NOT EXISTS collab_projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            my_department TEXT,
            partner_department TEXT,
            my_lead TEXT,
            partner_lead TEXT,
            status TEXT DEFAULT 'active',
            priority TEXT DEFAULT 'normal',
            start_date TEXT,
            target_date TEXT,
            sla_days INTEGER,
            milestones TEXT DEFAULT '[]',
            raci TEXT DEFAULT '{}',
            blockers TEXT,
            description TEXT,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_collab_status ON collab_projects(status)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_collab_partner ON collab_projects(partner_department)")

    # 跨部门协作请求表
    c.execute("""
        CREATE TABLE IF NOT EXISTS collab_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER,
            request_type TEXT DEFAULT 'info',
            title TEXT NOT NULL,
            to_department TEXT NOT NULL,
            to_person TEXT,
            content TEXT,
            priority TEXT DEFAULT 'normal',
            status TEXT DEFAULT 'sent',
            sent_at TEXT DEFAULT (datetime('now','localtime')),
            responded_at TEXT,
            response TEXT,
            due_date TEXT,
            FOREIGN KEY (project_id) REFERENCES collab_projects(id) ON DELETE SET NULL
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_collab_req_status ON collab_requests(status)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_collab_req_dept ON collab_requests(to_department)")

    # 沟通话术库表
    c.execute("""
        CREATE TABLE IF NOT EXISTS communication_scripts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            scenario TEXT NOT NULL,
            target_audience TEXT DEFAULT 'peer',
            content TEXT NOT NULL,
            tips TEXT,
            effectiveness_score REAL,
            usage_count INTEGER DEFAULT 0,
            tags TEXT DEFAULT '[]',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_comm_scenario ON communication_scripts(scenario)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_comm_audience ON communication_scripts(target_audience)")

    # 利益相关方表
    c.execute("""
        CREATE TABLE IF NOT EXISTS stakeholders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            role TEXT,
            department TEXT,
            influence_level TEXT DEFAULT 'medium',
            interest_level TEXT DEFAULT 'medium',
            quadrant TEXT DEFAULT 'keep_informed',
            communication_freq TEXT DEFAULT 'monthly',
            last_contact TEXT,
            notes TEXT,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_stakeholder_quadrant ON stakeholders(quadrant)")

    conn.commit()
    conn.close()
    return True


def dict_from_row(row):
    """将sqlite3.Row转为dict"""
    if row is None:
        return None
    return dict(row)


def dicts_from_rows(rows):
    """将多行转为dict列表"""
    return [dict(r) for r in rows]
def reset_db():
    """重置数据库 — 删除所有表数据，保留表结构。用于清空测试数据重新开始。"""
    conn = get_db()
    c = conn.cursor()
    # 临时关闭外键约束，避免删除顺序依赖
    c.execute("PRAGMA foreign_keys=OFF")
    tables = ["task_dependencies", "key_results", "okrs", "one_on_one",
              "work_reports", "emails", "calendar_events", "work_logs",
              "tasks", "evolution_log", "employees",
              "meeting_distributions", "tencent_meetings",
              # v3.0 新表
              "collab_requests", "collab_projects", "communication_scripts",
              "stakeholders", "pip_records", "succession_plans", "talent_reviews",
              "skill_matrix", "training_plans", "team_mood_surveys", "team_activities"]
    for table in tables:
        try:
            c.execute(f"DELETE FROM {table}")
        except (sqlite3.OperationalError, sqlite3.IntegrityError):
            pass
    c.execute("PRAGMA foreign_keys=ON")
    conn.commit()
    conn.close()
    return True

# ============= 数据备份/恢复 (v1.4) =============

def backup_db(backup_path=None):
    """备份数据库到指定路径或 tempdir 下 backups 目录。返回备份文件路径。

    v3.1 修复：备份目录默认在 tempdir（避免二进制文件上传被拒）。
    """
    import shutil
    from datetime import datetime
    src = DB_PATH
    if not src.exists():
        return {"error": f"数据库不存在: {src}"}
    if backup_path is None:
        # v3.1: 备份放到 tempdir（与数据库同目录的 backups/）
        backup_dir = DB_PATH.parent / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = backup_dir / f"leader_assistant_{timestamp}.db"
    else:
        backup_path = Path(backup_path)
    shutil.copy2(str(src), str(backup_path))
    return {"backup_path": str(backup_path), "source": str(src), "size": backup_path.stat().st_size}


def restore_db(backup_path):
    """从备份文件恢复数据库。会覆盖当前数据库，请谨慎使用。"""
    import shutil
    src = Path(backup_path)
    if not src.exists():
        return {"error": f"备份文件不存在: {backup_path}"}
    # 先备份当前数据库
    current_backup = None
    if DB_PATH.exists():
        backup_dir = DB_PATH.parent / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        current_backup = backup_dir / f"pre_restore_{timestamp}.db"
        shutil.copy2(str(DB_PATH), str(current_backup))
    shutil.copy2(str(src), str(DB_PATH))
    return {"restored_from": str(src), "pre_restore_backup": str(current_backup) if current_backup else None}


def list_backups():
    """列出数据库 backups/ 目录下的所有备份文件（v3.2 修复：datetime 未导入导致 NameError）"""
    backup_dir = DB_PATH.parent / "backups"
    if not backup_dir.exists():
        return {"backups": [], "count": 0}
    files = sorted(backup_dir.glob("*.db"), key=lambda f: f.stat().st_mtime, reverse=True)
    return {
        "backups": [
            {"name": f.name, "size": f.stat().st_size,
             "modified": datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")}
            for f in files
        ],
        "count": len(files),
    }