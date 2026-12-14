# -*- coding: utf-8 -*-
"""团队深度分析模块 (v3.0)

功能：
  - 工作负荷均衡度分析（超载/空闲识别、再平衡建议）
  - 员工情绪趋势分析（基于1对1 mood 时间序列）
  - 协作网络分析（任务 assigner↔assignee 关系，信息孤岛/核心枢纽识别）
  - 人效分析（任务类型分布、平均完成天数、人效排名）

复用现有数据，无需新建表。
"""
from __future__ import annotations

from datetime import datetime, timedelta
from collections import defaultdict
from .models import get_db_ctx, dicts_from_rows


class TeamAnalyticsManager:
    """团队深度分析管理器"""

    # ============= F1. 工作负荷均衡度 =============
    def analyze_workload_balance(self, days=30):
        """分析团队工作负荷均衡度"""
        start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        with get_db_ctx() as conn:
            rows = conn.execute(
                """SELECT e.id, e.name,
                          COUNT(t.id) as total,
                          SUM(CASE WHEN t.status IN ('pending','in_progress') THEN 1 ELSE 0 END) as active,
                          SUM(CASE WHEN t.status='completed' THEN 1 ELSE 0 END) as done,
                          SUM(CASE WHEN t.deadline < date('now','localtime')
                                   AND t.status != 'completed' THEN 1 ELSE 0 END) as overdue
                   FROM employees e
                   LEFT JOIN tasks t ON e.id = t.assignee_id
                       AND t.created_at >= ?
                   WHERE e.status='active'
                   GROUP BY e.id, e.name
                   ORDER BY active DESC""",
                (start,)
            ).fetchall()
            data = dicts_from_rows(rows)
        if not data:
            return {"error": "无员工数据"}

        active_counts = [d["active"] for d in data if d["active"]]
        avg_active = sum(active_counts) / len(active_counts) if active_counts else 0
        # 阈值：超载 = 平均的1.5倍，空闲 = 平均的0.5倍
        overload_threshold = avg_active * 1.5 if avg_active > 0 else 5
        underload_threshold = avg_active * 0.5 if avg_active > 0 else 1

        overloaded, underloaded, balanced = [], [], []
        for d in data:
            d["active"] = d["active"] or 0
            d["overload_pct"] = round(d["active"] / overload_threshold * 100, 0) if overload_threshold else 0
            if d["active"] >= overload_threshold and d["active"] > 0:
                d["status"] = "超载"
                overloaded.append(d)
            elif d["active"] <= underload_threshold:
                d["status"] = "空闲"
                underloaded.append(d)
            else:
                d["status"] = "均衡"
                balanced.append(d)

        # 再平衡建议
        suggestions = self._rebalance_suggestions(overloaded, underloaded)

        return {
            "period_days": days,
            "team_size": len(data),
            "avg_active_tasks": round(avg_active, 1),
            "overloaded": overloaded,
            "underloaded": underloaded,
            "balanced_count": len(balanced),
            "rebalance_suggestions": suggestions,
            "balance_score": round(len(balanced) / len(data) * 100, 1) if data else 0,
        }

    def _rebalance_suggestions(self, overloaded, underloaded):
        suggestions = []
        for o in overloaded:
            for u in underloaded:
                if u["active"] < o["active"] - 2:
                    suggestions.append(
                        f"建议将「{o['name']}」的 1-2 个任务转给「{u['name']}」"
                        f"（{o['name']}当前{o['active']}个活跃任务，{u['name']}仅{u['active']}个）"
                    )
                    break  # 每个超载者只建议一次
        return suggestions[:5]  # 最多5条

    # ============= F2. 员工情绪趋势 =============
    def analyze_mood_trend(self, employee_id=None, days=90):
        """分析员工情绪趋势"""
        start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        mood_scores = {"great": 5, "good": 4, "neutral": 3, "anxious": 2, "sad": 1.5, "bad": 1}
        with get_db_ctx() as conn:
            if employee_id:
                rows = conn.execute(
                    """SELECT o.meeting_date, o.mood, o.employee_id, e.name
                       FROM one_on_one o LEFT JOIN employees e ON o.employee_id = e.id
                       WHERE o.employee_id=? AND o.meeting_date >= ?
                       ORDER BY o.meeting_date""",
                    (employee_id, start)
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT o.meeting_date, o.mood, o.employee_id, e.name
                       FROM one_on_one o LEFT JOIN employees e ON o.employee_id = e.id
                       WHERE o.meeting_date >= ?
                       ORDER BY o.meeting_date""",
                    (start,)
                ).fetchall()
            records = dicts_from_rows(rows)

        if not records:
            return {"message": "无1对1情绪数据", "trend": [], "alerts": []}

        # 按员工分组的时间序列
        by_emp = defaultdict(list)
        for r in records:
            score = mood_scores.get(r.get("mood", "neutral"), 3)
            by_emp[r["employee_id"]].append({
                "date": r["meeting_date"], "mood": r["mood"], "score": score,
                "name": r.get("name"),
            })

        alerts = []
        trends = {}
        for eid, items in by_emp.items():
            items.sort(key=lambda x: x["date"])
            name = items[0]["name"]
            avg = sum(i["score"] for i in items) / len(items)
            recent_avg = sum(i["score"] for i in items[-3:]) / min(3, len(items))
            # v3.2 修复：记录≤3条时 items[:-3] 为空，older_avg 曾被误算为 0 导致假"上升"；
            # 小样本无对比基准，以整体均值作为基线（判定为平稳）
            older_items = items[:-3]
            older_avg = sum(i["score"] for i in older_items) / len(older_items) if older_items else avg
            declining = recent_avg < older_avg - 0.5
            trends[eid] = {
                "name": name,
                "avg_score": round(avg, 2),
                "recent_avg": round(recent_avg, 2),
                "trend": "下降⬇️" if declining else ("上升⬆️" if recent_avg > older_avg + 0.5 else "平稳➡️"),
                "records": len(items),
                "data_points": [{"date": i["date"], "mood": i["mood"]} for i in items],
            }
            if declining:
                alerts.append(f"⚠️ {name} 近期情绪呈下降趋势（{round(older_avg,1)}→{round(recent_avg,1)}），建议关注")

        return {"trends": trends, "alerts": alerts, "total_employees": len(by_emp)}

    # ============= F3. 协作网络分析 =============
    def analyze_collaboration_network(self, days=90):
        """分析团队协作网络（基于任务的 assigner→assignee 关系）"""
        start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        with get_db_ctx() as conn:
            # v3.2 修复：原有 LEFT JOIN employees e1 ON 1=1 为笛卡尔积，
            # 每条任务被复制 N（员工数）倍，导致协作边/度/总连接数虚高 N 倍；
            # assigner 为文本字段（默认"领导"），无需 JOIN。
            rows = conn.execute(
                """SELECT t.assigner, t.assignee_id, e2.name as assignee_name
                   FROM tasks t
                   LEFT JOIN employees e2 ON t.assignee_id = e2.id
                   WHERE t.created_at >= ? AND t.assignee_id IS NOT NULL""",
                (start,)
            ).fetchall()
            tasks = dicts_from_rows(rows)

        if not tasks:
            return {"message": "无任务协作数据", "nodes": [], "edges": [], "isolated": [], "hubs": []}

        # 构建协作关系图
        edges = defaultdict(int)  # (assigner, assignee) -> count
        degree = defaultdict(int)
        names = {}
        for t in tasks:
            assigner = t.get("assigner", "领导")
            assignee_id = t.get("assignee_id")
            assignee_name = t.get("assignee_name", f"员工{assignee_id}")
            names[assigner] = assigner
            names[assignee_name] = assignee_name
            key = (assigner, assignee_name)
            edges[key] += 1
            degree[assigner] += 1
            degree[assignee_name] += 1

        # 识别信息孤岛（度数最低）和核心枢纽（度数最高）
        sorted_degree = sorted(degree.items(), key=lambda x: x[1], reverse=True)
        hubs = [{"name": n, "connections": d} for n, d in sorted_degree[:3]]
        isolated = [{"name": n, "connections": d} for n, d in sorted_degree[-3:] if d <= 1]

        edge_list = [{"from": k[0], "to": k[1], "weight": v} for k, v in edges.items()]

        return {
            "nodes": [{"name": n} for n in names],
            "edges": edge_list,
            "hubs": hubs,
            "isolated": isolated,
            "total_connections": sum(edges.values()),
            "density": round(len(edges) / max(1, len(names) * (len(names) - 1)) * 100, 1),
        }

    # ============= F4. 人效分析 =============
    def analyze_efficiency(self, days=60):
        """分析团队人效"""
        start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        with get_db_ctx() as conn:
            rows = conn.execute(
                """SELECT e.id, e.name,
                          COUNT(t.id) as total,
                          SUM(CASE WHEN t.status='completed' THEN 1 ELSE 0 END) as completed,
                          AVG(CASE WHEN t.status='completed' AND t.completed_at IS NOT NULL
                              THEN julianday(t.completed_at) - julianday(t.created_at)
                              END) as avg_days
                   FROM employees e
                   LEFT JOIN tasks t ON e.id = t.assignee_id AND t.created_at >= ?
                   WHERE e.status='active'
                   GROUP BY e.id, e.name
                   HAVING total > 0
                   ORDER BY avg_days ASC""",
                (start,)
            ).fetchall()
            data = dicts_from_rows(rows)

        if not data:
            return {"message": "无任务数据", "rankings": []}

        rankings = []
        for d in data:
            completion_rate = round(d["completed"] / d["total"] * 100, 1) if d["total"] else 0
            avg_days = round(d["avg_days"], 1) if d["avg_days"] else None
            # 效率分 = 完成率*0.6 + 速度分*0.4（速度分=30/avg_days，封顶100）
            speed_score = min(100, 30 / d["avg_days"]) if d["avg_days"] and d["avg_days"] > 0 else 50
            efficiency = round(completion_rate * 0.6 + speed_score * 0.4, 1)
            rankings.append({
                "name": d["name"],
                "total_tasks": d["total"],
                "completed": d["completed"],
                "completion_rate": completion_rate,
                "avg_complete_days": avg_days,
                "efficiency_score": efficiency,
            })
        rankings.sort(key=lambda x: x["efficiency_score"], reverse=True)
        for i, r in enumerate(rankings):
            r["rank"] = i + 1
            r["level"] = "高效" if r["efficiency_score"] >= 70 else ("中等" if r["efficiency_score"] >= 40 else "待提升")

        team_avg = round(sum(r["efficiency_score"] for r in rankings) / len(rankings), 1)
        return {
            "rankings": rankings,
            "team_avg_efficiency": team_avg,
            "top_performer": rankings[0]["name"] if rankings else None,
            "period_days": days,
        }

    # ============= 综合仪表盘 =============
    def get_analytics_dashboard(self):
        """团队分析综合仪表盘"""
        return {
            "workload": self.analyze_workload_balance(),
            "mood": self.analyze_mood_trend(),
            "collaboration": self.analyze_collaboration_network(),
            "efficiency": self.analyze_efficiency(),
        }
