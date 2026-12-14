# -*- coding: utf-8 -*-
"""工作日志管理模块"""
import json
from datetime import datetime, timedelta
from .models import get_db, get_db_ctx, dicts_from_rows


class LogManager:
    """工作日志管理器"""

    def add_log(self, content, log_date=None, category="日常", tags=None, employee_id=None):
        """添加工作日志（v3.2：可选关联员工，支持按员工统计活跃度）"""
        if log_date is None:
            log_date = datetime.now().strftime("%Y-%m-%d")
        tags_str = json.dumps(tags or [], ensure_ascii=False)
        with get_db_ctx() as conn:
            c = conn.execute(
                "INSERT INTO work_logs (log_date, content, category, tags, employee_id) VALUES (?, ?, ?, ?, ?)",
                (log_date, content, category, tags_str, employee_id)
            )
            log_id = c.lastrowid
        return log_id

    def get_logs(self, start_date=None, end_date=None, category=None,
                 employee_id=None, limit=50):
        """获取日志列表（v3.3：支持按 employee_id 过滤）

        员工归属语义（与 get_employee_profile 一致）：
        1. 优先按 employee_id 字段精确匹配
        2. 若 employee_id 给定但未命中，额外匹配内容包含员工姓名（兼容旧数据）
        """
        with get_db_ctx() as conn:
            query = "SELECT * FROM work_logs WHERE 1=1"
            params = []
            if start_date:
                query += " AND log_date>=?"
                params.append(start_date)
            if end_date:
                query += " AND log_date<=?"
                params.append(end_date)
            if category:
                query += " AND category=?"
                params.append(category)
            if employee_id is not None:
                # 精确匹配 + 关联员工姓名匹配（向后兼容）
                emp_name_row = conn.execute(
                    "SELECT name FROM employees WHERE id=?", (employee_id,)
                ).fetchone()
                if emp_name_row and emp_name_row["name"]:
                    query += " AND (employee_id=? OR content LIKE ?)"
                    params.extend([employee_id, f"%{emp_name_row['name']}%"])
                else:
                    query += " AND employee_id=?"
                    params.append(employee_id)
            query += " ORDER BY log_date DESC, created_at DESC LIMIT ?"
            params.append(limit)
            rows = conn.execute(query, params).fetchall()
        return dicts_from_rows(rows)

    def get_today_logs(self):
        """获取今日日志"""
        today = datetime.now().strftime("%Y-%m-%d")
        return self.get_logs(start_date=today, end_date=today)

    def get_week_logs(self):
        """获取本周日志"""
        today = datetime.now()
        monday = (today - timedelta(days=today.weekday())).strftime("%Y-%m-%d")
        return self.get_logs(start_date=monday)

    def search_logs(self, keyword):
        """搜索日志"""
        with get_db_ctx() as conn:
            rows = conn.execute(
                "SELECT * FROM work_logs WHERE content LIKE ? ORDER BY log_date DESC LIMIT 50",
                (f"%{keyword}%",)
            ).fetchall()
        return dicts_from_rows(rows)

    def get_log_stats(self, days=30):
        """日志统计"""
        since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        with get_db_ctx() as conn:
            row = conn.execute(
                "SELECT COUNT(*) as total, COUNT(DISTINCT log_date) as active_days FROM work_logs WHERE log_date>=?",
                (since,)
            ).fetchone()
            categories = conn.execute(
                "SELECT category, COUNT(*) as cnt FROM work_logs WHERE log_date>=? GROUP BY category ORDER BY cnt DESC",
                (since,)
            ).fetchall()
        return {
            "total_logs": row["total"],
            "active_days": row["active_days"],
            "categories": dicts_from_rows(categories)
        }

    def update_log(self, log_id, content=None, category=None, tags=None):
        """更新日志"""
        updates = {}
        if content is not None:
            updates["content"] = content
        if category is not None:
            updates["category"] = category
        if tags is not None:
            updates["tags"] = json.dumps(tags, ensure_ascii=False)
        if updates:
            with get_db_ctx() as conn:
                set_clause = ", ".join(f"{k}=?" for k in updates)
                conn.execute(f"UPDATE work_logs SET {set_clause} WHERE id=?", (*updates.values(), log_id))
        return {"updated": log_id}

    def delete_log(self, log_id):
        """删除日志"""
        with get_db_ctx() as conn:
            conn.execute("DELETE FROM work_logs WHERE id=?", (log_id,))
        return {"deleted": log_id}


    # ============= 趋势/聚合 =============

    def get_daily_counts(self, days=30):
        """按天返回日志条数 — 给趋势图用
        返回: [{date: 'YYYY-MM-DD', count: N, categories: {cat: cnt}}, ...]
        """
        if days <= 0:
            days = 1
        with get_db_ctx() as conn:
            start = (datetime.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")
            rows = conn.execute(
                "SELECT log_date, category, COUNT(*) as cnt FROM work_logs "
                "WHERE log_date >= ? GROUP BY log_date, category ORDER BY log_date",
                (start,)
            ).fetchall()

        by_date = {}
        for r in rows:
            d = r["log_date"]
            if d not in by_date:
                by_date[d] = {"date": d, "count": 0, "categories": {}}
            by_date[d]["count"] += r["cnt"]
            cat = r["category"] or "未分类"
            by_date[d]["categories"][cat] = by_date[d]["categories"].get(cat, 0) + r["cnt"]
        # 补齐缺失日期
        result = []
        for i in range(days):
            d = (datetime.now() - timedelta(days=days - 1 - i)).strftime("%Y-%m-%d")
            result.append(by_date.get(d, {"date": d, "count": 0, "categories": {}}))
        return result

    def get_weekly_counts(self, weeks=12):
        """按周返回日志条数 — 给周报趋势图用
        返回: [{week: 'YYYY-WW', start: 'YYYY-MM-DD', end: 'YYYY-MM-DD', count: N}, ...]
        """
        with get_db_ctx() as conn:
            start = (datetime.now() - timedelta(days=weeks * 7 - 1)).strftime("%Y-%m-%d")
            rows = conn.execute(
                "SELECT log_date, COUNT(*) as cnt FROM work_logs "
                "WHERE log_date >= ? GROUP BY log_date",
                (start,)
            ).fetchall()

        by_date = {r["log_date"]: r["cnt"] for r in rows}
        # 按周聚合（用周一的日期做 key）
        by_week = {}
        for date_str, cnt in by_date.items():
            d = datetime.strptime(date_str, "%Y-%m-%d")
            monday = d - timedelta(days=d.weekday())
            wk = monday.strftime("%Y-%m-%d")
            if wk not in by_week:
                by_week[wk] = {"week": wk, "start": wk,
                               "end": (monday + timedelta(days=6)).strftime("%Y-%m-%d"),
                               "count": 0}
            by_week[wk]["count"] += cnt
        return sorted(by_week.values(), key=lambda x: x["start"])

    def get_active_hours(self, days=30):
        """返回日志的小时分布（0-23）— 给活跃时段图用
        注：当前日志只存日期，没有时间戳，固定返回空分布。占位扩展点。
        """
        # 留作扩展点：如果后续给 work_logs 加 created_at 解析
        return [{"hour": h, "count": 0} for h in range(24)]