#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# v3.1: 禁止 .pyc 生成（避免二进制文件上传被拒）
import sys as _sys
_sys.dont_write_bytecode = True
"""
中层领导工作助理 MCP Server
通过MCP协议暴露员工管理、任务管理、日历、日志、报表等工具。
"""
import json
import sys
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("mcp-server")

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from scripts.models import init_db
from scripts.employee_manager import EmployeeManager
from scripts.task_manager import TaskManager
from scripts.log_manager import LogManager
from scripts.calendar_manager import CalendarManager
from scripts.report_generator import ReportGenerator
from scripts.ppt_generator import PPTGenerator
from scripts.email_processor import EmailProcessor
from scripts.evolution import EvolutionEngine
from scripts.one_on_one import OneOnOneManager
from scripts.okr_manager import OKRManager
from scripts.dashboard import Dashboard
from scripts.search_engine import SearchEngine
from scripts.content_writer import (list_templates as cw_list_templates, get_template as cw_get_template, render as cw_render)

from scripts.export_manager import export_employees, export_tasks, export_logs, export_all
from scripts.task_templates import list_templates as tt_list, apply_template as tt_apply
from scripts.models import backup_db, restore_db, list_backups
from scripts.tencent_meeting import MeetingManager
# v3.0 新模块
from scripts.team_building import TeamBuildingManager
from scripts.training_manager import TrainingManager
from scripts.talent_review import TalentReviewManager
from scripts.turnover_alert import TurnoverAlertManager
from scripts.pip_manager import PIPManager
from scripts.collab_manager import CollabManager
from scripts.communication_kit import CommunicationKitManager
from scripts.stakeholder_manager import StakeholderManager
from scripts.team_analytics import TeamAnalyticsManager
from scripts.chart_engine import ChartEngine
from scripts.postcheck import postcheck_report

# init_db 在 main() 中调用，避免被 import 时副作用
emp_mgr = EmployeeManager()
task_mgr = TaskManager()
log_mgr = LogManager()
cal_mgr = CalendarManager()
report_gen = ReportGenerator()
ppt_gen = PPTGenerator()
email_proc = EmailProcessor()
evolution = EvolutionEngine()
oonone_mgr = OneOnOneManager()
okr_mgr = OKRManager()
dashboard = Dashboard()
search_engine = SearchEngine()
meeting_mgr = MeetingManager()
# v3.0 新 Manager 实例化
team_bldg_mgr = TeamBuildingManager()
training_mgr = TrainingManager()
talent_mgr = TalentReviewManager()
turnover_mgr = TurnoverAlertManager()
pip_mgr = PIPManager()
collab_mgr = CollabManager()
comm_kit_mgr = CommunicationKitManager()
stakeholder_mgr = StakeholderManager()
analytics_mgr = TeamAnalyticsManager()
chart_engine = ChartEngine()

# MCP协议实现
def handle_request(req):
    method = req.get("method")
    params = req.get("params", {})
    req_id = req.get("id")

    if method == "initialize":
        return {
            "jsonrpc": "2.0", "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "mid-leader-assistant", "version": "3.5.0"}
            }
        }
    elif method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    elif method == "tools/call":
        name = params.get("name")
        args = params.get("arguments", {})
        try:
            handler = CALL_MAP.get(name)
            if handler is None:
                return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"未知工具: {name}"}}
            result = handler(args)
            return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False, indent=2)}]}}
        except Exception as e:
            return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": f"错误: {str(e)}"}], "isError": True}}
    elif method == "notifications/initialized":
        return None
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"未知方法: {method}"}}

