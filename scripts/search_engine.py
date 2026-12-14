# -*- coding: utf-8 -*-
"""全局搜索模块 — 跨数据源搜索"""
from .models import get_db


class SearchEngine:
    """全局搜索引擎 — 跨任务、日志、员工、会议、邮件搜索"""

    # 权重表: 不同来源和字段的相关性权重
    SOURCE_WEIGHTS = {
        "task": 1.0,
        "log": 0.8,
        "employee": 0.9,
        "meeting": 0.7,
        "email": 0.6,
    }
    FIELD_MULTIPLIERS = {
        "title": 2.0,
        "name": 2.0,
        "subject": 1.8,
        "content": 1.0,
        "description": 1.0,
        "department": 1.2,
        "position": 1.2,
    }

    def search(self, query):
        """全局搜索: 搜索任务、日志、员工、会议、邮件
        返回按相关性排序的结果列表
        """
        if not query or not query.strip():
            return []
        query = query.strip()
        results = []

        results.extend(self._search_tasks(query))
        results.extend(self._search_logs(query))
        results.extend(self._search_employees(query))
        results.extend(self._search_meetings(query))
        results.extend(self._search_emails(query))

        # 按相关性得分降序排序
        results.sort(key=lambda r: r["score"], reverse=True)
        return results

    def _calc_score(self, source_type, field, query, text):
        """计算相关性得分"""
        if not text:
            return 0
        text_lower = str(text).lower()
        query_lower = query.lower()
        if query_lower not in text_lower:
            return 0
        base = self.SOURCE_WEIGHTS.get(source_type, 0.5)
        multiplier = self.FIELD_MULTIPLIERS.get(field, 1.0)
        # 精确匹配加分
        exact_bonus = 1.5 if query_lower == text_lower else 1.0
        return round(base * multiplier * exact_bonus, 3)

    def _search_tasks(self, query):
        """搜索任务"""
        conn = get_db()
        rows = conn.execute(
            """SELECT t.*, e.name as assignee_name FROM tasks t
               LEFT JOIN employees e ON t.assignee_id=e.id
               WHERE t.title LIKE ? OR t.description LIKE ?""",
            (f"%{query}%", f"%{query}%")
        ).fetchall()
        conn.close()
        results = []
        for r in rows:
            d = dict(r)
            title_score = self._calc_score("task", "title", query, d.get("title", ""))
            desc_score = self._calc_score("task", "description", query, d.get("description", ""))
            score = max(title_score, desc_score)
            if score > 0:
                results.append({
                    "source": "task",
                    "id": d["id"],
                    "title": d.get("title", ""),
                    "summary": f"任务: {d.get('title', '')} (状态: {d.get('status', '')}, 负责人: {d.get('assignee_name', '未分配')})",
                    "score": score,
                    "data": d,
                })
        return results

    def _search_logs(self, query):
        """搜索工作日志"""
        conn = get_db()
        rows = conn.execute(
            "SELECT * FROM work_logs WHERE content LIKE ?",
            (f"%{query}%",)
        ).fetchall()
        conn.close()
        results = []
        for r in rows:
            d = dict(r)
            score = self._calc_score("log", "content", query, d.get("content", ""))
            if score > 0:
                results.append({
                    "source": "log",
                    "id": d["id"],
                    "title": f"日志 [{d.get('log_date', '')}]",
                    "summary": f"工作日志: {d.get('content', '')[:80]}...",
                    "score": score,
                    "data": d,
                })
        return results

    def _search_employees(self, query):
        """搜索员工"""
        conn = get_db()
        rows = conn.execute(
            """SELECT * FROM employees WHERE status='active'
               AND (name LIKE ? OR email LIKE ? OR department LIKE ? OR position LIKE ? OR work_content LIKE ?)""",
            (f"%{query}%",) * 5
        ).fetchall()
        conn.close()
        results = []
        for r in rows:
            d = dict(r)
            name_score = self._calc_score("employee", "name", query, d.get("name", ""))
            dept_score = self._calc_score("employee", "department", query, d.get("department", ""))
            pos_score = self._calc_score("employee", "position", query, d.get("position", ""))
            score = max(name_score, dept_score, pos_score)
            if score > 0:
                results.append({
                    "source": "employee",
                    "id": d["id"],
                    "title": d.get("name", ""),
                    "summary": f"员工: {d.get('name', '')} ({d.get('department', '')} / {d.get('position', '')})",
                    "score": score,
                    "data": d,
                })
        return results

    def _search_meetings(self, query):
        """搜索会议/日历事件"""
        conn = get_db()
        rows = conn.execute(
            "SELECT * FROM calendar_events WHERE title LIKE ? OR description LIKE ?",
            (f"%{query}%", f"%{query}%")
        ).fetchall()
        conn.close()
        results = []
        for r in rows:
            d = dict(r)
            title_score = self._calc_score("meeting", "title", query, d.get("title", ""))
            desc_score = self._calc_score("meeting", "description", query, d.get("description", ""))
            score = max(title_score, desc_score)
            if score > 0:
                results.append({
                    "source": "meeting",
                    "id": d["id"],
                    "title": d.get("title", ""),
                    "summary": f"会议: {d.get('title', '')} ({d.get('event_date', '')})",
                    "score": score,
                    "data": d,
                })
        return results

    def _search_emails(self, query):
        """搜索邮件"""
        conn = get_db()
        rows = conn.execute(
            "SELECT * FROM emails WHERE subject LIKE ? OR content LIKE ? OR sender LIKE ?",
            (f"%{query}%",) * 3
        ).fetchall()
        conn.close()
        results = []
        for r in rows:
            d = dict(r)
            subj_score = self._calc_score("email", "subject", query, d.get("subject", ""))
            content_score = self._calc_score("email", "content", query, d.get("content", ""))
            score = max(subj_score, content_score)
            if score > 0:
                results.append({
                    "source": "email",
                    "id": d["id"],
                    "title": d.get("subject", "(无主题)"),
                    "summary": f"邮件: {d.get('subject', '')} (来自: {d.get('sender', '')})",
                    "score": score,
                    "data": d,
                })
        return results
