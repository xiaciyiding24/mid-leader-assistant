# -*- coding: utf-8 -*-
"""任务模板系统 — 预置常见场景的任务清单模板 (v1.4)"""

from datetime import datetime, timedelta

# 模板：name → {description, tasks: [{title, priority, description}]}
TASK_TEMPLATES = {
    "new_employee_onboarding": {
        "name": "新员工入职",
        "description": "新员工入职第一周的待办事项清单",
        "tasks": [
            {"title": "准备工位和设备（电脑/显示器/办公用品）", "priority": "urgent",
             "description": "入职前一天完成，确保新员工到岗即可办公"},
            {"title": "开通系统账号权限（邮箱/内网/VPN/代码仓库等）", "priority": "urgent",
             "description": "入职当天上午完成，协调IT部门提前准备"},
            {"title": "安排入职引导人/导师见面", "priority": "high",
             "description": "入职当天下午，介绍团队和工作内容"},
            {"title": "发送团队欢迎邮件", "priority": "high",
             "description": "入职当天下午，抄送相关部门"},
            {"title": "组织团队午餐/迎新活动", "priority": "normal",
             "description": "入职第一周内，帮助新员工融入团队"},
            {"title": "完成HR入职培训", "priority": "high",
             "description": "入职第一周内，按HR安排参加"},
            {"title": "安排第1周1对1谈话", "priority": "high",
             "description": "入职第5天左右，了解适应情况和问题"},
            {"title": "发送试用期目标和考核标准", "priority": "high",
             "description": "入职第3天，明确期望和里程碑"},
        ]
    },
    "project_kickoff": {
        "name": "项目启动",
        "description": "新项目启动阶段的待办事项清单",
        "tasks": [
            {"title": "编写项目章程（目标/范围/约束/里程碑）", "priority": "urgent",
             "description": "启动会议前完成，确保各方对齐"},
            {"title": "明确团队分工和角色职责", "priority": "urgent",
             "description": "确定PM、技术负责人、测试负责人等角色"},
            {"title": "创建项目看板和任务池", "priority": "urgent",
             "description": "搭建项目追踪工具，初始化任务列表"},
            {"title": "制定沟通计划（站会/周报/评审节奏）", "priority": "high",
             "description": "确定每日站会时间、周报提交方式等"},
            {"title": "完成技术方案评审", "priority": "high",
             "description": "启动后1-2周内完成，识别技术风险"},
            {"title": "搭建开发环境和CI/CD流水线", "priority": "high",
             "description": "启动后1周内完成，确保团队可正常开发"},
            {"title": "召开项目启动会（Kickoff Meeting）", "priority": "urgent",
             "description": "召集所有干系人，明确目标和计划"},
        ]
    },
    "quarterly_planning": {
        "name": "季度规划",
        "description": "季度OKR制定和团队规划清单",
        "tasks": [
            {"title": "回顾上季度OKR完成情况", "priority": "urgent",
             "description": "统计完成率、总结得失、经验沉淀"},
            {"title": "对齐上级/公司季度目标", "priority": "urgent",
             "description": "了解公司级OKR，确保团队目标与之对齐"},
            {"title": "制定本季度OKR（O+3~5个KR）", "priority": "urgent",
             "description": "与团队骨干讨论确定，SMART原则"},
            {"title": "完成季度资源规划（人员/预算/工具）", "priority": "high",
             "description": "评估所需资源和潜在缺口"},
            {"title": "安排全员季度启动会", "priority": "high",
             "description": "向全团队传达季度目标和重点"},
            {"title": "拆解OKR到月度里程碑", "priority": "high",
             "description": "将季度目标细化为月度可交付成果"},
            {"title": "更新团队任务看板（清理旧任务/新建季初任务）", "priority": "normal",
             "description": "确保看板反映当前季度真实状态"},
        ]
    },
    "release_checklist": {
        "name": "版本发布",
        "description": "软件版本发布上线清单",
        "tasks": [
            {"title": "完成全量回归测试", "priority": "urgent",
             "description": "确认所有核心功能正常运行"},
            {"title": "准备发布说明（Release Notes）", "priority": "high",
             "description": "列出新功能、修复项、已知问题"},
            {"title": "更新用户文档/帮助中心", "priority": "high",
             "description": "新功能的操作说明和FAQ"},
            {"title": "通知相关方（客服/运营/销售）", "priority": "high",
             "description": "提前1-2天告知发布时间和影响范围"},
            {"title": "准备回滚预案", "priority": "high",
             "description": "确认可快速回滚的步骤和决策人"},
            {"title": "执行灰度发布/分批上线", "priority": "urgent",
             "description": "按计划逐步放量，监控核心指标"},
            {"title": "发布后监控（错误率/性能/用户反馈）", "priority": "urgent",
             "description": "发布后24小时内密切监控"},
            {"title": "发布回顾会议", "priority": "normal",
             "description": "发布后1-2天内，复盘问题和改进点"},
        ]
    },
    "team_retrospective": {
        "name": "团队复盘",
        "description": "迭代/项目复盘会议准备清单",
        "tasks": [
            {"title": "收集本迭代/项目的关键数据（完成率/质量/Bug数）", "priority": "high",
             "description": "复盘会议前准备好数据支撑"},
            {"title": "整理「做得好」的事项和具体案例", "priority": "high",
             "description": "正面激励，识别可复制的成功实践"},
            {"title": "整理「待改进」的事项和根因分析", "priority": "high",
             "description": "不只是列问题，要找到深层原因"},
            {"title": "设计改进行动（Action Items）", "priority": "high",
             "description": "每个改进项有明确负责人和截止日期"},
            {"title": "召开复盘会议", "priority": "high",
             "description": "全员参与，鼓励开放讨论"},
            {"title": "发出复盘会议纪要和行动清单", "priority": "normal",
             "description": "24小时内发出，确保对齐"},
            {"title": "跟进行动项执行情况", "priority": "normal",
             "description": "下次迭代检查上个迭代的action items"},
        ]
    },
}


