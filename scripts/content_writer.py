# -*- coding: utf-8 -*-
"""
内容撰写助手 — 模板库 + 占位符替换
为中层领导提供常用文书的快速起草能力：邮件回复、周报开头/结尾、月报摘要、
1对1谈话问题清单、会议纪要模板。所有模板支持 {placeholders} 占位符替换，
未填充的占位符显示为 [TODO: 字段名] 便于补全。
"""
import re
from datetime import datetime
from typing import Dict, List


# 占位符格式: {key}  — 用大括号避免与正文标点冲突
_PLACEHOLDER = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")

# 需要动态日期的占位符 key（避免模块导入时固化日期）
_DATE_SENSITIVE_KEYS = {"date", "datetime", "meeting_date", "year", "month", "next_month"}

def _resolve_date_default(key, default):
    """如果 key 是日期相关的，动态生成当前日期默认值"""
    if key in _DATE_SENSITIVE_KEYS:
        now = datetime.now()
        if key == "year":
            return str(now.year)
        elif key == "month":
            return str(now.month)
        elif key == "next_month":
            return str(now.month + 1 if now.month < 12 else 1)
        elif key == "datetime":
            return now.strftime("%Y-%m-%d 14:00-16:00")
        else:  # date, meeting_date
            return now.strftime("%Y-%m-%d")
    return default

# 模板分类清单（顺序即界面显示顺序）
TEMPLATE_CATEGORIES = [
    "邮件回复", "周报", "月报", "1对1谈话", "会议纪要", "通知公告",
    "OKR目标", "项目管理", "绩效评估",
    # v3.0 新增分类
    "述职报告", "请示签报", "年终总结", "跨部门沟通", "团队管理",
]


