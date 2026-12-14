# -*- coding: utf-8 -*-
"""人员培养与发展模块 (v3.0)

功能：
  - 培训计划管理（课程/讲师/进度/证书/成本）
  - 技能矩阵（成员×技能 评级1-5，目标等级，差距分析）
  - 成长路径（职级体系、晋升条件）
  - 导师制记录

数据库表：training_plans, skill_matrix
"""
from __future__ import annotations

import json
from datetime import datetime
from .models import get_db_ctx, dict_from_row, dicts_from_rows


class TrainingManager:
    """人员培养管理器"""

    # ---------- 培训计划 ----------
    def create_training(self, title, employee_id, course_name, instructor="",
                        start_date="", end_date="", cost=0, notes=""):
        with get_db_ctx() as conn:
            cur = conn.execute(
                """INSERT INTO training_plans
                   (title, employee_id, course_name, instructor, start_date, end_date, status, progress, cost, notes)
                   VALUES (?, ?, ?, ?, ?, ?, 'planned', 0, ?, ?)""",
                (title, employee_id, course_name, instructor, start_date, end_date, cost, notes)
            )
            tid = cur.lastrowid
        return {"id": tid, "title": title, "message": f"培训计划「{title}」已创建"}

    def list_trainings(self, employee_id=None, status=None, limit=50):
        with get_db_ctx() as conn:
            sql = """SELECT tp.*, e.name as employee_name
                     FROM training_plans tp LEFT JOIN employees e ON tp.employee_id = e.id WHERE 1=1"""
            params = []
            if employee_id:
                sql += " AND tp.employee_id=?"
                params.append(employee_id)
            if status:
                sql += " AND tp.status=?"
                params.append(status)
            sql += " ORDER BY tp.created_at DESC LIMIT ?"
            params.append(limit)
            rows = conn.execute(sql, params).fetchall()
            return dicts_from_rows(rows)

    def update_training(self, tid, **kwargs):
        allowed = {"title", "course_name", "instructor", "start_date", "end_date",
                   "status", "progress", "certificate", "cost", "notes"}
        sets, vals = [], []
        for k, v in kwargs.items():
            if k in allowed:
                sets.append(f"{k}=?")
                vals.append(v)
        if not sets:
            return {"error": "无可更新字段"}
        sets.append("updated_at=?")
        vals.append(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        vals.append(tid)
        with get_db_ctx() as conn:
            conn.execute(f"UPDATE training_plans SET {', '.join(sets)} WHERE id=?", vals)
        return {"id": tid, "updated": len(sets) - 1}

    def delete_training(self, tid):
        with get_db_ctx() as conn:
            conn.execute("DELETE FROM training_plans WHERE id=?", (tid,))
        return {"id": tid, "deleted": True}

    # ---------- 技能矩阵 ----------
    def set_skill(self, employee_id, skill_name, level, target_level=None, assessed_at=None):
        if assessed_at is None:
            assessed_at = datetime.now().strftime("%Y-%m-%d")
        target_level = target_level or max(level, 3)
        with get_db_ctx() as conn:
            conn.execute(
                """INSERT INTO skill_matrix (employee_id, skill_name, level, target_level, assessed_at)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(employee_id, skill_name)
                   DO UPDATE SET level=excluded.level, target_level=excluded.target_level,
                                 assessed_at=excluded.assessed_at, updated_at=datetime('now','localtime')""",
                (employee_id, skill_name, level, target_level, assessed_at)
            )
        return {"employee_id": employee_id, "skill": skill_name, "level": level, "target": target_level}

    def get_skill_matrix(self, employee_id=None):
        with get_db_ctx() as conn:
            if employee_id:
                rows = conn.execute(
                    """SELECT sm.*, e.name as employee_name
                       FROM skill_matrix sm LEFT JOIN employees e ON sm.employee_id = e.id
                       WHERE sm.employee_id=? ORDER BY sm.skill_name""",
                    (employee_id,)
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT sm.*, e.name as employee_name
                       FROM skill_matrix sm LEFT JOIN employees e ON sm.employee_id = e.id
                       ORDER BY e.name, sm.skill_name"""
                ).fetchall()
            return dicts_from_rows(rows)

    def get_skill_gaps(self, employee_id=None):
        """分析技能差距（当前等级 < 目标等级）"""
        matrix = self.get_skill_matrix(employee_id)
        gaps = []
        for s in matrix:
            gap = (s.get("target_level") or 3) - (s.get("level") or 1)
            if gap > 0:
                gaps.append({
                    "employee_id": s["employee_id"],
                    "employee_name": s.get("employee_name"),
                    "skill": s["skill_name"],
                    "current": s["level"],
                    "target": s["target_level"],
                    "gap": gap,
                })
        gaps.sort(key=lambda x: x["gap"], reverse=True)
        return {"gaps": gaps, "count": len(gaps),
                "priority": [g for g in gaps if g["gap"] >= 2]}

    def get_team_skill_coverage(self):
        """团队技能覆盖度分析"""
        with get_db_ctx() as conn:
            rows = conn.execute(
                """SELECT skill_name, COUNT(*) as holder_count,
                        AVG(level) as avg_level, MAX(level) as max_level
                   FROM skill_matrix GROUP BY skill_name ORDER BY skill_name"""
            ).fetchall()
            total_employees = conn.execute("SELECT COUNT(*) as cnt FROM employees WHERE status='active'").fetchone()["cnt"]
        coverage = []
        for r in rows:
            coverage.append({
                "skill": r["skill_name"],
                "holders": r["holder_count"],
                "coverage_pct": round(r["holder_count"] / total_employees * 100, 1) if total_employees else 0,
                "avg_level": round(r["avg_level"], 1),
                "max_level": r["max_level"],
                "risk": "高风险" if r["holder_count"] <= 1 else ("中风险" if r["holder_count"] <= 2 else "充足"),
            })
        return {"total_skills": len(coverage), "total_employees": total_employees, "coverage": coverage}

    # ---------- 成长路径 ----------
    CAREER_LEVELS = [
        {"level": "P1", "title": "初级", "criteria": "能完成明确指派的任务"},
        {"level": "P2", "title": "中级", "criteria": "能独立解决常规问题"},
        {"level": "P3", "title": "高级", "criteria": "能指导他人、解决复杂问题"},
        {"level": "P4", "title": "专家", "criteria": "能制定技术方案、影响团队方向"},
        {"level": "M1", "title": "基层管理", "criteria": "管理3-5人小团队"},
        {"level": "M2", "title": "中层管理", "criteria": "管理部门、跨团队协调"},
    ]

    def get_career_path(self):
        """获取职级体系定义"""
        return {"levels": self.CAREER_LEVELS}

    def get_training_summary(self):
        with get_db_ctx() as conn:
            total = conn.execute("SELECT COUNT(*) as cnt FROM training_plans").fetchone()["cnt"]
            completed = conn.execute("SELECT COUNT(*) as cnt FROM training_plans WHERE status='completed'").fetchone()["cnt"]
            in_progress = conn.execute("SELECT COUNT(*) as cnt FROM training_plans WHERE status='in_progress'").fetchone()["cnt"]
            total_cost = conn.execute("SELECT COALESCE(SUM(cost),0) as s FROM training_plans").fetchone()["s"]
            skill_count = conn.execute("SELECT COUNT(DISTINCT skill_name) as cnt FROM skill_matrix").fetchone()["cnt"]
        return {
            "total_trainings": total, "completed": completed, "in_progress": in_progress,
            "total_cost": total_cost, "distinct_skills": skill_count,
        }
