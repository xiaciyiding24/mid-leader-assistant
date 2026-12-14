# -*- coding: utf-8 -*-
"""沟通话术库模块 (v3.0)

功能：
  - 按场景分类的话术模板（资源争取/进度催办/冲突处理/拒绝请求/寻求支持/感谢致意）
  - 按对象区分（对平级/对上级/对下级/对外部）
  - 话术效果评分与迭代
  - 预置常用话术

数据库表：communication_scripts
"""
from __future__ import annotations

import json
from datetime import datetime
from .models import get_db_ctx, dict_from_row, dicts_from_rows


# 场景分类
SCENARIOS = {
    "resource": "资源争取",
    "urgency": "进度催办",
    "conflict": "冲突处理",
    "reject": "拒绝请求",
    "support": "寻求支持",
    "thanks": "感谢致意",
    "persuade": "说服建议",
    "report_bad_news": "坏消息传达",
}

# 对象分类
AUDIENCES = {
    "peer": "对平级",
    "superior": "对上级",
    "subordinate": "对下级",
    "external": "对外部",
}


# 预置话术库
BUILTIN_SCRIPTS = [
    {
        "title": "向同级部门争取资源",
        "scenario": "resource", "target_audience": "peer",
        "content": """{my_name}好，

关于{project_name}项目，我们团队目前面临{resource_challenge}的情况。

了解到贵部门在{resource_type}方面有丰富经验/富余产能，希望能协调{specific_request}，预计需要{duration}。

这对双方{mutual_benefit}都有帮助，完成后我们也可以在{return_favor}方面提供支持。

方便的话，我们本周约个时间详细沟通？期待回复。

此致
{your_name}""",
        "tips": "先说共同利益，再提具体请求，最后给出回报承诺。语气平等、不卑不亢。",
    },
    {
        "title": "催办同级部门进度",
        "scenario": "urgency", "target_audience": "peer",
        "content": """{my_name}好，

关于{task_name}，我们的项目时间线已经到了{milestone}节点。

根据之前约定，{deliverable}应在{deadline}前完成。目前{current_status}，想了解下进度和是否有需要我们配合的地方。

如果遇到困难，我们可以一起想办法。期待{expected_date}前能有阶段性反馈。

谢谢支持！""",
        "tips": "先确认对方是否有困难，表达协助意愿，再明确时间预期。避免施压语气。",
    },
    {
        "title": "处理跨部门冲突",
        "scenario": "conflict", "target_audience": "peer",
        "content": """{my_name}好，

关于{conflict_topic}，我理解我们双方可能存在一些不同看法。

我想约个时间面对面（或视频）沟通一下，把各自的{concerns}摆到桌面上，找到双方都能接受的方案。

我的初步想法是{my_proposal}，但也想听听你们的考虑。最终目标是{common_goal}。

本周{time_slot}方便吗？""",
        "tips": "不指责对方，聚焦问题本身。先倾听，再表达。寻找共同目标作为锚点。",
    },
    {
        "title": "委婉拒绝同级请求",
        "scenario": "reject", "target_audience": "peer",
        "content": """{my_name}好，

感谢你关于{request_topic}的沟通，非常理解这个需求的重要性。

很遗憾，目前我们团队{current_constraint}，短期内难以{specific_constraint}。

不过我可以{alternative_1}，或者推荐{alternative_2}。

如果确实紧急，建议我们可以{escalation_option}，由领导层面协调优先级。

再次感谢理解，期待后续合作。""",
        "tips": "先感谢理解，说明客观困难而非主观不愿。提供替代方案，留出升级通道。",
    },
    {
        "title": "向上级汇报坏消息",
        "scenario": "report_bad_news", "target_audience": "superior",
        "content": """{leader_title}：

关于{project_name}，需要向您汇报一个情况：{bad_news_brief}。

**影响分析：**
- 对{dimension_1}的影响：{impact_1}
- 对{dimension_2}的影响：{impact_2}

**已采取措施：**
1. {action_taken_1}
2. {action_taken_2}

**建议方案：**
{recommended_solution}

请您指示是否{escalation_need}。我将继续跟进并在{next_update}前更新进展。""",
        "tips": "坏消息要快、要全。先说事实，再说影响，然后给措施，最后请指示。绝不隐瞒。",
    },
    {
        "title": "向上级申请资源支持",
        "scenario": "support", "target_audience": "superior",
        "content": """{leader_title}：

关于{project_name}，为确保{objective}按期达成，需要申请{resource_type}支持。

**申请理由：**
{justification}

**具体需求：**
{specific_need}

**预期收益：**
{expected_benefit}

**如不支持的影响：**
{impact_if_not}

妥否，请批示。""",
        "tips": "数据说话，对齐上级目标。说清不支持的影响比强调需求更有力。",
    },
    {
        "title": "感谢同级部门配合",
        "scenario": "thanks", "target_audience": "peer",
        "content": """{my_name}好，

{project_name}已顺利完成，特别感谢贵部门在{contribution_area}的大力支持。

正是因为{specific_contribution}，我们才能{achievement}。

后续在{return_area}如有需要，请随时联系。期待更多合作！

此致""",
        "tips": "感谢要具体，说清对方贡献的价值。建立长期互惠关系。",
    },
    {
        "title": "说服上级采纳建议",
        "scenario": "persuade", "target_audience": "superior",
        "content": """{leader_title}：

关于{topic}，经过调研分析，我有一个建议想向您汇报。

**现状问题：**
{current_problem}，造成了{negative_impact}。

**建议方案：**
{proposal}，预计可实现{expected_result}。

**依据：**
1. {evidence_1}
2. {evidence_2}

**所需支持：**
{support_needed}

如有不妥，请批评指正。期待您的意见。""",
        "tips": "用数据和事实支撑，对齐领导关注点。先说问题，再给方案，让建议有理有据。",
    },
]