# 工具定义
TOOLS = [
    {"name": "add_employee", "description": "添加员工", "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}, "email": {"type": "string"}, "phone": {"type": "string"}, "department": {"type": "string"}, "position": {"type": "string"}, "work_content": {"type": "string"}, "group_name": {"type": "string"}}, "required": ["name"]}},
    {"name": "list_employees", "description": "列出所有员工", "inputSchema": {"type": "object", "properties": {"group_name": {"type": "string"}}}},
    {"name": "search_employee", "description": "搜索员工", "inputSchema": {"type": "object", "properties": {"keyword": {"type": "string"}}, "required": ["keyword"]}},
    {"name": "import_employees_text", "description": "从文本导入员工信息", "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}},
    {"name": "create_task", "description": "创建任务", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "description": {"type": "string"}, "assignee_id": {"type": "integer"}, "priority": {"type": "string", "enum": ["low", "normal", "high", "urgent"]}, "deadline": {"type": "string"}}, "required": ["title"]}},
    {"name": "list_tasks", "description": "列出任务", "inputSchema": {"type": "object", "properties": {"status": {"type": "string"}, "assignee_id": {"type": "integer"}}}},
    {"name": "update_task_status", "description": "更新任务状态", "inputSchema": {"type": "object", "properties": {"task_id": {"type": "integer"}, "status": {"type": "string"}}, "required": ["task_id", "status"]}},
    {"name": "get_team_summary", "description": "获取团队工作汇总", "inputSchema": {"type": "object", "properties": {"days": {"type": "integer"}}}},
    {"name": "add_log", "description": "记录工作日志", "inputSchema": {"type": "object", "properties": {"content": {"type": "string"}, "log_date": {"type": "string"}, "category": {"type": "string"}}, "required": ["content"]}},
    {"name": "get_logs", "description": "获取工作日志", "inputSchema": {"type": "object", "properties": {"start_date": {"type": "string"}, "end_date": {"type": "string"}, "limit": {"type": "integer"}}}},
    {"name": "add_calendar_event", "description": "添加日历事件", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "event_date": {"type": "string"}, "event_type": {"type": "string"}, "description": {"type": "string"}, "reminder_days": {"type": "integer", "default": 1, "description": "提前几天提醒"}}, "required": ["title", "event_date"]}},
    {"name": "get_reminders", "description": "获取近期提醒", "inputSchema": {"type": "object", "properties": {"days": {"type": "integer"}}}},
    {"name": "parse_email", "description": "解析邮件内容，提取行动项和时间节点", "inputSchema": {"type": "object", "properties": {"subject": {"type": "string"}, "sender": {"type": "string"}, "content": {"type": "string"}}, "required": ["content"]}},
    {"name": "generate_report", "description": "生成汇报材料（周报/月报/季度汇报）", "inputSchema": {"type": "object", "properties": {"report_type": {"type": "string", "enum": ["weekly", "monthly", "quarterly"]}}, "required": ["report_type"]}},
    {"name": "generate_ppt", "description": "生成PPT演示文稿", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "report_type": {"type": "string", "enum": ["weekly", "monthly", "quarterly"]}, "template": {"type": "string"}}, "required": ["title"]}},
    {"name": "launch_web_ui", "description": "启动Web可视化仪表盘", "inputSchema": {"type": "object", "properties": {"port": {"type": "integer"}}}},
    {"name": "update_task", "description": "更新任务（标题/描述/截止日/优先级/状态）", "inputSchema": {"type": "object", "properties": {"task_id": {"type": "integer"}, "title": {"type": "string"}, "description": {"type": "string"}, "deadline": {"type": "string"}, "priority": {"type": "string", "enum": ["low", "normal", "high", "urgent"]}, "status": {"type": "string", "enum": ["pending", "in_progress", "completed", "overdue", "cancelled"]}, "assignee_id": {"type": "integer"}}, "required": ["task_id"]}},
    {"name": "delete_task", "description": "删除任务", "inputSchema": {"type": "object", "properties": {"task_id": {"type": "integer"}}, "required": ["task_id"]}},
    {"name": "calendar_from_email", "description": "从邮件正文提取时间节点并创建日历事件", "inputSchema": {"type": "object", "properties": {"subject": {"type": "string"}, "content": {"type": "string"}}, "required": ["content"]}},
    {"name": "add_one_on_one", "description": "记录1对1谈话", "inputSchema": {"type": "object", "properties": {"employee_id": {"type": "integer"}, "content": {"type": "string"}, "meeting_date": {"type": "string"}, "mood": {"type": "string", "enum": ["great", "good", "neutral", "concerned", "bad"]}, "rating": {"type": "integer", "minimum": 1, "maximum": 5}, "action_items": {"type": "array", "items": {"type": "string"}}}, "required": ["employee_id", "content"]}},
    {"name": "list_one_on_one", "description": "列出1对1谈话记录", "inputSchema": {"type": "object", "properties": {"employee_id": {"type": "integer"}, "limit": {"type": "integer"}}}},
    {"name": "set_evolution_template", "description": "设置用户偏好的PPT模板（business/modern/minimal/tech）", "inputSchema": {"type": "object", "properties": {"template": {"type": "string", "enum": ["business", "modern", "minimal", "tech"]}}, "required": ["template"]}},
    {"name": "list_content_templates", "description": "列出可用的内容撰写模板（邮件/周报/月报/1对1/会议纪要/通知）", "inputSchema": {"type": "object", "properties": {"category": {"type": "string"}}}},
    {"name": "render_content_template", "description": "用给定值渲染内容模板", "inputSchema": {"type": "object", "properties": {"template_id": {"type": "string"}, "values": {"type": "object"}}, "required": ["template_id"]}},
    {"name": "get_employee_profile", "description": "获取员工完整画像", "inputSchema": {"type": "object", "properties": {"employee_id": {"type": "integer"}, "days": {"type": "integer"}}, "required": ["employee_id"]}},
    {"name": "get_log_trends", "description": "日志趋势数据（按日/按周）", "inputSchema": {"type": "object", "properties": {"granularity": {"type": "string", "enum": ["daily", "weekly"]}, "period": {"type": "integer"}}}},
    {"name": "generate_team_overview_ppt", "description": "一键生成团队工作概览PPT", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "template": {"type": "string"}, "author": {"type": "string"}}}},
    # OKR/目标管理 (v1.2)
    {"name": "create_okr", "description": "创建OKR目标", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "description": {"type": "string"}, "owner_id": {"type": "integer"}, "quarter": {"type": "string"}, "year": {"type": "integer"}}, "required": ["title"]}},
    {"name": "add_key_result", "description": "为OKR添加关键结果", "inputSchema": {"type": "object", "properties": {"okr_id": {"type": "integer"}, "title": {"type": "string"}, "target_value": {"type": "number"}, "current_value": {"type": "number"}, "unit": {"type": "string"}}, "required": ["okr_id", "title"]}},
    {"name": "list_okrs", "description": "列出OKR目标", "inputSchema": {"type": "object", "properties": {"quarter": {"type": "string"}, "year": {"type": "integer"}, "owner_id": {"type": "integer"}}}},
    {"name": "update_okr_progress", "description": "更新OKR进度", "inputSchema": {"type": "object", "properties": {"okr_id": {"type": "integer"}, "progress": {"type": "number"}}, "required": ["okr_id", "progress"]}},
    {"name": "get_okr_summary", "description": "获取季度OKR汇总", "inputSchema": {"type": "object", "properties": {"quarter": {"type": "string"}, "year": {"type": "integer"}}}},
    # Dashboard (v1.3)
    {"name": "get_dashboard_overview", "description": "获取团队仪表盘总览（团队规模、活跃任务、完成率、近期事件、近期日志）", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "get_team_health", "description": "获取团队健康度指标（平均完成时间、逾期率、1对1频率）", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "get_alerts", "description": "获取告警信息（逾期任务、3天内截止、无近期1对1）", "inputSchema": {"type": "object", "properties": {}}},
    # Search (v1.3)
    {"name": "global_search", "description": "全局搜索：跨任务、日志、员工、会议、邮件搜索", "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
    # Task batch & dependencies (v1.3)
    {"name": "batch_create_tasks", "description": "批量创建任务", "inputSchema": {"type": "object", "properties": {"tasks": {"type": "array", "items": {"type": "object", "properties": {"title": {"type": "string"}, "description": {"type": "string"}, "assignee_id": {"type": "integer"}, "priority": {"type": "string"}, "deadline": {"type": "string"}}}}}, "required": ["tasks"]}},
    {"name": "add_task_dependency", "description": "添加任务依赖（被另一个任务阻塞）", "inputSchema": {"type": "object", "properties": {"task_id": {"type": "integer"}, "blocked_by_task_id": {"type": "integer"}}, "required": ["task_id", "blocked_by_task_id"]}},
    {"name": "get_blocked_tasks", "description": "获取被阻塞的任务列表", "inputSchema": {"type": "object", "properties": {}}},
    # Performance (v1.3)
    {"name": "get_performance_score", "description": "获取员工绩效评分", "inputSchema": {"type": "object", "properties": {"employee_id": {"type": "integer"}, "days": {"type": "integer"}}, "required": ["employee_id"]}},
    {"name": "get_team_ranking", "description": "获取团队绩效排名", "inputSchema": {"type": "object", "properties": {"days": {"type": "integer"}}}},
    {"name": "get_weekly_digest", "description": "生成一周活动摘要", "inputSchema": {"type": "object", "properties": {"week_offset": {"type": "integer"}}}},
    {"name": "export_employees", "description": "导出员工列表为Excel", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "export_tasks", "description": "导出任务列表为Excel", "inputSchema": {"type": "object", "properties": {"status": {"type": "string"}, "assignee_id": {"type": "integer"}}}},
    {"name": "export_logs", "description": "导出工作日志为Excel", "inputSchema": {"type": "object", "properties": {"start_date": {"type": "string"}, "end_date": {"type": "string"}}}},
    {"name": "export_all", "description": "导出所有数据到一个Excel文件（多sheet）", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "backup_db", "description": "备份数据库", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "restore_db", "description": "从备份恢复数据库", "inputSchema": {"type": "object", "properties": {"backup_path": {"type": "string"}}, "required": ["backup_path"]}},
    {"name": "list_backups", "description": "列出所有备份文件", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "list_task_templates", "description": "列出所有任务模板", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "apply_task_template", "description": "根据模板批量创建任务", "inputSchema": {"type": "object", "properties": {"template_id": {"type": "string"}, "assignee_id": {"type": "integer"}, "deadline_offset_days": {"type": "integer"}}, "required": ["template_id"]}},
    # 腾讯会议集成 (v1.5) - 18个
    {"name": "configure_tencent_meeting", "description": "配置腾讯会议开放平台应用凭证（secret_id/secret_key/admin_userid 等），写入 data/tencent_config.json", "inputSchema": {"type": "object", "properties": {"app_id": {"type": "string"}, "secret_id": {"type": "string"}, "secret_key": {"type": "string"}, "sdk_id": {"type": "string"}, "admin_userid": {"type": "string"}, "base_url": {"type": "string"}}, "required": ["secret_id", "secret_key", "admin_userid"]}},
    {"name": "get_tencent_meeting_config", "description": "查看腾讯会议配置状态（api/manual 模式）", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "book_tencent_meeting", "description": "预定腾讯会议（通用）。未配置凭证时走记录模式", "inputSchema": {"type": "object", "properties": {"topic": {"type": "string"}, "meeting_type": {"type": "string", "enum": ["work_assignment", "employee_report", "company", "department"]}, "start_time": {"type": "string", "description": "YYYY-MM-DD HH:MM"}, "duration": {"type": "integer", "description": "会议时长(分钟)"}, "attendee_ids": {"type": "array", "items": {"type": "integer"}}, "agenda": {"type": "string"}, "host_name": {"type": "string"}, "host_id": {"type": "integer"}}, "required": ["topic", "meeting_type"]}},
    {"name": "book_work_assignment_meeting", "description": "一键预定工作布置会议（中层领导向员工布置工作）", "inputSchema": {"type": "object", "properties": {"topic": {"type": "string"}, "start_time": {"type": "string"}, "duration": {"type": "integer"}, "attendee_ids": {"type": "array", "items": {"type": "integer"}}, "agenda": {"type": "string"}, "host_name": {"type": "string"}}, "required": ["topic", "start_time", "attendee_ids"]}},
    {"name": "book_employee_report_meeting", "description": "预定员工向部门总汇报的腾讯会议", "inputSchema": {"type": "object", "properties": {"employee_id": {"type": "integer"}, "start_time": {"type": "string"}, "duration": {"type": "integer"}, "host_name": {"type": "string"}}, "required": ["employee_id"]}},
    {"name": "list_tencent_meetings", "description": "列出腾讯会议记录", "inputSchema": {"type": "object", "properties": {"meeting_type": {"type": "string"}, "status": {"type": "string"}, "limit": {"type": "integer"}}}},
    {"name": "get_meeting_detail", "description": "获取腾讯会议详情", "inputSchema": {"type": "object", "properties": {"meeting_id": {"type": "integer"}}, "required": ["meeting_id"]}},
    {"name": "update_meeting_status", "description": "更新会议状态（scheduled/in_progress/ended/cancelled）", "inputSchema": {"type": "object", "properties": {"meeting_id": {"type": "integer"}, "status": {"type": "string"}}, "required": ["meeting_id", "status"]}},
    {"name": "import_meeting_transcript", "description": "导入会议转写文本（记录模式或手动粘贴）", "inputSchema": {"type": "object", "properties": {"meeting_id": {"type": "integer"}, "transcript": {"type": "string"}}, "required": ["meeting_id", "transcript"]}},
    {"name": "fetch_meeting_transcript", "description": "从腾讯会议 API 拉取转写并入库（仅 api 模式）", "inputSchema": {"type": "object", "properties": {"meeting_id": {"type": "integer"}}, "required": ["meeting_id"]}},
    {"name": "generate_meeting_minutes", "description": "根据会议转写生成会议纪要(Markdown/Word/PPT)，默认md纯文本便于上传分享，可选自动建任务与日历", "inputSchema": {"type": "object", "properties": {"meeting_id": {"type": "integer"}, "fmt": {"type": "string", "enum": ["md", "word", "ppt"]}, "auto_create_tasks": {"type": "boolean"}, "template": {"type": "string"}}, "required": ["meeting_id"]}},
    {"name": "distribute_meeting_minutes", "description": "分发会议纪要给全员/指定人员/分组（生成文档+记录分发+草拟通知，不实际发送）", "inputSchema": {"type": "object", "properties": {"meeting_id": {"type": "integer"}, "recipient_type": {"type": "string", "enum": ["all", "specific", "group"]}, "recipient_ids": {"type": "array", "items": {"type": "integer"}}, "group_name": {"type": "string"}, "doc_format": {"type": "string", "enum": ["md", "word", "ppt"]}}, "required": ["meeting_id"]}},
    {"name": "generate_employee_report_doc", "description": "员工汇报会议结束后生成汇报(Markdown/Word/PPT，默认md)，按部门总要求", "inputSchema": {"type": "object", "properties": {"meeting_id": {"type": "integer"}, "fmt": {"type": "string", "enum": ["md", "word", "ppt"]}, "template": {"type": "string"}}, "required": ["meeting_id"]}},
    {"name": "generate_department_report", "description": "基于公司腾讯会议要求生成部门汇报(Markdown/Word/PPT)，默认md纯文本便于上传分享", "inputSchema": {"type": "object", "properties": {"company_meeting_id": {"type": "integer"}, "fmt": {"type": "string", "enum": ["md", "word", "ppt"]}, "title": {"type": "string"}, "template": {"type": "string"}}, "required": ["company_meeting_id"]}},
    {"name": "generate_department_report_ppt", "description": "基于公司腾讯会议要求生成部门汇报 PPT（等价 generate_department_report fmt=ppt）", "inputSchema": {"type": "object", "properties": {"company_meeting_id": {"type": "integer"}, "title": {"type": "string"}, "template": {"type": "string"}}, "required": ["company_meeting_id"]}},
    {"name": "generate_department_report_word", "description": "基于公司腾讯会议要求生成部门工作汇报 Word（等价 generate_department_report fmt=word）", "inputSchema": {"type": "object", "properties": {"company_meeting_id": {"type": "integer"}, "title": {"type": "string"}}, "required": ["company_meeting_id"]}},
    {"name": "generate_work_calendar_from_meeting", "description": "从会议纪要/转写抽取行动项与时间节点，批量生成工作日历事件", "inputSchema": {"type": "object", "properties": {"meeting_id": {"type": "integer"}}, "required": ["meeting_id"]}},
    {"name": "get_meeting_reminders", "description": "获取近期会议相关提醒（含循环规则）", "inputSchema": {"type": "object", "properties": {"days": {"type": "integer"}}}},
    # 腾讯会议纪要纯文本查阅（v1.5.1 — 解决二进制文件无法读取问题）
    {"name": "read_meeting_minutes", "description": "以纯文本读取会议纪要内容（无需下载文件，直接返回Markdown文本）", "inputSchema": {"type": "object", "properties": {"meeting_id": {"type": "integer"}}, "required": ["meeting_id"]}},
    {"name": "get_meeting_full_content", "description": "获取会议全部文本内容（转写+纪要），纯文本返回", "inputSchema": {"type": "object", "properties": {"meeting_id": {"type": "integer"}}, "required": ["meeting_id"]}},
    {"name": "read_document_text", "description": "读取任意已生成文档的文本内容（Word/PPT的Markdown源，无需下载二进制文件）", "inputSchema": {"type": "object", "properties": {"meeting_id": {"type": "integer"}, "doc_type": {"type": "string", "enum": ["minutes", "employee_report", "department_report"]}}, "required": ["meeting_id"]}},
    # ============= v3.0 人员管理强化 =============
    # 团队建设 (6个)
    {"name": "create_team_activity", "description": "创建团建活动（主题/预算/参与人）", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "activity_date": {"type": "string"}, "activity_type": {"type": "string"}, "budget": {"type": "number"}, "location": {"type": "string"}, "participant_ids": {"type": "array", "items": {"type": "integer"}}, "description": {"type": "string"}}, "required": ["title", "activity_date"]}},
    {"name": "list_team_activities", "description": "列出团建活动", "inputSchema": {"type": "object", "properties": {"status": {"type": "string"}, "limit": {"type": "integer"}}}},
    {"name": "add_mood_survey", "description": "记录团队士气/满意度调研（打分1-5）", "inputSchema": {"type": "object", "properties": {"survey_date": {"type": "string"}, "score": {"type": "number"}, "survey_type": {"type": "string", "enum": ["mood", "engagement"], "description": "mood=士气(1-5)，engagement=eNPS(0-10)"}, "employee_id": {"type": "integer"}, "comment": {"type": "string"}, "is_anonymous": {"type": "boolean"}}, "required": ["survey_date", "score"]}},
    {"name": "get_mood_trend", "description": "获取团队士气趋势", "inputSchema": {"type": "object", "properties": {"days": {"type": "integer"}, "survey_type": {"type": "string"}}}},
    {"name": "add_engagement_survey", "description": "记录季度敬业度调研（eNPS 0-10分）", "inputSchema": {"type": "object", "properties": {"survey_date": {"type": "string"}, "employee_id": {"type": "integer"}, "nps_score": {"type": "integer"}, "comment": {"type": "string"}}, "required": ["survey_date", "employee_id", "nps_score"]}},
    {"name": "get_team_building_summary", "description": "获取团队建设综合汇总", "inputSchema": {"type": "object", "properties": {}}},
    # 人员培养 (4个)
    {"name": "create_training", "description": "创建培训计划", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "employee_id": {"type": "integer"}, "course_name": {"type": "string"}, "instructor": {"type": "string"}, "start_date": {"type": "string"}, "end_date": {"type": "string"}, "cost": {"type": "number"}}, "required": ["title", "employee_id", "course_name"]}},
    {"name": "list_trainings", "description": "列出培训计划", "inputSchema": {"type": "object", "properties": {"employee_id": {"type": "integer"}, "status": {"type": "string"}}}},
    {"name": "set_skill", "description": "设置/更新员工技能评级（1-5级）", "inputSchema": {"type": "object", "properties": {"employee_id": {"type": "integer"}, "skill_name": {"type": "string"}, "level": {"type": "integer"}, "target_level": {"type": "integer"}}, "required": ["employee_id", "skill_name", "level"]}},
    {"name": "get_skill_gaps", "description": "分析技能差距（当前<目标）", "inputSchema": {"type": "object", "properties": {"employee_id": {"type": "integer"}}}},
    # 人才盘点 (3个)
    {"name": "create_talent_review", "description": "创建人才盘点记录（绩效×潜力九宫格）", "inputSchema": {"type": "object", "properties": {"employee_id": {"type": "integer"}, "review_period": {"type": "string"}, "performance_score": {"type": "number"}, "potential_score": {"type": "number"}, "strengths": {"type": "string"}, "improvement_areas": {"type": "string"}}, "required": ["employee_id", "performance_score", "potential_score"]}},
    {"name": "get_nine_box", "description": "获取九宫格人才分布", "inputSchema": {"type": "object", "properties": {"period": {"type": "string"}}}},
    {"name": "get_high_potential_pool", "description": "获取高潜人才池", "inputSchema": {"type": "object", "properties": {}}},
    # 离职预警 (2个)
    {"name": "assess_turnover_risk", "description": "评估员工离职风险（多维度信号）", "inputSchema": {"type": "object", "properties": {"employee_id": {"type": "integer"}}, "required": ["employee_id"]}},
    {"name": "assess_team_turnover", "description": "评估整个团队的离职风险", "inputSchema": {"type": "object", "properties": {}}},
    # PIP (3个)
    {"name": "create_pip", "description": "创建绩效改进计划(PIP)", "inputSchema": {"type": "object", "properties": {"employee_id": {"type": "integer"}, "improvement_goals": {"type": "string"}, "duration_weeks": {"type": "integer"}, "success_metrics": {"type": "string"}, "checkin_frequency": {"type": "string"}, "support_measures": {"type": "string"}}, "required": ["employee_id", "improvement_goals"]}},
    {"name": "add_pip_checkin", "description": "添加PIP check-in记录", "inputSchema": {"type": "object", "properties": {"pip_id": {"type": "integer"}, "note": {"type": "string"}}, "required": ["pip_id", "note"]}},
    {"name": "complete_pip", "description": "结束PIP（achieved/not_achieved/extended）", "inputSchema": {"type": "object", "properties": {"pip_id": {"type": "integer"}, "outcome": {"type": "string", "enum": ["achieved", "not_achieved", "extended"]}, "summary": {"type": "string"}}, "required": ["pip_id", "outcome"]}},
    # ============= v3.0 跨部门协作 =============
    # 协作项目 (4个)
    {"name": "create_collab_project", "description": "创建跨部门协作项目", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "my_department": {"type": "string"}, "partner_department": {"type": "string"}, "my_lead": {"type": "string"}, "partner_lead": {"type": "string"}, "sla_days": {"type": "integer"}, "description": {"type": "string"}}, "required": ["title"]}},
    {"name": "list_collab_projects", "description": "列出跨部门协作项目", "inputSchema": {"type": "object", "properties": {"status": {"type": "string"}, "partner_department": {"type": "string"}}}},
    {"name": "create_collab_request", "description": "创建跨部门协作请求（资源协调/进度催办/信息共享等）", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "to_department": {"type": "string"}, "request_type": {"type": "string", "enum": ["resource", "urgency", "info", "approval", "support", "feedback"]}, "content": {"type": "string"}, "priority": {"type": "string"}, "due_date": {"type": "string"}}, "required": ["title", "to_department"]}},
    {"name": "respond_collab_request", "description": "响应跨部门协作请求", "inputSchema": {"type": "object", "properties": {"request_id": {"type": "integer"}, "response": {"type": "string"}, "new_status": {"type": "string"}}, "required": ["request_id", "response"]}},
    # 沟通话术库 (3个)
    {"name": "list_communication_scripts", "description": "列出沟通话术模板（按场景/对象）", "inputSchema": {"type": "object", "properties": {"scenario": {"type": "string"}, "target_audience": {"type": "string"}}}},
    {"name": "render_communication_script", "description": "渲染沟通话术模板（填充占位符）", "inputSchema": {"type": "object", "properties": {"script_id": {"type": "integer"}, "values": {"type": "object"}}, "required": ["script_id"]}},
    {"name": "search_communication_scripts", "description": "搜索沟通话术", "inputSchema": {"type": "object", "properties": {"keyword": {"type": "string"}}, "required": ["keyword"]}},
    # 利益相关方 (2个)
    {"name": "add_stakeholder", "description": "添加利益相关方（权力×利益四象限）", "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}, "role": {"type": "string"}, "department": {"type": "string"}, "influence_level": {"type": "string", "enum": ["high", "medium", "low"]}, "interest_level": {"type": "string", "enum": ["high", "medium", "low"]}, "communication_freq": {"type": "string"}}, "required": ["name"]}},
    {"name": "get_stakeholder_map", "description": "获取利益相关方四象限地图", "inputSchema": {"type": "object", "properties": {}}},
    # ============= v3.0 团队分析 =============
    {"name": "analyze_workload_balance", "description": "分析团队工作负荷均衡度（超载/空闲识别+再平衡建议）", "inputSchema": {"type": "object", "properties": {"days": {"type": "integer"}}}},
    {"name": "analyze_mood_trend", "description": "分析员工情绪趋势（基于1对1数据）", "inputSchema": {"type": "object", "properties": {"employee_id": {"type": "integer"}, "days": {"type": "integer"}}}},
    {"name": "analyze_collaboration_network", "description": "分析协作网络（信息孤岛/核心枢纽识别）", "inputSchema": {"type": "object", "properties": {"days": {"type": "integer"}}}},
    {"name": "analyze_efficiency", "description": "分析团队人效（排名+效率分）", "inputSchema": {"type": "object", "properties": {"days": {"type": "integer"}}}},
    # ============= v3.0 汇报提炼 + 图表 + 校验 =============
    {"name": "extract_highlights", "description": "从数据自动提炼业绩亮点（带数字支撑）", "inputSchema": {"type": "object", "properties": {"days": {"type": "integer"}}}},
    {"name": "extract_risks", "description": "从数据自动提炼风险预警", "inputSchema": {"type": "object", "properties": {"days": {"type": "integer"}}}},
    {"name": "generate_chart", "description": "生成图表PNG（bar/line/pie/radar/heatmap/combo，支持中文字体）", "inputSchema": {"type": "object", "properties": {"chart_type": {"type": "string", "enum": ["bar", "line", "pie", "radar", "heatmap", "combo"]}, "title": {"type": "string"}, "labels": {"type": "array"}, "values": {"type": "array"}, "series": {"type": "object"}, "palette": {"type": "string"}, "unit": {"type": "string"}}, "required": ["chart_type", "title", "labels"]}},
    {"name": "postcheck_report", "description": "对报告文件运行后置校验（字体/表格/占位符/图表字体）", "inputSchema": {"type": "object", "properties": {"file_path": {"type": "string"}, "extra_warnings": {"type": "array", "items": {"type": "string"}}}, "required": ["file_path"]}},
    # ============= v3.3 新增工具（7个）=============
    {"name": "cancel_tencent_meeting", "description": "取消腾讯会议（同步本地状态为cancelled，可选记录原因；api模式会远程取消并关闭关联日历事件）", "inputSchema": {"type": "object", "properties": {"meeting_id": {"type": "integer"}, "reason": {"type": "string", "description": "取消原因"}}, "required": ["meeting_id"]}},
    {"name": "delete_meeting", "description": "删除会议本地记录（不调远程API；适合清理重复预定/测试占位）", "inputSchema": {"type": "object", "properties": {"meeting_id": {"type": "integer"}}, "required": ["meeting_id"]}},
    {"name": "prepare_meeting_brief", "description": "会前简报生成：参会人画像 + 历史会议 + 关联任务 + 准备清单", "inputSchema": {"type": "object", "properties": {"meeting_id": {"type": "integer"}}, "required": ["meeting_id"]}},
    {"name": "search_logs", "description": "按关键词全文搜索工作日志", "inputSchema": {"type": "object", "properties": {"keyword": {"type": "string"}}, "required": ["keyword"]}},
    {"name": "list_logs", "description": "列出工作日志（支持按日期/分类/员工ID过滤）", "inputSchema": {"type": "object", "properties": {"start_date": {"type": "string"}, "end_date": {"type": "string"}, "category": {"type": "string"}, "employee_id": {"type": "integer"}, "limit": {"type": "integer"}}}},
    {"name": "update_calendar_event", "description": "更新日历事件（标题/描述/日期/类型/提醒天数）", "inputSchema": {"type": "object", "properties": {"event_id": {"type": "integer"}, "title": {"type": "string"}, "description": {"type": "string"}, "event_date": {"type": "string"}, "event_type": {"type": "string"}, "reminder_days": {"type": "integer"}}, "required": ["event_id"]}},
    {"name": "get_task", "description": "获取单个任务的完整详情", "inputSchema": {"type": "object", "properties": {"task_id": {"type": "integer"}}, "required": ["task_id"]}},
]

