# -*- coding: utf-8 -*-
"""跨部门协作管理模块 (v3.0) —— 当前最薄弱维度的补强

功能：
  - 跨部门协作项目跟踪（我方/对方部门、负责人、SLA、状态）
  - RACI 矩阵（Responsible/Accountable/Consulted/Informed）
  - 协作请求/工单系统（资源协调/进度催办/信息共享/审批配合）
  - 争议/阻塞记录与升级
  - 超时提醒

数据库表：collab_projects, collab_requests
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from .models import get_db_ctx, dict_from_row, dicts_from_rows


# 请求类型
REQUEST_TYPES = {
    "resource": "资源协调",
    "urgency": "进度催办",
    "info": "信息共享",
    "approval": "审批配合",
    "support": "技术支持",
    "feedback": "意见征询",
}


class CollabManager:
    """跨部门协作管理器"""

    # ============= 协作项目 =============
    def create_project(self, title, my_department="", partner_department="",
                       my_lead="", partner_lead="", priority="normal",
                       start_date="", target_date="", sla_days=None,
                       description="", raci=None):
        raci = raci or {}
        with get_db_ctx() as conn:
            cur = conn.execute(
                """INSERT INTO collab_projects
                   (title, my_department, partner_department, my_lead, partner_lead,
                    status, priority, start_date, target_date, sla_days, raci, description)
                   VALUES (?, ?, ?, ?, ?, 'active', ?, ?, ?, ?, ?, ?)""",
                (title, my_department, partner_department, my_lead, partner_lead,
                 priority, start_date, target_date, sla_days, json.dumps(raci), description)
            )
            pid = cur.lastrowid
        return {"id": pid, "title": title, "status": "active",
                "message": f"协作项目「{title}」已创建"}

    def list_projects(self, status=None, partner_department=None, limit=50):
        with get_db_ctx() as conn:
            sql = "SELECT * FROM collab_projects WHERE 1=1"
            params = []
            if status:
                sql += " AND status=?"
                params.append(status)
            if partner_department:
                sql += " AND partner_department=?"
                params.append(partner_department)
            sql += " ORDER BY updated_at DESC LIMIT ?"
            params.append(limit)
            rows = conn.execute(sql, params).fetchall()
            result = dicts_from_rows(rows)
            for p in result:
                p["raci"] = json.loads(p.get("raci", "{}"))
                p["milestones"] = json.loads(p.get("milestones", "[]"))
            return result

    def get_project(self, pid):
        with get_db_ctx() as conn:
            row = conn.execute("SELECT * FROM collab_projects WHERE id=?", (pid,)).fetchone()
            if not row:
                return {"error": f"项目不存在: {pid}"}
            project = dict_from_row(row)
            project["raci"] = json.loads(project.get("raci", "{}"))
            project["milestones"] = json.loads(project.get("milestones", "[]"))
            # 关联的请求
            reqs = conn.execute("SELECT * FROM collab_requests WHERE project_id=?", (pid,)).fetchall()
            project["requests"] = dicts_from_rows(reqs)
            # SLA 检查
            if project.get("sla_days") and project.get("start_date"):
                try:
                    start = datetime.strptime(project["start_date"], "%Y-%m-%d")
                    deadline = start + timedelta(days=project["sla_days"])
                    days_left = (deadline - datetime.now()).days
                    project["sla_deadline"] = deadline.strftime("%Y-%m-%d")
                    project["sla_days_left"] = days_left
                    project["sla_status"] = "超时" if days_left < 0 else ("临期" if days_left <= 3 else "正常")
                except Exception:
                    pass
            return project

    def update_project(self, pid, **kwargs):
        allowed = {"title", "my_department", "partner_department", "my_lead", "partner_lead",
                   "status", "priority", "start_date", "target_date", "sla_days",
                   "milestones", "raci", "blockers", "description"}
        sets, vals = [], []
        for k, v in kwargs.items():
            if k in allowed:
                if k in ("raci", "milestones") and isinstance(v, (dict, list)):
                    v = json.dumps(v)
                sets.append(f"{k}=?")
                vals.append(v)
        if not sets:
            return {"error": "无可更新字段"}
        sets.append("updated_at=?")
        vals.append(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        vals.append(pid)
        with get_db_ctx() as conn:
            conn.execute(f"UPDATE collab_projects SET {', '.join(sets)} WHERE id=?", vals)
        return {"id": pid, "updated": len(sets) - 1}

    def delete_project(self, pid):
        with get_db_ctx() as conn:
            conn.execute("DELETE FROM collab_projects WHERE id=?", (pid,))
        return {"id": pid, "deleted": True}

    def add_milestone(self, pid, milestone, date=""):
        """添加里程碑"""
        project = self.get_project(pid)
        if "error" in project:
            return project
        milestones = project.get("milestones", [])
        milestones.append({"milestone": milestone, "date": date, "done": False})
        return self.update_project(pid, milestones=milestones)

    def set_raci(self, pid, role, person, raci_letter):
        """设置 RACI（R/A/C/I）"""
        project = self.get_project(pid)
        if "error" in project:
            return project
        raci = project.get("raci", {})
        raci[f"{role}({raci_letter})"] = person
        return self.update_project(pid, raci=raci)

    # ============= 协作请求 =============
    def create_request(self, title, to_department, request_type="info", content="",
                       to_person="", priority="normal", project_id=None, due_date=""):
        with get_db_ctx() as conn:
            cur = conn.execute(
                """INSERT INTO collab_requests
                   (project_id, request_type, title, to_department, to_person,
                    content, priority, status, due_date)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'sent', ?)""",
                (project_id, request_type, title, to_department, to_person,
                 content, priority, due_date)
            )
            rid = cur.lastrowid
        return {"id": rid, "title": title, "status": "sent",
                "type_cn": REQUEST_TYPES.get(request_type, request_type),
                "message": f"协作请求已发送至 {to_department}"}

    def list_requests(self, status=None, to_department=None, limit=50):
        with get_db_ctx() as conn:
            sql = """SELECT cr.*, cp.title as project_title
                     FROM collab_requests cr
                     LEFT JOIN collab_projects cp ON cr.project_id = cp.id WHERE 1=1"""
            params = []
            if status:
                sql += " AND cr.status=?"
                params.append(status)
            if to_department:
                sql += " AND cr.to_department=?"
                params.append(to_department)
            sql += " ORDER BY cr.sent_at DESC LIMIT ?"
            params.append(limit)
            rows = conn.execute(sql, params).fetchall()
            return dicts_from_rows(rows)

    def respond_request(self, rid, response, new_status="responded"):
        """响应协作请求"""
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with get_db_ctx() as conn:
            conn.execute(
                "UPDATE collab_requests SET status=?, response=?, responded_at=? WHERE id=?",
                (new_status, response, ts, rid)
            )
        return {"id": rid, "status": new_status, "responded_at": ts}

    def get_overdue_requests(self):
        """获取超时未响应的请求"""
        now = datetime.now().strftime("%Y-%m-%d")
        with get_db_ctx() as conn:
            rows = conn.execute(
                """SELECT * FROM collab_requests
                   WHERE status='sent' AND due_date < ? AND due_date != ''""",
                (now,)
            ).fetchall()
            return {"overdue": dicts_from_rows(rows), "count": len(rows)}

    def get_blockers(self):
        """获取所有有阻塞的项目"""
        with get_db_ctx() as conn:
            rows = conn.execute(
                "SELECT * FROM collab_projects WHERE blockers IS NOT NULL AND blockers != '' AND status='active'"
            ).fetchall()
            return {"blocked_projects": dicts_from_rows(rows), "count": len(rows)}

    def get_collab_summary(self):
        with get_db_ctx() as conn:
            total_projects = conn.execute("SELECT COUNT(*) as cnt FROM collab_projects").fetchone()["cnt"]
            active = conn.execute("SELECT COUNT(*) as cnt FROM collab_projects WHERE status='active'").fetchone()["cnt"]
            total_reqs = conn.execute("SELECT COUNT(*) as cnt FROM collab_requests").fetchone()["cnt"]
            pending = conn.execute("SELECT COUNT(*) as cnt FROM collab_requests WHERE status='sent'").fetchone()["cnt"]
            responded = conn.execute("SELECT COUNT(*) as cnt FROM collab_requests WHERE status='responded'").fetchone()["cnt"]
            completed = conn.execute("SELECT COUNT(*) as cnt FROM collab_requests WHERE status='completed'").fetchone()["cnt"]
            overdue = self.get_overdue_requests()["count"]
            blocked = self.get_blockers()["count"]
        return {
            "total_projects": total_projects, "active_projects": active,
            "total_requests": total_reqs, "pending_requests": pending,
            "responded_requests": responded, "completed_requests": completed,
            "overdue_requests": overdue, "blocked_projects": blocked,
            "response_rate": round(responded / total_reqs * 100, 1) if total_reqs else 0,
        }