class CommunicationKitManager:
    """沟通话术库管理器"""

    def __init__(self):
        self._ensure_builtin()

    def _ensure_builtin(self):
        """首次使用时灌入预置话术"""
        with get_db_ctx() as conn:
            count = conn.execute("SELECT COUNT(*) as cnt FROM communication_scripts").fetchone()["cnt"]
            if count == 0:
                for s in BUILTIN_SCRIPTS:
                    conn.execute(
                        """INSERT INTO communication_scripts
                           (title, scenario, target_audience, content, tips, tags)
                           VALUES (?, ?, ?, ?, ?, '[]')""",
                        (s["title"], s["scenario"], s["target_audience"],
                         s["content"], s["tips"])
                    )

    def list_scripts(self, scenario=None, target_audience=None, limit=50):
        with get_db_ctx() as conn:
            sql = "SELECT * FROM communication_scripts WHERE 1=1"
            params = []
            if scenario:
                sql += " AND scenario=?"
                params.append(scenario)
            if target_audience:
                sql += " AND target_audience=?"
                params.append(target_audience)
            sql += " ORDER BY usage_count DESC, created_at DESC LIMIT ?"
            params.append(limit)
            rows = conn.execute(sql, params).fetchall()
            result = dicts_from_rows(rows)
            for s in result:
                s["scenario_cn"] = SCENARIOS.get(s["scenario"], s["scenario"])
                s["audience_cn"] = AUDIENCES.get(s["target_audience"], s["target_audience"])
            return result

    def get_script(self, sid):
        with get_db_ctx() as conn:
            row = conn.execute("SELECT * FROM communication_scripts WHERE id=?", (sid,)).fetchone()
            if not row:
                return {"error": f"话术不存在: {sid}"}
            script = dict_from_row(row)
            script["scenario_cn"] = SCENARIOS.get(script["scenario"], script["scenario"])
            script["audience_cn"] = AUDIENCES.get(script["target_audience"], script["target_audience"])
            return script

    def create_script(self, title, scenario, content, target_audience="peer", tips="", tags=None):
        tags = tags or []
        with get_db_ctx() as conn:
            cur = conn.execute(
                """INSERT INTO communication_scripts
                   (title, scenario, target_audience, content, tips, tags)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (title, scenario, target_audience, content, tips, json.dumps(tags))
            )
            sid = cur.lastrowid
        return {"id": sid, "title": title, "message": "话术已创建"}

    def render_script(self, sid, values=None):
        """渲染话术模板（填充占位符）"""
        values = values or {}
        script = self.get_script(sid)
        if "error" in script:
            return script
        content = script["content"]
        # 统计未填充的占位符
        import re
        placeholders = re.findall(r"\{([a-zA-Z_]\w*)\}", content)
        filled = content
        for ph in placeholders:
            filled = filled.replace("{" + ph + "}", values.get(ph, f"[TODO:{ph}]"))
        # 增加使用计数
        with get_db_ctx() as conn:
            conn.execute(
                "UPDATE communication_scripts SET usage_count=usage_count+1 WHERE id=?",
                (sid,)
            )
        missing = [ph for ph in placeholders if ph not in values]
        return {
            "rendered": filled,
            "title": script["title"],
            "tips": script.get("tips"),
            "missing_placeholders": missing,
            "is_complete": len(missing) == 0,
        }

    def rate_script(self, sid, score):
        """评分（1-5），更新效果均分"""
        with get_db_ctx() as conn:
            row = conn.execute("SELECT effectiveness_score, usage_count FROM communication_scripts WHERE id=?", (sid,)).fetchone()
            if not row:
                return {"error": "话术不存在"}
            old_score = row["effectiveness_score"] or 0
            old_count = row["usage_count"] or 1
            new_avg = round((old_score * old_count + score) / (old_count + 1), 2)
            conn.execute(
                "UPDATE communication_scripts SET effectiveness_score=? WHERE id=?",
                (new_avg, sid)
            )
        return {"id": sid, "effectiveness_score": new_avg}

    def search_scripts(self, keyword):
        with get_db_ctx() as conn:
            rows = conn.execute(
                """SELECT * FROM communication_scripts
                   WHERE title LIKE ? OR content LIKE ? OR tips LIKE ?
                   ORDER BY usage_count DESC""",
                (f"%{keyword}%", f"%{keyword}%", f"%{keyword}%")
            ).fetchall()
            return {"results": dicts_from_rows(rows), "count": len(rows)}

    def list_scenarios(self):
        return {"scenarios": SCENARIOS, "audiences": AUDIENCES}