# 工具调用映射
CALL_MAP = {
    "add_employee": lambda a: emp_mgr.add_employee(a["name"], a.get("email",""), a.get("phone",""), a.get("department",""), a.get("position",""), a.get("work_content",""), a.get("group_name","默认组")),
    "list_employees": lambda a: emp_mgr.list_employees(a.get("group_name")),
    "search_employee": lambda a: emp_mgr.search_employee(a["keyword"]),
    "import_employees_text": lambda a: emp_mgr.import_from_text(a["text"]),
    "create_task": lambda a: task_mgr.create_task(a["title"], a.get("description",""), a.get("assignee_id"), a.get("priority","normal"), a.get("deadline")),
    "list_tasks": lambda a: task_mgr.list_tasks(a.get("status"), a.get("assignee_id")),
    "update_task_status": lambda a: task_mgr.update_status(a["task_id"], a["status"]),
    "get_team_summary": lambda a: task_mgr.get_team_summary(a.get("days", 7)),
    "add_log": lambda a: log_mgr.add_log(a["content"], a.get("log_date"), a.get("category","日常")),
    "get_logs": lambda a: log_mgr.get_logs(a.get("start_date"), a.get("end_date"), limit=a.get("limit", 50)),
    "add_calendar_event": lambda a: cal_mgr.add_event(a["title"], a["event_date"], a.get("description",""), event_type=a.get("event_type","会议"), reminder_days=a.get("reminder_days", 1)),
    "get_reminders": lambda a: cal_mgr.get_reminders(a.get("days", 3)),
    "parse_email": lambda a: email_proc.parse_email(a.get("subject",""), a.get("sender",""), a["content"]),
    "generate_report": lambda a: _safe_generate_report(a),
    "generate_ppt": lambda a: _safe_generate_ppt(a),
    "launch_web_ui": lambda a: _launch_web(a.get("port", 5003)),
    "update_task": lambda a: task_mgr.update_task(a["task_id"], **{k: v for k, v in a.items() if k != "task_id"}),
    "delete_task": lambda a: task_mgr.delete_task(a["task_id"]),
    "calendar_from_email": lambda a: {"events": cal_mgr.parse_email_to_events(a["content"], a.get("subject", ""))},
    "add_one_on_one": lambda a: {"id": oonone_mgr.add_record(
        employee_id=a["employee_id"], content=a["content"],
        meeting_date=a.get("meeting_date"), mood=a.get("mood", "neutral"),
        action_items=a.get("action_items"), rating=a.get("rating"))},
    "list_one_on_one": lambda a: oonone_mgr.list_records(a.get("employee_id"), limit=a.get("limit", 50)),
    "set_evolution_template": lambda a: (evolution.set_preferred_template(a["template"]), {"template": a["template"]})[1],
    "list_content_templates": lambda a: cw_list_templates(a.get("category")),
    "render_content_template": lambda a: cw_render(a["template_id"], a.get("values") or {}),
    "get_employee_profile": lambda a: emp_mgr.get_employee_profile(a["employee_id"], a.get("days", 30)),
    "get_log_trends": lambda a: log_mgr.get_daily_counts(a.get("period", 30)) if a.get("granularity", "daily") == "daily" else log_mgr.get_weekly_counts(a.get("period", 12)),
    "generate_team_overview_ppt": lambda a: ppt_gen.generate_team_overview_ppt(a.get("title", "团队工作概览"), a.get("template") or evolution.get_preferred_template(), a.get("author")),
    # OKR/目标管理 (v1.2)
    "create_okr": lambda a: {"id": okr_mgr.create_okr(a["title"], a.get("description",""), a.get("owner_id"), a.get("quarter"), a.get("year"))},
    "add_key_result": lambda a: {"id": okr_mgr.add_key_result(a["okr_id"], a["title"], a.get("target_value",100), a.get("unit","%"), a.get("current_value",0))},
    "list_okrs": lambda a: okr_mgr.list_okrs(a.get("quarter"), a.get("year"), a.get("owner_id")),
    "update_okr_progress": lambda a: okr_mgr.update_progress(a["okr_id"], a["progress"]),
    "get_okr_summary": lambda a: okr_mgr.get_quarter_summary(a.get("quarter"), a.get("year")),
    # Dashboard & Search (v1.3)
    "get_dashboard_overview": lambda a: dashboard.get_overview(),
    "get_team_health": lambda a: dashboard.get_team_health(),
    "get_alerts": lambda a: dashboard.get_alerts(),
    "global_search": lambda a: search_engine.search(a["query"]),
    # Task batch & dependencies (v1.3)
    "batch_create_tasks": lambda a: task_mgr.batch_create(a["tasks"]),
    "add_task_dependency": lambda a: task_mgr.add_dependency(a["task_id"], a["blocked_by_task_id"]),
    "get_blocked_tasks": lambda a: task_mgr.get_blocked_tasks(),
    # Performance (v1.3)
    "get_performance_score": lambda a: emp_mgr.get_performance_score(a["employee_id"], a.get("days", 90)),
    "get_team_ranking": lambda a: emp_mgr.get_team_ranking(a.get("days", 90)),
    # Weekly digest (v1.3)
    "get_weekly_digest": lambda a: task_mgr.generate_weekly_digest(a.get("week_offset", 0)),
    # Data management (v1.4)
    "export_employees": lambda a: export_employees(),
    "export_tasks": lambda a: export_tasks(status=a.get("status"), assignee_id=a.get("assignee_id")),
    "export_logs": lambda a: export_logs(start_date=a.get("start_date"), end_date=a.get("end_date")),
    "export_all": lambda a: export_all(),
    "backup_db": lambda a: backup_db(),
    "restore_db": lambda a: restore_db(a["backup_path"]),
    "list_backups": lambda a: list_backups(),
    "list_task_templates": lambda a: tt_list(),
    "apply_task_template": lambda a: tt_apply(a["template_id"], a.get("assignee_id"), a.get("deadline_offset_days", 14), task_mgr),
    # 腾讯会议集成 (v1.5)
    "configure_tencent_meeting": lambda a: meeting_mgr.configure(a),
    "get_tencent_meeting_config": lambda a: meeting_mgr.get_config_status(),
    "book_tencent_meeting": lambda a: meeting_mgr.book_meeting(
        a["topic"], a["meeting_type"], a.get("start_time"), a.get("duration", 60),
        a.get("attendee_ids"), a.get("agenda", ""), a.get("host_name", ""), a.get("host_id")),
    "book_work_assignment_meeting": lambda a: meeting_mgr.book_work_assignment_meeting(
        a["topic"], a["start_time"], a.get("duration", 60), a.get("attendee_ids"),
        a.get("agenda", ""), a.get("host_name", "")),
    "book_employee_report_meeting": lambda a: meeting_mgr.book_employee_report_meeting(
        a["employee_id"], a.get("start_time"), a.get("duration", 30), a.get("host_name", "部门总")),
    "list_tencent_meetings": lambda a: meeting_mgr.list_meetings(a.get("meeting_type"), a.get("status"), a.get("limit", 50)),
    "get_meeting_detail": lambda a: meeting_mgr.get_meeting(a["meeting_id"]),
    "update_meeting_status": lambda a: meeting_mgr.update_meeting_status(a["meeting_id"], a["status"]),
    "import_meeting_transcript": lambda a: meeting_mgr.import_transcript(a["meeting_id"], a["transcript"]),
    "fetch_meeting_transcript": lambda a: meeting_mgr.fetch_transcript(a["meeting_id"]),
    "generate_meeting_minutes": lambda a: _safe_generate_minutes(a),
    "distribute_meeting_minutes": lambda a: meeting_mgr.distribute_minutes(
        a["meeting_id"], a.get("recipient_type", "all"), a.get("recipient_ids"),
        a.get("group_name"), a.get("doc_format", "md")),
    "generate_employee_report_doc": lambda a: _safe_doc_result(
        meeting_mgr.generate_employee_report_doc(a["meeting_id"], a.get("fmt", "md"), a.get("template", "business"))),
    "generate_department_report": lambda a: _safe_doc_result(
        meeting_mgr.generate_department_report(a["company_meeting_id"], a.get("fmt", "md"), a.get("title"), a.get("template", "business"))),
    "generate_department_report_ppt": lambda a: _safe_doc_result(
        meeting_mgr.generate_department_report_ppt(a["company_meeting_id"], a.get("title"), a.get("template", "business"))),
    "generate_department_report_word": lambda a: _safe_doc_result(
        meeting_mgr.generate_department_report_word(a["company_meeting_id"], a.get("title"))),
    "generate_work_calendar_from_meeting": lambda a: meeting_mgr.generate_work_calendar_from_meeting(a["meeting_id"]),
    "get_meeting_reminders": lambda a: meeting_mgr.get_meeting_reminders(a.get("days", 3)),
    # 纯文本查阅（v1.5.1）
    "read_meeting_minutes": lambda a: _read_meeting_minutes(a["meeting_id"]),
    "get_meeting_full_content": lambda a: _get_meeting_full_content(a["meeting_id"]),
    "read_document_text": lambda a: _read_document_text(a["meeting_id"], a.get("doc_type", "minutes")),
    # ============= v3.0 人员管理 =============
    "create_team_activity": lambda a: team_bldg_mgr.create_activity(
        a["title"], a["activity_date"], a.get("activity_type", "团建"), a.get("budget", 0),
        a.get("location", ""), a.get("participant_ids"), a.get("description", "")),
    "list_team_activities": lambda a: team_bldg_mgr.list_activities(a.get("status"), a.get("limit", 50)),
    "add_mood_survey": lambda a: team_bldg_mgr.add_mood_survey(
        a["survey_date"], a["score"], a.get("employee_id"), a.get("survey_type", "mood"),
        comment=a.get("comment", ""), is_anonymous=a.get("is_anonymous", False)),
    "get_mood_trend": lambda a: team_bldg_mgr.get_mood_trend(a.get("days", 90), a.get("survey_type")),
    "add_engagement_survey": lambda a: team_bldg_mgr.add_engagement_survey(
        a["survey_date"], a["employee_id"], a["nps_score"], comment=a.get("comment", "")),
    "get_team_building_summary": lambda a: team_bldg_mgr.get_team_building_summary(),
    "create_training": lambda a: training_mgr.create_training(
        a["title"], a["employee_id"], a["course_name"], a.get("instructor", ""),
        a.get("start_date", ""), a.get("end_date", ""), a.get("cost", 0), a.get("notes", "")),
    "list_trainings": lambda a: training_mgr.list_trainings(a.get("employee_id"), a.get("status")),
    "set_skill": lambda a: training_mgr.set_skill(
        a["employee_id"], a["skill_name"], a["level"], a.get("target_level")),
    "get_skill_gaps": lambda a: training_mgr.get_skill_gaps(a.get("employee_id")),
    "create_talent_review": lambda a: talent_mgr.create_review(
        a["employee_id"], a.get("review_period"), a["performance_score"], a["potential_score"],
        a.get("strengths", ""), a.get("improvement_areas", "")),
    "get_nine_box": lambda a: talent_mgr.get_nine_box(a.get("period")),
    "get_high_potential_pool": lambda a: talent_mgr.get_high_potential_pool(),
    "assess_turnover_risk": lambda a: turnover_mgr.assess_employee(a["employee_id"]),
    "assess_team_turnover": lambda a: turnover_mgr.assess_team(),
    "create_pip": lambda a: pip_mgr.create_pip(
        a["employee_id"], a["improvement_goals"], duration_weeks=a.get("duration_weeks", 8),
        success_metrics=a.get("success_metrics", ""), checkin_frequency=a.get("checkin_frequency", "weekly"),
        support_measures=a.get("support_measures", "")),
    "add_pip_checkin": lambda a: pip_mgr.add_checkin_note(a["pip_id"], a["note"]),
    "complete_pip": lambda a: pip_mgr.complete_pip(a["pip_id"], a["outcome"], a.get("summary", "")),
    # ============= v3.0 跨部门协作 =============
    "create_collab_project": lambda a: collab_mgr.create_project(
        a["title"], a.get("my_department", ""), a.get("partner_department", ""),
        a.get("my_lead", ""), a.get("partner_lead", ""), a.get("priority", "normal"),
        a.get("start_date", ""), a.get("target_date", ""), a.get("sla_days"),
        a.get("description", "")),
    "list_collab_projects": lambda a: collab_mgr.list_projects(a.get("status"), a.get("partner_department")),
    "create_collab_request": lambda a: collab_mgr.create_request(
        a["title"], a["to_department"], a.get("request_type", "info"), a.get("content", ""),
        a.get("to_person", ""), a.get("priority", "normal"), a.get("project_id"), a.get("due_date", "")),
    "respond_collab_request": lambda a: collab_mgr.respond_request(
        a["request_id"], a["response"], a.get("new_status", "responded")),
    "list_communication_scripts": lambda a: comm_kit_mgr.list_scripts(a.get("scenario"), a.get("target_audience")),
    "render_communication_script": lambda a: comm_kit_mgr.render_script(a["script_id"], a.get("values") or {}),
    "search_communication_scripts": lambda a: comm_kit_mgr.search_scripts(a["keyword"]),
    "add_stakeholder": lambda a: stakeholder_mgr.add_stakeholder(
        a["name"], a.get("role", ""), a.get("department", ""),
        a.get("influence_level", "medium"), a.get("interest_level", "medium"),
        a.get("communication_freq", "monthly"), a.get("notes", "")),
    "get_stakeholder_map": lambda a: stakeholder_mgr.get_stakeholder_map(),
    # ============= v3.0 团队分析 =============
    "analyze_workload_balance": lambda a: analytics_mgr.analyze_workload_balance(a.get("days", 30)),
    "analyze_mood_trend": lambda a: analytics_mgr.analyze_mood_trend(a.get("employee_id"), a.get("days", 90)),
    "analyze_collaboration_network": lambda a: analytics_mgr.analyze_collaboration_network(a.get("days", 90)),
    "analyze_efficiency": lambda a: analytics_mgr.analyze_efficiency(a.get("days", 60)),
    # ============= v3.0 汇报提炼 + 图表 + 校验 =============
    "extract_highlights": lambda a: report_gen.extract_highlights(a.get("days", 30)),
    "extract_risks": lambda a: report_gen.extract_risks(a.get("days", 30)),
    "generate_chart": lambda a: chart_engine.generate_chart(
        a["chart_type"], a["title"], a["labels"], a.get("values"),
        a.get("series"), a.get("palette", "business"), unit=a.get("unit", "")),
    "postcheck_report": lambda a: postcheck_report(a["file_path"], a.get("extra_warnings")),
    # ============= v3.3 新增工具 (7个) =============
    "cancel_tencent_meeting": lambda a: meeting_mgr.cancel_meeting(a["meeting_id"], a.get("reason", "")),
    "delete_meeting": lambda a: meeting_mgr.delete_meeting(a["meeting_id"]),
    "prepare_meeting_brief": lambda a: meeting_mgr.prepare_meeting_brief(a["meeting_id"]),
    "search_logs": lambda a: log_mgr.search_logs(a["keyword"]),
    "list_logs": lambda a: log_mgr.get_logs(
        start_date=a.get("start_date"), end_date=a.get("end_date"),
        category=a.get("category"), employee_id=a.get("employee_id"),
        limit=a.get("limit", 50)),
    "update_calendar_event": lambda a: cal_mgr.update_event(
        a["event_id"],
        title=a.get("title"), description=a.get("description"),
        event_date=a.get("event_date"), event_type=a.get("event_type"),
        reminder_days=a.get("reminder_days")),
    "get_task": lambda a: task_mgr.get_task(a["task_id"]),
}

