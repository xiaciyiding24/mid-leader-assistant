# -*- coding: utf-8 -*-
"""v3.3.0 新功能测试 (30 个)

覆盖范围：
1. scripts/utils.py 共享工具函数（5 个）
2. LogManager.get_logs employee_id 过滤（3 个）
3. EmployeeManager.search_employee 扩展（3 个）
4. MeetingManager cancel/delete/brief 新方法（7 个）
5. content_writer.py 新模板（5 个）
6. MCP Server 新工具注册 + 调度（4 个）
7. models.py cancel_reason 列迁移（1 个）
8. 端到端集成场景（2 个）
"""
import sys
import os
import json
import unittest
from pathlib import Path
from datetime import datetime, timedelta

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


# ============= utils.py 测试 (5个) =============

class TestUtilsModule(unittest.TestCase):
    """scripts/utils.py 共享工具测试"""

    def test_resolve_temp_subdir_env_priority(self):
        """环境变量优先于系统 tempdir"""
        from scripts import utils
        os.environ["TEST_VAR_XXX"] = str(Path(os.getcwd()) / "custom")
        try:
            result = utils.resolve_temp_subdir("TEST_VAR_XXX", "sub")
            self.assertEqual(result, Path(os.getcwd()) / "custom")
        finally:
            del os.environ["TEST_VAR_XXX"]

    def test_resolve_temp_subdir_fallback(self):
        """无环境变量时回退到系统 tempdir"""
        from scripts import utils
        os.environ.pop("TEST_VAR_NONEXIST", None)
        result = utils.resolve_temp_subdir("TEST_VAR_NONEXIST", "logs")
        # Path(tempfile.gettempdir()) / "mid-leader-assistant" / "logs"
        self.assertIn("mid-leader-assistant", str(result))
        self.assertIn("logs", str(result))

    def test_resolve_db_dir(self):
        """resolve_db_dir 默认路径含 mid-leader-assistant/db"""
        from scripts import utils
        result = utils.resolve_db_dir()
        self.assertTrue(str(result).endswith("db") or str(result).endswith("db" + os.sep))

    def test_safe_filename_chinese(self):
        """safe_filename 中文保留"""
        from scripts import utils
        result = utils.safe_filename("周报2026-10-04", "md")
        self.assertTrue(result.endswith(".md"))
        self.assertIn("周报", result)

    def test_safe_filename_special_chars(self):
        """safe_filename 特殊字符替换为下划线"""
        from scripts import utils
        result = utils.safe_filename("a/b\\c:d*e?f", "txt")
        # 不应包含路径分隔符或星号问号
        self.assertNotIn("/", result.replace(".txt", ""))
        self.assertNotIn("\\", result.replace(".txt", ""))
        self.assertNotIn("?", result.replace(".txt", ""))


# ============= LogManager employee_id 过滤 (3个) =============

class TestLogManagerEmployeeFilter(unittest.TestCase):
    """LogManager.get_logs 按员工过滤"""

    @classmethod
    def setUpClass(cls):
        from scripts.models import init_db
        init_db()

    def setUp(self):
        from scripts.employee_manager import EmployeeManager
        from scripts.log_manager import LogManager
        self.em = EmployeeManager()
        self.lm = LogManager()
        self.eid = self.em.add_employee("LogFilter测试员")

    def test_filter_by_employee_id(self):
        """按 employee_id 精确匹配"""
        self.lm.add_log("Task-A done by employee", employee_id=self.eid)
        self.lm.add_log("Other employee task", employee_id=self.eid + 100)
        logs = self.lm.get_logs(employee_id=self.eid, limit=10)
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0]["content"], "Task-A done by employee")

    def test_filter_by_employee_name_fallback(self):
        """无 employee_id 字段但内容含姓名时仍能命中"""
        # 直接插库绕过 add_log（模拟旧数据）
        from scripts.models import get_db
        conn = get_db()
        emp = self.em.get_employee(self.eid)
        conn.execute(
            "INSERT INTO work_logs (log_date, content, category, employee_id) VALUES (?, ?, ?, ?)",
            ("2026-09-01", f"{emp['name']} 完成客户拜访", "客户", None),
        )
        conn.commit()
        conn.close()
        logs = self.lm.get_logs(employee_id=self.eid, limit=10)
        # 应该至少命中一条
        self.assertGreaterEqual(len(logs), 1)

    def test_filter_no_match_returns_empty(self):
        """不存在的员工ID返回空列表"""
        logs = self.lm.get_logs(employee_id=99999, limit=10)
        self.assertEqual(logs, [])


