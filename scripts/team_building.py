# -*- coding: utf-8 -*-
"""团队建设与士气管理模块 (v3.0)

功能：
  - 团建活动策划与记录（主题/预算/参与人/反馈）
  - 团队氛围/士气调研（打分1-5、维度评分）
  - 季度敬业度调研（eNPS 计算）
  - 团建效果评估（活动前后士气对比）
  - 士气趋势分析

数据库表：team_activities, team_mood_surveys
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from .models import get_db_ctx, dict_from_row, dicts_from_rows


class TeamBuildingManager:
    """团队建设管理器"""

    # ---------- 团建活动 CRUD ----------
    def create_activity(self, title, activity_date, activity_type="团建", budget=0,
                        location="", participant_ids=None, description=""):
        participant_ids = participant_ids or []
        with get_db_ctx() as conn:
            cur = conn.execute(
                """INSERT INTO team_activities
                   (title, activity_type, activity_date, budget, location,
                    participant_ids, description, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'planned')""",
                (title, activity_type, activity_date, budget, location,
                 json.dumps(participant_ids), description)
            )
            aid = cur.lastrowid
            return {"id": aid, "title": title, "status": "planned",
                    "message": f"团建活动「{title}」已创建"}

    def list_activities(self, status=None, limit=50):
        with get_db_ctx() as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM team_activities WHERE status=? ORDER BY activity_date DESC LIMIT ?",
                    (status, limit)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM team_activities ORDER BY activity_date DESC LIMIT ?",
                    (limit,)
                ).fetchall()
            result = dicts_from_rows(rows)
            for a in result:
                a["participant_ids"] = json.loads(a.get("participant_ids", "[]"))
            return result

    def update_activity(self, aid, **kwargs):
        allowed = {"title", "activity_type", "activity_date", "budget", "location",
                   "participant_ids", "description", "status", "feedback_score"}
        sets, vals = [], []
        for k, v in kwargs.items():
            if k in allowed:
                if k == "participant_ids" and isinstance(v, list):
                    v = json.dumps(v)
                sets.append(f"{k}=?")
                vals.append(v)
        if not sets:
            return {"error": "无可更新字段"}
        sets.append("updated_at=?")
        vals.append(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        vals.append(aid)
        with get_db_ctx() as conn:
            conn.execute(f"UPDATE team_activities SET {', '.join(sets)} WHERE id=?", vals)
        return {"id": aid, "updated": len(sets) - 1}

    def delete_activity(self, aid):
        with get_db_ctx() as conn:
            conn.execute("DELETE FROM team_activities WHERE id=?", (aid,))
        return {"id": aid, "deleted": True}

    # ---------- 士气/满意度调研 ----------
    def add_mood_survey(self, survey_date, score, employee_id=None, survey_type="mood",
                        dimensions=None, comment="", is_anonymous=False):
        dimensions = dimensions or {}
        with get_db_ctx() as conn:
            cur = conn.execute(
                """INSERT INTO team_mood_surveys
                   (survey_type, survey_date, employee_id, score, dimensions, comment, is_anonymous)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (survey_type, survey_date, employee_id, score,
                 json.dumps(dimensions), comment, 1 if is_anonymous else 0)
            )
            sid = cur.lastrowid
            return {"id": sid, "score": score, "message": "调研记录已添加"}

    def get_mood_trend(self, days=90, survey_type=None):
        start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        with get_db_ctx() as conn:
            if survey_type:
                rows = conn.execute(
                    """SELECT survey_date, AVG(score) as avg_score, COUNT(*) as cnt
                       FROM team_mood_surveys
                       WHERE survey_date >= ? AND survey_type=?
                       GROUP BY survey_date ORDER BY survey_date""",
                    (start, survey_type)
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT survey_date, AVG(score) as avg_score, COUNT(*) as cnt
                       FROM team_mood_surveys
                       WHERE survey_date >= ?
                       GROUP BY survey_date ORDER BY survey_date""",
                    (start,)
                ).fetchall()
            trend = dicts_from_rows(rows)
            avg = sum(t["avg_score"] for t in trend) / len(trend) if trend else 0
            return {"period_days": days, "avg_score": round(avg, 2),
                    "data_points": len(trend), "trend": trend}

    # ---------- 季度敬业度调研 + eNPS ----------
    def add_engagement_survey(self, survey_date, employee_id, nps_score, dimensions=None, comment=""):
        """eNPS: score 0-10, 9-10=推荐者, 7-8=中立, 0-6=贬损者"""
        dimensions = dimensions or {}
        with get_db_ctx() as conn:
            cur = conn.execute(
                """INSERT INTO team_mood_surveys
                   (survey_type, survey_date, employee_id, score, dimensions, comment, is_anonymous)
                   VALUES ('engagement', ?, ?, ?, ?, ?, 0)""",
                (survey_date, employee_id, nps_score,
                 json.dumps(dimensions), comment)
            )
            sid = cur.lastrowid
        enps = self.calculate_enps(survey_date=survey_date)
        return {"id": sid, "enps": enps}

    def calculate_enps(self, survey_date=None):
        with get_db_ctx() as conn:
            if survey_date:
                rows = conn.execute(
                    "SELECT score FROM team_mood_surveys WHERE survey_type='engagement' AND survey_date=?",
                    (survey_date,)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT score FROM team_mood_surveys WHERE survey_type='engagement' ORDER BY survey_date DESC LIMIT 50"
                ).fetchall()
        scores = [r["score"] for r in rows]
        if not scores:
            return {"enps": 0, "total": 0, "promoters": 0, "passives": 0, "detractors": 0}
        promoters = sum(1 for s in scores if s >= 9)
        passives = sum(1 for s in scores if 7 <= s <= 8)
        detractors = sum(1 for s in scores if s <= 6)
        total = len(scores)
        enps = round((promoters - detractors) / total * 100, 1)
        return {"enps": enps, "total": total, "promoters": promoters,
                "passives": passives, "detractors": detractors}

    # ---------- 团建效果评估 ----------
    def evaluate_activity(self, aid):
        """评估团建活动效果（活动前后士气对比）"""
        with get_db_ctx() as conn:
            row = conn.execute("SELECT * FROM team_activities WHERE id=?", (aid,)).fetchone()
            if not row:
                return {"error": f"活动不存在: {aid}"}
            activity = dict_from_row(row)
            activity["participant_ids"] = json.loads(activity.get("participant_ids", "[]"))
            act_date = activity["activity_date"]
            before_start = (datetime.strptime(act_date, "%Y-%m-%d") - timedelta(days=14)).strftime("%Y-%m-%d")
            after_end = (datetime.strptime(act_date, "%Y-%m-%d") + timedelta(days=14)).strftime("%Y-%m-%d")
            before = conn.execute(
                "SELECT AVG(score) as avg FROM team_mood_surveys WHERE survey_date BETWEEN ? AND ?",
                (before_start, act_date)
            ).fetchone()
            after = conn.execute(
                "SELECT AVG(score) as avg FROM team_mood_surveys WHERE survey_date BETWEEN ? AND ?",
                (act_date, after_end)
            ).fetchone()
        before_avg = round(before["avg"], 2) if before and before["avg"] else 0
        after_avg = round(after["avg"], 2) if after and after["avg"] else 0
        delta = round(after_avg - before_avg, 2)
        return {
            "activity": activity,
            "before_score": before_avg,
            "after_score": after_avg,
            "delta": delta,
            "assessment": "正面" if delta > 0.2 else ("负面" if delta < -0.2 else "中性"),
            "feedback_score": activity.get("feedback_score"),
        }

    def get_team_building_summary(self):
        with get_db_ctx() as conn:
            total = conn.execute("SELECT COUNT(*) as cnt FROM team_activities").fetchone()["cnt"]
            planned = conn.execute("SELECT COUNT(*) as cnt FROM team_activities WHERE status='planned'").fetchone()["cnt"]
            done = conn.execute("SELECT COUNT(*) as cnt FROM team_activities WHERE status='completed'").fetchone()["cnt"]
            total_budget = conn.execute("SELECT COALESCE(SUM(budget),0) as s FROM team_activities").fetchone()["s"]
            mood_avg = conn.execute("SELECT AVG(score) as avg FROM team_mood_surveys WHERE survey_type='mood'").fetchone()["avg"]
            enps = self.calculate_enps()
        return {
            "total_activities": total,
            "planned": planned,
            "completed": done,
            "total_budget": total_budget,
            "avg_mood_score": round(mood_avg, 2) if mood_avg else 0,
            "enps": enps["enps"],
        }
