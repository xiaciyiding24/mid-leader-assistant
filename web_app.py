#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# v3.1: 禁止 .pyc 生成（避免二进制文件上传被拒）
import sys as _sys
_sys.dont_write_bytecode = True
"""
中层领导工作助理 — Web UI
Flask可视化仪表盘
"""
import json
import argparse
import logging
import os
import socket
import sys
import tempfile
import traceback
from pathlib import Path
from datetime import datetime, timedelta

# 路径初始化
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

__version__ = "3.5.0"

from flask import Flask, render_template, request, jsonify, redirect, url_for, send_file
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
from scripts.tencent_meeting import MeetingManager
from scripts.team_building import TeamBuildingManager
from scripts.training_manager import TrainingManager
from scripts.talent_review import TalentReviewManager
from scripts.turnover_alert import TurnoverAlertManager
from scripts.pip_manager import PIPManager
from scripts.collab_manager import CollabManager
from scripts.communication_kit import CommunicationKitManager
from scripts.stakeholder_manager import StakeholderManager
from scripts.team_analytics import TeamAnalyticsManager

from scripts.content_writer import (
    list_templates as cw_list_templates,
    get_template as cw_get_template,
    render as cw_render,
    list_categories as cw_list_categories,
)

from scripts.export_manager import export_employees, export_tasks, export_logs, export_all
from scripts.task_templates import list_templates as tt_list, apply_template as tt_apply
from scripts.models import backup_db, restore_db, list_backups


app = Flask(__name__, template_folder=str(SCRIPT_DIR / "templates"),
            static_folder=str(SCRIPT_DIR / "static"))

# 日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stderr)]
)
log = logging.getLogger("mid-leader")

# 初始化模块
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
# v3.0 新模块
team_bldg_mgr = TeamBuildingManager()
training_mgr = TrainingManager()
talent_mgr = TalentReviewManager()
turnover_mgr = TurnoverAlertManager()
pip_mgr = PIPManager()
collab_mgr = CollabManager()
comm_kit_mgr = CommunicationKitManager()
stakeholder_mgr = StakeholderManager()
analytics_mgr = TeamAnalyticsManager()

# ==================== 全局错误处理 ====================

@app.errorhandler(404)
def not_found(e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "接口不存在", "path": request.path}), 404
    return render_template("layout.html", content="<h3>404 页面未找到</h3>"), 404

@app.errorhandler(500)
def server_error(e):
    log.exception("服务器错误: %s", e)
    return jsonify({"error": "服务器内部错误", "detail": str(e)}), 500

@app.errorhandler(Exception)
def handle_exception(e):
    """兜底异常处理 — 避免直接 500 暴露堆栈。放过 HTTPException 让 Flask 正常处理。"""
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException):
        return e  # 404/405 等交给 Flask 默认处理
    log.exception("未捕获异常: %s", e)
    if request.path.startswith("/api/"):
        return jsonify({"error": f"操作失败: {type(e).__name__}", "detail": str(e)}), 500
    return render_template("layout.html", content=f"<h3>出错了</h3><pre>{e}</pre>"), 500

# ==================== 工具函数 ====================

def _is_port_free(host, port):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            s.bind((host, port))
            return True
    except OSError:
        return False

def _find_free_port(host, preferred):
    """从 preferred 开始找一个可用端口，最多往后试 20 个"""
    for p in range(preferred, preferred + 20):
        if _is_port_free(host, p):
            return p
    raise RuntimeError(f"未找到 {preferred}..{preferred+19} 范围内的可用端口")

# ==================== 页面路由 ====================

@app.route("/")
def index():
    """仪表盘首页"""
    today_events = cal_mgr.get_today_events()
    reminders = cal_mgr.get_reminders(days=7)
    overdue = task_mgr.get_overdue_tasks()
    team = task_mgr.get_team_summary(days=7)
    today_logs = log_mgr.get_today_logs()
    stats = {
        "employees": len(emp_mgr.list_employees()),
        "active_tasks": len(task_mgr.list_tasks(status="pending")) + len(task_mgr.list_tasks(status="in_progress")),
        "overdue_tasks": len(overdue),
        "today_events": len(today_events),
        "today_logs": len(today_logs),
    }
    # 按周/月生成完成率供图表使用
    weekly_completion = _build_weekly_completion()
    return render_template("dashboard.html",
                           stats=stats, today_events=today_events,
                           reminders=reminders, overdue=overdue,
                           team_summary=team, today_logs=today_logs,
                           now=datetime.now(),
                           weekly_completion=weekly_completion)

def _build_weekly_completion(weeks=8):
    """最近 N 周每周的完成率"""
    rows = []
    today = datetime.now().date()
    for i in range(weeks - 1, -1, -1):
        week_end = today - timedelta(days=today.weekday() + 7 * i)
        week_start = week_end - timedelta(days=6)
        logs = log_mgr.get_logs(start_date=str(week_start), end_date=str(week_end), limit=500)
        rows.append({
            "label": f"{week_start.month}/{week_start.day}",
            "logs": len(logs),
            "start": str(week_start),
            "end": str(week_end),
        })
    return rows

@app.route("/employees")
def employees_page():
    """员工管理页"""
    employees = emp_mgr.list_employees()
    groups = emp_mgr.get_groups()
    return render_template("employees.html", employees=employees, groups=groups)

@app.route("/tasks")
def tasks_page():
    """任务管理页"""
    status_filter = request.args.get("status", "")
    tasks = task_mgr.list_tasks(status=status_filter if status_filter else None)
    employees = emp_mgr.list_employees()
    return render_template("tasks.html", tasks=tasks, employees=employees, current_status=status_filter)

@app.route("/calendar")
def calendar_page():
    """日历页"""
    month = request.args.get("month")
    year = request.args.get("year")
    if month and year:
        events = cal_mgr.get_month_events(int(year), int(month))
    else:
        events = cal_mgr.get_month_events()
    return render_template("calendar.html", events=events)

@app.route("/logs")
def logs_page():
    """日志页 — 支持 keyword 搜索与日期范围"""
    start = request.args.get("start")
    end = request.args.get("end")
    category = request.args.get("category")
    keyword = request.args.get("keyword", "").strip()
    if keyword:
        logs = log_mgr.search_logs(keyword)
    else:
        logs = log_mgr.get_logs(start_date=start, end_date=end, category=category)
    log_stats = log_mgr.get_log_stats()
    return render_template("logs.html", logs=logs, stats=log_stats,
                           keyword=keyword, current_category=category or "")

@app.route("/reports")
def reports_page():
    """报表页"""
    return render_template("reports.html")

