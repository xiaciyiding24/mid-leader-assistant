# -*- coding: utf-8 -*-
"""腾讯会议集成模块测试 (v1.5)

沿用现有测试约定：unittest.TestCase、共享真实 SQLite、setUpClass 调 init_db()、
懒导入、可选依赖 try/except。用伪造客户端注入测试 API 模式，无需网络/凭证。
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class _MeetingTestBase(unittest.TestCase):
    """会议测试基类：隔离 DB 会议相关数据 + 备份/恢复腾讯会议配置文件。"""

    @classmethod
    def setUpClass(cls):
        from scripts.models import init_db
        init_db()

    def setUp(self):
        from scripts.models import get_db
        from scripts.tencent_meeting import CONFIG_PATH
        # 备份配置文件
        self._cfg_bak = None
        if CONFIG_PATH.exists():
            self._cfg_bak = tempfile.NamedTemporaryFile(
                prefix="tencfg_bak_", suffix=".json", delete=False)
            shutil.copy2(str(CONFIG_PATH), self._cfg_bak.name)
            CONFIG_PATH.unlink()
        # 清理会议相关数据，保证测试隔离
        conn = get_db()
        try:
            conn.execute("DELETE FROM meeting_distributions")
            conn.execute("DELETE FROM tencent_meetings")
            conn.execute("DELETE FROM calendar_events WHERE source IN ('tencent','meeting') OR meeting_id IS NOT NULL")
            conn.execute("DELETE FROM tasks WHERE assigner IN ('会议纪要','测试主持人','TEST_MEETING')")
            conn.commit()
        finally:
            conn.close()

    def tearDown(self):
        from scripts.tencent_meeting import CONFIG_PATH
        if self._cfg_bak:
            shutil.copy2(self._cfg_bak.name, str(CONFIG_PATH))
            Path(self._cfg_bak.name).unlink(missing_ok=True)
        elif CONFIG_PATH.exists():
            # 测试可能写入了配置，恢复为无配置状态
            CONFIG_PATH.unlink()

    def _add_test_employees(self, n=2):
        from scripts.employee_manager import EmployeeManager
        em = EmployeeManager()
        ids = []
        for i in range(n):
            ids.append(em.add_employee(f"测试员工{i}", f"test{i}@x.com", "13800000000",
                                       "测试部", "工程师", "测试工作", "测试组"))
        return ids


class TestTencentConfig(_MeetingTestBase):
    def test_manual_mode_when_not_configured(self):
        from scripts.tencent_meeting import MeetingManager
        mm = MeetingManager()
        status = mm.get_config_status()
        self.assertFalse(status["configured"])
        self.assertEqual(status["mode"], "manual")

    def test_configure_enables_api_mode(self):
        from scripts.tencent_meeting import MeetingManager
        mm = MeetingManager()
        r = mm.configure({"secret_id": "sid", "secret_key": "skey", "admin_userid": "admin001"})
        self.assertTrue(r["configured"])
        self.assertTrue(r["api_mode"])
        mm2 = MeetingManager()  # 重新加载
        self.assertTrue(mm2.client.is_configured())

    def test_get_config_masks_secret_key(self):
        from scripts.tencent_meeting import MeetingManager
        mm = MeetingManager()
        mm.configure({"secret_id": "sid", "secret_key": "topsecret", "admin_userid": "u"})
        cfg = mm.get_config_status()["config"]
        self.assertEqual(cfg["secret_key"], "***")


class TestMinutesHelpers(unittest.TestCase):
    def test_extract_action_items(self):
        from scripts.tencent_meeting import _extract_action_items
        text = "张三：请李四负责在7月20日前完成Q3方案\n王五：本周推进登录优化\n主持人：今天天气不错"
        items = _extract_action_items(text)
        self.assertTrue(any(i["owner"] == "李四" for i in items))
        self.assertTrue(any("登录" in i["item"] for i in items))
        self.assertFalse(any("天气" in i["item"] for i in items))  # 非行动项

    def test_extract_deadlines(self):
        from scripts.tencent_meeting import _extract_deadlines
        d = _extract_deadlines("请在7月20日前完成，2026-08-01 截止，下周评审")
        self.assertIn("2026-07-20", d)
        self.assertIn("2026-08-01", d)
        self.assertIn("下周", d)

    def test_structure_minutes(self):
        from scripts.tencent_meeting import _structure_minutes
        transcript = "张三：讨论了Q3规划\n李四：负责在7月25日前提交方案\n决定：本周三启动"
        md = _structure_minutes(transcript, {"topic": "Q3规划会", "meeting_type": "work_assignment",
                                             "start_time": "2026-07-18 10:00", "host_name": "张总",
                                             "attendees": ["张三", "李四"], "agenda": "Q3方向"})
        self.assertIn("Q3规划会", md)
        self.assertIn("讨论要点", md)
        self.assertIn("行动项", md)
        self.assertIn("李四", md)


class TestMeetingBooking(_MeetingTestBase):
    def test_book_work_assignment_meeting_record_mode(self):
        from scripts.tencent_meeting import MeetingManager
        ids = self._add_test_employees(2)
        mm = MeetingManager()
        r = mm.book_work_assignment_meeting(
            "Q3工作布置", "2026-08-01 10:00", 60, attendee_ids=ids,
            agenda="布置Q3任务", host_name="测试主持人")
        self.assertNotIn("error", r)
        self.assertTrue(r["meeting_code"].startswith("MANUAL-"))
        self.assertEqual(r["config_mode"], "manual")
        self.assertEqual(r["meeting_type"], "work_assignment")
        self.assertEqual(len(r["attendees"]), 2)
        self.assertIsNotNone(r["calendar_event_id"])
        # 日历事件已回填 meeting_id
        detail = mm.get_meeting(r["meeting_id"])
        self.assertEqual(detail["status"], "scheduled")

    def test_book_employee_report_meeting(self):
        from scripts.tencent_meeting import MeetingManager
        ids = self._add_test_employees(1)
        mm = MeetingManager()
        r = mm.book_employee_report_meeting(ids[0], "2026-08-02 14:00", 30, host_name="测试主持人")
        self.assertNotIn("error", r)
        self.assertEqual(r["meeting_type"], "employee_report")
        self.assertIn("工作汇报", r["topic"])

    def test_book_meeting_invalid_type(self):
        from scripts.tencent_meeting import MeetingManager
        mm = MeetingManager()
        r = mm.book_meeting("测试", "invalid_type", "2026-08-01 10:00")
        self.assertIn("error", r)

    def test_book_employee_report_unknown_employee(self):
        from scripts.tencent_meeting import MeetingManager
        mm = MeetingManager()
        r = mm.book_employee_report_meeting(999999)
        self.assertIn("error", r)

    def test_list_and_get_meeting(self):
        from scripts.tencent_meeting import MeetingManager
        ids = self._add_test_employees(1)
        mm = MeetingManager()
        booked = mm.book_work_assignment_meeting("列表测试", "2026-08-03 10:00", 60, attendee_ids=ids, host_name="测试主持人")
        lst = mm.list_meetings(meeting_type="work_assignment")
        self.assertTrue(any(m["id"] == booked["meeting_id"] for m in lst))
        got = mm.get_meeting(booked["meeting_id"])
        self.assertEqual(got["topic"], "列表测试")
        self.assertEqual(len(got["attendees"]), 1)


class TestMinutesGeneration(_MeetingTestBase):
    def _setup_meeting_with_transcript(self, mm, transcript):
        ids = self._add_test_employees(2)
        booked = mm.book_work_assignment_meeting(
            "纪要测试会", "2026-08-01 10:00", 60, attendee_ids=ids, host_name="测试主持人")
        mm.import_transcript(booked["meeting_id"], transcript)
        return booked["meeting_id"]

    def test_generate_minutes_word(self):
        from scripts.tencent_meeting import MeetingManager
        mm = MeetingManager()
        mid = self._setup_meeting_with_transcript(
            mm, "张三：讨论Q3方案\n李四：负责在7月25日前完成接口开发\n决定：本周启动")
        r = mm.generate_meeting_minutes(mid, fmt="word", auto_create_tasks=True)
        self.assertNotIn("error", r)
        self.assertEqual(r["format"], "word")
        self.assertTrue(r["file"].endswith(".docx"))
        from pathlib import Path
        self.assertTrue(Path(r["file"]).exists())
        self.assertGreater(r["tasks_created"], 0)
        # 纪要已落库
        detail = mm.get_meeting(mid)
        self.assertTrue(detail["minutes_md"])
        self.assertTrue(detail["minutes_doc_path"])

    def test_generate_minutes_ppt(self):
        from scripts.tencent_meeting import MeetingManager
        mm = MeetingManager()
        mid = self._setup_meeting_with_transcript(
            mm, "张三：评审架构\n王五：负责8月1日前输出文档")
        r = mm.generate_meeting_minutes(mid, fmt="ppt", auto_create_tasks=False)
        # python-pptx 可能未装 -> 优雅降级
        if "error" in r:
            self.assertIn("python-pptx", r["error"])
        else:
            self.assertEqual(r["format"], "ppt")
            self.assertTrue(r["file"].endswith(".pptx"))

    def test_generate_minutes_no_transcript(self):
        from scripts.tencent_meeting import MeetingManager
        ids = self._add_test_employees(1)
        mm = MeetingManager()
        booked = mm.book_work_assignment_meeting("空纪要", "2026-08-01 10:00", 60, attendee_ids=ids, host_name="测试主持人")
        r = mm.generate_meeting_minutes(booked["meeting_id"], fmt="word")
        self.assertIn("error", r)


class TestDistribute(_MeetingTestBase):
    def test_distribute_all(self):
        from scripts.tencent_meeting import MeetingManager
        ids = self._add_test_employees(3)
        mm = MeetingManager()
        booked = mm.book_work_assignment_meeting("分发测试", "2026-08-01 10:00", 60, attendee_ids=ids, host_name="测试主持人")
        mm.import_transcript(booked["meeting_id"], "张三：负责完成方案")
        mm.generate_meeting_minutes(booked["meeting_id"], fmt="word", auto_create_tasks=False)
        r = mm.distribute_minutes(booked["meeting_id"], recipient_type="all", doc_format="word")
        self.assertNotIn("error", r)
        self.assertEqual(r["recipient_type"], "all")
        # "全员" 包含本测试新增的 3 人（共享 DB 可能还有历史员工）
        self.assertGreaterEqual(r["recipient_count"], 3)
        recip_ids = {p["id"] for p in r["recipients"]}
        self.assertTrue(set(ids).issubset(recip_ids))
        self.assertTrue(r["notification_draft"])
        # 分发记录已落库
        dists = mm.list_distributions(booked["meeting_id"])
        self.assertEqual(len(dists), 1)

    def test_distribute_specific(self):
        from scripts.tencent_meeting import MeetingManager
        ids = self._add_test_employees(3)
        mm = MeetingManager()
        booked = mm.book_work_assignment_meeting("指定分发", "2026-08-01 10:00", 60, attendee_ids=ids, host_name="测试主持人")
        mm.import_transcript(booked["meeting_id"], "张三：完成A")
        mm.generate_meeting_minutes(booked["meeting_id"], fmt="word", auto_create_tasks=False)
        r = mm.distribute_minutes(booked["meeting_id"], recipient_type="specific",
                                  recipient_ids=[ids[0], ids[1]], doc_format="word")
        self.assertNotIn("error", r)
        self.assertEqual(r["recipient_count"], 2)

    def test_distribute_no_doc(self):
        from scripts.tencent_meeting import MeetingManager
        ids = self._add_test_employees(1)
        mm = MeetingManager()
        booked = mm.book_work_assignment_meeting("无文档分发", "2026-08-01 10:00", 60, attendee_ids=ids, host_name="测试主持人")
        r = mm.distribute_minutes(booked["meeting_id"], doc_format="word")
        self.assertIn("error", r)


class TestEmployeeReport(_MeetingTestBase):
    def test_generate_employee_report_word(self):
        from scripts.tencent_meeting import MeetingManager
        ids = self._add_test_employees(1)
        mm = MeetingManager()
        booked = mm.book_employee_report_meeting(ids[0], "2026-08-02 14:00", 30, host_name="测试主持人")
        mm.import_transcript(booked["meeting_id"],
                             "本周完成了登录模块\n进行中：支付对接\n遇到的问题：需要后端支持")
        r = mm.generate_employee_report_doc(booked["meeting_id"], fmt="word")
        self.assertNotIn("error", r)
        self.assertTrue(r["file"].endswith(".docx"))
        self.assertEqual(r["employee_id"], ids[0])
        from pathlib import Path
        self.assertTrue(Path(r["file"]).exists())


class TestDepartmentReport(_MeetingTestBase):
    def _setup_company_meeting(self, mm):
        ids = self._add_test_employees(2)
        booked = mm.book_meeting("公司Q3战略会", "company", "2026-08-01 09:00", 90,
                                 attendee_ids=ids, agenda="公司Q3战略", host_name="测试主持人")
        mm.import_transcript(booked["meeting_id"],
                             "公司要求：各部门8月15日前提交部门规划\n李四：负责完成技术部规划\n决定：Q3聚焦稳定性")
        mm.generate_meeting_minutes(booked["meeting_id"], fmt="word", auto_create_tasks=False)
        return booked["meeting_id"]

    def test_department_report_ppt(self):
        from scripts.tencent_meeting import MeetingManager
        mm = MeetingManager()
        cid = self._setup_company_meeting(mm)
        r = mm.generate_department_report_ppt(cid, title="技术部Q3部门汇报")
        if "error" in r:
            self.assertIn("python-pptx", r["error"])
        else:
            self.assertEqual(r["format"], "ppt")
            self.assertEqual(r["source_company_meeting_id"], cid)
            self.assertTrue(r["file"].endswith(".pptx"))

    def test_department_report_word(self):
        from scripts.tencent_meeting import MeetingManager
        mm = MeetingManager()
        cid = self._setup_company_meeting(mm)
        r = mm.generate_department_report_word(cid, title="技术部Q3工作汇报")
        self.assertNotIn("error", r)
        self.assertEqual(r["format"], "word")
        self.assertTrue(r["file"].endswith(".docx"))
        from pathlib import Path
        self.assertTrue(Path(r["file"]).exists())


class TestWorkCalendar(_MeetingTestBase):
    def test_generate_work_calendar_from_meeting(self):
        from scripts.tencent_meeting import MeetingManager
        ids = self._add_test_employees(1)
        mm = MeetingManager()
        booked = mm.book_work_assignment_meeting("日历测试", "2026-08-01 10:00", 60, attendee_ids=ids, host_name="测试主持人")
        mm.import_transcript(booked["meeting_id"],
                             "李四：负责在2026-08-15前完成方案\n关键节点：2026-08-20 评审")
        r = mm.generate_work_calendar_from_meeting(booked["meeting_id"])
        self.assertNotIn("error", r)
        self.assertGreater(r["calendar_events_created"], 0)

    def test_get_meeting_reminders(self):
        from scripts.tencent_meeting import MeetingManager
        from datetime import datetime, timedelta
        ids = self._add_test_employees(1)
        mm = MeetingManager()
        booked = mm.book_work_assignment_meeting("提醒测试", "2026-08-01 10:00", 60, attendee_ids=ids, host_name="测试主持人")
        # 安排一条今天的提醒
        today = datetime.now().strftime("%Y-%m-%d")
        mm.schedule_reminder(booked["meeting_id"], today, title="今日提醒")
        r = mm.get_meeting_reminders(days=3)
        self.assertNotIn("error", r)
        self.assertGreater(r["count"], 0)
        self.assertTrue(any(rem["meeting_id"] == booked["meeting_id"] for rem in r["reminders"]))


class TestAPIModeBooking(_MeetingTestBase):
    """用伪造客户端测试 API 模式预定（无需网络/凭证）。"""

    def test_api_mode_booking(self):
        from scripts.tencent_meeting import MeetingManager

        class FakeClient:
            def is_configured(self):
                return True
            def book_meeting(self, subject, start_time, end_time):
                return {"meeting_id_remote": "remote-123", "meeting_code": "123-456-789",
                        "join_url": "https://meeting.tencent.com/d/123", "config_mode": "api"}
            def get_transcript(self, meeting_id_remote, userid=None):
                return {"error": "测试不拉取"}

        mm = MeetingManager(client=FakeClient())
        ids = self._add_test_employees(1)
        r = mm.book_work_assignment_meeting("API模式会", "2026-08-01 10:00", 60, attendee_ids=ids, host_name="测试主持人")
        self.assertNotIn("error", r)
        self.assertEqual(r["config_mode"], "api")
        self.assertEqual(r["meeting_code"], "123-456-789")
        detail = mm.get_meeting(r["meeting_id"])
        self.assertEqual(detail["config_mode"], "api")
        self.assertEqual(detail["meeting_id_remote"], "remote-123")


class TestMCPMeetingTools(_MeetingTestBase):
    def test_mcp_config_and_book_and_list(self):
        from mcp_server import handle_request

        def call(name, args=None):
            r = handle_request({"method": "tools/call", "id": 1,
                                "params": {"name": name, "arguments": args or {}}})
            return json.loads(r["result"]["content"][0]["text"])

        # 配置状态
        cfg = call("get_tencent_meeting_config")
        self.assertEqual(cfg["mode"], "manual")

        ids = self._add_test_employees(2)
        # 预定会议
        booked = call("book_work_assignment_meeting", {
            "topic": "MCP布置会", "start_time": "2026-08-01 10:00",
            "attendee_ids": ids, "host_name": "测试主持人"})
        self.assertNotIn("error", booked)
        self.assertIn("meeting_id", booked)
        # 列表
        lst = call("list_tencent_meetings", {"meeting_type": "work_assignment"})
        self.assertTrue(any(m["id"] == booked["meeting_id"] for m in lst))
        # 导入转写并生成纪要
        call("import_meeting_transcript", {
            "meeting_id": booked["meeting_id"],
            "transcript": "张三：负责在7月25日前完成方案"})
        minutes = call("generate_meeting_minutes", {
            "meeting_id": booked["meeting_id"], "fmt": "word"})
        self.assertNotIn("error", minutes)
        self.assertTrue((minutes.get("binary_file") or "").endswith(".docx"))
        self.assertTrue(minutes.get("text_content_available"))
        # 提醒
        rem = call("get_meeting_reminders", {"days": 3})
        self.assertIn("reminders", rem)


class TestMdOutput(_MeetingTestBase):
    """v1.6: Markdown 输出测试（默认格式，纯文本可上传分享）。"""

    def test_generate_minutes_md(self):
        from scripts.tencent_meeting import MeetingManager
        ids = self._add_test_employees(2)
        mm = MeetingManager()
        booked = mm.book_work_assignment_meeting(
            "MD纪要", "2026-08-01 10:00", 60, attendee_ids=ids, host_name="测试主持人")
        mm.import_transcript(booked["meeting_id"],
                             "张三：讨论Q3方案\n李四：负责在7月25日前完成接口开发\n决定：本周启动")
        r = mm.generate_meeting_minutes(booked["meeting_id"])  # 默认 md
        self.assertNotIn("error", r)
        self.assertEqual(r["format"], "md")
        self.assertTrue(r["file"].endswith(".md"))
        from pathlib import Path
        self.assertTrue(Path(r["file"]).exists())
        text = Path(r["file"]).read_text(encoding="utf-8")
        self.assertIn("张三", text)
        # 落库 minutes_md_path
        detail = mm.get_meeting(booked["meeting_id"])
        self.assertTrue(detail["minutes_md_path"])

    def test_generate_employee_report_md(self):
        from scripts.tencent_meeting import MeetingManager
        ids = self._add_test_employees(1)
        mm = MeetingManager()
        booked = mm.book_employee_report_meeting(ids[0], "2026-08-02 14:00", 30, host_name="测试主持人")
        mm.import_transcript(booked["meeting_id"],
                             "本周完成了登录模块\n进行中：支付对接\n遇到的问题：需要后端支持")
        r = mm.generate_employee_report_doc(booked["meeting_id"])  # 默认 md
        self.assertNotIn("error", r)
        self.assertEqual(r["format"], "md")
        self.assertTrue(r["file"].endswith(".md"))
        from pathlib import Path
        self.assertTrue(Path(r["file"]).exists())

    def test_department_report_md(self):
        from scripts.tencent_meeting import MeetingManager
        ids = self._add_test_employees(2)
        mm = MeetingManager()
        booked = mm.book_meeting("公司Q3战略会", "company", "2026-08-01 09:00", 90,
                                 attendee_ids=ids, agenda="公司Q3战略", host_name="测试主持人")
        mm.import_transcript(booked["meeting_id"],
                             "公司要求：各部门8月15日前提交部门规划\n李四：负责完成技术部规划\n决定：Q3聚焦稳定性")
        mm.generate_meeting_minutes(booked["meeting_id"], auto_create_tasks=False)  # 默认 md
        r = mm.generate_department_report(booked["meeting_id"], title="技术部Q3部门汇报")  # 默认 md
        self.assertNotIn("error", r)
        self.assertEqual(r["format"], "md")
        self.assertTrue(r["file"].endswith(".md"))
        self.assertEqual(r["source_company_meeting_id"], booked["meeting_id"])
        from pathlib import Path
        self.assertTrue(Path(r["file"]).exists())

    def test_distribute_md(self):
        from scripts.tencent_meeting import MeetingManager
        ids = self._add_test_employees(2)
        mm = MeetingManager()
        booked = mm.book_work_assignment_meeting(
            "MD分发", "2026-08-01 10:00", 60, attendee_ids=ids, host_name="测试主持人")
        mm.import_transcript(booked["meeting_id"], "张三：负责完成方案")
        mm.generate_meeting_minutes(booked["meeting_id"], auto_create_tasks=False)  # 默认 md
        r = mm.distribute_minutes(booked["meeting_id"], recipient_type="all")  # 默认 md
        self.assertNotIn("error", r)
        self.assertEqual(r["doc_format"], "md")
        self.assertGreaterEqual(r["recipient_count"], 2)

    def test_mcp_generate_minutes_md(self):
        from mcp_server import handle_request

        def call(name, args=None):
            r = handle_request({"method": "tools/call", "id": 1,
                                "params": {"name": name, "arguments": args or {}}})
            return json.loads(r["result"]["content"][0]["text"])

        ids = self._add_test_employees(2)
        booked = call("book_work_assignment_meeting", {
            "topic": "MCP-MD", "start_time": "2026-08-01 10:00",
            "attendee_ids": ids, "host_name": "测试主持人"})
        call("import_meeting_transcript", {
            "meeting_id": booked["meeting_id"],
            "transcript": "张三：负责在7月25日前完成方案"})
        # 默认 fmt=md -> md_file（可上传文本）
        minutes = call("generate_meeting_minutes", {"meeting_id": booked["meeting_id"]})
        self.assertNotIn("error", minutes)
        self.assertTrue((minutes.get("md_file") or "").endswith(".md"))
        self.assertTrue(minutes.get("text_content_available"))
        # 新增的 generate_department_report 工具可被列举
        tools = handle_request({"method": "tools/list", "id": 2})
        names = {t["name"] for t in tools["result"]["tools"]}
        self.assertIn("generate_department_report", names)


if __name__ == "__main__":
    unittest.main()