# 模板库结构：category -> [ {id, name, description, content, placeholders} ]
TEMPLATES: Dict[str, List[Dict]] = {
    "邮件回复": [
        {
            "id": "email_reply_formal",
            "name": "正式邮件回复",
            "description": "标准商务正式回复模板",
            "content": (
                "收件人：{recipient}\n"
                "主题：Re: {original_subject}\n"
                "日期：{date}\n"
                "---\n\n"
                "{recipient_name} 您好，\n\n"
                "感谢您的来信。关于「{topic}」，回复如下：\n\n"
                "{key_points}\n\n"
                "如需进一步沟通，欢迎随时联系。\n\n"
                "此致\n"
                "敬礼\n\n"
                "{sender_name}\n"
                "{sender_title}\n"
                "{date}\n"
            ),
            "placeholders": [
                ("recipient", "收件人邮箱", ""),
                ("recipient_name", "收件人姓名/称呼", "老师"),
                ("original_subject", "原邮件主题", "关于Q3规划的讨论"),
                ("topic", "回复主题", "Q3规划方案"),
                ("key_points", "回复要点（每行一条）", "• 已收到方案初稿\n• 周三前反馈修改意见"),
                ("sender_name", "发件人姓名", "张三"),
                ("sender_title", "发件人职位", "技术部经理"),
                ("date", "日期", datetime.now().strftime("%Y-%m-%d")),
            ],
        },
        {
            "id": "email_reply_brief",
            "name": "简洁确认邮件",
            "description": "短小确认/收到回执",
            "content": (
                "{recipient_name} 您好，\n\n"
                "已收到您关于「{topic}」的{action}。\n\n"
                "{extra}\n"
                "如有疑问请回复此邮件。\n\n"
                "{sender_name}\n"
            ),
            "placeholders": [
                ("recipient_name", "收件人称呼", "李总"),
                ("topic", "主题", "项目周报"),
                ("action", "事项", "邮件/方案/报告"),
                ("extra", "补充说明（可留空）", "我将于下周一前反馈意见。"),
                ("sender_name", "发件人", "王经理"),
            ],
        },
    ],
    "周报": [
        {
            "id": "weekly_opening",
            "name": "周报开头",
            "description": "周报的第一段引言",
            "content": (
                "本周（{week_range}）部门工作整体推进顺利，重点围绕"
                "{focus_areas}展开。现将主要工作完成情况、存在问题和下周计划"
                "汇报如下，请审阅。\n"
            ),
            "placeholders": [
                ("week_range", "本周日期范围", "7月1日-7月5日"),
                ("focus_areas", "重点工作方向", "Q3产品规划与团队建设"),
            ],
        },
        {
            "id": "weekly_closing",
            "name": "周报结尾",
            "description": "周报的总结段",
            "content": (
                "以上是本周工作汇报。下周将重点推进：\n"
                "1. {next_focus_1}\n"
                "2. {next_focus_2}\n"
                "3. {next_focus_3}\n\n"
                "如有问题或需要协调资源，请及时反馈。\n"
            ),
            "placeholders": [
                ("next_focus_1", "下周重点1", "完成Q3规划评审"),
                ("next_focus_2", "下周重点2", "启动新员工培训"),
                ("next_focus_3", "下周重点3", "推进跨部门协作项目"),
            ],
        },
    ],
    "月报": [
        {
            "id": "monthly_summary",
            "name": "月报综述",
            "description": "月度工作综合描述",
            "content": (
                "{year}年{month}月，部门紧扣{annual_focus}的年度目标，"
                "重点推进{month_focus}。本月共完成核心任务{completed_count}项，"
                "团队整体完成率{completion_rate}%。\n\n"
                "一、本月关键成果\n"
                "{achievements}\n\n"
                "二、存在问题与风险\n"
                "{risks}\n\n"
                "三、{next_month}月工作重点\n"
                "{next_month_focus}\n"
            ),
            "placeholders": [
                ("year", "年份", str(datetime.now().year)),
                ("month", "月份", str(datetime.now().month)),
                ("annual_focus", "年度工作主线", "数字化转型与降本增效"),
                ("month_focus", "本月工作重心", "系统V2.0上线"),
                ("completed_count", "完成任务数", "12"),
                ("completion_rate", "团队完成率", "87"),
                ("achievements", "本月关键成果（每行一条）", "• 核心系统V2.0顺利上线\n• 完成3次客户培训"),
                ("risks", "存在风险（可留空）", "• 部分模块联调进度滞后"),
                ("next_month", "下月", str(datetime.now().month + 1 if datetime.now().month < 12 else 1)),
                ("next_month_focus", "下月重点（每行一条）", "• 启动V3.0需求调研\n• 推进团队扩编"),
            ],
        },
    ],
    "1对1谈话": [
        {
            "id": "one_on_one_questions",
            "name": "1对1谈话问题清单",
            "description": "结构化的谈话提纲",
            "content": (
                "1对1谈话记录 — {employee_name}（{position}）\n"
                "谈话日期：{meeting_date}\n"
                "心情状态：{mood}\n\n"
                "【工作近况】\n"
                "1. 本周/本月最有成就感的工作是？\n"
                "   {q1_answer}\n"
                "2. 当前遇到的最大挑战或困难是？\n"
                "   {q2_answer}\n"
                "3. 需要我（领导）支持或协调什么？\n"
                "   {q3_answer}\n\n"
                "【职业发展】\n"
                "4. 短期（半年）内希望重点提升的能力？\n"
                "   {q4_answer}\n"
                "5. 长期（1-2年）的职业方向？\n"
                "   {q5_answer}\n\n"
                "【团队与文化】\n"
                "6. 对团队氛围/流程/协作有什么建议？\n"
                "   {q6_answer}\n\n"
                "【行动项】\n"
                "{action_items}\n\n"
                "【综合评分】{rating}/5\n"
                "【下次谈话】{next_meeting}\n"
            ),
            "placeholders": [
                ("employee_name", "员工姓名", "李四"),
                ("position", "岗位", "高级工程师"),
                ("meeting_date", "谈话日期", datetime.now().strftime("%Y-%m-%d")),
                ("mood", "心情", "良好"),
                ("q1_answer", "问题1回答", ""),
                ("q2_answer", "问题2回答", ""),
                ("q3_answer", "问题3回答", ""),
                ("q4_answer", "问题4回答", ""),
                ("q5_answer", "问题5回答", ""),
                ("q6_answer", "问题6回答", ""),
                ("action_items", "行动项（每行一条）", "• 申请参加架构师培训\n• 尝试主导一个小组项目"),
                ("rating", "综合评分(1-5)", "4"),
                ("next_meeting", "下次谈话时间", "两周后"),
            ],
        },
    ],
    "会议纪要": [
        {
            "id": "meeting_minutes",
            "name": "标准会议纪要",
            "description": "完整会议纪要模板",
            "content": (
                "【会议主题】{topic}\n"
                "【会议时间】{datetime}\n"
                "【会议地点】{location}\n"
                "【主持人】{host}\n"
                "【参会人员】{attendees}\n"
                "【记录人】{recorder}\n\n"
                "一、会议议题\n"
                "{agenda}\n\n"
                "二、讨论要点\n"
                "{discussion}\n\n"
                "三、决议事项\n"
                "{decisions}\n\n"
                "四、行动项与负责人\n"
                "{action_items}\n\n"
                "五、下次会议\n"
                "{next_meeting}\n"
            ),
            "placeholders": [
                ("topic", "会议主题", "Q3产品规划评审"),
                ("datetime", "会议时间", datetime.now().strftime("%Y-%m-%d 14:00-16:00")),
                ("location", "会议地点", "会议室A / 腾讯会议"),
                ("host", "主持人", "张总"),
                ("attendees", "参会人员（逗号分隔）", "张三、李四、王五"),
                ("recorder", "记录人", "赵六"),
                ("agenda", "议题（每行一条）", "1. Q3 OKR回顾\n2. Q4规划草案"),
                ("discussion", "讨论要点", "围绕Q3完成情况展开讨论……"),
                ("decisions", "决议事项", "Q4目标调整为：营收增长15%"),
                ("action_items", "行动项（每行一条）", "• 李四: 下周五前完成Q4 OKR初稿\n• 王五: 启动招聘HC评估"),
                ("next_meeting", "下次会议", "下周一上午10:00"),
            ],
        },
    ],
    "通知公告": [
        {
            "id": "announcement",
            "name": "团队通知公告",
            "description": "部门内部通知",
            "content": (
                "【{category}】{title}\n"
                "{date}\n\n"
                "{team}各位同事：\n\n"
                "{body}\n\n"
                "请大家：\n"
                "{requirements}\n\n"
                "如有疑问，请联系{sender_name}（{sender_contact}）。\n\n"
                "谢谢配合！\n"
            ),
            "placeholders": [
                ("category", "通知类别", "重要通知"),
                ("title", "通知标题", "关于年度体检安排的通知"),
                ("date", "日期", datetime.now().strftime("%Y-%m-%d")),
                ("team", "团队/部门", "技术部"),
                ("body", "正文", "现就2026年度体检安排通知如下……"),
                ("requirements", "要求/注意事项（每行一条）", "1. 请于7月15日前完成报名\n2. 自费部分可凭发票报销"),
                ("sender_name", "联系人", "行政部-王老师"),
                ("sender_contact", "联系方式", "内线8001"),
            ],
        },
        {
            # v3.3 新增
            "id": "meeting_cancellation",
            "name": "会议取消通知",
            "description": "预定会议因故取消的对外通知",
            "content": (
                "【会议取消通知】{meeting_title}\n\n"
                "{team}各位同事：\n\n"
                "原定于 **{original_time}** 召开的「{meeting_title}」会议，"
                "因 **{reason}** 需要**取消**。\n\n"
                "## 原会议信息\n"
                "- 会议时间：{original_time} ~ {original_end_time}\n"
                "- 会议地点：{location}\n"
                "- 会议号：{meeting_code}\n"
                "- 主持人：{host_name}\n\n"
                "## 后续安排\n{next_arrangement}\n\n"
                "## 会议材料\n如有会前已分发的材料，请：\n{material_handling}\n\n"
                "如对本次取消有任何疑问，请联系 {host_name}（{host_contact}）。\n\n"
                "由此造成的不便，敬请谅解。\n\n"
                "{sender_name}\n"
                "{date}\n"
            ),
            "placeholders": [
                ("meeting_title", "会议标题", "Q3方案评审会"),
                ("team", "团队/部门", "技术部+产品部"),
                ("original_time", "原计划开始时间", "2026-10-15 14:00"),
                ("original_end_time", "原计划结束时间", "2026-10-15 16:00"),
                ("reason", "取消原因", "主持人临时紧急出差"),
                ("location", "会议地点", "3楼会议室A / 腾讯会议线上"),
                ("meeting_code", "会议号", "123-456-789"),
                ("host_name", "主持人", "张三"),
                ("next_arrangement", "后续安排", "会议改至 **2026-10-18 14:00**，会议号不变，将另行通知。"),
                ("material_handling", "材料处理方式", "• 提前阅读的资料无需重发\n• 新议题请于会前1天补充\n• 历史会议纪要仍可参考以往归档"),
                ("host_contact", "主持人联系方式", "内线8001 / zhangsan@company.com"),
                ("sender_name", "通知发送人", "李四（行政助理）"),
                ("date", "通知日期", datetime.now().strftime("%Y-%m-%d")),
            ],
        },
        {
            # v3.3 新增
            "id": "customer_complaint",
            "name": "客户投诉处理回复",
            "description": "客户投诉的正式回复模板（情绪安抚+解决方案+改进承诺）",
            "content": (
                "# 关于「{complaint_topic}」的回复\n\n"
                "**致：** {customer_name}（{customer_company}）\n"
                "**发件人：** {sender_name}，{sender_title}\n"
                "**日期：** {date}\n"
                "**主题：** Re: {original_subject}\n\n"
                "---\n\n"
                "## 一、致歉与确认\n\n"
                "{customer_name} 您好，\n\n"
                "首先，对您反映的「{complaint_topic}」问题，我们郑重致歉。\n"
                "已确认问题发生于 {incident_date}，给您的工作造成了不便，我们深表歉意。\n\n"
                "## 二、问题核实\n\n"
                "经我方技术团队核查，问题原因为：\n{root_cause}\n\n"
                "## 三、解决方案\n\n"
                "我们已采取以下措施：\n{solution_steps}\n\n"
                "## 四、补偿措施\n{compensation}\n\n"
                "## 五、改进承诺\n\n"
                "为避免类似问题再次发生，我们将：\n{improvement_commitments}\n\n"
                "## 六、回访安排\n\n"
                "我们将安排专人在 {followup_date} 前回访，确认问题已彻底解决。\n"
                "如您在此期间有任何疑问，可随时联系 {contact_name}（{contact_info}）。\n\n"
                "再次为本次问题向您致歉。\n\n"
                "此致\n"
                "敬礼\n\n"
                "{sender_name}\n"
                "{sender_title}\n"
                "{date}\n"
            ),
            "placeholders": [
                ("complaint_topic", "投诉主题", "订单#20261015-001延迟发货"),
                ("customer_name", "客户称呼", "王总"),
                ("customer_company", "客户公司", "某某科技有限公司"),
                ("sender_name", "发件人姓名", "李经理"),
                ("sender_title", "发件人职位", "客户服务部经理"),
                ("date", "日期", datetime.now().strftime("%Y-%m-%d")),
                ("original_subject", "原邮件主题", "关于订单延迟的投诉"),
                ("incident_date", "问题发生日期", "2026-10-10"),
                ("root_cause", "问题根本原因", "• 仓库系统对接接口异常\n• 未能及时触发自动发货流程\n• 值班监控告警阈值设置偏高"),
                ("solution_steps", "已采取的解决步骤", "1. 已加急安排发货，预计3日内送达\n2. 仓库系统接口已切换至备用通道\n3. 告警阈值已调整为更敏感级别"),
                ("compensation", "补偿措施", "• 本次订单免运费\n• 赠送价值200元代金券\n• 后续3个月享受9折优惠"),
                ("improvement_commitments", "改进承诺", "• 建立订单全链路监控\n• 每周进行系统健康检查\n• 增加值班SLA响应时间至30分钟内"),
                ("followup_date", "回访日期", "2026-10-20"),
                ("contact_name", "回访联系人", "客户经理-刘老师"),
                ("contact_info", "回访联系方式", "内线8002 / liul@company.com"),
            ],
        },
    ],
    "OKR目标": [
        {
            "id": "okr_summary",
            "name": "OKR季度总结",
            "description": "OKR季度回顾与总结模板",
            "content": (
                "{quarter} OKR总结\n\n"
                "【目标】{objective}\n"
                "【负责人】{owner}\n"
                "【整体进度】{overall_progress}%\n\n"
                "关键结果完成情况：\n"
                "{key_results}\n\n"
                "本季度亮点：\n"
                "{highlights}\n\n"
                "未达成原因分析：\n"
                "{gaps_analysis}\n\n"
                "下季度改进计划：\n"
                "{improvement_plan}\n"
            ),
            "placeholders": [
                ("quarter", "季度", "2026年Q3"),
                ("objective", "核心目标", "提升产品用户体验"),
                ("owner", "负责人", "张三"),
                ("overall_progress", "整体进度(%)", "75"),
                ("key_results", "关键结果（每行一条）", "• KR1: NPS分数从60提升到75 — 完成80%\n• KR2: 用户留存率提升10% — 完成60%\n• KR3: 核心功能满意度达90% — 完成85%"),
                ("highlights", "本季度亮点", "• 成功上线V2.0改版\n• 用户反馈响应速度提升50%"),
                ("gaps_analysis", "未达成原因", "• 留存率提升受市场环境影响\n• 部分功能迭代周期较长"),
                ("improvement_plan", "改进计划", "• 增加用户访谈频次\n• 优化迭代流程，缩短交付周期"),
            ],
        },
        {
            "id": "okr_draft",
            "name": "OKR制定模板",
            "description": "新季度OKR制定框架",
            "content": (
                "{quarter} OKR草案\n\n"
                "【目标O】{objective}\n"
                "【目标描述】{objective_desc}\n"
                "【对齐上级】{parent_goal}\n\n"
                "关键结果：\n\n"
                "KR1: {kr1_title}\n"
                "  - 当前基线: {kr1_baseline}\n"
                "  - 目标值: {kr1_target}\n"
                "  - 衡量方式: {kr1_measure}\n\n"
                "KR2: {kr2_title}\n"
                "  - 当前基线: {kr2_baseline}\n"
                "  - 目标值: {kr2_target}\n"
                "  - 衡量方式: {kr2_measure}\n\n"
                "KR3: {kr3_title}\n"
                "  - 当前基线: {kr3_baseline}\n"
                "  - 目标值: {kr3_target}\n"
                "  - 衡量方式: {kr3_measure}\n\n"
                "所需资源与支持：\n{resources}\n"
            ),
            "placeholders": [
                ("quarter", "季度", "2026年Q4"),
                ("objective", "核心目标", "打造行业领先的用户体验"),
                ("objective_desc", "目标描述", "通过产品优化和流程改进，显著提升用户满意度"),
                ("parent_goal", "对齐的上级目标", "公司年度战略目标#2"),
                ("kr1_title", "KR1标题", "NPS分数达到80"),
                ("kr1_baseline", "KR1当前值", "65"),
                ("kr1_target", "KR1目标值", "80"),
                ("kr1_measure", "KR1衡量方式", "季度NPS调研"),
                ("kr2_title", "KR2标题", "用户留存率提升15%"),
                ("kr2_baseline", "KR2当前值", "45%"),
                ("kr2_target", "KR2目标值", "60%"),
                ("kr2_measure", "KR2衡量方式", "月度留存分析"),
                ("kr3_title", "KR3标题", "核心功能满意度达90%"),
                ("kr3_baseline", "KR3当前值", "78%"),
                ("kr3_target", "KR3目标值", "90%"),
                ("kr3_measure", "KR3衡量方式", "功能使用反馈"),
                ("resources", "所需资源", "• 增加2名UX设计师\n• 用户调研预算5万"),
            ],
        },
        {
            # v3.3 新增
            "id": "okr_progress_update",
            "name": "OKR双周进度更新",
            "description": "OKR执行过程中的双周进度汇报（轻量级，区别于季度总结）",
            "content": (
                "## OKR双周进度更新 — {biweekly_label}\n\n"
                "**目标：** {objective}\n"
                "**负责人：** {owner}\n"
                "**更新日期：** {date}\n"
                "**整体进度：** {overall_progress}% （{traffic_light}）\n\n"
                "---\n\n"
                "### 关键结果进度\n\n"
                "{kr_progress_table}\n\n"
                "### 本双周主要进展\n{progress_summary}\n\n"
                "### 遇到的阻碍\n{blockers}\n\n"
                "### 需要的支持\n{support_needed}\n\n"
                "### 下双周计划\n{next_plan}\n\n"
                "### 信心指数：{confidence}/5\n"
                "（5=非常确定达成，1=几乎不可能达成）\n\n"
                "---\n"
                "*此更新将同步至OKR看板与团队周会。*\n"
            ),
            "placeholders": [
                ("biweekly_label", "双周标签", "2026-W41~W42"),
                ("objective", "OKR目标", "提升系统稳定性与用户体验"),
                ("owner", "负责人", "张三"),
                ("date", "更新日期", datetime.now().strftime("%Y-%m-%d")),
                ("overall_progress", "整体进度(%)", "68"),
                ("traffic_light", "状态灯", "🟡 正常推进"),
                ("kr_progress_table", "KR进度表格行", "| KR1: P99延迟≤200ms | 250ms | 200ms | 80% | 正常 |\n| KR2: 错误率≤0.1% | 0.15% | 0.1% | 65% | 落后 |\n| KR3: 用户满意度≥85% | 78 | 85 | 70% | 正常 |"),
                ("progress_summary", "本双周进展", "• KR1: 完成数据库慢查询优化，影响范围缩小\n• KR2: 已修复3个P0级故障，剩余2个跟进中\n• KR3: 完成2轮用户访谈，调研报告已输出"),
                ("blockers", "遇到的阻碍", "• 性能压测环境资源不足，影响验证进度\n• 第三方SDK升级引入新的兼容性问题"),
                ("support_needed", "需要的支持", "• 申请额外的压测环境配额\n• 协调第三方SDK技术支持对接"),
                ("next_plan", "下双周计划", "• 完成剩余P0故障修复\n• 上线KR3相关功能优化\n• 启动下一轮用户调研"),
                ("confidence", "信心指数(1-5)", "4"),
            ],
        },
    ],
    "项目管理": [
        {
            "id": "project_kickoff",
            "name": "项目启动通知",
            "description": "新项目启动会议通知模板",
            "content": (
                "【项目启动】{project_name}\n\n"
                "{team}各位同事：\n\n"
                "「{project_name}」项目即将启动，现将基本信息通知如下：\n\n"
                "一、项目背景\n"
                "{background}\n\n"
                "二、项目目标\n"
                "{goals}\n\n"
                "三、关键时间节点\n"
                "{milestones}\n\n"
                "四、团队分工\n"
                "{team_roles}\n\n"
                "五、沟通机制\n"
                "{communication}\n\n"
                "请各位做好准备，按时参加启动会议。\n\n"
                "项目负责人：{pm_name}\n"
                "联系方式：{pm_contact}\n"
            ),
            "placeholders": [
                ("project_name", "项目名称", "V3.0产品升级"),
                ("team", "团队/部门", "技术部"),
                ("background", "项目背景", "基于用户反馈和市场调研，需要对核心产品进行重大升级"),
                ("goals", "项目目标", "1. 提升系统性能50%\n2. 新增3个核心功能\n3. 优化用户界面"),
                ("milestones", "关键节点", "• 7月15日：需求评审\n• 8月1日：开发启动\n• 9月15日：测试完成\n• 10月1日：正式发布"),
                ("team_roles", "团队分工", "• 产品经理：需求管理\n• 技术负责人：架构设计\n• 前端团队：UI实现\n• 后端团队：服务开发\n• 测试团队：质量保障"),
                ("communication", "沟通机制", "• 每日站会：9:30\n• 周报：每周五\n• 里程碑评审：按节点"),
                ("pm_name", "项目经理", "张三"),
                ("pm_contact", "联系方式", "内线8001 / 邮箱 zhangsan@company.com"),
            ],
        },
        {
            "id": "risk_report",
            "name": "风险报告",
            "description": "项目/业务风险报告模板",
            "content": (
                "【风险报告】{report_title}\n"
                "报告日期：{date}\n"
                "报告人：{reporter}\n\n"
                "一、风险概述\n"
                "{risk_summary}\n\n"
                "二、风险详情\n\n"
                "风险1: {risk1_name}\n"
                "  - 级别: {risk1_level}\n"
                "  - 影响: {risk1_impact}\n"
                "  - 概率: {risk1_probability}\n"
                "  - 应对措施: {risk1_action}\n\n"
                "风险2: {risk2_name}\n"
                "  - 级别: {risk2_level}\n"
                "  - 影响: {risk2_impact}\n"
                "  - 概率: {risk2_probability}\n"
                "  - 应对措施: {risk2_action}\n\n"
                "三、需要的支持\n"
                "{support_needed}\n\n"
                "四、下一步计划\n"
                "{next_steps}\n"
            ),
            "placeholders": [
                ("report_title", "报告标题", "Q3项目风险评估"),
                ("date", "日期", datetime.now().strftime("%Y-%m-%d")),
                ("reporter", "报告人", "李四"),
                ("risk_summary", "风险概述", "当前项目面临2个主要风险，需及时关注和处理"),
                ("risk1_name", "风险1名称", "核心人员离职风险"),
                ("risk1_level", "风险1级别", "高"),
                ("risk1_impact", "风险1影响", "可能导致项目延期2-4周"),
                ("risk1_probability", "风险1概率", "中"),
                ("risk1_action", "风险1应对", "• 启动知识转移计划\n• 加快招聘补充人员"),
                ("risk2_name", "风险2名称", "技术方案不确定性"),
                ("risk2_level", "风险2级别", "中"),
                ("risk2_impact", "风险2影响", "可能影响系统性能目标"),
                ("risk2_probability", "风险2概率", "中"),
                ("risk2_action", "风险2应对", "• 增加技术POC投入\n• 准备备选方案"),
                ("support_needed", "需要的支持", "• 申请额外测试资源\n• 协调架构评审"),
                ("next_steps", "下一步计划", "1. 本周完成风险评估会议\n2. 下周制定详细应对计划"),
            ],
        },
        {
            # v3.3 新增
            "id": "project_retrospective",
            "name": "项目复盘报告",
            "description": "项目结束后结构化复盘（STAR模型+改进措施）",
            "content": (
                "# {project_name} 项目复盘报告\n\n"
                "**项目周期：** {start_date} ~ {end_date}\n"
                "**项目经理：** {pm_name}\n"
                "**复盘日期：** {date}\n"
                "**参与人员：** {participants}\n\n"
                "---\n\n"
                "## 一、项目概述\n{project_summary}\n\n"
                "## 二、原始目标与达成度\n\n"
                "| 目标 | 设定值 | 实际值 | 达成率 |\n"
                "|------|--------|--------|--------|\n"
                "{goal_table}\n\n"
                "## 三、做得好的方面（Keep）\n{keep_doing}\n\n"
                "## 四、做得不足的方面（Drop）\n{drop_doing}\n\n"
                "## 五、待尝试的新做法（Try）\n{try_new}\n\n"
                "## 六、关键问题深度剖析\n\n"
                "### 问题1：{issue1_title}\n"
                "- 表面现象：{issue1_symptom}\n"
                "- 根本原因（5 Why）：{issue1_root_cause}\n"
                "- 后续行动：{issue1_action}\n\n"
                "### 问题2：{issue2_title}\n"
                "- 表面现象：{issue2_symptom}\n"
                "- 根本原因（5 Why）：{issue2_root_cause}\n"
                "- 后续行动：{issue2_action}\n\n"
                "## 七、过程指标回顾\n{process_metrics}\n\n"
                "## 八、经验沉淀（资产化）\n{knowledge_assets}\n\n"
                "## 九、下一步行动项\n\n"
                "| 序号 | 行动项 | 负责人 | 截止日期 |\n"
                "|------|--------|--------|----------|\n"
                "{action_items}\n\n"
                "---\n"
                "*请团队成员在1周内补充意见，最终版归档至项目知识库。*\n"
            ),
            "placeholders": [
                ("project_name", "项目名称", "V3.0产品升级"),
                ("start_date", "开始日期", "2026-04-01"),
                ("end_date", "结束日期", "2026-09-30"),
                ("pm_name", "项目经理", "张三"),
                ("date", "复盘日期", datetime.now().strftime("%Y-%m-%d")),
                ("participants", "参与人员", "技术部全体+产品组"),
                ("project_summary", "项目概述", "本次项目旨在完成产品V3.0全面升级，覆盖核心模块重构、新功能上线、性能优化三大方向。"),
                ("goal_table", "目标达成表（HTML表格行）", "| 性能提升50% | 50% | 65% | 130% |\n| 新增3个核心功能 | 3个 | 3个 | 100% |\n| 用户满意度90% | 90% | 85% | 94% |"),
                ("keep_doing", "做得好的方面", "• 每日站会机制高效，问题响应及时\n• 关键节点评审做得到位\n• 文档先行原则降低了返工率"),
                ("drop_doing", "做得不足的方面", "• 需求变更管理不严，多次出现返工\n• 测试左移执行不到位\n• 风险预警滞后"),
                ("try_new", "待尝试的新做法", "• 引入feature flag机制\n• 强化需求冻结期管理\n• 建立专项技术评审小组"),
                ("issue1_title", "问题1标题", "性能优化未达预期"),
                ("issue1_symptom", "问题1表面现象", "线上P99延迟仍高于目标200ms"),
                ("issue1_root_cause", "问题1根本原因", "• Why 1: 数据库慢查询未优化\n• Why 2: 缺少索引分析\n• Why 3: 数据量增长超预期\n• Why 4: 容量评估未做\n• Why 5: 架构评审缺失性能基线"),
                ("issue1_action", "问题1后续行动", "• 增加DBA角色\n• 建立容量评估标准流程"),
                ("issue2_title", "问题2标题", "跨团队协作摩擦"),
                ("issue2_symptom", "问题2表面现象", "前端/后端接口联调耗时3周"),
                ("issue2_root_cause", "问题2根本原因", "• Why 1: 接口规范不一致\n• Why 2: 缺少mock服务\n• Why 3: 联调窗口未被提前规划\n• Why 4: 沟通机制不清晰"),
                ("issue2_action", "问题2后续行动", "• 引入契约测试\n• 提前2周预留联调窗口"),
                ("process_metrics", "过程指标回顾", "• 需求变更次数：12次（偏高）\n• 缺陷逃逸率：8%\n• 单元测试覆盖率：78%\n• 代码评审通过率：92%"),
                ("knowledge_assets", "经验沉淀", "• 性能优化checklist\n• 跨团队协作模板\n• 容量评估标准"),
                ("action_items", "行动项（表格行）", "| 1 | 引入feature flag机制 | 王五 | 2026-11-15 |\n| 2 | 建立DBA评审流程 | 李四 | 2026-11-30 |\n| 3 | 补全性能基线文档 | 张三 | 2026-12-15 |"),
            ],
        },
    ],
    "绩效评估": [
        {
            "id": "performance_review",
            "name": "绩效评估模板",
            "description": "员工季度/年度绩效评估",
            "content": (
                "【绩效评估】{employee_name}（{position}）\n"
                "评估期间：{review_period}\n"
                "评估人：{reviewer}\n\n"
                "一、工作成果\n"
                "{achievements}\n\n"
                "二、能力表现\n"
                "专业能力：{skill_rating}/5\n"
                "沟通协作：{collab_rating}/5\n"
                "执行力：{execution_rating}/5\n"
                "创新能力：{innovation_rating}/5\n\n"
                "三、优势与亮点\n"
                "{strengths}\n\n"
                "四、待改进方面\n"
                "{improvements}\n\n"
                "五、下阶段目标\n"
                "{next_goals}\n\n"
                "综合评级：{overall_rating}\n"
                "评估人签字：{reviewer_sign}\n"
            ),
            "placeholders": [
                ("employee_name", "员工姓名", "王五"),
                ("position", "岗位", "高级工程师"),
                ("review_period", "评估期间", "2026年Q3"),
                ("reviewer", "评估人", "张三"),
                ("achievements", "工作成果", "• 主导完成核心系统重构\n• 指导2名新人快速上手\n• 参与3个跨部门项目"),
                ("skill_rating", "专业能力评分", "4"),
                ("collab_rating", "沟通协作评分", "4"),
                ("execution_rating", "执行力评分", "5"),
                ("innovation_rating", "创新能力评分", "3"),
                ("strengths", "优势与亮点", "• 技术能力扎实，代码质量高\n• 工作主动性强，能独当一面\n• 团队协作意识好"),
                ("improvements", "待改进", "• 需加强技术分享和知识沉淀\n• 可提升跨部门沟通技巧"),
                ("next_goals", "下阶段目标", "• 完成架构师认证\n• 主导一个创新项目\n• 培养1名技术骨干"),
                ("overall_rating", "综合评级", "B+（良好）"),
                ("reviewer_sign", "签字", "张三"),
            ],
        },
    ],
    # ============= v3.0 新增模板（14个）=============
    "述职报告": [
        {
            "id": "annual_review",
            "name": "年度述职报告",
            "description": "年度岗位述职，含职责/成绩/不足/规划",
            "content": (
                "# {year}年度述职报告\n\n"
                "**述职人：** {name}\n"
                "**岗位：** {position}\n"
                "**部门：** {department}\n"
                "**日期：** {date}\n\n"
                "---\n\n"
                "## 一、岗位职责概述\n{responsibilities}\n\n"
                "## 二、主要工作成绩\n{achievements}\n\n"
                "## 三、关键指标达成\n{kpis}\n\n"
                "## 四、能力提升与学习\n{growth}\n\n"
                "## 五、不足与反思\n{shortcomings}\n\n"
                "## 六、{next_year}年工作规划\n{plan}\n\n"
                "---\n*以上述职报告请领导审阅。*"
            ),
            "placeholders": [
                ("year", "年度", str(datetime.now().year)),
                ("name", "述职人", ""),
                ("position", "岗位", ""),
                ("department", "部门", ""),
                ("date", "日期", ""),
                ("responsibilities", "岗位职责", ""),
                ("achievements", "主要成绩", ""),
                ("kpis", "关键指标", ""),
                ("growth", "能力提升", ""),
                ("shortcomings", "不足反思", ""),
                ("next_year", "下一年", str(datetime.now().year + 1)),
                ("plan", "工作规划", ""),
            ],
        },
        {
            "id": "promotion_review",
            "name": "晋升述职报告",
            "description": "竞聘晋升述职，含胜任理由与业绩支撑",
            "content": (
                "# 晋升述职报告\n\n"
                "**竞聘岗位：** {target_position}\n"
                "**述职人：** {name}\n"
                "**现任岗位：** {current_position}\n"
                "**日期：** {date}\n\n"
                "---\n\n"
                "## 一、竞聘理由\n{motivation}\n\n"
                "## 二、胜任理由\n{qualifications}\n\n"
                "## 三、业绩支撑\n{evidence}\n\n"
                "## 四、对竞聘岗位的理解\n{understanding}\n\n"
                "## 五、上任后的设想与计划\n{vision}\n\n"
                "---\n*恳请各位评委批评指正。*"
            ),
            "placeholders": [
                ("target_position", "竞聘岗位", ""),
                ("name", "述职人", ""),
                ("current_position", "现任岗位", ""),
                ("date", "日期", ""),
                ("motivation", "竞聘理由", ""),
                ("qualifications", "胜任理由", ""),
                ("evidence", "业绩支撑", ""),
                ("understanding", "岗位理解", ""),
                ("vision", "未来设想", ""),
            ],
        },
        {
            "id": "debrief_report",
            "name": "述职汇报（简版）",
            "description": "5分钟述职简报，聚焦核心亮点",
            "content": (
                "## 述职简报 · {name}\n\n"
                "**本季三大亮点：**\n{top3}\n\n"
                "**核心数据：** {metrics}\n\n"
                "**最大挑战与应对：** {challenge}\n\n"
                "**下季重点：** {next_focus}\n"
            ),
            "placeholders": [
                ("name", "姓名", ""),
                ("top3", "三大亮点", "1. ...\n2. ...\n3. ..."),
                ("metrics", "核心数据", ""),
                ("challenge", "挑战应对", ""),
                ("next_focus", "下季重点", ""),
            ],
        },
    ],
    "请示签报": [
        {
            "id": "request_report",
            "name": "请示报告",
            "description": "向上级请示决策事项",
            "content": (
                "# 关于{topic}的请示\n\n"
                "**呈报：** {leader_title}\n"
                "**主送：** {department}\n"
                "**日期：** {date}\n"
                "**密级：** {confidentiality}\n\n"
                "---\n\n"
                "## 一、事由\n{background}\n\n"
                "## 二、依据\n{basis}\n\n"
                "## 三、方案\n{proposal}\n\n"
                "## 四、预算/资源\n{budget}\n\n"
                "## 五、请示事项\n{request_items}\n\n"
                "---\n妥否，请批示。\n\n**承办人：** {preparer}  **电话：** {phone}"
            ),
            "placeholders": [
                ("topic", "事项主题", ""),
                ("leader_title", "呈报领导", ""),
                ("department", "主送部门", ""),
                ("date", "日期", ""),
                ("confidentiality", "密级", "内部"),
                ("background", "事由背景", ""),
                ("basis", "依据", ""),
                ("proposal", "方案", ""),
                ("budget", "预算/资源", ""),
                ("request_items", "请示事项", ""),
                ("preparer", "承办人", ""),
                ("phone", "电话", ""),
            ],
        },
        {
            "id": "sign_report",
            "name": "签报",
            "description": "内部签报，多部门会签",
            "content": (
                "# 签报\n\n"
                "**事由：** {subject}\n"
                "**签报人：** {submitter}\n"
                "**日期：** {date}\n\n"
                "---\n\n"
                "## 事项\n{matter}\n\n"
                "## 背景\n{context}\n\n"
                "## 分析\n{analysis}\n\n"
                "## 建议\n{suggestion}\n\n"
                "---\n**会签：**\n{co_signers}"
            ),
            "placeholders": [
                ("subject", "事由", ""),
                ("submitter", "签报人", ""),
                ("date", "日期", ""),
                ("matter", "事项", ""),
                ("context", "背景", ""),
                ("analysis", "分析", ""),
                ("suggestion", "建议", ""),
                ("co_signers", "会签栏", "财务部：____\n法务部：____\n分管总：____"),
            ],
        },
        {
            "id": "budget_request",
            "name": "预算/编制申请",
            "description": "申请预算或人员编制",
            "content": (
                "# {request_type}申请\n\n"
                "**申请部门：** {dept}\n"
                "**申请人：** {applicant}\n"
                "**日期：** {date}\n\n"
                "---\n\n"
                "## 申请内容\n{content}\n\n"
                "## 申请理由\n{justification}\n\n"
                "## 金额/数量\n{amount}\n\n"
                "## 预期效益\n{benefit}\n\n"
                "## 如不批准的影响\n{impact}\n\n"
                "---\n妥否，请批示。"
            ),
            "placeholders": [
                ("request_type", "申请类型", "预算"),
                ("dept", "申请部门", ""),
                ("applicant", "申请人", ""),
                ("date", "日期", ""),
                ("content", "申请内容", ""),
                ("justification", "申请理由", ""),
                ("amount", "金额/数量", ""),
                ("benefit", "预期效益", ""),
                ("impact", "不批准影响", ""),
            ],
        },
    ],
    "年终总结": [
        {
            "id": "year_end_summary",
            "name": "年终工作总结",
            "description": "全年工作总结",
            "content": (
                "# {year}年度工作总结\n\n"
                "**部门：** {department}\n"
                "**姓名：** {name}\n"
                "**岗位：** {position}\n\n"
                "---\n\n"
                "## 一、全年工作回顾\n{overview}\n\n"
                "## 二、主要成绩与亮点\n{highlights}\n\n"
                "## 三、数据说话\n{data}\n\n"
                "## 四、存在的不足\n{gaps}\n\n"
                "## 五、经验与教训\n{lessons}\n\n"
                "## 六、{next_year}年展望\n{outlook}\n\n"
                "---\n*总结人：{name}  {date}*"
            ),
            "placeholders": [
                ("year", "年度", str(datetime.now().year)),
                ("department", "部门", ""),
                ("name", "姓名", ""),
                ("position", "岗位", ""),
                ("overview", "全年回顾", ""),
                ("highlights", "成绩亮点", ""),
                ("data", "数据", ""),
                ("gaps", "不足", ""),
                ("lessons", "经验教训", ""),
                ("next_year", "下一年", str(datetime.now().year + 1)),
                ("outlook", "展望", ""),
                ("date", "日期", ""),
            ],
        },
        {
            "id": "annual_plan",
            "name": "部门年度规划",
            "description": "部门年度工作规划",
            "content": (
                "# {department}{year}年度规划\n\n"
                "**编制人：** {author}\n"
                "**日期：** {date}\n\n"
                "---\n\n"
                "## 一、年度目标\n{goals}\n\n"
                "## 二、战略主题\n{themes}\n\n"
                "## 三、关键举措\n{initiatives}\n\n"
                "## 四、资源需求\n{resources}\n\n"
                "## 五、里程碑计划\n{milestones}\n\n"
                "## 六、风险评估\n{risks}\n\n"
                "## 七、成功衡量标准\n{success_criteria}\n\n"
                "---\n*请领导审阅。*"
            ),
            "placeholders": [
                ("department", "部门", ""),
                ("year", "年度", str(datetime.now().year + 1)),
                ("author", "编制人", ""),
                ("date", "日期", ""),
                ("goals", "年度目标", ""),
                ("themes", "战略主题", ""),
                ("initiatives", "关键举措", ""),
                ("resources", "资源需求", ""),
                ("milestones", "里程碑", ""),
                ("risks", "风险评估", ""),
                ("success_criteria", "成功标准", ""),
            ],
        },
        {
            "id": "strategy_3year",
            "name": "三年战略规划",
            "description": "三年滚动战略规划",
            "content": (
                "# {department}三年战略规划（{year1}-{year3}）\n\n"
                "---\n\n"
                "## 一、愿景与使命\n{vision}\n\n"
                "## 二、战略主题\n{strategy_themes}\n\n"
                "## 三、年度重点\n"
                "**{year1}年（打基础）：** {year1_focus}\n\n"
                "**{year2}年（上台阶）：** {year2_focus}\n\n"
                "**{year3}年（求突破）：** {year3_focus}\n\n"
                "## 四、能力建设\n{capability}\n\n"
                "## 五、组织保障\n{organization}\n\n"
                "## 六、关键风险\n{key_risks}\n"
            ),
            "placeholders": [
                ("department", "部门", ""),
                ("year1", "第一年", str(datetime.now().year + 1)),
                ("year2", "第二年", str(datetime.now().year + 2)),
                ("year3", "第三年", str(datetime.now().year + 3)),
                ("vision", "愿景使命", ""),
                ("strategy_themes", "战略主题", ""),
                ("year1_focus", "第一年重点", ""),
                ("year2_focus", "第二年重点", ""),
                ("year3_focus", "第三年重点", ""),
                ("capability", "能力建设", ""),
                ("organization", "组织保障", ""),
                ("key_risks", "关键风险", ""),
            ],
        },
    ],
    "跨部门沟通": [
        {
            "id": "collab_resource",
            "name": "资源协调话术",
            "description": "向同级部门协调资源",
            "content": (
                "{peer_name}好，\n\n"
                "关于{project}，我部门目前需要{need}。\n\n"
                "了解到贵部门在{area}有优势，希望能协调{request}。这对双方{benefit}都有利。\n\n"
                "方便本周约时间详谈？\n\n"
                "{my_name}"
            ),
            "placeholders": [
                ("peer_name", "对方姓名", ""),
                ("project", "项目", ""),
                ("need", "需求", ""),
                ("area", "对方优势领域", ""),
                ("request", "具体请求", ""),
                ("benefit", "共同利益", ""),
                ("my_name", "你的名字", ""),
            ],
        },
        {
            "id": "collab_urgency",
            "name": "进度催办话术",
            "description": "催促同级部门交付",
            "content": (
                "{peer_name}好，\n\n"
                "关于{task}，按计划应在{deadline}前完成。\n\n"
                "目前进度如何？是否有需要我们配合的？\n\n"
                "如有困难请尽早告知，我们可以协调。期待{expect_date}前有反馈。\n\n"
                "谢谢支持！\n{my_name}"
            ),
            "placeholders": [
                ("peer_name", "对方姓名", ""),
                ("task", "任务", ""),
                ("deadline", "截止日期", ""),
                ("expect_date", "期望反馈日期", ""),
                ("my_name", "你的名字", ""),
            ],
        },
        {
            "id": "collab_conflict",
            "name": "冲突处理话术",
            "description": "化解跨部门冲突",
            "content": (
                "{peer_name}好，\n\n"
                "关于{issue}，我想我们可能存在一些不同看法。\n\n"
                "建议约个时间面对面沟通，把各自顾虑说清楚，找到双方都能接受的方案。\n\n"
                "我的初步想法是{proposal}，也想听听你的考虑。共同目标是{goal}。\n\n"
                "本周{time}方便吗？\n{my_name}"
            ),
            "placeholders": [
                ("peer_name", "对方姓名", ""),
                ("issue", "争议事项", ""),
                ("proposal", "你的提议", ""),
                ("goal", "共同目标", ""),
                ("time", "建议时间", ""),
                ("my_name", "你的名字", ""),
            ],
        },
        {
            "id": "collab_support",
            "name": "寻求上级支持话术",
            "description": "向上级寻求跨部门协调支持",
            "content": (
                "{leader_title}：\n\n"
                "关于{project}，需要向您汇报并请示。\n\n"
                "目前{situation}，已与{peer_dept}沟通，但{blocker}。\n\n"
                "建议{solution}，恳请您{request}。\n\n"
                "如需我提供更多背景，请随时告知。\n{my_name}"
            ),
            "placeholders": [
                ("leader_title", "领导称谓", ""),
                ("project", "项目", ""),
                ("situation", "当前情况", ""),
                ("peer_dept", "对方部门", ""),
                ("blocker", "阻塞点", ""),
                ("solution", "你的建议", ""),
                ("request", "请示事项", ""),
                ("my_name", "你的名字", ""),
            ],
        },
    ],
    "团队管理": [
        {
            "id": "pip_notice",
            "name": "PIP启动通知",
            "description": "绩效改进计划启动通知",
            "content": (
                "## 绩效改进计划（PIP）启动通知\n\n"
                "**员工：** {employee_name}\n"
                "**岗位：** {position}\n"
                "**启动日期：** {start_date}\n"
                "**周期：** {duration}周\n\n"
                "---\n\n"
                "### 改进目标\n{goals}\n\n"
                "### 成功标准\n{metrics}\n\n"
                "### 支持措施\n{support}\n\n"
                "### Check-in 频率\n{frequency}\n\n"
                "---\n"
                "本计划旨在帮助你提升绩效，我们相信通过共同努力可以达成目标。\n"
                "请签字确认：_______________\n\n"
                "**主管：** {manager_name}  **日期：** {date}"
            ),
            "placeholders": [
                ("employee_name", "员工姓名", ""),
                ("position", "岗位", ""),
                ("start_date", "启动日期", ""),
                ("duration", "周期（周）", "8"),
                ("goals", "改进目标", ""),
                ("metrics", "成功标准", ""),
                ("support", "支持措施", ""),
                ("frequency", "Check-in频率", "每周"),
                ("manager_name", "主管姓名", ""),
                ("date", "日期", ""),
            ],
        },
        {
            "id": "performance_feedback",
            "name": "绩效面谈反馈",
            "description": "绩效面谈后的书面反馈",
            "content": (
                "## 绩效面谈反馈记录\n\n"
                "**员工：** {employee_name}\n"
                "**面谈日期：** {meeting_date}\n"
                "**面谈人：** {manager_name}\n\n"
                "---\n\n"
                "### 本期绩效总结\n{summary}\n\n"
                "### 员工自评\n{self_assessment}\n\n"
                "### 主管评价\n{manager_feedback}\n\n"
                "### 双方共识\n{agreements}\n\n"
                "### 下期改进重点\n{improvements}\n\n"
                "### 发展建议\n{development}\n\n"
                "---\n员工签字：___________  主管签字：___________  日期：{date}"
            ),
            "placeholders": [
                ("employee_name", "员工姓名", ""),
                ("meeting_date", "面谈日期", ""),
                ("manager_name", "主管姓名", ""),
                ("summary", "绩效总结", ""),
                ("self_assessment", "员工自评", ""),
                ("manager_feedback", "主管评价", ""),
                ("agreements", "双方共识", ""),
                ("improvements", "改进重点", ""),
                ("development", "发展建议", ""),
                ("date", "日期", ""),
            ],
        },
        {
            # v3.3 新增
            "id": "hiring_request",
            "name": "招聘需求申请",
            "description": "向HR/上级提出的招聘需求（含理由、JD、能力模型）",
            "content": (
                "# 招聘需求申请\n\n"
                "**申请部门：** {department}\n"
                "**申请人：** {requester}（{requester_title}）\n"
                "**申请日期：** {date}\n"
                "**期望到岗时间：** {expected_onboard_date}\n\n"
                "---\n\n"
                "## 一、招聘岗位\n\n"
                "- **岗位名称：** {position_title}\n"
                "- **岗位层级：** {level}\n"
                "- **招聘人数：** {headcount}人\n"
                "- **工作地点：** {location}\n"
                "- **汇报对象：** {report_to}\n\n"
                "## 二、招聘理由\n\n"
                "### 业务背景\n{business_background}\n\n"
                "### 紧迫性\n{urgency_reason}\n\n"
                "### 不招的后果\n{consequence}\n\n"
                "## 三、岗位职责\n{responsibilities}\n\n"
                "## 四、任职要求\n\n"
                "### 必须满足（Hard Requirements）\n{must_have}\n\n"
                "### 加分项（Nice to Have）\n{nice_to_have}\n\n"
                "## 五、能力模型\n\n"
                "| 能力维度 | 期望水平（1-5） | 备注 |\n"
                "|----------|-----------------|------|\n"
                "{capability_table}\n\n"
                "## 六、薪酬范围\n\n"
                "- **预算范围：** {salary_range}\n"
                "- **股票/期权：** {equity}\n"
                "- **其他福利：** {benefits}\n\n"
                "## 七、面试流程建议\n{interview_process}\n\n"
                "## 八、招聘渠道建议\n{recruitment_channels}\n\n"
                "---\n"
                "**审批人意见：**\n\n"
                "_直属上级：____________  日期：_______\n\n"
                "_部门负责人：____________  日期：_______\n\n"
                "_HRBP：____________  日期：_______\n"
            ),
            "placeholders": [
                ("department", "申请部门", "技术部-后端组"),
                ("requester", "申请人", "李四"),
                ("requester_title", "申请人职位", "后端组组长"),
                ("date", "申请日期", datetime.now().strftime("%Y-%m-%d")),
                ("expected_onboard_date", "期望到岗时间", "2026-12-01"),
                ("position_title", "岗位名称", "高级后端工程师"),
                ("level", "岗位层级", "P6"),
                ("headcount", "招聘人数", "2"),
                ("location", "工作地点", "北京/上海"),
                ("report_to", "汇报对象", "后端组组长-李四"),
                ("business_background", "业务背景", "• Q4启动3个新项目，需扩充后端力量\n• 当前团队仅5人，无法支撑并行交付\n• 关键模块Owner存在单点风险"),
                ("urgency_reason", "紧迫性", "• 1名核心工程师已确认下月离职\n• Q4新项目立项已通过，无法延期"),
                ("consequence", "不招的后果", "• Q4项目预计延期2-3个月\n• 现有团队加班严重，离职风险加剧\n• 关键技术债务无法偿还"),
                ("responsibilities", "岗位职责", "• 负责核心交易系统的设计与开发\n• 主导技术方案评审与代码评审\n• 指导初中级工程师成长\n• 推动性能优化与稳定性建设"),
                ("must_have", "必须满足", "• 5年以上后端开发经验\n• 精通Go/Python/Java至少一种\n• 有高并发系统经验（QPS > 5000）\n• 熟悉MySQL/Redis/Kafka等中间件"),
                ("nice_to_have", "加分项", "• 有大型互联网公司经验\n• 主导过开源项目\n• 技术博客/Github活跃"),
                ("capability_table", "能力表格行", "| 编程能力 | 4 | 扎实工程基础 |\n| 系统设计 | 4 | 能独立设计方案 |\n| 沟通协作 | 3 | 跨团队协作 |\n| 学习成长 | 4 | 持续学习新技术 |\n| 业务理解 | 3 | 理解交易场景 |"),
                ("salary_range", "薪酬范围", "月薪25K-40K × 14薪"),
                ("equity", "股票/期权", "视级别授予RSU"),
                ("benefits", "其他福利", "• 五险一金全额缴纳\n• 补充商业医疗\n• 年度体检+旅游\n• 弹性工作时间"),
                ("interview_process", "面试流程", "1. HR初筛（30分钟）\n2. 技术一面（60分钟，编码+系统设计）\n3. 技术二面（60分钟，项目深挖）\n4. 主管面（45分钟，综合素质）\n5. HR面（30分钟，薪酬期望）"),
                ("recruitment_channels", "招聘渠道", "• 内部推荐（设立伯乐奖）\n• 拉勾/Boss直聘\n• 猎头（仅限高级别）\n• 行业技术社区定向挖角"),
            ],
        },
    ],
}