_ALLOWED_REPORTS = {"weekly", "monthly", "quarterly"}

def _safe_generate_minutes(args):
    """生成会议纪要，响应中明确区分文本内容和文件路径（md 为可上传文本，word/ppt 为二进制）"""
    fmt = args.get("fmt", "md")
    result = meeting_mgr.generate_meeting_minutes(
        args["meeting_id"], fmt,
        args.get("auto_create_tasks", True), args.get("template", "business"))
    if "error" in result:
        return result
    # 先 pop 文件路径，避免 **result 展开时仍保留 file 字段
    file_path = result.pop("file", None)
    if fmt == "md":
        return {
            **result,
            "text_content_available": bool(result.get("minutes_md", "").strip()),
            "text_length": len(result.get("minutes_md", "")),
            "md_file": file_path,
            "note": "md_file 是 Markdown 纯文本文件路径，可直接上传/分享；纪要文本也见 minutes_md 字段。",
        }
    return {
        **result,
        "text_content_available": bool(result.get("minutes_md", "").strip()),
        "text_length": len(result.get("minutes_md", "")),
        "note": "纪要文本内容见 minutes_md 字段，可直接阅读。binary_file 是 .docx/.pptx 二进制文件路径，仅供 Web UI 下载使用，无需通过文本工具读取。",
        "binary_file": file_path,
    }


