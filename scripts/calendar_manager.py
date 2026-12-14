# -*- coding: utf-8 -*-
"""日历管理模块 — 事件创建/提醒/日程查看"""
from datetime import datetime, timedelta
from .models import get_db, get_db_ctx, dicts_from_rows


class CalendarManager:
    """工作日历管理器"""

    def add_event(self, title, event_date, description="", event_time=None,
                  event_type="会议", reminder_days=1, source="manual"):
        """添加日历事件"""
        with get_db_ctx() as conn:
            c = conn.execute(
                """INSERT INTO calendar_events (title, event_date, event_time, description, event_type, reminder_days, source)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (title, event_date, event_time, description, event_type, reminder_days, source)
            )
            event_id = c.lastrowid
        return event_id

    def parse_email_to_events(self, email_content, email_subject=""):
        """从邮件内容中提取时间节点，创建日历事件 — 批量插入避免 N+1"""
        import re
        from .models import get_db
        year_now = datetime.now().year
        patterns = [
            (r"(\d{4})[年/-](\d{1,2})[月/-](\d{1,2})[日号]?", "full"),
            (r"(\d{1,2})[月/-](\d{1,2})[日号]?", "short"),
        ]
        # 优先匹配完整日期 (YYYY-MM-DD)，避免 2026年7月15日 和 7月15日 双匹配
        seen = set()
        to_insert = []
        for line in email_content.splitlines():
            # 先尝试完整日期
            matched = []
            for m in re.finditer(patterns[0][0], line):
                matched.append(("full", m))
            if not matched:
                for m in re.finditer(patterns[1][0], line):
                    matched.append(("short", m))
            for kind, m in matched:
                try:
                    if kind == "full":
                        date_str = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
                    else:
                        date_str = f"{year_now}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
                    before = line[:m.start()].strip().rstrip("，,：:、")
                    if not before:
                        before = email_subject or "待办事项"
                    key = (date_str, before)
                    if key in seen:
                        continue
                    seen.add(key)
                    to_insert.append((before, date_str, f"来自邮件: {line.strip()}", "邮件提醒", 1, "email"))
                except (ValueError, IndexError):
                    continue
        if not to_insert:
            return []
        # SQLite 的 cursor.lastrowid 在 executemany 后是 None，需要单独查
        conn = get_db()
        try:
            cursor = conn.executemany(
                """INSERT INTO calendar_events (title, event_date, description, event_type, reminder_days, source)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                to_insert
            )
            conn.commit()
            row_count = cursor.rowcount
            # 查询首条新插入的 id — 在同一个事务中查询避免竞态
            row = conn.execute(
                "SELECT id FROM calendar_events ORDER BY id DESC LIMIT 1"
            ).fetchone()
            last_id = row["id"] if row else 0
            first_id = last_id - row_count + 1 if row_count else last_id
        finally:
            conn.close()
        return [
            {"id": first_id + i, "title": t[0], "date": t[1]}
            for i, t in enumerate(to_insert[:row_count])
        ]

    def get_events(self, start_date=None, end_date=None, event_type=None):
        """获取事件列表"""
        with get_db_ctx() as conn:
            query = "SELECT * FROM calendar_events WHERE 1=1"
            params = []
            if start_date:
                query += " AND event_date>=?"
                params.append(start_date)
            if end_date:
                query += " AND event_date<=?"
                params.append(end_date)
            if event_type:
                query += " AND event_type=?"
                params.append(event_type)
            query += " ORDER BY event_date, event_time"
            rows = conn.execute(query, params).fetchall()
        return dicts_from_rows(rows)

    def get_week_events(self):
        """获取本周事件"""
        today = datetime.now()
        monday = (today - timedelta(days=today.weekday())).strftime("%Y-%m-%d")
        sunday = (today + timedelta(days=6-today.weekday())).strftime("%Y-%m-%d")
        return self.get_events(start_date=monday, end_date=sunday)

    def get_month_events(self, year=None, month=None):
        """获取本月事件"""
        if year is None:
            year = datetime.now().year
        if month is None:
            month = datetime.now().month
        start = f"{year}-{month:02d}-01"
        # 计算月末最后一天，避免 off-by-one 包含下月第一天
        if month == 12:
            end = f"{year+1}-01-01"
        else:
            end = f"{year}-{month+1:02d}-01"
        # 用 timedelta 回退一天得到本月最后一天
        from datetime import date
        end_dt = date.fromisoformat(end) - timedelta(days=1)
        end = end_dt.strftime("%Y-%m-%d")
        return self.get_events(start_date=start, end_date=end)

    def get_today_events(self):
        """获取今日事件"""
        today = datetime.now().strftime("%Y-%m-%d")
        return self.get_events(start_date=today, end_date=today)

    def get_reminders(self, days=3):
        """获取需要提醒的事件"""
        with get_db_ctx() as conn:
            today = datetime.now().strftime("%Y-%m-%d")
            future = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")
            rows = conn.execute(
                """SELECT * FROM calendar_events
                   WHERE event_date BETWEEN ? AND ? AND is_done=0
                   ORDER BY event_date, event_time""",
                (today, future)
            ).fetchall()
        return dicts_from_rows(rows)

    def mark_done(self, event_id):
        """标记事件完成"""
        with get_db_ctx() as conn:
            conn.execute("UPDATE calendar_events SET is_done=1 WHERE id=?", (event_id,))
        return {"done": event_id}

    def delete_event(self, event_id):
        """删除事件"""
        with get_db_ctx() as conn:
            conn.execute("DELETE FROM calendar_events WHERE id=?", (event_id,))
        return {"deleted": event_id}

    def update_event(self, event_id, **kwargs):
        """更新事件"""
        allowed = ["title", "description", "event_date", "event_time", "event_type", "reminder_days"]
        updates = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
        if not updates:
            return {"error": "无有效更新"}
        set_clause = ", ".join(f"{k}=?" for k in updates)
        with get_db_ctx() as conn:
            conn.execute(f"UPDATE calendar_events SET {set_clause} WHERE id=?", (*updates.values(), event_id))
        return {"updated": event_id}
