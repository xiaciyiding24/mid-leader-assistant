# -*- coding: utf-8 -*-
"""离职风险预警模块 (v3.0)

基于多维度信号评估员工离职风险，复用现有数据（1对1、任务、日志），无需新建表。

风险评分模型（0-100，越高越危险）：
  - 1对1频率下降（30天内无记录）     权重 25%
  - 情绪低落（近期 mood 差）          权重 25%
  - 任务延期率上升                    权重 20%
  - 日志活跃度下降                    权重 15%
  - 工作年限（<1年或>3年无晋升）      权重 15%

风险等级：低(<30) / 中(30-60) / 高(>60)
"""
from __future__ import annotations

from datetime import datetime, timedelta
from .models import get_db_ctx, dicts_from_rows


class TurnoverAlertManager:
    """离职风险预警管理器"""

    def assess_employee(self, employee_id):
        """评估单个员工的离职风险"""
        scores = {}
        with get_db_ctx() as conn:
            # 1. 1对1频率
            rows = conn.execute(
                "SELECT meeting_date, mood FROM one_on_one WHERE employee_id=? ORDER BY meeting_date DESC LIMIT 5",
                (employee_id,)
            ).fetchall()
            oonones = dicts_from_rows(rows)
            scores["one_on_one"] = self._score_one_on_one(oonones)

            # 2. 情绪
            scores["mood"] = self._score_mood(oonones)

            # 3. 任务延期率
            tasks = conn.execute(
                "SELECT status, deadline, completed_at FROM tasks WHERE assignee_id=?",
                (employee_id,)
            ).fetchall()
            scores["task_overdue"] = self._score_tasks(dicts_from_rows(tasks))

            # 4. 日志活跃度（v3.2：按员工过滤，不再误用全团队日志；
            #    旧日志无 employee_id 归属时视为"无数据"中性分）
            history_cnt = conn.execute(
                "SELECT COUNT(*) as cnt FROM work_logs WHERE employee_id=?",
                (employee_id,)
            ).fetchone()["cnt"]
            recent_cnt = conn.execute(
                "SELECT COUNT(*) as cnt FROM work_logs WHERE employee_id=? AND log_date >= ?",
                (employee_id, (datetime.now() - timedelta(days=14)).strftime("%Y-%m-%d"))
            ).fetchone()["cnt"]
            scores["log_activity"] = self._score_log_activity(recent_cnt, has_history=history_cnt > 0)

            # 5. 工作年限
            emp = conn.execute("SELECT created_at FROM employees WHERE id=?", (employee_id,)).fetchone()
            scores["tenure"] = self._score_tenure(emp["created_at"] if emp else None)

        total = (
            scores["one_on_one"]["score"] * 0.25 +
            scores["mood"]["score"] * 0.25 +
            scores["task_overdue"]["score"] * 0.20 +
            scores["log_activity"]["score"] * 0.15 +
            scores["tenure"]["score"] * 0.15
        )
        total = round(total, 1)
        level = "高" if total > 60 else ("中" if total > 30 else "低")
        return {
            "employee_id": employee_id,
            "risk_score": total,
            "risk_level": level,
            "dimensions": scores,
            "intervention": self._intervention_suggestions(level, scores),
        }

    def _score_one_on_one(self, oonones):
        if not oonones:
            return {"score": 80, "detail": "30天内无1对1记录", "signal": "沟通缺失"}
        last_date = oonones[0].get("meeting_date", "")
        try:
            days = (datetime.now() - datetime.strptime(last_date, "%Y-%m-%d")).days
        except Exception:
            days = 999
        if days > 30:
            return {"score": 70, "detail": f"上次1对1在{days}天前", "signal": "沟通频率低"}
        elif days > 14:
            return {"score": 40, "detail": f"上次1对1在{days}天前", "signal": "频率下降"}
        return {"score": 10, "detail": f"上次1对1在{days}天前", "signal": "正常"}

    def _score_mood(self, oonones):
        if not oonones:
            return {"score": 30, "detail": "无情绪数据", "signal": "未知"}
        mood_map = {"bad": 80, "sad": 70, "anxious": 65, "neutral": 30, "good": 10, "great": 5}
        recent_moods = [o.get("mood", "neutral") for o in oonones[:3]]
        avg = sum(mood_map.get(m, 30) for m in recent_moods) / len(recent_moods)
        return {"score": round(avg), "detail": f"近期情绪: {recent_moods}", "signal": "情绪低落" if avg > 50 else "正常"}

    def _score_tasks(self, tasks):
        if not tasks:
            return {"score": 20, "detail": "无任务数据", "signal": "未知"}
        now = datetime.now().strftime("%Y-%m-%d")
        overdue = sum(1 for t in tasks if t.get("deadline") and t["deadline"] < now and t.get("status") != "completed")
        rate = overdue / len(tasks) * 100
        score = min(100, rate * 2)
        return {"score": round(score), "detail": f"延期率{rate:.0f}%（{overdue}/{len(tasks)}）", "signal": "延期严重" if rate > 30 else "正常"}

    def _score_log_activity(self, recent_count, has_history=True):
        """日志活跃度评分（v3.2：入参改为该员工近14天日志数 + 是否有历史归属日志）"""
        if recent_count == 0 and not has_history:
            return {"score": 30, "detail": "无归属该员工的日志记录", "signal": "无数据"}
        if recent_count == 0:
            return {"score": 60, "detail": "近14天无工作日志", "signal": "活跃度极低"}
        return {"score": 15, "detail": f"近14天{recent_count}条日志", "signal": "正常"}

    def _score_tenure(self, created_at):
        if not created_at:
            return {"score": 30, "detail": "入职日期未知", "signal": "未知"}
        try:
            days = (datetime.now() - datetime.strptime(created_at[:10], "%Y-%m-%d")).days
        except Exception:
            return {"score": 30, "detail": "日期解析失败", "signal": "未知"}
        if days < 90:
            return {"score": 45, "detail": f"入职{days}天（试用期）", "signal": "新员工不稳定期"}
        elif days > 1095:
            return {"score": 40, "detail": f"入职{days//365}年（可能倦怠）", "signal": "长期未晋升"}
        return {"score": 15, "detail": f"入职{days//30}个月", "signal": "稳定期"}

    def _intervention_suggestions(self, level, scores):
        suggestions = []
        if level == "高":
            suggestions.append("🔴 建议立即安排深度1对1面谈，了解真实想法")
            suggestions.append("🔴 评估是否有未满足的核心诉求（薪资/发展/关系）")
        elif level == "中":
            suggestions.append("🟡 建议增加1对1频率至每周1次")
        if scores["one_on_one"]["score"] > 50:
            suggestions.append("恢复定期1对1沟通节奏")
        if scores["mood"]["score"] > 50:
            suggestions.append("关注情绪变化，必要时寻求HR支持")
        if scores["task_overdue"]["score"] > 50:
            suggestions.append("排查任务负荷是否过重，考虑调整分工")
        if not suggestions:
            suggestions.append("维持现状，保持定期关注")
        return suggestions

    def assess_team(self):
        """评估整个团队的离职风险"""
        with get_db_ctx() as conn:
            emps = conn.execute(
                "SELECT id, name FROM employees WHERE status='active' ORDER BY name"
            ).fetchall()
        results = []
        for e in dicts_from_rows(emps):
            assessment = self.assess_employee(e["id"])
            assessment["name"] = e["name"]
            results.append(assessment)
        results.sort(key=lambda x: x["risk_score"], reverse=True)
        high = sum(1 for r in results if r["risk_level"] == "高")
        medium = sum(1 for r in results if r["risk_level"] == "中")
        return {
            "total": len(results),
            "high_risk": high,
            "medium_risk": medium,
            "low_risk": len(results) - high - medium,
            "assessments": results,
        }