def list_templates(category=None):
    """列出模板（不含完整正文，节省传输量）"""
    cats = [category] if category else TEMPLATE_CATEGORIES
    out = []
    for cat in cats:
        for t in TEMPLATES.get(cat, []):
            out.append({
                "id": t["id"],
                "category": cat,
                "name": t["name"],
                "description": t["description"],
                "placeholders": [
                    (k, label, _resolve_date_default(k, d))
                    for k, label, d in t["placeholders"]
                ],
            })
    return out


def get_template(template_id):
    """获取单个模板的完整内容"""
    for cat, items in TEMPLATES.items():
        for t in items:
            if t["id"] == template_id:
                resolved = {
                    **t,
                    "category": cat,
                    "placeholders": [
                        (k, label, _resolve_date_default(k, d))
                        for k, label, d in t["placeholders"]
                    ]
                }
                return resolved
    return None


def fill_placeholders(content, values):
    """替换 {key} 占位符，未填充的标记为 [TODO: key]"""

    def _replace(m):
        key = m.group(1)
        v = values.get(key)
        if v is None or v == "":
            return f"[TODO: {key}]"
        return str(v)

    return _PLACEHOLDER.sub(_replace, content)


def render(template_id, values=None):
    """根据模板和值生成最终内容"""
    tpl = get_template(template_id)
    if not tpl:
        return {"error": f"未知模板: {template_id}"}
    values = values or {}
    content = fill_placeholders(tpl["content"], values)

    # 统计 TODO 数（用于提示用户补全）
    todo_count = content.count("[TODO: ")
    return {
        "template_id": template_id,
        "template_name": tpl["name"],
        "category": tpl["category"],
        "content": content,
        "todo_count": todo_count,
        "is_complete": todo_count == 0,
        "missing_placeholders": [k for k, _, _ in tpl["placeholders"] if k not in values or values.get(k) is None or values.get(k) == ""],
    }


def render_brief(template_id, values=None):
    """render() 的简化版本，直接返回内容字符串"""
    r = render(template_id, values)
    return r.get("content", r.get("error", ""))


def suggest_for_scenario(scenario):
    """根据场景关键词推荐模板"""
    s = scenario.lower()
    keywords = {
        "邮件回复": ["邮件", "回复", "email", "mail"],
        "周报": ["周报", "weekly", "本周"],
        "月报": ["月报", "monthly", "本月"],
        "1对1谈话": ["1对1", "one-on-one", "谈话", "沟通"],
        "会议纪要": ["会议", "纪要", "minutes", "meeting"],
        "通知公告": ["通知", "公告", "announcement"],
    }
    for cat, kws in keywords.items():
        if any(k in s for k in kws):
            return list_templates(cat)
    return list_templates()


def list_categories():
    """返回所有分类"""
    return list(TEMPLATE_CATEGORIES)