def _safe_generate_report(args):
    rt = args.get("report_type")
    if rt not in _ALLOWED_REPORTS:
        return {"error": f"未知报告类型: {rt}", "allowed": list(_ALLOWED_REPORTS)}
    method = getattr(report_gen, f"generate_{rt}_report")
    return {"report": method(), "type": rt}

def _safe_generate_ppt(args):
    rt = args.get("report_type", "weekly")
    if rt not in _ALLOWED_REPORTS:
        return {"error": f"未知报告类型: {rt}", "allowed": list(_ALLOWED_REPORTS)}
    method = getattr(report_gen, f"generate_{rt}_report")
    report = method()  # 只生成一次报告内容
    return ppt_gen.generate_from_report(
        report, args["title"],
        args.get("template", evolution.get_preferred_template())
    )


def _launch_web(port=5003):
    import subprocess
    proc = subprocess.Popen([sys.executable, str(SCRIPT_DIR / "web_app.py"), "--port", str(port)])
    return {"status": "started", "port": port, "url": f"http://127.0.0.1:{port}", "pid": proc.pid}


def _safe_doc_result(result):
    """包装文档生成结果：md 标为 md_file（可上传文本），word/ppt 标为 binary_file"""
    if "error" in result:
        return result
    file_path = result.pop("file", None)
    report_md = result.pop("report_md", None) or result.get("minutes_md") or ""
    fmt = result.get("format", "")
    if fmt == "md":
        return {
            **result,
            "text_content_available": bool(report_md.strip()),
            "md_file": file_path,
            "note": "md_file 是 Markdown 纯文本文件路径，可直接上传/分享；文本内容见 report_md/minutes_md 字段。",
            "report_md": report_md,
        }
    return {
        **result,
        "text_content_available": bool(report_md.strip()),
        "binary_file": file_path,
        "note": "binary_file 是二进制文件路径，仅供 Web UI 下载，无需直接读取。文本摘要见上方字段。",
        "report_md": report_md,
    }


