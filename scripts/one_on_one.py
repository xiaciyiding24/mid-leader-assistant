# -*- coding: utf-8 -*-
"""1对1谈话记录模块 — 管理层高频场景"""
import json
from datetime import datetime
from .models import get_db, get_db_ctx, dict_from_row, dicts_from_rows


class OneOnOneManager:
    """1对1谈话记录管理器"""

    VALID_MOODS = {"great": "愉快", "good": "良好", "neutral": "一般", "concerned": "担忧", "bad": "差"}

    def add_record(self, employee_id, content, meeting_date=None, mood="neutral",
                   action_items=None, rating=None):
        if meeting_date is None:
            meeting_date = datetime.now().strftime("%Y-%m-%d")
        if mood not in self.VALID_MOODS:
            mood = "neutral"
        try:
            rating = int(rating) if rating is not None else None
            if rating is not None and not (1 <= rating <= 5):
                rating = None
        except (ValueError, TypeError):
            rating = None

        items = action_items if isinstance(action_items, list) else []
        with get_db_ctx() as conn:
            c = conn.execute(
                """INSERT INTO one_on_one (employee_id, meeting_date, content, mood, action_items, rating)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (employee_id, meeting_date, content, mood, json.dumps(items, ensure_ascii=False), rating)
            )
            oid = c.lastrowid
        return oid

    def list_records(self, employee_id=None, limit=50):
        with get_db_ctx() as conn:
            query = """SELECT o.*, e.name as employee_name, e.position as employee_position
                       FROM one_on_one o LEFT JOIN employees e ON o.employee_id=e.id
                       WHERE 1=1"""
            params = []
            if employee_id:
                query += " AND o.employee_id=?"
                params.append(employee_id)
            query += " ORDER BY o.meeting_date DESC, o.id DESC LIMIT ?"
            params.append(limit)
            rows = conn.execute(query, params).fetchall()
        result = dicts_from_rows(rows)
        for r in result:
            try:
                r["action_items"] = json.loads(r.get("action_items") or "[]")
            except (json.JSONDecodeError, TypeError):
                r["action_items"] = []
            r["mood_label"] = self.VALID_MOODS.get(r.get("mood", "neutral"), "一般")
        return result

    def get_record(self, oid):
        with get_db_ctx() as conn:
            row = conn.execute(
                """SELECT o.*, e.name as employee_name FROM one_on_one o
                   LEFT JOIN employees e ON o.employee_id=e.id WHERE o.id=?""",
                (oid,)
            ).fetchone()
        if not row:
            return None
        d = dict_from_row(row)
        try:
            d["action_items"] = json.loads(d.get("action_items") or "[]")
        except (json.JSONDecodeError, TypeError):
            d["action_items"] = []
        d["mood_label"] = self.VALID_MOODS.get(d.get("mood", "neutral"), "一般")
        return d

    def update_record(self, oid, **kwargs):
        allowed = ["content", "meeting_date", "mood", "action_items", "rating"]
        updates = {}
        for k, v in kwargs.items():
            if k in allowed and v is not None:
                if k == "mood" and v not in self.VALID_MOODS:
                    continue
                if k == "action_items" and not isinstance(v, list):
                    v = [str(v)]
                if k == "action_items":
                    v = json.dumps(v, ensure_ascii=False)
                if k == "rating" and v is not None:
                    try:
                        v = int(v)
                        if not (1 <= v <= 5):
                            continue
                    except (ValueError, TypeError):
                        continue
                updates[k] = v
        if not updates:
            return {"error": "无有效更新"}
        set_clause = ", ".join(f"{k}=?" for k in updates)
        with get_db_ctx() as conn:
            conn.execute(f"UPDATE one_on_one SET {set_clause} WHERE id=?", (*updates.values(), oid))
        return {"updated": oid}

    def delete_record(self, oid):
        with get_db_ctx() as conn:
            conn.execute("DELETE FROM one_on_one WHERE id=?", (oid,))
        return {"deleted": oid}

    def get_summary(self, employee_id, days=90):
        """员工近期谈话概览"""
        with get_db_ctx() as conn:
            rows = conn.execute(
                """SELECT mood, rating, meeting_date FROM one_on_one
                   WHERE employee_id=? AND meeting_date>=date('now', ?)
                   ORDER BY meeting_date DESC""",
                (employee_id, f"-{days} days")
            ).fetchall()
        if not rows:
            return {"count": 0}
        moods = [dict(r) for r in rows]
        avg_rating = sum(m["rating"] or 0 for m in moods) / len(moods)
        return {
            "count": len(moods),
            "avg_rating": round(avg_rating, 2),
            "latest_meeting": moods[0]["meeting_date"],
            "mood_distribution": {
                label: sum(1 for m in moods if m["mood"] == key)
                for key, label in self.VALID_MOODS.items()
            }
        }
