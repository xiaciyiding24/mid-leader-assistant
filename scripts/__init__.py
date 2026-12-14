# -*- coding: utf-8 -*-
"""中层领导工作助理 - 核心脚本包 (v3.5.0)"""
__version__ = "3.5.0"

from .models import init_db, get_db, get_db_ctx, reset_db
from .employee_manager import EmployeeManager
from .task_manager import TaskManager
from .log_manager import LogManager
from .calendar_manager import CalendarManager
from .report_generator import ReportGenerator
from .ppt_generator import PPTGenerator
from .email_processor import EmailProcessor
from .evolution import EvolutionEngine
from .one_on_one import OneOnOneManager
from .okr_manager import OKRManager
from .dashboard import Dashboard
from .search_engine import SearchEngine
from .tencent_meeting import MeetingManager, TencentMeetingClient

__all__ = [
    "init_db", "get_db", "get_db_ctx", "reset_db",
    "EmployeeManager", "TaskManager", "LogManager",
    "CalendarManager", "ReportGenerator", "PPTGenerator",
    "EmailProcessor", "EvolutionEngine", "OneOnOneManager",
    "OKRManager", "Dashboard", "SearchEngine",
    "MeetingManager", "TencentMeetingClient",
]


def get_managers():
    """Create and return all manager instances."""
    return {
        "emp_mgr": EmployeeManager(), "task_mgr": TaskManager(),
        "log_mgr": LogManager(), "cal_mgr": CalendarManager(),
        "report_gen": ReportGenerator(), "ppt_gen": PPTGenerator(),
        "email_proc": EmailProcessor(), "evolution": EvolutionEngine(),
        "oonone_mgr": OneOnOneManager(), "okr_mgr": OKRManager(),
        "dashboard": Dashboard(), "search_engine": SearchEngine(),
        "meeting_mgr": MeetingManager(),
    }