def _read_meeting_minutes(meeting_id):
    """读取会议纪要纯文本 — 不涉及二进制文件"""
    m = meeting_mgr.get_meeting(meeting_id)
    if "error" in m:
        return m
    minutes_md = m.get("minutes_md") or ""
    if not minutes_md.strip():
        return {
            "meeting_id": meeting_id,
            "topic": m.get("topic", ""),
            "has_content": False,
            "message": "该会议尚未生成纪要。请先用 generate_meeting_minutes 生成纪要，或先导入转写文本。",
            "hint": "如果有转写文本，调用 generate_meeting_minutes(meeting_id=" + str(meeting_id) + ") 生成纪要",
        }
    return {
        "meeting_id": meeting_id,
        "topic": m.get("topic", ""),
        "meeting_type": m.get("meeting_type", ""),
        "start_time": m.get("start_time", ""),
        "has_content": True,
        "content": minutes_md,
        "content_length": len(minutes_md),
        "has_binary_file": bool(m.get("minutes_doc_path") or m.get("minutes_ppt_path")),
        "note": "以上为会议纪要完整文本。如需 .docx/.pptx 文件请在 Web UI 中下载（http://127.0.0.1:5003/meetings）。",
    }


def _get_meeting_full_content(meeting_id):
    """获取会议全部文本（转写+纪要）"""
    m = meeting_mgr.get_meeting(meeting_id)
    if "error" in m:
        return m
    transcript = m.get("transcript") or ""
    minutes_md = m.get("minutes_md") or ""
    parts = []
    if transcript.strip():
        parts.append(f"=== 会议转写原文 ===\n{transcript}")
    if minutes_md.strip():
        parts.append(f"=== 会议纪要 ===\n{minutes_md}")
    if not parts:
        return {
            "meeting_id": meeting_id,
            "topic": m.get("topic", ""),
            "has_content": False,
            "message": "该会议既无转写也无纪要。请先 import_meeting_transcript 导入转写文本。",
        }
    return {
        "meeting_id": meeting_id,
        "topic": m.get("topic", ""),
        "meeting_type": m.get("meeting_type", ""),
        "start_time": m.get("start_time", ""),
        "has_transcript": bool(transcript.strip()),
        "has_minutes": bool(minutes_md.strip()),
        "content": "\n\n".join(parts),
        "total_length": sum(len(p) for p in parts),
    }


def _read_document_text(meeting_id, doc_type="minutes"):
    """读取已生成文档的文本（不读二进制）"""
    m = meeting_mgr.get_meeting(meeting_id)
    if "error" in m:
        return m
    if doc_type == "minutes":
        return _read_meeting_minutes(meeting_id)
    # For employee_report / department_report, check if minutes_md exists
    content = m.get("minutes_md") or m.get("transcript") or ""
    if not content.strip():
        return {
            "meeting_id": meeting_id,
            "doc_type": doc_type,
            "has_content": False,
            "message": f"该会议尚未生成 {doc_type} 文档内容。",
        }
    return {
        "meeting_id": meeting_id,
        "doc_type": doc_type,
        "topic": m.get("topic", ""),
        "has_content": True,
        "content": content,
        "content_length": len(content),
    }


def main():
    """MCP stdio 通信"""
    init_db()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            resp = handle_request(req)
            if resp:
                print(json.dumps(resp), flush=True)
        except json.JSONDecodeError:
            log.warning("无法解析 JSON 行: %.100s", line)
        except Exception as e:
            print(json.dumps({"jsonrpc": "2.0", "error": {"code": -32603, "message": str(e)}}), flush=True)


if __name__ == "__main__":
    main()
