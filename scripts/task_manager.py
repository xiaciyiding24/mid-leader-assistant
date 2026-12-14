# -*- coding: utf-8 -*-
"""任务管理模块 — 创建/分配/追踪/汇总/依赖/仪表盘 (v1.3)"""
import json
from datetime import datetime, timedelta
from .models import get_db, get_db_ctx, dict_from_row, dicts_from_rows


class TaskManager:
    """任务管理器"""

    PRIORITY_MAP = {"high": "高", "normal": "中", "low": "低", "urgent": "紧急"}
    STATUS_MAP = {"pending": "待处理", "in_progress": "进行中", "completed": "已完成", "overdue": "已逾期", "cancelled": "已取消"}

    def create_task(self, title, description="", assignee_id=None, priority="normal",
                    deadline=None, assigner="领导", blocked_by=None):
        """创建任务"""
        blocked_str = json.dumps(blocked_by or [], ensure_ascii=False)
        conn = get_db()
        c = conn.execute(
            """INSERT INTO tasks (title, description, assignee_id, assigner, priority, deadline, blocked_by)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (title, description, assignee_id, assigner, priority, deadline, blocked_str)
        )
        task_id = c.lastrowid
        conn.commit()
        conn.close()
        return task_id

    def assign_task(self, task_id, employee_id):
        """将任务分配给员工"""
        conn = get_db()
        conn.execute(
            "UPDATE tasks SET assignee_id=?, status='pending', updated_at=? WHERE id=?",
            (employee_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), task_id)
        )
        conn.commit()
        conn.close()
        return {"assigned": task_id, "to": employee_id}

    VALID_STATUSES = {"pending", "in_progress", "completed", "overdue", "cancelled"}

    def update_status(self, task_id, status):
        """更新任务状态"""
        if status not in self.VALID_STATUSES:
            return {"error": f"无效状态: {status}", "allowed": list(self.VALID_STATUSES)}
        updates = {"status": status, "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
        if status == "completed":
            updates["completed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        set_clause = ", ".join(f"{k}=?" for k in updates)
        conn = get_db()
        conn.execute(f"UPDATE tasks SET {set_clause} WHERE id=?", (*updates.values(), task_id))
        conn.commit()
        conn.close()
        return {"task_id": task_id, "new_status": status}

    def list_tasks(self, status=None, assignee_id=None, priority=None, limit=50):
        """列出任务"""
        conn = get_db()
        query = "SELECT t.*, e.name as assignee_name FROM tasks t LEFT JOIN employees e ON t.assignee_id=e.id WHERE 1=1"
        params = []
        if status:
            query += " AND t.status=?"
            params.append(status)
        if assignee_id:
            query += " AND t.assignee_id=?"
            params.append(assignee_id)
        if priority:
            query += " AND t.priority=?"
            params.append(priority)
        query += " ORDER BY CASE t.priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 WHEN 'normal' THEN 2 ELSE 3 END, t.deadline ASC"
        query += " LIMIT ?"
        params.append(limit)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return dicts_from_rows(rows)

    def get_overdue_tasks(self):
        """获取逾期任务"""
        conn = get_db()
        today = datetime.now().strftime("%Y-%m-%d")
        rows = conn.execute(
            """SELECT t.*, e.name as assignee_name FROM tasks t
               LEFT JOIN employees e ON t.assignee_id=e.id
               WHERE t.deadline < ? AND t.status NOT IN ('completed', 'cancelled')
               ORDER BY t.deadline""",
            (today,)
        ).fetchall()
        conn.close()
        # 自动标记逾期
        if rows:
            conn = get_db()
            conn.execute(
                "UPDATE tasks SET status='overdue' WHERE deadline < ? AND status NOT IN ('completed', 'cancelled', 'overdue')",
                (today,)
            )
            conn.commit()
            conn.close()
        return dicts_from_rows(rows)

    def get_employee_workload(self, employee_id, days=30):
        """获取员工工作量统计"""
        conn = get_db()
        since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        stats = {}
        # 总任务数
        row = conn.execute(
            "SELECT COUNT(*) as total FROM tasks WHERE assignee_id=? AND created_at>=?",
            (employee_id, since)
        ).fetchone()
        stats["total_tasks"] = row["total"]
        # 各状态
        for status in ["completed", "in_progress", "pending", "overdue"]:
            row = conn.execute(
                "SELECT COUNT(*) as cnt FROM tasks WHERE assignee_id=? AND status=? AND created_at>=?",
                (employee_id, status, since)
            ).fetchone()
            stats[status] = row["cnt"]
        # 完成率
        stats["completion_rate"] = (
            round(stats["completed"] / stats["total_tasks"] * 100, 1) if stats["total_tasks"] > 0 else 0
        )
        conn.close()
        return stats

    def get_team_summary(self, days=7):
        """获取团队工作汇总"""
        conn = get_db()
        since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        rows = conn.execute("""
            SELECT e.id, e.name, e.department, e.position,
                   COUNT(t.id) as total_tasks,
                   SUM(CASE WHEN t.status='completed' THEN 1 ELSE 0 END) as completed,
                   SUM(CASE WHEN t.status='in_progress' THEN 1 ELSE 0 END) as in_progress,
                   SUM(CASE WHEN t.status='pending' THEN 1 ELSE 0 END) as pending,
                   SUM(CASE WHEN t.status='overdue' THEN 1 ELSE 0 END) as overdue
            FROM employees e
            LEFT JOIN tasks t ON e.id=t.assignee_id AND t.created_at>=?
            WHERE e.status='active'
            GROUP BY e.id
            ORDER BY completed DESC
        """, (since,)).fetchall()
        conn.close()
        result = dicts_from_rows(rows)
        for r in result:
            r["completion_rate"] = round(r["completed"] / r["total_tasks"] * 100, 1) if r["total_tasks"] > 0 else 0
        return result

    def get_task(self, task_id):
        """获取单个任务详情"""
        conn = get_db()
        row = conn.execute(
            "SELECT t.*, e.name as assignee_name FROM tasks t LEFT JOIN employees e ON t.assignee_id=e.id WHERE t.id=?",
            (task_id,)
        ).fetchone()
        conn.close()
        task = dict_from_row(row)
        if task and task.get("blocked_by"):
            try:
                task["blocked_by"] = json.loads(task["blocked_by"])
            except (json.JSONDecodeError, TypeError):
                task["blocked_by"] = []
        return task

    def update_task(self, task_id, **kwargs):
        # 局部更新任务字段（白名单 + 枚举校验）
        allowed = ["title", "description", "assignee_id", "priority", "deadline", "status", "assigner"]
        valid_priorities = {"urgent", "high", "normal", "low"}
        valid_statuses = {"pending", "in_progress", "completed", "overdue", "cancelled"}
        updates = {}
        for k, v in kwargs.items():
            if k in allowed and v is not None:
                if k == "priority" and v not in valid_priorities:
                    continue
                if k == "status" and v not in valid_statuses:
                    continue
                updates[k] = v
        if not updates:
            return {"error": "无有效更新"}
        updates["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if updates.get("status") == "completed" and "completed_at" not in updates:
            updates["completed_at"] = updates["updated_at"]
        set_clause = ", ".join(f"{k}=?" for k in updates)
        conn = get_db()
        conn.execute(f"UPDATE tasks SET {set_clause} WHERE id=?", (*updates.values(), task_id))
        conn.commit()
        conn.close()
        return {"updated": task_id}

    def delete_task(self, task_id):
        conn = get_db()
        conn.execute("DELETE FROM tasks WHERE id=?", (task_id,))
        conn.commit()
        conn.close()
        return {"deleted": task_id}

    def get_upcoming_deadlines(self, days=7):
        """获取即将到来的截止日期"""
        conn = get_db()
        today = datetime.now().strftime("%Y-%m-%d")
        future = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")
        rows = conn.execute(
            """SELECT t.*, e.name as assignee_name FROM tasks t
               LEFT JOIN employees e ON t.assignee_id=e.id
               WHERE t.deadline BETWEEN ? AND ? AND t.status NOT IN ('completed', 'cancelled')
               ORDER BY t.deadline""",
            (today, future)
        ).fetchall()
        conn.close()
        return dicts_from_rows(rows)

    def create_tasks_batch(self, tasks_list):
        """批量创建任务
        tasks_list: list of dicts, each with keys like title, description, assignee_id, priority, deadline, blocked_by
        """
        conn = get_db()
        created = []
        for t in tasks_list:
            title = t.get("title")
            if not title:
                continue
            blocked_str = json.dumps(t.get("blocked_by", []), ensure_ascii=False)
            c = conn.execute(
                """INSERT INTO tasks (title, description, assignee_id, assigner, priority, deadline, blocked_by)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (title, t.get("description", ""), t.get("assignee_id"),
                 t.get("assigner", "领导"), t.get("priority", "normal"),
                 t.get("deadline"), blocked_str)
            )
            created.append(c.lastrowid)
        conn.commit()
        conn.close()
        return {"created": len(created), "task_ids": created}

    def batch_create(self, tasks_list):
        """批量创建任务 — 返回创建的任务ID列表"""
        if not tasks_list:
            return []
        result = self.create_tasks_batch(tasks_list)
        return result.get("task_ids", [])

    def add_dependency(self, task_id, blocked_by_task_id):
        """添加任务依赖: task_id 被 blocked_by_task_id 阻塞
        将 blocked_by_task_id 添加到 task_id 的 blocked_by 列表中
        """
        if task_id == blocked_by_task_id:
            return {"error": "任务不能依赖自身"}
        conn = get_db()
        task = conn.execute("SELECT id, blocked_by FROM tasks WHERE id=?", (task_id,)).fetchone()
        if not task:
            conn.close()
            return {"error": f"任务 {task_id} 不存在"}
        blocker = conn.execute("SELECT id FROM tasks WHERE id=?", (blocked_by_task_id,)).fetchone()
        if not blocker:
            conn.close()
            return {"error": f"任务 {blocked_by_task_id} 不存在"}
        try:
            current = json.loads(task["blocked_by"] or "[]")
        except (json.JSONDecodeError, TypeError):
            current = []
        if blocked_by_task_id not in current:
            current.append(blocked_by_task_id)
        conn.execute(
            "UPDATE tasks SET blocked_by=?, updated_at=? WHERE id=?",
            (json.dumps(current, ensure_ascii=False), datetime.now().strftime("%Y-%m-%d %H:%M:%S"), task_id)
        )
        conn.commit()
        conn.close()
        return {"task_id": task_id, "blocked_by": blocked_by_task_id, "added": True}

    def get_blocked_tasks(self):
        """获取被阻塞的任务（blocked_by 不为空且依赖任务未完成）"""
        conn = get_db()
        rows = conn.execute(
            """SELECT t.*, e.name as assignee_name FROM tasks t
               LEFT JOIN employees e ON t.assignee_id=e.id
               WHERE t.blocked_by IS NOT NULL AND t.blocked_by != '[]'
               AND t.status NOT IN ('completed', 'cancelled')
               ORDER BY t.priority, t.deadline"""
        ).fetchall()
        conn.close()
        tasks = dicts_from_rows(rows)
        if not tasks:
            return []

        # 收集所有阻塞者 ID，一次性批量查询
        all_blocker_ids = set()
        for t in tasks:
            try:
                blockers = json.loads(t.get("blocked_by", "[]"))
            except (json.JSONDecodeError, TypeError):
                blockers = []
            for bid in blockers:
                if isinstance(bid, int) or (isinstance(bid, str) and bid.isdigit()):
                    all_blocker_ids.add(int(bid))
            t["_parsed_blockers"] = blockers

        # 批量查询所有阻塞者状态
        blocker_status = {}
        if all_blocker_ids:
            placeholders = ",".join("?" * len(all_blocker_ids))
            conn = get_db()
            blocker_rows = conn.execute(
                f"SELECT id, title, status FROM tasks WHERE id IN ({placeholders})",
                tuple(all_blocker_ids)
            ).fetchall()
            conn.close()
            for br in blocker_rows:
                blocker_status[br["id"]] = {"title": br["title"], "status": br["status"]}

        result = []
        for t in tasks:
            blockers = t.pop("_parsed_blockers", [])
            if not blockers:
                continue
            still_blocking = []
            for bid in blockers:
                try:
                    bid_int = int(bid) if isinstance(bid, str) else bid
                except (ValueError, TypeError):
                    continue
                bs = blocker_status.get(bid_int)
                if bs and bs["status"] not in ("completed", "cancelled"):
                    still_blocking.append({"id": bid_int, "title": bs["title"], "status": bs["status"]})
            t["blocked_by"] = blockers
            t["still_blocking"] = still_blocking
            t["is_blocked"] = len(still_blocking) > 0
            result.append(t)
        return result

    def get_dashboard(self, days=7):
        """团队仪表盘概览"""
        from .employee_manager import EmployeeManager
        from .log_manager import LogManager
        from .calendar_manager import CalendarManager

        emp_mgr = EmployeeManager()
        log_mgr = LogManager()
        cal_mgr = CalendarManager()

        employees = emp_mgr.list_employees()
        team = self.get_team_summary(days=days)
        overdue = self.get_overdue_tasks()
        upcoming = self.get_upcoming_deadlines(days=7)
        today_events = cal_mgr.get_today_events()
        recent_logs = log_mgr.get_logs(limit=10)

        # Task stats
        conn = get_db()
        pending = conn.execute("SELECT COUNT(*) as c FROM tasks WHERE status='pending'").fetchone()["c"]
        in_progress = conn.execute("SELECT COUNT(*) as c FROM tasks WHERE status='in_progress'").fetchone()["c"]
        completed_7d = conn.execute(
            "SELECT COUNT(*) as c FROM tasks WHERE status='completed' AND completed_at >= ?",
            ((datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d"),)
        ).fetchone()["c"]
        conn.close()

        return {
            "employee_count": len(employees),
            "task_stats": {
                "pending": pending,
                "in_progress": in_progress,
                "completed_7d": completed_7d,
                "overdue": len(overdue),
            },
            "upcoming_events": len(today_events),
            "upcoming_deadlines": len(upcoming),
            "recent_logs_count": len(recent_logs),
            "team_summary": team,
            "overdue_tasks": overdue[:5],
            "recent_logs": recent_logs[:5],
            "upcoming_tasks": upcoming[:5],
            "generated_at": datetime.now().isoformat(),
        }

    def get_performance_score(self, employee_id, days=90):
        """员工绩效评分（基于任务完成率、逾期率、及时率）"""
        conn = get_db()
        since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        total = conn.execute(
            "SELECT COUNT(*) as c FROM tasks WHERE assignee_id=? AND created_at>=?",
            (employee_id, since)
        ).fetchone()["c"]
        completed = conn.execute(
            "SELECT COUNT(*) as c FROM tasks WHERE assignee_id=? AND status='completed' AND created_at>=?",
            (employee_id, since)
        ).fetchone()["c"]
        overdue = conn.execute(
            "SELECT COUNT(*) as c FROM tasks WHERE assignee_id=? AND status='overdue' AND created_at>=?",
            (employee_id, since)
        ).fetchone()["c"]
        # Timely completions (completed on or before deadline)
        # 使用 date() 避免字符串比较 bug：datetime 字符串与 date 字符串
        # 字典序比较会将同日完成错误判定为不及时
        timely = conn.execute(
            """SELECT COUNT(*) as c FROM tasks WHERE assignee_id=? AND status='completed'
               AND completed_at IS NOT NULL AND deadline IS NOT NULL
               AND date(completed_at) <= date(deadline) AND created_at>=?""",
            (employee_id, since)
        ).fetchone()["c"]
        on_time_completed = conn.execute(
            "SELECT COUNT(*) as c FROM tasks WHERE assignee_id=? AND status='completed' AND deadline IS NOT NULL AND created_at>=?",
            (employee_id, since)
        ).fetchone()["c"]
        conn.close()

        completion_rate = round(completed / total * 100, 1) if total > 0 else 0
        overdue_rate = round(overdue / total * 100, 1) if total > 0 else 0
        timely_rate = round(timely / on_time_completed * 100, 1) if on_time_completed > 0 else 100

        # Weighted score: 50% completion, 30% timely, 20% (100 - overdue)
        if total == 0:
            score = 0.0
        else:
            score = round(
                completion_rate * 0.5 + timely_rate * 0.3 + (100 - overdue_rate) * 0.2, 1
            )
        score = max(0, min(100, score))

        # Grade
        if score >= 90:
            grade = "A"
        elif score >= 80:
            grade = "B"
        elif score >= 70:
            grade = "C"
        elif score >= 60:
            grade = "D"
        else:
            grade = "E"

        return {
            "employee_id": employee_id,
            "period_days": days,
            "total_tasks": total,
            "completed": completed,
            "overdue": overdue,
            "timely_completed": timely,
            "completion_rate": completion_rate,
            "overdue_rate": overdue_rate,
            "timely_rate": timely_rate,
            "score": score,
            "grade": grade,
        }

    def generate_weekly_digest(self, week_offset=0):
        """生成一周活动摘要"""
        from .log_manager import LogManager
        from .calendar_manager import CalendarManager

        today = datetime.now()
        monday = today - timedelta(days=today.weekday() + 7 * week_offset)
        sunday = monday + timedelta(days=6)
        period = f"{monday.strftime('%Y-%m-%d')} ~ {sunday.strftime('%Y-%m-%d')}"

        log_mgr = LogManager()
        cal_mgr = CalendarManager()

        logs = log_mgr.get_logs(start_date=monday.strftime("%Y-%m-%d"),
                                end_date=sunday.strftime("%Y-%m-%d"), limit=200)
        events = cal_mgr.get_events(start_date=monday.strftime("%Y-%m-%d"),
                                     end_date=sunday.strftime("%Y-%m-%d"))
        team = self.get_team_summary(days=7)

        total_tasks = sum(m["total_tasks"] for m in team)
        total_completed = sum(m["completed"] for m in team)
        total_overdue = sum(m["overdue"] for m in team)
        overall_rate = round(total_completed / total_tasks * 100, 1) if total_tasks > 0 else 0

        # Top performers
        top = sorted(
            [m for m in team if m["total_tasks"] > 0],
            key=lambda x: x["completion_rate"], reverse=True
        )[:3]

        digest = {
            "period": period,
            "summary": {
                "total_tasks": total_tasks,
                "completed": total_completed,
                "overdue": total_overdue,
                "completion_rate": overall_rate,
                "log_count": len(logs),
                "event_count": len(events),
            },
            "top_performers": [
                {"name": m["name"], "completion_rate": m["completion_rate"], "completed": m["completed"]}
                for m in top
            ],
            "log_highlights": [l["content"][:100] for l in logs[:5]],
            "events_held": [e["title"] for e in events],
            "generated_at": datetime.now().isoformat(),
        }
        return digest

    def search_all(self, keyword, limit=20):
        """全局搜索：跨任务、日志、员工、日历事件搜索"""
        from .employee_manager import EmployeeManager
        from .log_manager import LogManager
        from .calendar_manager import CalendarManager

        kw = f"%{keyword}%"

        # Search tasks
        conn = get_db()
        task_rows = conn.execute(
            """SELECT t.*, e.name as assignee_name FROM tasks t
               LEFT JOIN employees e ON t.assignee_id=e.id
               WHERE t.title LIKE ? OR t.description LIKE ?
               ORDER BY t.created_at DESC LIMIT ?""",
            (kw, kw, limit)
        ).fetchall()
        tasks = dicts_from_rows(task_rows)
        for t in tasks:
            if t.get("blocked_by"):
                try:
                    t["blocked_by"] = json.loads(t["blocked_by"])
                except (json.JSONDecodeError, TypeError):
                    t["blocked_by"] = []
        conn.close()

        # Search logs
        log_mgr = LogManager()
        logs = log_mgr.search_logs(keyword)[:limit]

        # Search employees
        emp_mgr = EmployeeManager()
        employees = emp_mgr.search_employee(keyword)[:limit]

        # Search calendar events
        conn = get_db()
        event_rows = conn.execute(
            "SELECT * FROM calendar_events WHERE title LIKE ? OR description LIKE ? ORDER BY event_date DESC LIMIT ?",
            (kw, kw, limit)
        ).fetchall()
        events = dicts_from_rows(event_rows)
        conn.close()

        return {
            "keyword": keyword,
            "results": {
                "tasks": tasks,
                "logs": logs,
                "employees": employees,
                "events": events,
            },
            "counts": {
                "tasks": len(tasks),
                "logs": len(logs),
                "employees": len(employees),
                "events": len(events),
                "total": len(tasks) + len(logs) + len(employees) + len(events),
            },
        }