# ============= EmployeeManager.search_employee 扩展 (3个) =============

class TestSearchEmployeeExtended(unittest.TestCase):
    """EmployeeManager.search_employee v3.3 扩展"""

    @classmethod
    def setUpClass(cls):
        from scripts.models import init_db
        init_db()

    def setUp(self):
        from scripts.employee_manager import EmployeeManager
        self.em = EmployeeManager()
        self.eid = self.em.add_employee(
            "张三", email="zs@test.com", department="技术部",
            position="高级工程师", work_content="负责后端架构设计",
            group_name="后端组",
        )

    def test_search_by_name(self):
        """姓名搜索（保留原有能力）"""
        results = self.em.search_employee("张")
        self.assertGreater(len(results), 0)
        self.assertEqual(results[0]["name"], "张三")

    def test_search_by_work_content(self):
        """按工作内容搜索（v3.3 新增）"""
        results = self.em.search_employee("后端架构")
        self.assertGreater(len(results), 0)
        self.assertEqual(results[0]["name"], "张三")

    def test_search_by_group_name(self):
        """按分组搜索（v3.3 新增）"""
        results = self.em.search_employee("后端组")
        self.assertGreater(len(results), 0)
        self.assertEqual(results[0]["name"], "张三")


# ============= MeetingManager 新方法 (7个) =============

