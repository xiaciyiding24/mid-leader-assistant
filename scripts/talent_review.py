# -*- coding: utf-8 -*-
"""人才盘点与继任计划模块 (v3.0)

功能：
  - 九宫格人才盘点（绩效×潜力，9个格子分类）
  - 关键岗位识别与继任计划
  - 高潜人才池管理
  - 盘点报告生成

数据库表：talent_reviews, succession_plans

九宫格布局（绩效×潜力）：
         低潜力    中潜力    高潜力
  高绩效  专业骨干  核心人才  明日之星
  中绩效  待发展者  稳健贡献  潜力新星
  低绩效  问题员工  观察对象  意外惊喜
"""
from __future__ import annotations

import json
from datetime import datetime
from .models import get_db_ctx, dict_from_row, dicts_from_rows


GRID_LABELS = {
    ("high", "high"): "明日之星",
    ("high", "medium"): "核心人才",
    ("high", "low"): "专业骨干",
    ("medium", "high"): "潜力新星",
    ("medium", "medium"): "稳健贡献",
    ("medium", "low"): "待发展者",
    ("low", "high"): "意外惊喜",
    ("low", "medium"): "观察对象",
    ("low", "low"): "问题员工",
}

GRID_ACTIONS = {
    "明日之星": "重点培养，给予挑战性项目，准备晋升",
    "核心人才": "保留激励，赋予更多责任，防流失",
    "专业骨干": "发挥专长，横向拓展，导师角色",
    "潜力新星": "加速培养，轮岗锻炼，提升绩效",
    "稳健贡献": "维持稳定，适时激励，技能深化",
    "待发展者": "明确期望，绩效辅导，限期改进",
    "意外惊喜": "深入诊断，激发动力，调整岗位",
    "观察对象": "持续观察，定期沟通，等待时机",
    "问题员工": "启动PIP，明确红线，准备预案",
}


def _score_band(score):
    """将分数转为 high/medium/low"""
    if score >= 4:
        return "high"
    elif score >= 3:
        return "medium"
    else:
        return "low"