@app.route("/one-on-one")
def one_on_one_page():
    """1对1谈话记录页"""
    employees = emp_mgr.list_employees()
    return render_template("one_on_one.html", employees=employees)

# ==================== API 路由 ====================

@app.route("/api/employees", methods=["GET", "POST"])
def api_employees():
    if request.method == "POST":
        data = request.json or {}
        if not data.get("name"):
            return jsonify({"error": "name 必填"}), 400
        emp_id = emp_mgr.add_employee(
            name=data["name"], email=data.get("email", ""),
            phone=data.get("phone", ""), department=data.get("department", ""),
            position=data.get("position", ""), work_content=data.get("work_content", ""),
            group_name=data.get("group_name", "默认组")
        )
        return jsonify({"id": emp_id, "status": "ok"})
    group = request.args.get("group")
    return jsonify(emp_mgr.list_employees(group_name=group))

@app.route("/api/employees/import", methods=["POST"])
def api_import_employees():
    """文件导入员工 — 跨平台临时目录"""
    if "file" not in request.files:
        return jsonify({"error": "未上传文件"}), 400
    f = request.files["file"]
    if not f.filename:
        return jsonify({"error": "文件名为空"}), 400
    ext = Path(f.filename).suffix.lower()
    if ext not in (".xlsx", ".xls", ".docx"):
        return jsonify({"error": f"不支持的文件格式: {ext}，仅支持 .xlsx/.xls/.docx"}), 400
    # 使用安全文件名防止路径遍历
    safe_name = Path(f.filename).name  # 只取文件名部分，丢弃路径
    # 跨平台临时目录
    tmp_dir = Path(tempfile.gettempdir()) / "mid-leader-import"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = tmp_dir / safe_name
    f.save(str(tmp_path))
    try:
        if ext in (".xlsx", ".xls"):
            result = emp_mgr.import_from_excel(str(tmp_path))
        else:
            result = emp_mgr.import_from_word(str(tmp_path))
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass
    return jsonify(result)

@app.route("/api/employees/<int:emp_id>", methods=["GET", "PUT", "DELETE"])
def api_employee_detail(emp_id):
    if request.method == "PUT":
        result = emp_mgr.update_employee(emp_id, **(request.json or {}))
        return jsonify(result)
    elif request.method == "DELETE":
        return jsonify(emp_mgr.delete_employee(emp_id))
    emp = emp_mgr.get_employee(emp_id)
    if not emp:
        return jsonify({"error": "未找到"}), 404
    return jsonify(emp)

@app.route("/api/employees/<int:emp_id>/workload")
def api_employee_workload(emp_id):
    days = request.args.get("days", 30, type=int)
    return jsonify(task_mgr.get_employee_workload(emp_id, days))

@app.route("/api/tasks", methods=["GET", "POST"])
def api_tasks():
    if request.method == "POST":
        data = request.json or {}
        if not data.get("title"):
            return jsonify({"error": "title 必填"}), 400
        # 进化：基于历史模式建议优先级（如果用户没指定）
        if not data.get("priority") and data.get("title"):
            data["priority"] = evolution.suggest_priority(data["title"])
        task_id = task_mgr.create_task(
            title=data["title"], description=data.get("description", ""),
            assignee_id=data.get("assignee_id"), priority=data.get("priority", "normal"),
            deadline=data.get("deadline")
        )
        return jsonify({"id": task_id, "status": "ok", "suggested_priority": data.get("priority")})
    status = request.args.get("status")
    assignee_id = request.args.get("assignee_id", type=int)
    return jsonify(task_mgr.list_tasks(status=status, assignee_id=assignee_id))

@app.route("/api/tasks/<int:task_id>", methods=["GET", "PUT", "DELETE"])
def api_task_detail(task_id):
    if request.method == "DELETE":
        return jsonify(task_mgr.delete_task(task_id))
    if request.method == "PUT":
        data = request.json or {}
        if "status" in data:
            return jsonify(task_mgr.update_status(task_id, data["status"]))
        if any(k in data for k in ("title", "description", "assignee_id", "priority", "deadline")):
            return jsonify(task_mgr.update_task(task_id, **data))
        return jsonify({"error": "无有效操作"}), 400
    task = task_mgr.get_task(task_id)
    if not task:
        return jsonify({"error": "未找到"}), 404
    return jsonify(task)

@app.route("/api/tasks/overdue")
def api_overdue():
    return jsonify(task_mgr.get_overdue_tasks())

@app.route("/api/tasks/upcoming")
def api_upcoming():
    days = request.args.get("days", 7, type=int)
    return jsonify(task_mgr.get_upcoming_deadlines(days))

@app.route("/api/team-summary")
def api_team_summary():
    days = request.args.get("days", 7, type=int)
    return jsonify(task_mgr.get_team_summary(days))

@app.route("/api/logs", methods=["GET", "POST"])
def api_logs():
    if request.method == "POST":
        data = request.json or {}
        if not data.get("content"):
            return jsonify({"error": "content 必填"}), 400
        log_id = log_mgr.add_log(
            content=data["content"], log_date=data.get("log_date"),
            category=data.get("category", "日常"), tags=data.get("tags")
        )
        return jsonify({"id": log_id, "status": "ok"})
    keyword = request.args.get("keyword", "").strip()
    if keyword:
        return jsonify(log_mgr.search_logs(keyword))
    return jsonify(log_mgr.get_logs())

@app.route("/api/calendar", methods=["GET", "POST"])
def api_calendar():
    if request.method == "POST":
        data = request.json or {}
        if not data.get("title") or not data.get("event_date"):
            return jsonify({"error": "title 和 event_date 必填"}), 400
        event_id = cal_mgr.add_event(
            title=data["title"], event_date=data["event_date"],
            description=data.get("description", ""), event_time=data.get("event_time"),
            event_type=data.get("event_type", "会议"),
            reminder_days=data.get("reminder_days", 1),
            source=data.get("source", "manual")
        )
        return jsonify({"id": event_id, "status": "ok"})
    return jsonify(cal_mgr.get_month_events())

@app.route("/api/calendar/reminders")
def api_reminders():
    days = request.args.get("days", 3, type=int)
    return jsonify(cal_mgr.get_reminders(days))

@app.route("/api/calendar/from-email", methods=["POST"])
def api_calendar_from_email():
    """从邮件文本提取时间节点创建日历事件"""
    data = request.json or {}
    content = data.get("content", "")
    subject = data.get("subject", "")
    if not content:
        return jsonify({"error": "content 必填"}), 400
    events = cal_mgr.parse_email_to_events(content, subject)
    return jsonify({"created": events, "count": len(events)})

