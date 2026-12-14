# -*- coding: utf-8 -*-
"""绩效改进计划(PIP)管理模块 (v3.0)

功能：
  - PIP 创建（目标/期限/检查点/支持措施）
  - 进度跟踪（check-in 记录）
  - 结果评估（达成/未达成/延长）

数据库表：pip_records
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from .models import get_db_ctx, dict_from_row, dicts_from_rows


class PIPManager:
    """绩效改进计划管理器"""

    def create_pip(self, employee_id, improvement_goals, start_date=None, end_date=None,
                   duration_weeks=8, success_metrics="", checkin_frequency="weekly",
                   support_measures=""):
        if start_date is None:
            start_date = datetime.now().strftime("%Y-%m-%d")
        if end_date is None:
            end_date = (datetime.now() + timedelta(weeks=duration_weeks)).strftime("%Y-%m-%d")
        with get_db_ctx() as conn:
            cur = conn.execute(
                """INSERT INTO pip_records
                   (employee_id, start_date, end_date, status, improvement_goals,
                    success_metrics, checkin_frequency, support_measures)
                   VALUES (?, ?, ?, 'active', ?, ?, ?, ?)""",
                (employee_id, start_date, end_date, improvement_goals,
                 success_metrics, checkin_frequency, support_measures)
            )
            pid = cur.lastrowid
        return {"id": pid, "employee_id": employee_id, "status": "active",
                "message": f"PIP 已创建，周期 {start_date} ~ {end_date}"}

    def list_pips(self, status=None, employee_id=None):
        with get_db_ctx() as conn:
            sql = """SELECT p.*, e.name as employee_name, e.department
                     FROM pip_records p LEFT JOIN employees e ON p.employee_id = e.id WHERE 1=1"""
            params = []
            if status:
                sql += " AND p.status=?"
                params.append(status)
            if employee_id:
                sql += " AND p.employee_id=?"
                params.append(employee_id)
            sql += " ORDER BY p.created_at DESC"
            rows = conn.execute(sql, params).fetchall()
            return dicts_from_rows(rows)

    def get_pip_detail(self, pid):
        with get_db_ctx() as conn:
            row = conn.execute(
                """SELECT p.*, e.name as employee_name, e.department
                   FROM pip_records p LEFT JOIN employees e ON p.employee_id = e.id
                   WHERE p.id=?""",
                (pid,)
            ).fetchone()
            if not row:
                return {"error": f"PIP 不存在: {pid}"}
            detail = dict_from_row(row)
            # 计算进度
            try:
                start = datetime.strptime(detail["start_date"], "%Y-%m-%d")
                end = datetime.strptime(detail["end_date"], "%Y-%m-%d")
                now = datetime.now()
                total_days = (end - start).days
                elapsed = max(0, (now - start).days)
                detail["days_elapsed"] = elapsed
                detail["days_remaining"] = max(0, (end - now).days)
                detail["time_progress_pct"] = round(elapsed / total_days * 100, 1) if total_days > 0 else 0
                if detail["days_remaining"] == 0 and detail["status"] == "active":
                    detail["alert"] = "PIP 已到期，请评估结果"
                elif detail["days_remaining"] <= 7 and detail["status"] == "active":
                    detail["alert"] = "PIP 即将到期（7天内）"
            except Exception:
                pass
            return detail

    def add_checkin_note(self, pid, note):
        """添加 check-in 记录（追加到 manager_notes）"""
        ts = datetime.now().strftime("%Y-%m-%d %H:%M")
        with get_db_ctx() as conn:
            row = conn.execute("SELECT manager_notes FROM pip_records WHERE id=?", (pid,)).fetchone()
            if not row:
                return {"error": f"PIP 不存在: {pid}"}
            existing = row["manager_notes"] or ""
            entry = f"\n[{ts}] {note}" if existing else f"[{ts}] {note}"
            conn.execute(
                "UPDATE pip_records SET manager_notes=?, updated_at=? WHERE id=?",
                (existing + entry, ts, pid)
            )
        return {"id": pid, "note_added": note, "timestamp": ts}

    def complete_pip(self, pid, outcome, summary=""):
        """结束 PIP（outcome: achieved / not_achieved / extended）"""
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        status = "extended" if outcome == "extended" else "completed"
        with get_db_ctx() as conn:
            conn.execute(
                "UPDATE pip_records SET status=?, outcome=?, manager_notes=COALESCE(manager_notes,'')||?, updated_at=? WHERE id=?",
                (status, outcome, f"\n[{ts}] 结果: {outcome}. {summary}", ts, pid)
            )
        return {"id": pid, "status": status, "outcome": outcome}

    def get_pip_summary(self):
        with get_db_ctx() as conn:
            total = conn.execute("SELECT COUNT(*) as cnt FROM pip_records").fetchone()["cnt"]
            active = conn.execute("SELECT COUNT(*) as cnt FROM pip_records WHERE status='active'").fetchone()["cnt"]
            completed = conn.execute("SELECT COUNT(*) as cnt FROM pip_records WHERE status='completed'").fetchone()["cnt"]
            achieved = conn.execute("SELECT COUNT(*) as cnt FROM pip_records WHERE outcome='achieved'").fetchone()["cnt"]
            not_achieved = conn.execute("SELECT COUNT(*) as cnt FROM pip_records WHERE outcome='not_achieved'").fetchone()["cnt"]
            extended = conn.execute("SELECT COUNT(*) as cnt FROM pip_records WHERE outcome='extended'").fetchone()["cnt"]
        return {
            "total": total, "active": active, "completed": completed,
            "achieved": achieved, "not_achieved": not_achieved, "extended": extended,
            "success_rate": round(achieved / completed * 100, 1) if completed else 0,
        }
