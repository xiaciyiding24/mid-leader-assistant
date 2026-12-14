# -*- coding: utf-8 -*-
"""团队仪表盘模块 — 概览/健康度/告警"""
from datetime import datetime, timedelta
from .models import get_db, dicts_from_rows


class Dashboard:
    """团队仪表盘"""

    def get_overview(self):
        """获取团队总览: 团队规模、活跃任务、完成率、近期事件、近期日志"""
        conn = get_db()

        # 团队规模
        team_size = conn.execute(
            "SELECT COUNT(*) as cnt FROM employees WHERE status='active'"
        ).fetchone()["cnt"]

        # 任务统计
        total_tasks = conn.execute(
            "SELECT COUNT(*) as cnt FROM tasks WHERE status NOT IN ('cancelled')"
        ).fetchone()["cnt"]
        active_tasks = conn.execute(
            "SELECT COUNT(*) as cnt FROM tasks WHERE status IN ('pending', 'in_progress')"
        ).fetchone()["cnt"]
        completed_tasks = conn.execute(
            "SELECT COUNT(*) as cnt FROM tasks WHERE status='completed'"
        ).fetchone()["cnt"]
        completion_rate = (
            round(completed_tasks / total_tasks * 100, 1) if total_tasks > 0 else 0
        )

        # 即将到来的事件 (7天)
        today = datetime.now().strftime("%Y-%m-%d")
        future_7d = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d")
        upcoming_events = dicts_from_rows(conn.execute(
            """SELECT * FROM calendar_events
               WHERE event_date BETWEEN ? AND ? AND is_done=0
               ORDER BY event_date LIMIT 10""",
            (today, future_7d)
        ).fetchall())

        # 近期工作日志 (5条)
        recent_logs = dicts_from_rows(conn.execute(
            "SELECT * FROM work_logs ORDER BY log_date DESC, created_at DESC LIMIT 5"
        ).fetchall())

        conn.close()
        return {
            "team_size": team_size,
            "active_tasks": active_tasks,
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "completion_rate": completion_rate,
            "upcoming_events": upcoming_events,
            "recent_logs": recent_logs,
        }

    def get_team_health(self):
        """获取团队健康度指标: 平均任务完成时间、逾期率、1对1谈话频率"""
        conn = get_db()
        today = datetime.now().strftime("%Y-%m-%d")
        since_30d = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")

        # 平均完成时间 (completed tasks with both created_at and completed_at)
        avg_row = conn.execute(
            """SELECT AVG(julianday(completed_at) - julianday(created_at)) as avg_days
               FROM tasks
               WHERE status='completed' AND completed_at IS NOT NULL AND created_at>=?""",
            (since_30d,)
        ).fetchone()
        avg_completion_days = round(avg_row["avg_days"], 1) if avg_row["avg_days"] else None

        # 逾期率
        total_recent = conn.execute(
            "SELECT COUNT(*) as cnt FROM tasks WHERE created_at>=?",
            (since_30d,)
        ).fetchone()["cnt"]
        overdue_count = conn.execute(
            """SELECT COUNT(*) as cnt FROM tasks
               WHERE status='overdue' AND created_at>=?""",
            (since_30d,)
        ).fetchone()["cnt"]
        overdue_rate = round(overdue_count / total_recent * 100, 1) if total_recent > 0 else 0

        # 1对1谈话频率 (过去30天内每人谈话次数)
        ooo_counts = conn.execute(
            """SELECT e.id, e.name, COUNT(o.id) as meeting_count
               FROM employees e
               LEFT JOIN one_on_one o ON e.id=o.employee_id AND o.meeting_date>=?
               WHERE e.status='active'
               GROUP BY e.id ORDER BY meeting_count""",
            (since_30d,)
        ).fetchall()
        ooo_list = dicts_from_rows(ooo_counts)
        avg_ooo = (
            round(sum(r["meeting_count"] for r in ooo_list) / len(ooo_list), 1)
            if ooo_list else 0
        )

        conn.close()
        return {
            "avg_completion_days": avg_completion_days,
            "overdue_count": overdue_count,
            "overdue_rate": overdue_rate,
            "avg_1on1_per_person_30d": avg_ooo,
            "team_1on1_details": ooo_list,
        }

    def get_alerts(self):
        """获取告警: 逾期任务、3天内截止任务、无近期1对1谈话的员工"""
        conn = get_db()
        today = datetime.now().strftime("%Y-%m-%d")
        future_3d = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%d")

        # 逾期任务
        overdue_tasks = dicts_from_rows(conn.execute(
            """SELECT t.*, e.name as assignee_name FROM tasks t
               LEFT JOIN employees e ON t.assignee_id=e.id
               WHERE t.deadline < ? AND t.status NOT IN ('completed', 'cancelled')
               ORDER BY t.deadline""",
            (today,)
        ).fetchall())

        # 3天内截止任务
        upcoming_deadlines = dicts_from_rows(conn.execute(
            """SELECT t.*, e.name as assignee_name FROM tasks t
               LEFT JOIN employees e ON t.assignee_id=e.id
               WHERE t.deadline BETWEEN ? AND ? AND t.status NOT IN ('completed', 'cancelled')
               ORDER BY t.deadline""",
            (today, future_3d)
        ).fetchall())

        # 30天内没有1对1谈话的员工
        since_30d = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        no_1on1 = dicts_from_rows(conn.execute(
            """SELECT e.id, e.name, e.department, e.position
               FROM employees e
               WHERE e.status='active'
               AND e.id NOT IN (
                   SELECT DISTINCT employee_id FROM one_on_one WHERE meeting_date>=?
               )
               ORDER BY e.name""",
            (since_30d,)
        ).fetchall())

        conn.close()
        return {
            "overdue_tasks": overdue_tasks,
            "upcoming_deadlines_3d": upcoming_deadlines,
            "employees_without_recent_1on1": no_1on1,
            "alert_summary": {
                "overdue_count": len(overdue_tasks),
                "upcoming_count": len(upcoming_deadlines),
                "no_1on1_count": len(no_1on1),
            },
        }