@app.route("/api/email/parse", methods=["POST"])
def api_parse_email():
    data = request.json or {}
    if not data.get("content"):
        return jsonify({"error": "content 必填"}), 400
    return jsonify(email_proc.parse_email(
        subject=data.get("subject", ""),
        sender=data.get("sender", ""),
        content=data.get("content", "")
    ))

@app.route("/api/email/draft", methods=["POST"])
def api_email_draft():
    data = request.json or {}
    email_id = data.get("email_id")
    if not email_id:
        return jsonify({"error": "email_id 必填"}), 400
    return jsonify(email_proc.draft_reply(email_id, tone=data.get("tone", "formal"),
                                          key_points=data.get("key_points")))

# 报告类型白名单
ALLOWED_REPORT_TYPES = {"weekly", "monthly", "quarterly"}

@app.route("/api/reports/<report_type>")
def api_report(report_type):
    if report_type not in ALLOWED_REPORT_TYPES:
        return jsonify({"error": f"未知报告类型: {report_type}"}), 400
    method = getattr(report_gen, f"generate_{report_type}_report")
    return jsonify({"report": method(), "type": report_type, "generated_at": datetime.now().isoformat()})

@app.route("/api/reports/<report_type>/export")
def api_export_report(report_type):
    if report_type not in ALLOWED_REPORT_TYPES:
        return jsonify({"error": f"未知报告类型: {report_type}"}), 400
    method = getattr(report_gen, f"generate_{report_type}_report")
    content = method()
    fmt = request.args.get("format", "md")
    if fmt == "word":
        result = report_gen.export_to_word(content, filename=f"{report_type}_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx")
    else:
        result = report_gen.export_to_markdown(content, filename=f"{report_type}_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md")
    return jsonify(result)

@app.route("/api/reports/preview-html/<report_type>")
def api_report_preview_html(report_type):
    """返回 HTML 预览，避免前端脆弱的 markdown 替换"""
    if report_type not in ALLOWED_REPORT_TYPES:
        return jsonify({"error": f"未知报告类型: {report_type}"}), 400
    method = getattr(report_gen, f"generate_{report_type}_report")
    html = report_gen.render_html(method())
    return jsonify({"html": html, "type": report_type})

@app.route("/api/ppt/generate", methods=["POST"])
def api_generate_ppt():
    data = request.json or {}
    title = data.get("title", "工作汇报")
    sections = data.get("sections", [])
    template = data.get("template") or evolution.get_preferred_template()
    result = ppt_gen.generate_ppt(title, sections, template)
    return jsonify(result)

@app.route("/api/ppt/from-report", methods=["POST"])
def api_ppt_from_report():
    data = request.json or {}
    report_type = data.get("report_type", "weekly")
    if report_type not in ALLOWED_REPORT_TYPES:
        return jsonify({"error": f"未知报告类型: {report_type}"}), 400
    method = getattr(report_gen, f"generate_{report_type}_report")
    result = ppt_gen.generate_from_report(method(), data.get("title", "工作汇报"),
                                           data.get("template") or evolution.get_preferred_template())
    return jsonify(result)

@app.route("/api/evolution/stats")
def api_evolution_stats():
    return jsonify(evolution.get_stats())

@app.route("/api/evolution/template", methods=["GET", "POST"])
def api_evolution_template():
    if request.method == "POST":
        data = request.json or {}
        template = data.get("template", "business")
        evolution.set_preferred_template(template)
        return jsonify({"status": "ok", "template": template})
    return jsonify({"template": evolution.get_preferred_template()})

# ==================== 1对1 谈话 ====================

@app.route("/api/one-on-one", methods=["GET", "POST"])
def api_one_on_one():
    if request.method == "POST":
        data = request.json or {}
        if not data.get("employee_id") or not data.get("content"):
            return jsonify({"error": "employee_id 和 content 必填"}), 400
        oid = oonone_mgr.add_record(
            employee_id=data["employee_id"],
            content=data["content"],
            meeting_date=data.get("meeting_date"),
            mood=data.get("mood", "neutral"),
            action_items=data.get("action_items"),
            rating=data.get("rating")
        )
        return jsonify({"id": oid, "status": "ok"})
    employee_id = request.args.get("employee_id", type=int)
    return jsonify(oonone_mgr.list_records(employee_id=employee_id))

@app.route("/api/one-on-one/<int:oid>", methods=["GET", "PUT", "DELETE"])
def api_one_on_one_detail(oid):
    if request.method == "DELETE":
        return jsonify(oonone_mgr.delete_record(oid))
    if request.method == "PUT":
        return jsonify(oonone_mgr.update_record(oid, **(request.json or {})))
    rec = oonone_mgr.get_record(oid)
    if not rec:
        return jsonify({"error": "未找到"}), 404
    return jsonify(rec)

# ==================== 仪表盘与导出 ====================

@app.route("/api/dashboard-data")
def api_dashboard_data():
    """仪表盘综合数据"""
    return jsonify({
        "stats": {
            "employees": len(emp_mgr.list_employees()),
            "active_tasks": len(task_mgr.list_tasks(status="pending")) + len(task_mgr.list_tasks(status="in_progress")),
            "overdue_tasks": len(task_mgr.get_overdue_tasks()),
            "today_events": len(cal_mgr.get_today_events()),
            "today_logs": len(log_mgr.get_today_logs()),
        },
        "team_summary": task_mgr.get_team_summary(days=7),
        "reminders": cal_mgr.get_reminders(days=7),
        "overdue": task_mgr.get_overdue_tasks(),
        "upcoming": task_mgr.get_upcoming_deadlines(days=7),
        "weekly_completion": _build_weekly_completion(),
        "generated_at": datetime.now().isoformat(),
    })