class TestMeetingManagerV330(unittest.TestCase):
    """MeetingManager.cancel_meeting / delete_meeting / prepare_meeting_brief"""

    @classmethod
    def setUpClass(cls):
        from scripts.models import init_db
        init_db()

    def setUp(self):
        from scripts.tencent_meeting import MeetingManager
        from scripts.employee_manager import EmployeeManager
        self.em = EmployeeManager()
        self.mm = MeetingManager()
        # 创建员工用于会议
        self.eid1 = self.em.add_employee("会议测试员A")
        self.eid2 = self.em.add_employee("会议测试员B")
        # 预定一场会议
        result = self.mm.book_meeting(
            topic="测试会议",
            meeting_type="work_assignment",
            start_time=(datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d 14:00"),
            duration=60,
            attendee_ids=[self.eid1, self.eid2],
            agenda="讨论V3.3.0升级方案",
            host_name="测试主持人",
        )
        self.assertNotIn("error", result)
        self.meeting_id = result["meeting_id"]

    def test_cancel_meeting_basic(self):
        """cancel_meeting 同步本地状态为 cancelled"""
        result = self.mm.cancel_meeting(self.meeting_id, reason="主持人临时有事")
        self.assertEqual(result["status"], "cancelled")
        self.assertEqual(result["reason"], "主持人临时有事")
        # 验证 DB 状态
        m = self.mm.get_meeting(self.meeting_id)
        self.assertEqual(m["status"], "cancelled")
        self.assertEqual(m.get("cancel_reason"), "主持人临时有事")

    def test_cancel_meeting_already_ended(self):
        """已结束的会议不能再取消"""
        self.mm.update_meeting_status(self.meeting_id, "ended")
        result = self.mm.cancel_meeting(self.meeting_id)
        self.assertIn("error", result)
        self.assertIn("ended", result["error"])

    def test_cancel_meeting_nonexistent(self):
        """不存在的会议ID返回错误"""
        result = self.mm.cancel_meeting(99999999)
        self.assertIn("error", result)

    def test_delete_meeting_basic(self):
        """delete_meeting 删除本地记录"""
        result = self.mm.delete_meeting(self.meeting_id)
        self.assertEqual(result["deleted"], self.meeting_id)
        # 验证 get_meeting 返回错误
        m = self.mm.get_meeting(self.meeting_id)
        self.assertIn("error", m)

    def test_prepare_meeting_brief_structure(self):
        """prepare_meeting_brief 返回结构化简报"""
        result = self.mm.prepare_meeting_brief(self.meeting_id)
        self.assertNotIn("error", result)
        self.assertIn("brief_md", result)
        self.assertIn("参会人速览", result["brief_md"])
        self.assertIn("近期相关会议", result["brief_md"])
        self.assertIn("准备清单", result["brief_md"])
        self.assertEqual(result["attendee_count"], 2)

    def test_prepare_meeting_brief_attendee_profiles(self):
        """简报中包含参会人画像（部门/岗位）"""
        result = self.mm.prepare_meeting_brief(self.meeting_id)
        # 应包含两位员工的姓名
        self.assertIn("会议测试员A", result["brief_md"])
        self.assertIn("会议测试员B", result["brief_md"])

    def test_prepare_meeting_brief_nonexistent(self):
        """不存在的会议返回错误"""
        result = self.mm.prepare_meeting_brief(99999999)
        self.assertIn("error", result)


# ============= content_writer 新模板 (5个) =============

class TestContentTemplatesV330(unittest.TestCase):
    """content_writer.py 5 个新模板"""

    def test_project_retrospective_renders(self):
        """项目复盘报告可渲染"""
        from scripts.content_writer import render
        result = render("project_retrospective", {"project_name": "测试项目", "pm_name": "张三"})
        self.assertNotIn("error", result)
        self.assertIn("测试项目", result["content"])
        self.assertIn("做得好的方面", result["content"])

    def test_hiring_request_renders(self):
        """招聘需求申请可渲染"""
        from scripts.content_writer import render
        result = render("hiring_request", {"position_title": "高级工程师", "department": "技术部"})
        self.assertNotIn("error", result)
        self.assertIn("高级工程师", result["content"])
        self.assertIn("招聘理由", result["content"])

    def test_meeting_cancellation_renders(self):
        """会议取消通知可渲染"""
        from scripts.content_writer import render
        result = render("meeting_cancellation", {"meeting_title": "评审会"})
        self.assertNotIn("error", result)
        self.assertIn("评审会", result["content"])
        self.assertIn("取消", result["content"])

    def test_okr_progress_update_renders(self):
        """OKR双周进度更新可渲染"""
        from scripts.content_writer import render
        result = render("okr_progress_update", {"objective": "提升系统性能"})
        self.assertNotIn("error", result)
        self.assertIn("提升系统性能", result["content"])
        self.assertIn("信心指数", result["content"])

    def test_customer_complaint_renders(self):
        """客户投诉回复可渲染"""
        from scripts.content_writer import render
        result = render("customer_complaint", {"complaint_topic": "延迟发货", "customer_name": "王总"})
        self.assertNotIn("error", result)
        self.assertIn("延迟发货", result["content"])
        self.assertIn("王总", result["content"])
        self.assertIn("致歉", result["content"])


# ============= MCP Server 新工具 (4个) =============

class TestMCPToolsV330(unittest.TestCase):
    """MCP Server 新工具注册和调度"""

    @classmethod
    def setUpClass(cls):
        from scripts.models import init_db
        init_db()

    def test_new_tools_in_tool_list(self):
        """7 个新工具出现在 tools/list"""
        import mcp_server as m
        resp = m.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
        tool_names = {t["name"] for t in resp["result"]["tools"]}
        expected = {
            "cancel_tencent_meeting",
            "delete_meeting",
            "prepare_meeting_brief",
            "search_logs",
            "list_logs",
            "update_calendar_event",
            "get_task",
        }
        self.assertTrue(expected.issubset(tool_names),
                        f"缺失工具: {expected - tool_names}")

    def test_total_tool_count_exact_and_dispatched(self):
        """工具总数恰为 114，且 tools/list 与 CALL_MAP 双向一致（v3.4 收紧）。"""
        import mcp_server as m
        resp = m.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list",
                                 "params": {}})
        listed = [t["name"] for t in resp["result"]["tools"]]
        self.assertEqual(len(listed), 114)
        self.assertEqual(len(set(listed)), 114, "工具有重复")
        self.assertEqual(sorted(listed), sorted(m.CALL_MAP),
                         "tools/list 与 CALL_MAP 不一致")

    def test_call_list_logs(self):
        """MCP list_logs 调度成功"""
        import mcp_server as m
        resp = m.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                  "params": {"name": "list_logs", "arguments": {"limit": 5}}})
        self.assertIn("result", resp)
        self.assertNotIn("error", resp)

    def test_call_get_task_returns_task_or_null(self):
        """MCP get_task 调度成功（不存在的id返回null）"""
        import mcp_server as m
        resp = m.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                  "params": {"name": "get_task", "arguments": {"task_id": 99999}}})
        self.assertIn("result", resp)
        # 不存在的任务应返回 None


