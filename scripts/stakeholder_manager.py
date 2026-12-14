# -*- coding: utf-8 -*-
"""利益相关方管理模块 (v3.0)

功能：
  - 利益相关方地图（权力×利益四象限）
  - 沟通策略（管理重点/保持满意/保持告知/监督）
  - 沟通频率与记录
  - 参与度评估

数据库表：stakeholders

四象限模型（权力×利益）：
  高权力+高利益 = 管理重点（Manage Closely）
  高权力+低利益 = 保持满意（Keep Satisfied）
  低权力+高利益 = 保持告知（Keep Informed）
  低权力+低利益 = 监督（Monitor）
"""
from __future__ import annotations

from datetime import datetime
from .models import get_db_ctx, dict_from_row, dicts_from_rows


QUADRANT_STRATEGY = {
    "manage_closely": {
        "label": "管理重点",
        "strategy": "密切管理，定期面对面沟通，主动征询意见，确保支持",
        "frequency": "每周",
    },
    "keep_satisfied": {
        "label": "保持满意",
        "strategy": "保持满意，定期汇报成果，避免意外，减少干预需求",
        "frequency": "每两周",
    },
    "keep_informed": {
        "label": "保持告知",
        "strategy": "保持告知，通过邮件/简报同步进展，提供反馈渠道",
        "frequency": "每月",
    },
    "monitor": {
        "label": "监督",
        "strategy": "监督观察，低成本监控变化，不过度投入精力",
        "frequency": "每季度",
    },
}


def _quadrant(influence, interest):
    hi_inf = influence in ("high", "高")
    hi_int = interest in ("high", "高")
    if hi_inf and hi_int:
        return "manage_closely"
    elif hi_inf:
        return "keep_satisfied"
    elif hi_int:
        return "keep_informed"
    else:
        return "monitor"


class StakeholderManager:
    """利益相关方管理器"""

    def add_stakeholder(self, name, role="", department="", influence_level="medium",
                        interest_level="medium", communication_freq="monthly", notes=""):
        quadrant = _quadrant(influence_level, interest_level)
        with get_db_ctx() as conn:
            cur = conn.execute(
                """INSERT INTO stakeholders
                   (name, role, department, influence_level, interest_level,
                    quadrant, communication_freq, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (name, role, department, influence_level, interest_level,
                 quadrant, communication_freq, notes)
            )
            sid = cur.lastrowid
        return {"id": sid, "name": name, "quadrant": quadrant,
                "strategy": QUADRANT_STRATEGY[quadrant]["label"]}

    def list_stakeholders(self, quadrant=None):
        with get_db_ctx() as conn:
            if quadrant:
                rows = conn.execute(
                    "SELECT * FROM stakeholders WHERE quadrant=? ORDER BY name", (quadrant,)
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM stakeholders ORDER BY name").fetchall()
            result = dicts_from_rows(rows)
            for s in result:
                s["strategy"] = QUADRANT_STRATEGY.get(s["quadrant"], {})
            return result

    def get_stakeholder(self, sid):
        with get_db_ctx() as conn:
            row = conn.execute("SELECT * FROM stakeholders WHERE id=?", (sid,)).fetchone()
            if not row:
                return {"error": f"利益相关方不存在: {sid}"}
            s = dict_from_row(row)
            s["strategy_detail"] = QUADRANT_STRATEGY.get(s["quadrant"], {})
            return s

    def update_stakeholder(self, sid, **kwargs):
        allowed = {"name", "role", "department", "influence_level", "interest_level",
                   "communication_freq", "last_contact", "notes"}
        sets, vals = [], []
        for k, v in kwargs.items():
            if k in allowed:
                sets.append(f"{k}=?")
                vals.append(v)
        # 重新计算象限
        if "influence_level" in kwargs or "interest_level" in kwargs:
            current = self.get_stakeholder(sid)
            if "error" not in current:
                inf = kwargs.get("influence_level", current["influence_level"])
                interest = kwargs.get("interest_level", current["interest_level"])
                sets.append("quadrant=?")
                vals.append(_quadrant(inf, interest))
        if not sets:
            return {"error": "无可更新字段"}
        sets.append("updated_at=?")
        vals.append(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        vals.append(sid)
        with get_db_ctx() as conn:
            conn.execute(f"UPDATE stakeholders SET {', '.join(sets)} WHERE id=?", vals)
        return {"id": sid, "updated": len(sets) - 1}

    def record_contact(self, sid, contact_date=None, notes=""):
        """记录最近沟通"""
        if contact_date is None:
            contact_date = datetime.now().strftime("%Y-%m-%d")
        return self.update_stakeholder(sid, last_contact=contact_date, notes=notes)

    def get_stakeholder_map(self):
        """生成四象限地图"""
        all_sh = self.list_stakeholders()
        quadrants = {q: {"label": v["label"], "strategy": v["strategy"],
                         "frequency": v["frequency"], "stakeholders": []}
                     for q, v in QUADRANT_STRATEGY.items()}
        for s in all_sh:
            q = s.get("quadrant", "monitor")
            quadrants[q]["stakeholders"].append(s)
        summary = {q: len(v["stakeholders"]) for q, v in quadrants.items()}
        return {"quadrants": quadrants, "summary": summary, "total": len(all_sh)}

    def get_contact_due(self):
        """获取应沟通的利益相关方（按频率）"""
        all_sh = self.list_stakeholders()
        now = datetime.now()
        due = []
        for s in all_sh:
            freq = s.get("communication_freq", "monthly")
            freq_days = {"weekly": 7, "biweekly": 14, "monthly": 30, "quarterly": 90}
            threshold = freq_days.get(freq, 30)
            last = s.get("last_contact")
            if not last:
                due.append({**s, "days_overdue": "从未沟通", "priority": "高"})
            else:
                try:
                    days = (now - datetime.strptime(last[:10], "%Y-%m-%d")).days
                    if days >= threshold:
                        due.append({**s, "days_overdue": f"{days}天",
                                    "priority": "高" if days > threshold * 1.5 else "中"})
                except Exception:
                    pass
        return {"due": due, "count": len(due)}

    def get_stakeholder_summary(self):
        map_data = self.get_stakeholder_map()
        return {
            "total": map_data["total"],
            "quadrant_distribution": map_data["summary"],
            "contact_due": self.get_contact_due()["count"],
        }