@app.route("/api/export/<data_type>")
def api_export(data_type):
    """CSV 数据导出"""
    import csv
    import io
    buf = io.StringIO()
    writer = csv.writer(buf)
    if data_type == "employees":
        writer.writerow(["ID", "姓名", "邮箱", "电话", "部门", "岗位", "工作内容", "分组"])
        for e in emp_mgr.list_employees():
            writer.writerow([e["id"], e["name"], e["email"], e["phone"], e["department"], e["position"], e["work_content"], e["group_name"]])
        filename = "employees.csv"
    elif data_type == "tasks":
        writer.writerow(["ID", "标题", "描述", "负责人", "优先级", "状态", "截止日期", "创建时间"])
        for t in task_mgr.list_tasks(limit=1000):
            writer.writerow([t["id"], t["title"], t.get("description", ""), t.get("assignee_name", ""), t["priority"], t["status"], t.get("deadline", ""), t["created_at"]])
        filename = "tasks.csv"
    elif data_type == "logs":
        writer.writerow(["ID", "日期", "分类", "内容"])
        for l in log_mgr.get_logs(limit=1000):
            writer.writerow([l["id"], l["log_date"], l["category"], l["content"]])
        filename = "logs.csv"
    else:
        return jsonify({"error": f"未知数据类型: {data_type}"}), 400
    from flask import Response
    return Response(
        "\ufeff" + buf.getvalue(),  # BOM 让 Excel 正确识别 UTF-8
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


# ==================== 腾讯会议集成 (v1.5) ====================

@app.route("/meetings")
def meetings_page():
    """腾讯会议管理页"""
    meeting_type = request.args.get("meeting_type", "")
    status = request.args.get("status", "")
    meetings = meeting_mgr.list_meetings(
        meeting_type=meeting_type if meeting_type else None,
        status=status if status else None,
    )
    employees = emp_mgr.list_employees()
    config_status = meeting_mgr.get_config_status()
    reminders = meeting_mgr.get_meeting_reminders(days=7)
    return render_template("meetings.html", meetings=meetings, employees=employees,
                           current_type=meeting_type, current_status=status,
                           config_status=config_status, reminders=reminders)


@app.route("/api/meetings")
def api_meetings_list():
    meeting_type = request.args.get("meeting_type")
    status = request.args.get("status")
    return jsonify(meeting_mgr.list_meetings(
        meeting_type=meeting_type, status=status,
        limit=int(request.args.get("limit", 50))))


@app.route("/api/meetings", methods=["POST"])
def api_meetings_book():
    data = request.json or {}
    result = meeting_mgr.book_meeting(
        topic=data.get("topic", ""),
        meeting_type=data.get("meeting_type", "work_assignment"),
        start_time=data.get("start_time"),
        duration=int(data.get("duration", 60)),
        attendee_ids=data.get("attendee_ids") or [],
        agenda=data.get("agenda", ""),
        host_name=data.get("host_name", ""),
        host_id=data.get("host_id"),
    )
    if "error" in result:
        return jsonify(result), 400
    return jsonify(result)


@app.route("/api/meetings/<int:mid>")
def api_meeting_detail(mid):
    result = meeting_mgr.get_meeting(mid)
    if "error" in result:
        return jsonify(result), 404
    result["distributions"] = meeting_mgr.list_distributions(mid)
    return jsonify(result)


@app.route("/api/meetings/<int:mid>", methods=["PUT"])
def api_meeting_update(mid):
    data = request.json or {}
    result = meeting_mgr.update_meeting_status(mid, data.get("status", "ended"))
    if "error" in result:
        return jsonify(result), 400
    return jsonify(result)


@app.route("/api/meetings/<int:mid>/transcript", methods=["POST"])
def api_meeting_transcript(mid):
    data = request.json or {}
    if data.get("fetch"):
        result = meeting_mgr.fetch_transcript(mid)
    else:
        result = meeting_mgr.import_transcript(mid, data.get("transcript", ""))
    if "error" in result:
        return jsonify(result), 400
    return jsonify(result)


@app.route("/api/meetings/<int:mid>/minutes", methods=["POST"])
def api_meeting_minutes(mid):
    data = request.json or {}
    result = meeting_mgr.generate_meeting_minutes(
        mid,
        fmt=data.get("fmt", "word"),
        auto_create_tasks=data.get("auto_create_tasks", True),
        template=data.get("template", "business"),
    )
    if "error" in result:
        return jsonify(result), 400
    return jsonify(result)


@app.route("/api/meetings/<int:mid>/distribute", methods=["POST"])
def api_meeting_distribute(mid):
    data = request.json or {}
    result = meeting_mgr.distribute_minutes(
        mid,
        recipient_type=data.get("recipient_type", "all"),
        recipient_ids=data.get("recipient_ids"),
        group_name=data.get("group_name"),
        doc_format=data.get("doc_format", "md"),
    )
    if "error" in result:
        return jsonify(result), 400
    return jsonify(result)


@app.route("/api/meetings/<int:mid>/calendar", methods=["POST"])
def api_meeting_calendar(mid):
    result = meeting_mgr.generate_work_calendar_from_meeting(mid)
    if "error" in result:
        return jsonify(result), 400
    return jsonify(result)


@app.route("/api/meetings/<int:mid>/employee-report", methods=["POST"])
def api_meeting_employee_report(mid):
    data = request.json or {}
    result = meeting_mgr.generate_employee_report_doc(
        mid, fmt=data.get("fmt", "word"), template=data.get("template", "business"))
    if "error" in result:
        return jsonify(result), 400
    return jsonify(result)


@app.route("/api/meetings/<int:mid>/department-report", methods=["POST"])
def api_meeting_department_report(mid):
    """以当前会议为公司会议来源，生成部门汇报 PPT/Word。"""
    data = request.json or {}
    fmt = data.get("fmt", "ppt")
    if fmt == "ppt":
        result = meeting_mgr.generate_department_report_ppt(
            mid, data.get("title"), data.get("template", "business"))
    else:
        result = meeting_mgr.generate_department_report_word(mid, data.get("title"))
    if "error" in result:
        return jsonify(result), 400
    return jsonify(result)


@app.route("/api/meetings/<int:mid>/download")
def api_meeting_download(mid):
    """下载会议生成的文档（Markdown/Word/PPT）。"""
    m = meeting_mgr.get_meeting(mid)
    if "error" in m:
        return jsonify(m), 404
    doc_format = request.args.get("doc_format", "md")
    if doc_format == "ppt":
        path = m.get("minutes_ppt_path")
    elif doc_format == "word":
        path = m.get("minutes_doc_path")
    else:
        path = m.get("minutes_md_path")
    if not path:
        return jsonify({"error": f"未生成 {doc_format} 文档，请先生成纪要", "help": f"POST /api/meetings/{mid}/minutes"}), 404
    p = Path(path)
    if not p.exists():
        return jsonify({"error": f"文件已被移动或删除: {path}", "help": "请重新生成纪要"}), 404
    if doc_format == "md":
        return send_file(str(p), as_attachment=True, download_name=p.name,
                         mimetype="text/markdown; charset=utf-8")
    return send_file(str(p), as_attachment=True, download_name=p.name)


@app.route("/api/meetings/<int:mid>/minutes-preview")
def api_meeting_minutes_preview(mid):
    """以 HTML 格式预览会议纪要（无需下载二进制文件）。"""
    m = meeting_mgr.get_meeting(mid)
    if "error" in m:
        return jsonify(m), 404
    minutes_md = m.get("minutes_md") or ""
    if not minutes_md.strip():
        return jsonify({"error": "该会议尚未生成纪要内容", "help": f"POST /api/meetings/{mid}/minutes 先生成纪要"}), 404
    html = report_gen.render_html(minutes_md)
    if m.get("minutes_md_path"):
        doc_format = "md"
    elif (m.get("minutes_ppt_path") or "").endswith(".pptx"):
        doc_format = "ppt"
    else:
        doc_format = "word"
    doc_path = (m.get("minutes_md_path") or m.get("minutes_doc_path")
                or m.get("minutes_ppt_path") or "")
    return jsonify({
        "meeting_id": mid,
        "topic": m.get("topic", ""),
        "html": html,
        "raw_md": minutes_md,
        "has_doc": bool(doc_path),
        "doc_path": doc_path,
        "doc_format": doc_format,
    })


@app.route("/api/meetings/<int:mid>/minutes-text")
def api_meeting_minutes_text(mid):
    """以纯文本返回会议纪要（可读，不会被拦截为二进制）。"""
    m = meeting_mgr.get_meeting(mid)
    if "error" in m:
        return jsonify(m), 404
    minutes_md = m.get("minutes_md") or ""
    if not minutes_md.strip():
        return jsonify({"error": "该会议尚未生成纪要内容"}), 404
    from flask import Response
    return Response(minutes_md, mimetype="text/plain; charset=utf-8")


@app.route("/meetings/<int:mid>/view")
def meeting_view_page(mid):
    """查看会议纪要内容（独立页面，纯文本+HTML渲染，无需下载二进制文件）。"""
    m = meeting_mgr.get_meeting(mid)
    if "error" in m:
        return render_template("layout.html", content=f"<h3>会议不存在</h3><p>{m['error']}</p>"), 404
    minutes_md = m.get("minutes_md") or ""
    if not minutes_md.strip():
        return render_template("layout.html", content=f"""
            <h3><i class="bi bi-camera-video me-2"></i>{m.get('topic', '会议')}</h3>
            <div class="alert alert-warning mt-3">
                <i class="bi bi-exclamation-triangle"></i> 该会议尚未生成纪要内容。<br>
                <small>请先通过 <code>POST /api/meetings/{mid}/minutes</code> 生成纪要。</small>
            </div>
            <a href="/meetings" class="btn btn-outline-primary btn-sm mt-2"><i class="bi bi-arrow-left"></i> 返回列表</a>
        """), 200
    html = report_gen.render_html(minutes_md)
    doc_path = m.get("minutes_doc_path") or m.get("minutes_ppt_path") or ""
    doc_fmt = "ppt" if (m.get("minutes_ppt_path") or "").endswith(".pptx") else "word"
    download_btn = ""
    if doc_path:
        download_btn = f'<a href="/api/meetings/{mid}/download?doc_format={doc_fmt}" class="btn btn-sm btn-outline-primary ms-2"><i class="bi bi-download"></i> 下载{doc_fmt.upper()}</a>'
    content = f"""
        <div class="d-flex justify-content-between align-items-center mb-3">
            <h4><i class="bi bi-file-earmark-text me-2"></i>{m.get('topic', '会议纪要')}</h4>
            <div>
                <span class="badge bg-secondary me-2">{m.get('start_time', '')}</span>
                {download_btn}
                <a href="/meetings" class="btn btn-sm btn-outline-secondary ms-1"><i class="bi bi-arrow-left"></i> 返回</a>
            </div>
        </div>
        <div class="card"><div class="card-body" style="max-height:75vh;overflow-y:auto;">{html}</div></div>
        <p class="text-muted small mt-2">* 由中层领导工作助理 v1.5 腾讯会议集成自动生成</p>
    """
    return render_template("layout.html", content=content)


@app.route("/api/meeting-config")
def api_meeting_config_get():
    return jsonify(meeting_mgr.get_config_status())


@app.route("/api/meeting-config", methods=["POST"])
def api_meeting_config_set():
    data = request.json or {}
    result = meeting_mgr.configure(data)
    return jsonify(result)


@app.route("/api/meeting-reminders")
def api_meeting_reminders():
    days = int(request.args.get("days", 3))
    return jsonify(meeting_mgr.get_meeting_reminders(days=days))


def main():
    parser = argparse.ArgumentParser(description="中层领导工作助理 Web UI")
    parser.add_argument("--port", type=int, default=5003, help="服务端口号")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址")
    parser.add_argument("--debug", action="store_true", help="调试模式")
    args = parser.parse_args()

    init_db()
    # 自动寻找空闲端口
    actual_port = args.port
    if not _is_port_free(args.host, args.port):
        actual_port = _find_free_port(args.host, args.port + 1)
        log.warning("端口 %d 已被占用，自动切换到 %d", args.port, actual_port)
    print(f"🏢 中层领导工作助理 Web UI 启动中...")
    print(f"📍 访问地址: http://{args.host}:{actual_port}")
    app.run(host=args.host, port=actual_port, debug=args.debug)




# ==================== 员工详情页 ====================

@app.route("/employee/<int:emp_id>")
def employee_detail_page(emp_id):
    emp = emp_mgr.get_employee(emp_id)
    if not emp:
        return render_template("layout.html", content="<h3>员工不存在</h3>"), 404
    profile = emp_mgr.get_employee_profile(emp_id, days=30)
    return render_template("employee_detail.html",
                           emp=emp,
                           workload=profile["workload"],
                           recent_tasks=profile["recent_tasks"],
                           ooo_summary=profile["ooo_summary"],
                           ooo_recent=profile["ooo_recent"],
                           log_stats=profile["log_stats_30d"])


# ==================== 内容撰写助手 ====================

@app.route("/content-writer")
def content_writer_page():
    return render_template("content_writer.html")


@app.route("/api/content-writer/templates", methods=["GET"])
def api_cw_templates():
    cat = request.args.get("category")
    return jsonify(cw_list_templates(cat))


@app.route("/api/content-writer/categories", methods=["GET"])
def api_cw_categories():
    return jsonify(cw_list_categories())


@app.route("/api/content-writer/template/<template_id>", methods=["GET"])
def api_cw_template(template_id):
    tpl = cw_get_template(template_id)
    if not tpl:
        return jsonify({"error": "模板不存在"}), 404
    return jsonify(tpl)


@app.route("/api/content-writer/render", methods=["POST"])
def api_cw_render():
    data = request.json or {}
    template_id = data.get("template_id")
    values = data.get("values") or {}
    if not template_id:
        return jsonify({"error": "template_id 必填"}), 400
    return jsonify(cw_render(template_id, values))


# ==================== 日志趋势/聚合 ====================

@app.route("/api/logs/trends/daily", methods=["GET"])
def api_logs_trends_daily():
    days = request.args.get("days", 30, type=int)
    return jsonify(log_mgr.get_daily_counts(days))


@app.route("/api/logs/trends/weekly", methods=["GET"])
def api_logs_trends_weekly():
    weeks = request.args.get("weeks", 12, type=int)
    return jsonify(log_mgr.get_weekly_counts(weeks))


@app.route("/api/logs/stats", methods=["GET"])
def api_logs_stats():
    days = request.args.get("days", 30, type=int)
    return jsonify(log_mgr.get_log_stats(days))


@app.route("/api/logs/<int:log_id>", methods=["DELETE"])
def api_log_detail(log_id):
    return jsonify(log_mgr.delete_log(log_id))


# ==================== 员工扩展 API ====================

@app.route("/api/employees/<int:emp_id>/profile", methods=["GET"])
def api_employee_profile(emp_id):
    days = request.args.get("days", 30, type=int)
    p = emp_mgr.get_employee_profile(emp_id, days)
    if not p:
        return jsonify({"error": "员工不存在"}), 404
    return jsonify(p)


@app.route("/api/employees/batch-group", methods=["POST"])
def api_employees_batch_group():
    data = request.json or {}
    ids = data.get("employee_ids", [])
    group = data.get("group_name", "")
    return jsonify(emp_mgr.batch_update_group(ids, group))


@app.route("/api/employees/departments", methods=["GET"])
def api_departments():
    return jsonify(emp_mgr.list_departments())


@app.route("/api/employees/positions", methods=["GET"])
def api_positions():
    return jsonify(emp_mgr.list_positions())


# ==================== PPT 团队概览 ====================

@app.route("/api/ppt/team-overview", methods=["POST"])
def api_ppt_team_overview():
    data = request.json or {}
    return jsonify(ppt_gen.generate_team_overview_ppt(
        title=data.get("title", "团队工作概览"),
        template=data.get("template") or evolution.get_preferred_template(),
        author=data.get("author")
    ))


# ==================== 进化统计增强 ====================

@app.route("/api/evolution/patterns", methods=["GET"])
def api_evolution_patterns():
    return jsonify({
        "patterns": evolution.get_work_patterns(),
        "stats": evolution.get_stats(),
        "preferred_phrases_sample": evolution.get_common_phrases()[:10],
    })


# ==================== OKR/目标管理 API (v1.2) ====================

@app.route("/api/okrs", methods=["GET", "POST"])
def api_okrs():
    if request.method == "POST":
        data = request.json or {}
        if not data.get("title"):
            return jsonify({"error": "title 必填"}), 400
        okr_id = okr_mgr.create_okr(
            title=data["title"], description=data.get("description", ""),
            owner_id=data.get("owner_id"), quarter=data.get("quarter"),
            year=data.get("year")
        )
        return jsonify({"id": okr_id, "status": "ok"})
    quarter = request.args.get("quarter")
    year = request.args.get("year", type=int)
    owner_id = request.args.get("owner_id", type=int)
    return jsonify(okr_mgr.list_okrs(quarter=quarter, year=year, owner_id=owner_id))


@app.route("/api/okrs/<int:okr_id>", methods=["GET", "PUT", "DELETE"])
def api_okr_detail(okr_id):
    if request.method == "DELETE":
        return jsonify(okr_mgr.delete_okr(okr_id))
    if request.method == "PUT":
        data = request.json or {}
        if "progress" in data:
            return jsonify(okr_mgr.update_progress(okr_id, data["progress"]))
        return jsonify(okr_mgr.update_okr(okr_id, **data))
    okr = okr_mgr.get_okr(okr_id)
    if not okr:
        return jsonify({"error": "未找到"}), 404
    return jsonify(okr)


@app.route("/api/okrs/<int:okr_id>/key-results", methods=["POST"])
def api_add_key_result(okr_id):
    data = request.json or {}
    if not data.get("title"):
        return jsonify({"error": "title 必填"}), 400
    kr_id = okr_mgr.add_key_result(
        okr_id=okr_id, title=data["title"],
        target_value=data.get("target_value", 100),
        unit=data.get("unit", "%"),
        current_value=data.get("current_value", 0)
    )
    return jsonify({"id": kr_id, "status": "ok"})


@app.route("/api/key-results/<int:kr_id>", methods=["PUT", "DELETE"])
def api_key_result_detail(kr_id):
    if request.method == "DELETE":
        return jsonify(okr_mgr.delete_key_result(kr_id))
    data = request.json or {}
    return jsonify(okr_mgr.update_key_result(kr_id, **data))


@app.route("/api/okrs/summary")
def api_okr_summary():
    quarter = request.args.get("quarter")
    year = request.args.get("year", type=int)
    return jsonify(okr_mgr.get_quarter_summary(quarter=quarter, year=year))


@app.route("/api/okrs/alignment")
def api_okr_alignment():
    quarter = request.args.get("quarter")
    year = request.args.get("year", type=int)
    return jsonify(okr_mgr.get_alignment_view(quarter=quarter, year=year))


@app.route("/api/okrs/distribution")
def api_okr_distribution():
    quarter = request.args.get("quarter")
    year = request.args.get("year", type=int)
    return jsonify(okr_mgr.get_progress_distribution(quarter=quarter, year=year))


# ==================== v1.3 新增 API ====================

@app.route("/api/dashboard")
def api_dashboard():
    """团队仪表盘概览"""
    days = request.args.get("days", 7, type=int)
    return jsonify(task_mgr.get_dashboard(days))


@app.route("/api/tasks/batch", methods=["POST"])
def api_tasks_batch():
    """批量创建任务"""
    data = request.json or {}
    tasks = data.get("tasks", [])
    if not tasks:
        return jsonify({"error": "tasks 列表为空"}), 400
    return jsonify(task_mgr.create_tasks_batch(tasks))


@app.route("/api/tasks/blocked")
def api_blocked_tasks():
    """获取被阻塞的任务"""
    return jsonify(task_mgr.get_blocked_tasks())


@app.route("/api/search")
def api_search_all():
    """全局搜索 — 使用 SearchEngine 提供加权评分"""
    keyword = request.args.get("q", "").strip()
    if not keyword:
        return jsonify({"error": "q 参数必填"}), 400
    limit = request.args.get("limit", 20, type=int)
    results = search_engine.search(keyword)
    return jsonify({"results": results[:limit], "total": len(results)})


@app.route("/api/employees/<int:emp_id>/performance")
def api_employee_performance(emp_id):
    """员工绩效评分"""
    days = request.args.get("days", 90, type=int)
    return jsonify(task_mgr.get_performance_score(emp_id, days))


@app.route("/api/team/ranking")
def api_team_ranking():
    """团队绩效排名"""
    days = request.args.get("days", 90, type=int)
    return jsonify(emp_mgr.get_team_ranking(days))


@app.route("/api/weekly-digest")
def api_weekly_digest():
    """一周活动摘要"""
    week_offset = request.args.get("week_offset", 0, type=int)
    return jsonify(task_mgr.generate_weekly_digest(week_offset))


# ============= Dashboard v1.3 专用路由 =============

@app.route("/api/dashboard/overview")
def api_dashboard_overview():
    """团队仪表盘总览"""
    return jsonify(dashboard.get_overview())


@app.route("/api/dashboard/health")
def api_dashboard_health():
    """团队健康度指标"""
    return jsonify(dashboard.get_team_health())


@app.route("/api/dashboard/alerts")
def api_dashboard_alerts():
    """告警信息"""
    return jsonify(dashboard.get_alerts())



# ==================== v1.4 数据管理 API ====================

@app.route("/api/export/employees")
def api_export_employees():
    try:
        result = export_employees()
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/export/tasks")
def api_export_tasks():
    try:
        status = request.args.get("status")
        assignee_id = request.args.get("assignee_id", type=int)
        result = export_tasks(status=status, assignee_id=assignee_id)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/export/logs")
def api_export_logs():
    try:
        start_date = request.args.get("start_date")
        end_date = request.args.get("end_date")
        result = export_logs(start_date=start_date, end_date=end_date)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/export/all")
def api_export_all():
    try:
        result = export_all()
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/backup", methods=["POST"])
def api_backup():
    try:
        result = backup_db()
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/backups")
def api_list_backups():
    try:
        result = list_backups()
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/task-templates")
def api_task_templates():
    try:
        templates = tt_list()
        return jsonify({"templates": templates})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/task-templates/apply", methods=["POST"])
def api_apply_task_template():
    try:
        data = request.get_json()
        result = tt_apply(
            data["template_id"],
            data.get("assignee_id"),
            data.get("deadline_offset_days", 14),
            task_mgr,
        )
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ==================== v3.0 人员管理 & 跨部门协作 & 团队分析 ====================

@app.route("/team-building")
def team_building_page():
    activities = team_bldg_mgr.list_activities()
    summary = team_bldg_mgr.get_team_building_summary()
    mood_trend = team_bldg_mgr.get_mood_trend(days=90)
    enps = team_bldg_mgr.calculate_enps()
    employees = emp_mgr.list_employees()
    return render_template("layout.html", content=f"""
    <h3><i class="bi bi-emoji-smile"></i> 团建与士气管理</h3>
    <div class="row mt-3">
        <div class="col-md-3"><div class="card stat-card"><div class="card-body"><h6>团建活动</h6><h3>{summary['total_activities']}</h3><small class="text-muted">已计划 {summary['planned']} / 已完成 {summary['completed']}</small></div></div></div>
        <div class="col-md-3"><div class="card stat-card"><div class="card-body"><h6>团队士气均分</h6><h3>{summary['avg_mood_score']}/5</h3></div></div></div>
        <div class="col-md-3"><div class="card stat-card"><div class="card-body"><h6>eNPS</h6><h3>{summary['enps']}</h3></div></div></div>
        <div class="col-md-3"><div class="card stat-card"><div class="card-body"><h6>团建总预算</h6><h3>¥{summary['total_budget']}</h3></div></div></div>
    </div>
    <h5 class="mt-4">近期团建活动</h5>
    <table class="table table-sm table-bordered">
        <thead><tr><th>活动</th><th>类型</th><th>日期</th><th>预算</th><th>状态</th></tr></thead>
        <tbody>
        {''.join(f"<tr><td>{a['title']}</td><td>{a.get('activity_type','')}</td><td>{a['activity_date']}</td><td>¥{a.get('budget',0)}</td><td>{a['status']}</td></tr>" for a in activities[:10]) or '<tr><td colspan=5 class=text-center text-muted>暂无活动</td></tr>'}
        </tbody>
    </table>
    <p class="text-muted mt-3"><small>💡 使用 MCP 工具 create_team_activity / add_mood_survey / add_engagement_survey 管理团建与士气</small></p>
    """)

@app.route("/talent")
def talent_page():
    nine_box = talent_mgr.get_nine_box()
    hi_po = talent_mgr.get_high_potential_pool()
    summary = talent_mgr.get_talent_summary()
    return render_template("layout.html", content=f"""
    <h3><i class="bi bi-grid-3x3"></i> 人才盘点（九宫格）</h3>
    <div class="row mt-3">
        <div class="col-md-3"><div class="card stat-card"><div class="card-body"><h6>已盘点</h6><h3>{summary['total_reviewed']}</h3></div></div></div>
        <div class="col-md-3"><div class="card stat-card"><div class="card-body"><h6>高潜人才</h6><h3>{summary['high_potential_count']}</h3></div></div></div>
        <div class="col-md-3"><div class="card stat-card"><div class="card-body"><h6>继任计划</h6><h3>{summary['succession_plans']}</h3></div></div></div>
        <div class="col-md-3"><div class="card stat-card"><div class="card-body"><h6>就绪继任者</h6><h3>{summary['ready_successors']}</h3></div></div></div>
    </div>
    <h5 class="mt-4">九宫格分布（绩效×潜力）</h5>
    <div class="row">
    {''.join(f'<div class="col-md-4 mb-2"><div class="card {"border-success" if "明日之星" in v["label"] else "border-warning" if "问题" in v["label"] else ""}"><div class="card-body p-2"><strong>{v["label"]}</strong> <span class="badge bg-secondary float-end">{v["count"]}</span><br><small class="text-muted">{v.get("action","")[:30]}</small></div></div></div>' for v in nine_box['grid'].values())}
    </div>
    <p class="text-muted mt-3"><small>💡 使用 MCP 工具 create_talent_review / get_nine_box / get_high_potential_pool 管理人才盘点</small></p>
    """)

@app.route("/collaboration")
def collaboration_page():
    projects = collab_mgr.list_projects()
    summary = collab_mgr.get_collab_summary()
    overdue = collab_mgr.get_overdue_requests()
    blockers = collab_mgr.get_blockers()
    return render_template("layout.html", content=f"""
    <h3><i class="bi bi-diagram-3"></i> 跨部门协作</h3>
    <div class="row mt-3">
        <div class="col-md-3"><div class="card stat-card"><div class="card-body"><h6>协作项目</h6><h3>{summary['total_projects']}</h3><small>活跃 {summary['active_projects']}</small></div></div></div>
        <div class="col-md-3"><div class="card stat-card"><div class="card-body"><h6>协作请求</h6><h3>{summary['total_requests']}</h3><small>待响应 {summary['pending_requests']}</small></div></div></div>
        <div class="col-md-3"><div class="card stat-card"><div class="card-body"><h6>超时请求</h6><h3 class="{'text-danger' if summary['overdue_requests']>0 else ''}">{summary['overdue_requests']}</h3></div></div></div>
        <div class="col-md-3"><div class="card stat-card"><div class="card-body"><h6>阻塞项目</h6><h3 class="{'text-danger' if summary['blocked_projects']>0 else ''}">{summary['blocked_projects']}</h3></div></div></div>
    </div>
    <h5 class="mt-4">协作项目列表</h5>
    <table class="table table-sm table-bordered">
        <thead><tr><th>项目</th><th>协作部门</th><th>我方负责人</th><th>对方负责人</th><th>状态</th><th>优先级</th></tr></thead>
        <tbody>
        {''.join(f"<tr><td>{p['title']}</td><td>{p.get('partner_department','')}</td><td>{p.get('my_lead','')}</td><td>{p.get('partner_lead','')}</td><td><span class='badge bg-{{'success' if p['status']=='active' else 'secondary'}}'>{p['status']}</span></td><td>{p.get('priority','')}</td></tr>" for p in projects[:10]) or '<tr><td colspan=6 class=text-center text-muted>暂无协作项目</td></tr>'}
        </tbody>
    </table>
    <p class="text-muted mt-3"><small>💡 使用 MCP 工具 create_collab_project / create_collab_request 管理跨部门协作</small></p>
    """)

@app.route("/communication")
def communication_page():
    scripts = comm_kit_mgr.list_scripts()
    scenarios = comm_kit_mgr.list_scenarios()
    return render_template("layout.html", content=f"""
    <h3><i class="bi bi-chat-dots"></i> 沟通话术库</h3>
    <p class="text-muted">按场景和对象分类的沟通话术模板，支持占位符填充。当前共 {len(scripts)} 个话术。</p>
    <div class="row mt-3">
    {''.join(f'''<div class="col-md-6 mb-3"><div class="card h-100"><div class="card-body"><h6>{s["title"]}</h6><span class="badge bg-info">{s.get("scenario_cn","")}</span> <span class="badge bg-secondary">{s.get("audience_cn","")}</span><p class="small text-muted mt-2">{(s.get("tips") or "")[:60]}</p><small>使用 {s["usage_count"]} 次 · 评分 {s.get("effectiveness_score") or "—"}</small></div></div></div>''' for s in scripts[:12])}
    </div>
    <p class="text-muted mt-3"><small>💡 使用 MCP 工具 list_communication_scripts / render_communication_script 渲染话术</small></p>
    """)

@app.route("/analytics")
def analytics_page():
    workload = analytics_mgr.analyze_workload_balance()
    efficiency = analytics_mgr.analyze_efficiency()
    mood = analytics_mgr.analyze_mood_trend()
    collab_net = analytics_mgr.analyze_collaboration_network()
    return render_template("layout.html", content=f"""
    <h3><i class="bi bi-graph-up"></i> 团队深度分析</h3>
    <div class="row mt-3">
        <div class="col-md-3"><div class="card stat-card"><div class="card-body"><h6>负荷均衡度</h6><h3>{workload.get('balance_score',0)}%</h3><small class="text-muted">超载 {len(workload.get('overloaded',[]))} / 空闲 {len(workload.get('underloaded',[]))}</small></div></div></div>
        <div class="col-md-3"><div class="card stat-card"><div class="card-body"><h6>团队均效</h6><h3>{efficiency.get('team_avg_efficiency',0)}</h3><small class="text-muted">最高效: {efficiency.get('top_performer','—')}</small></div></div></div>
        <div class="col-md-3"><div class="card stat-card"><div class="card-body"><h6>情绪预警</h6><h3 class="{'text-danger' if len(mood.get('alerts',[]))>0 else 'text-success'}">{len(mood.get('alerts',[]))}</h3><small class="text-muted">需关注人数</small></div></div></div>
        <div class="col-md-3"><div class="card stat-card"><div class="card-body"><h6>协作连接</h6><h3>{collab_net.get('total_connections') or 0}</h3><small class="text-muted">密度 {collab_net.get('density',0)}%</small></div></div></div>
    </div>
    <h5 class="mt-4">工作负荷分布</h5>
    <table class="table table-sm table-bordered">
        <thead><tr><th>员工</th><th>活跃任务</th><th>完成</th><th>逾期</th><th>负荷状态</th></tr></thead>
        <tbody>
        {''.join(f"<tr><td>{e.get('name','')}</td><td>{e.get('active',0)}</td><td>{e.get('done',0)}</td><td>{e.get('overdue',0)}</td><td><span class='badge bg-{'danger' if e.get('status')=='超载' else 'success' if e.get('status')=='均衡' else 'warning'}'>{e.get('status','')}</span></td></tr>" for e in (workload.get('overloaded',[]) + workload.get('underloaded',[]) + workload.get('balanced',[]))[:10]) or '<tr><td colspan=5 class=text-center text-muted>暂无数据</td></tr>'}
        </tbody>
    </table>
    {''.join(f'<div class="alert alert-warning mt-2">{a}</div>' for a in mood.get('alerts',[]))}
    {''.join(f'<div class="alert alert-info mt-2">💡 {s}</div>' for s in workload.get('rebalance_suggestions',[]))}
    <p class="text-muted mt-3"><small>💡 使用 MCP 工具 analyze_workload_balance / analyze_efficiency / analyze_mood_trend / analyze_collaboration_network</small></p>
    """)

# v3.0 API 路由
@app.route("/api/v3/team-building/summary")
def api_v3_tb_summary():
    return jsonify(team_bldg_mgr.get_team_building_summary())

@app.route("/api/v3/talent/nine-box")
def api_v3_nine_box():
    return jsonify(talent_mgr.get_nine_box(request.args.get("period")))

@app.route("/api/v3/collab/summary")
def api_v3_collab_summary():
    return jsonify(collab_mgr.get_collab_summary())

@app.route("/api/v3/analytics/dashboard")
def api_v3_analytics():
    return jsonify(analytics_mgr.get_analytics_dashboard())

@app.route("/api/v3/turnover/team")
def api_v3_turnover():
    return jsonify(turnover_mgr.assess_team())

if __name__ == "__main__":
    main()