class TalentReviewManager:
    """人才盘点管理器"""

    def create_review(self, employee_id, review_period=None, performance_score=None,
                      potential_score=None, strengths="", improvement_areas="", action_plan=""):
        # 自动计算九宫格位置
        p_band = _score_band(performance_score) if performance_score else "medium"
        pot_band = _score_band(potential_score) if potential_score else "medium"
        grid_pos = f"{p_band}-{pot_band}"
        category = GRID_LABELS.get((p_band, pot_band), "稳健贡献")
        if not action_plan:
            action_plan = GRID_ACTIONS.get(category, "")

        with get_db_ctx() as conn:
            cur = conn.execute(
                """INSERT INTO talent_reviews
                   (employee_id, review_period, performance_score, potential_score,
                    grid_position, category, strengths, improvement_areas, action_plan)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (employee_id, review_period, performance_score, potential_score,
                 grid_pos, category, strengths, improvement_areas, action_plan)
            )
            rid = cur.lastrowid
        return {"id": rid, "employee_id": employee_id, "category": category,
                "grid_position": grid_pos, "action_plan": action_plan}

    def list_reviews(self, category=None, period=None):
        with get_db_ctx() as conn:
            sql = """SELECT tr.*, e.name as employee_name, e.department, e.position
                     FROM talent_reviews tr LEFT JOIN employees e ON tr.employee_id = e.id WHERE 1=1"""
            params = []
            if category:
                sql += " AND tr.category=?"
                params.append(category)
            if period:
                sql += " AND tr.review_period=?"
                params.append(period)
            sql += " ORDER BY tr.created_at DESC"
            rows = conn.execute(sql, params).fetchall()
            return dicts_from_rows(rows)

    def get_nine_box(self, period=None):
        """生成九宫格分布"""
        reviews = self.list_reviews(period=period)
        grid = {}
        for key, label in GRID_LABELS.items():
            grid[f"{key[0]}-{key[1]}"] = {"label": label, "employees": [], "action": GRID_ACTIONS[label]}
        for r in reviews:
            pos = r.get("grid_position", "medium-medium")
            if pos in grid:
                grid[pos]["employees"].append({
                    "id": r["employee_id"],
                    "name": r.get("employee_name"),
                    "performance": r.get("performance_score"),
                    "potential": r.get("potential_score"),
                })
        summary = {}
        for pos, data in grid.items():
            summary[pos] = {"label": data["label"], "count": len(data["employees"])}
        return {"grid": grid, "summary": summary, "total": len(reviews)}

    def get_high_potential_pool(self):
        """高潜人才池（明日之星 + 潜力新星 + 意外惊喜）"""
        hi_po_categories = ["明日之星", "潜力新星", "意外惊喜"]
        with get_db_ctx() as conn:
            placeholders = ",".join("?" * len(hi_po_categories))
            rows = conn.execute(
                f"""SELECT tr.*, e.name, e.department, e.position
                    FROM talent_reviews tr LEFT JOIN employees e ON tr.employee_id = e.id
                    WHERE tr.category IN ({placeholders})
                    ORDER BY CASE tr.category
                        WHEN '明日之星' THEN 1 WHEN '潜力新星' THEN 2 ELSE 3 END""",
                hi_po_categories
            ).fetchall()
            return {"pool": dicts_from_rows(rows), "count": len(rows)}

    # ---------- 继任计划 ----------
    def create_succession_plan(self, position_title, current_holder_id=None,
                               successor_id=None, readiness="developing",
                               gap_analysis="", development_plan="", target_date=""):
        with get_db_ctx() as conn:
            cur = conn.execute(
                """INSERT INTO succession_plans
                   (position_title, current_holder_id, successor_id, readiness,
                    gap_analysis, development_plan, target_date)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (position_title, current_holder_id, successor_id, readiness,
                 gap_analysis, development_plan, target_date)
            )
            sid = cur.lastrowid
        return {"id": sid, "position": position_title, "readiness": readiness}

    def list_succession_plans(self):
        with get_db_ctx() as conn:
            rows = conn.execute(
                """SELECT sp.*,
                          e1.name as current_holder_name,
                          e2.name as successor_name
                   FROM succession_plans sp
                   LEFT JOIN employees e1 ON sp.current_holder_id = e1.id
                   LEFT JOIN employees e2 ON sp.successor_id = e2.id
                   ORDER BY sp.updated_at DESC"""
            ).fetchall()
            return dicts_from_rows(rows)

    def update_succession_plan(self, plan_id, **kwargs):
        allowed = {"position_title", "current_holder_id", "successor_id", "readiness",
                   "gap_analysis", "development_plan", "target_date"}
        sets, vals = [], []
        for k, v in kwargs.items():
            if k in allowed:
                sets.append(f"{k}=?")
                vals.append(v)
        if not sets:
            return {"error": "无可更新字段"}
        sets.append("updated_at=?")
        vals.append(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        vals.append(plan_id)
        with get_db_ctx() as conn:
            conn.execute(f"UPDATE succession_plans SET {', '.join(sets)} WHERE id=?", vals)
        return {"id": plan_id, "updated": len(sets) - 1}

    def get_talent_summary(self):
        nine_box = self.get_nine_box()
        hi_po = self.get_high_potential_pool()
        with get_db_ctx() as conn:
            total_successions = conn.execute("SELECT COUNT(*) as cnt FROM succession_plans").fetchone()["cnt"]
            ready = conn.execute("SELECT COUNT(*) as cnt FROM succession_plans WHERE readiness='ready'").fetchone()["cnt"]
        return {
            "total_reviewed": nine_box["total"],
            "nine_box_summary": nine_box["summary"],
            "high_potential_count": hi_po["count"],
            "succession_plans": total_successions,
            "ready_successors": ready,
        }