def list_templates():
    """列出所有可用任务模板（不含详细任务内容）"""
    return [
        {
            "id": tid,
            "name": t["name"],
            "description": t["description"],
            "task_count": len(t["tasks"]),
        }
        for tid, t in TASK_TEMPLATES.items()
    ]


def get_template(template_id):
    """获取任务模板的完整内容"""
    tpl = TASK_TEMPLATES.get(template_id)
    if not tpl:
        return {"error": f"未知模板: {template_id}", "available": list(TASK_TEMPLATES.keys())}
    return {
        "id": template_id,
        "name": tpl["name"],
        "description": tpl["description"],
        "tasks": tpl["tasks"],
    }


def apply_template(template_id, assignee_id=None, deadline_offset_days=14, task_manager=None):
    """根据模板批量创建任务。

    Args:
        template_id: 模板ID
        assignee_id: 任务负责人ID（可选）
        deadline_offset_days: 截止日距今天的天数偏移（默认14天）
        task_manager: TaskManager 实例（必需，用于调用 create_task）

    Returns:
        dict: {created: int, task_ids: list, template: str}
    """
    if task_manager is None:
        return {"error": "需要提供 TaskManager 实例"}
    tpl = TASK_TEMPLATES.get(template_id)
    if not tpl:
        return {"error": f"未知模板: {template_id}", "available": list(TASK_TEMPLATES.keys())}

    task_ids = []
    for i, task in enumerate(tpl["tasks"]):
        deadline = (datetime.now() + timedelta(days=deadline_offset_days)).strftime("%Y-%m-%d")
        tid = task_manager.create_task(
            title=task["title"],
            description=task.get("description", ""),
            assignee_id=assignee_id,
            priority=task.get("priority", "normal"),
            deadline=deadline,
        )
        task_ids.append(tid)

    return {
        "created": len(task_ids),
        "task_ids": task_ids,
        "template": template_id,
        "template_name": tpl["name"],
    }
