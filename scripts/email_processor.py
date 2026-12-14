# -*- coding: utf-8 -*-
"""邮件处理模块 — 解析/提取/草拟"""
import re
from datetime import datetime
from .models import get_db, get_db_ctx, dict_from_row, dicts_from_rows


class EmailProcessor:
    """邮件处理器"""

    def parse_email(self, subject="", sender="", content="", received_at=None):
        """解析邮件内容，提取关键信息和行动项"""
        if received_at is None:
            received_at = datetime.now().strftime("%Y-%m-%d %H:%M")

        # 提取关键信息
        parsed = {
            "deadlines": [],
            "action_items": [],
            "keywords": [],
            "urgency": "normal"
        }

        year_now = datetime.now().year
        # 提取截止日期 — 输出可读日期
        def _fmt_full(m): return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
        def _fmt_short(m): return f"{year_now}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
        date_patterns = [
            (r"(\d{4})[年/-](\d{1,2})[月/-](\d{1,2})[日号]?", _fmt_full),
            (r"(\d{1,2})[月/-](\d{1,2})[日号]?", _fmt_short),
            (r"截止[日期]*[：:]?\s*(\d{1,2})[月/-](\d{1,2})", _fmt_short),
        ]
        for pattern, fmt in date_patterns:
            for m in re.finditer(pattern, content, re.IGNORECASE):
                try:
                    parsed["deadlines"].append(fmt(m))
                except (ValueError, IndexError):
                    pass

        # 提取行动项（更稳健的判定）
        action_verbs = ["请", "需要", "务必", "必须", "尽快", "负责", "完成", "提交", "确认", "回复",
                        "安排", "准备", "跟进", "处理", "对接", "协调", "推进", "落实", "汇报"]
        for raw in content.splitlines():
            line = raw.strip()
            if not line or len(line) < 4:
                continue
            starts = any(line.startswith(v) for v in action_verbs)
            has_in = any(v in line for v in action_verbs)
            if starts or (("：" in line or ":" in line) and has_in):
                parsed["action_items"].append(line[:200])

        # 判断紧急程度
        urgent_keywords = ["紧急", "立即", "马上", "ASAP", "urgent", "尽快", "今日", "今天", "今日内"]
        if any(kw in content for kw in urgent_keywords):
            parsed["urgency"] = "urgent"
        elif any(kw in content for kw in ["重要", "优先", "重点"]):
            parsed["urgency"] = "high"

        # 提取关键词 — 过滤停用词
        STOP_WORDS = {
            "我们", "你们", "他们", "这个", "那个", "什么", "可以", "应该", "现在", "今天", "明天",
            "昨天", "一下", "一些", "以及", "如果", "因为", "所以", "但是", "然而", "并且",
            "通过", "进行", "完成", "已经", "正在", "相关", "目前", "随后", "同时", "另外",
        }
        words = re.findall(r'[\u4e00-\u9fff]{2,6}', content[:1000])
        seen, keywords = set(), []
        for w in words:
            if w in STOP_WORDS or w in seen:
                continue
            seen.add(w)
            keywords.append(w)
            if len(keywords) >= 10:
                break
        parsed["keywords"] = keywords

        # 保存到数据库
        with get_db_ctx() as conn:
            c = conn.execute(
                """INSERT INTO emails (subject, sender, content, email_type, parsed_items, received_at)
                   VALUES (?, ?, ?, 'incoming', ?, ?)""",
                (subject, sender, content, str(parsed), received_at)
            )
            email_id = c.lastrowid

        return {"email_id": email_id, "parsed": parsed}

    def list_emails(self, email_type=None, limit=20):
        """列出邮件"""
        with get_db_ctx() as conn:
            query = "SELECT * FROM emails WHERE 1=1"
            params = []
            if email_type:
                query += " AND email_type=?"
                params.append(email_type)
            query += " ORDER BY received_at DESC LIMIT ?"
            params.append(limit)
            rows = conn.execute(query, params).fetchall()
        return dicts_from_rows(rows)

    def draft_reply(self, email_id, tone="formal", key_points=None):
        """草拟回复邮件"""
        with get_db_ctx() as conn:
            email = conn.execute("SELECT * FROM emails WHERE id=?", (email_id,)).fetchone()
        if not email:
            return {"error": "邮件不存在"}

        email = dict_from_row(email)
        draft = f"""收件人: {email['sender']}
主题: Re: {email['subject']}
---
您好，

感谢来信。关于「{email['subject']}」，以下是我的回复：

"""
        if key_points:
            for point in key_points:
                draft += f"• {point}\n"
        else:
            draft += "（请在此处补充回复要点）\n"

        draft += """
如有其他问题，请随时联系。

此致
敬礼
"""
        return {"draft": draft, "to": email["sender"], "subject": f"Re: {email['subject']}"}

    def record_employee_report(self, employee_id, content, report_type="weekly"):
        """记录员工工作汇报"""
        # 解析汇报内容：用 set 存匹配位置去重
        completed_lines = {m.start() for m in re.finditer(r'已完成|✓|✔|done', content, re.IGNORECASE)}
        in_progress_lines = {m.start() for m in re.finditer(r'进行中|🔄|doing', content, re.IGNORECASE)}
        tasks_completed = len(completed_lines)
        tasks_in_progress = len(in_progress_lines)

        with get_db_ctx() as conn:
            conn.execute(
                """INSERT INTO work_reports (employee_id, report_type, report_period, content, tasks_completed, tasks_in_progress)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (employee_id, report_type,
                 datetime.now().strftime("%Y-%m-%d"), content, tasks_completed, tasks_in_progress)
            )
        return {"recorded": True, "employee_id": employee_id}