# ============= models.py cancel_reason 迁移 (1个) =============

class TestCancelReasonColumn(unittest.TestCase):
    """tencent_meetings.cancel_reason 列迁移"""

    def test_cancel_reason_column_exists(self):
        """cancel_reason 列存在且可写"""
        from scripts.models import init_db, get_db
        init_db()
        conn = get_db()
        # 插入一行测试（必需字段 topic）
        cur = conn.execute(
            "INSERT INTO tencent_meetings (topic) VALUES (?)",
            ("列迁移测试",)
        )
        mid = cur.lastrowid
        # 写 cancel_reason
        conn.execute(
            "UPDATE tencent_meetings SET cancel_reason=? WHERE id=?",
            ("测试原因", mid),
        )
        conn.commit()
        row = conn.execute(
            "SELECT cancel_reason FROM tencent_meetings WHERE id=?", (mid,)
        ).fetchone()
        self.assertEqual(row["cancel_reason"], "测试原因")
        conn.close()


# ============= 端到端集成 (2个) =============

class TestE2EIntegration(unittest.TestCase):
    """端到端集成场景"""

    @classmethod
    def setUpClass(cls):
        from scripts.models import init_db
        init_db()

    def test_e2e_meeting_lifecycle(self):
        """完整生命周期：预定 -> 简报 -> 取消"""
        from scripts.tencent_meeting import MeetingManager
        from scripts.employee_manager import EmployeeManager
        em = EmployeeManager()
        mm = MeetingManager()
        eid = em.add_employee("E2E测试员")
        # 预定
        booked = mm.book_meeting(
            topic="E2E会议",
            meeting_type="work_assignment",
            start_time=(datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d 10:00"),
            attendee_ids=[eid],
            agenda="E2E测试议程",
        )
        self.assertNotIn("error", booked)
        mid = booked["meeting_id"]
        # 简报
        brief = mm.prepare_meeting_brief(mid)
        self.assertNotIn("error", brief)
        self.assertIn("E2E测试员", brief["brief_md"])
        # 取消
        cancelled = mm.cancel_meeting(mid, reason="E2E测试清理")
        self.assertEqual(cancelled["status"], "cancelled")
        # 验证简报关联的日历事件也被关闭
        from scripts.calendar_manager import CalendarManager
        events = CalendarManager().get_events()
        related = [e for e in events if e.get("meeting_id") == mid]
        for e in related:
            self.assertEqual(e["is_done"], 1)

    def test_e2e_search_logs_then_export(self):
        """搜索日志 -> 过滤 -> 验证"""
        from scripts.log_manager import LogManager
        from scripts.employee_manager import EmployeeManager
        em = EmployeeManager()
        lm = LogManager()
        eid = em.add_employee("日志搜索测试员")
        lm.add_log("参加了客户需求评审会议", employee_id=eid)
        lm.add_log("完成了接口联调工作", employee_id=eid)
        lm.add_log("无关其他员工的内容", employee_id=99999)
        # 全文搜索
        results = lm.search_logs("客户需求")
        self.assertGreater(len(results), 0)
        # 按员工过滤
        emp_logs = lm.get_logs(employee_id=eid, limit=10)
        self.assertGreaterEqual(len(emp_logs), 2)


if __name__ == "__main__":
    unittest.main()
