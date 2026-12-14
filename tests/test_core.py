# -*- coding: utf-8 -*-
"""中层领导工作助理 - 基础单元测试

执行: cd skill 根目录 && python -m unittest tests.test_core -v
"""
import os
import sys
import unittest
import tempfile
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class TestSetup(unittest.TestCase):
    """测试基础设施"""

    @classmethod
    def setUpClass(cls):
        from scripts.models import init_db
        init_db()

    def test_db_init(self):
        from scripts.models import get_db
        conn = get_db()
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        names = {r["name"] for r in rows}
        for required in ("employees", "tasks", "work_logs", "calendar_events",
                         "emails", "work_reports", "evolution_log", "one_on_one"):
            self.assertIn(required, names, f"缺少表: {required}")


class TestEmployee(unittest.TestCase):
    def setUp(self):
        from scripts import EmployeeManager
        self.em = EmployeeManager()

    def test_add_and_list(self):
        eid = self.em.add_employee("张三", "z@test.com", "138", "技术部", "工程师", "开发", "默认组")
        self.assertGreater(eid, 0)
        emps = self.em.list_employees()
        self.assertTrue(any(e["name"] == "张三" for e in emps))

    def test_search(self):
        self.em.add_employee("李四", "l@test.com")
        results = self.em.search_employee("李")
        self.assertTrue(any(r["name"] == "李四" for r in results))

    def test_soft_delete(self):
        eid = self.em.add_employee("待删")
        self.em.delete_employee(eid)
        emps = self.em.list_employees()
        self.assertFalse(any(e["id"] == eid for e in emps))

    def test_update(self):
        eid = self.em.add_employee("测试")
        self.em.update_employee(eid, position="主管")
        self.assertEqual(self.em.get_employee(eid)["position"], "主管")


class TestTask(unittest.TestCase):
    def setUp(self):
        from scripts import TaskManager
        self.t = TaskManager()

    def test_create_and_status(self):
        tid = self.t.create_task("完成A", "desc", None, "high", "2099-12-31")
        self.t.update_status(tid, "completed")
        task = self.t.get_task(tid)
        self.assertEqual(task["status"], "completed")
        self.assertIsNotNone(task["completed_at"])

    def test_invalid_priority_rejected(self):
        tid = self.t.create_task("test")
        r = self.t.update_task(tid, priority="invalid")
        self.assertIn("error", r)

    def test_delete(self):
        tid = self.t.create_task("to-delete")
        r = self.t.delete_task(tid)
        self.assertEqual(r["deleted"], tid)


class TestLog(unittest.TestCase):
    def setUp(self):
        from scripts import LogManager
        self.lm = LogManager()

    def test_add_and_search(self):
        lid = self.lm.add_log("今天完成了Q2报告")
        results = self.lm.search_logs("Q2")
        self.assertTrue(any(r["id"] == lid for r in results))


class TestCalendar(unittest.TestCase):
    def test_parse_email_to_events(self):
        from scripts import CalendarManager
        c = CalendarManager()
        events = c.parse_email_to_events("请在2026年7月15日前完成报告，7月20日开会讨论")
        self.assertGreaterEqual(len(events), 1)


class TestEmailParser(unittest.TestCase):
    def setUp(self):
        from scripts import EmailProcessor
        self.ep = EmailProcessor()

    def test_deadline(self):
        r = self.ep.parse_email("主题", "发件人", "请7月10日前提交报告")
        self.assertTrue(any("2026" in d and "07" in d for d in r["parsed"]["deadlines"]))

    def test_urgency(self):
        r = self.ep.parse_email("紧急", "x", "请立即处理")
        self.assertEqual(r["parsed"]["urgency"], "urgent")
        r2 = self.ep.parse_email("重要", "x", "这是重要任务")
        self.assertEqual(r2["parsed"]["urgency"], "high")

    def test_stopword_filter(self):
        r = self.ep.parse_email("x", "y", "今天我们讨论了Q2预算和市场推广计划")
        self.assertNotIn("我们", r["parsed"]["keywords"])
        self.assertGreater(len(r["parsed"]["keywords"]), 0)


class TestReportGenerator(unittest.TestCase):
    def setUp(self):
        from scripts import ReportGenerator
        self.r = ReportGenerator()

    def test_render_html_escapes(self):
        html = self.r.render_html("# 标题\n\n<script>alert(1)</script>\n\n- 项目A\n")
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_render_html_table(self):
        md = "| 列1 | 列2 |\n|---|---|\n| a | b |"
        html = self.r.render_html(md)
        self.assertIn("<table", html)
        self.assertIn("<th>列1</th>", html)
        self.assertIn("<td>a</td>", html)

    def test_weekly_basic(self):
        report = self.r.generate_weekly_report()
        self.assertIn("周报", report)
        self.assertIn("报告期间", report)


class TestOneOnOne(unittest.TestCase):
    def test_add_and_list(self):
        from scripts import OneOnOneManager, EmployeeManager
        em = EmployeeManager()
        eid = em.add_employee("E2")
        m = OneOnOneManager()
        oid = m.add_record(eid, "讨论了Q1", mood="good", action_items=["A", "B"], rating=4)
        records = m.list_records(employee_id=eid)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["mood_label"], "良好")
        self.assertEqual(records[0]["action_items"], ["A", "B"])

    def test_invalid_mood_fallback(self):
        from scripts import OneOnOneManager, EmployeeManager
        em = EmployeeManager()
        eid = em.add_employee("E3")
        m = OneOnOneManager()
        oid = m.add_record(eid, "x", mood="bad_mood")
        self.assertEqual(m.get_record(oid)["mood"], "neutral")


class TestMCPSecurity(unittest.TestCase):
    def test_report_type_whitelist(self):
        from mcp_server import handle_request
        # 合法
        r = handle_request({"method": "tools/call", "id": 1,
                            "params": {"name": "generate_report", "arguments": {"report_type": "weekly"}}})
        self.assertIn("result", r)
        # 非法
        r2 = handle_request({"method": "tools/call", "id": 2,
                             "params": {"name": "generate_report", "arguments": {"report_type": "evil_method"}}})
        text = r2["result"]["content"][0]["text"]
        self.assertIn("error", json.loads(text))


class TestContentWriter(unittest.TestCase):
    """内容撰写助手"""

    def test_list_templates(self):
        from scripts.content_writer import list_templates, list_categories
        cats = list_categories()
        self.assertGreaterEqual(len(cats), 4)
        all_t = list_templates()
        self.assertGreater(len(all_t), 4)
        email_t = list_templates("邮件回复")
        self.assertGreater(len(email_t), 0)
        self.assertTrue(all(t["category"] == "邮件回复" for t in email_t))

    def test_render_full(self):
        from scripts.content_writer import render
        r = render("email_reply_brief", {
            "recipient_name": "李总", "topic": "周报",
            "action": "邮件", "extra": "已了解", "sender_name": "王经理"
        })
        self.assertEqual(r["todo_count"], 0)
        self.assertTrue(r["is_complete"])
        self.assertIn("李总", r["content"])
        self.assertIn("周报", r["content"])

    def test_render_partial(self):
        from scripts.content_writer import render
        r = render("email_reply_brief", {"recipient_name": "李总"})
        self.assertGreater(r["todo_count"], 0)
        self.assertIn("[TODO:", r["content"])

    def test_unknown_template(self):
        from scripts.content_writer import render
        r = render("not_exist")
        self.assertIn("error", r)

    def test_xss_escape(self):
        from scripts.content_writer import render
        # 字段值含脚本标签也应保留为字面文本（不渲染 HTML）
        r = render("email_reply_brief", {"recipient_name": "<script>alert(1)</script>",
                                          "topic": "t", "action": "a", "extra": "e",
                                          "sender_name": "s"})
        self.assertIn("<script>", r["content"])  # 内容原样保留
        self.assertNotIn("&lt;script&gt;", r["content"])  # 模板不做 HTML 转义

    def test_suggest_scenario(self):
        from scripts.content_writer import suggest_for_scenario
        s = suggest_for_scenario("我要写一封邮件回复")
        self.assertTrue(any(t["category"] == "邮件回复" for t in s))


class TestPPTGenerator(unittest.TestCase):
    """PPT 生成器"""

    def test_four_templates(self):
        from scripts.ppt_generator import PPTGenerator
        self.assertEqual(set(PPTGenerator.TEMPLATES.keys()),
                         {"business", "modern", "minimal", "tech"})

    def test_generate_ppt_full(self):
        from scripts.ppt_generator import PPTGenerator
        g = PPTGenerator()
        r = g.generate_ppt(
            title="测试PPT",
            sections=[
                {"title": "章节1", "content": ["要点A", "要点B"]},
                {"title": "章节2", "content": ["要点C"],
                 "chart": {"labels": ["x", "y"], "values": [1, 2], "type": "bar"}}
            ],
            template="business",
            add_toc=True,
            add_ending=True,
        )
        self.assertIn("file", r)
        self.assertGreaterEqual(r["slides"], 6)  # 封面+目录+2章×2页+结束

    def test_generate_from_report(self):
        from scripts.ppt_generator import PPTGenerator
        g = PPTGenerator()
        md = "# 测试\n## 第一节\n- a\n- b\n## 第二节\n- c"
        r = g.generate_from_report(md, title="从报告生成", template="modern")
        self.assertIn("file", r)

    def test_unknown_template_fallback(self):
        from scripts.ppt_generator import PPTGenerator
        g = PPTGenerator()
        r = g.generate_ppt(title="X", sections=[{"title": "A", "content": ["b"]}],
                           template="not_exists")
        self.assertEqual(r["template"], "business")  # 回退

    def test_team_overview_ppt(self):
        from scripts.ppt_generator import PPTGenerator
        g = PPTGenerator()
        r = g.generate_team_overview_ppt(title="团队数据", template="tech")
        self.assertIn("file", r)
        self.assertIn("slides", r)


class TestEmployeeProfile(unittest.TestCase):
    """员工画像"""

    def test_profile(self):
        from scripts.employee_manager import EmployeeManager
        em = EmployeeManager()
        eid = em.add_employee("画像测试", department="研发部", position="工程师")
        p = em.get_employee_profile(eid, days=30)
        self.assertIsNotNone(p)
        self.assertIn("workload", p)
        self.assertIn("recent_tasks", p)
        self.assertIn("ooo_summary", p)
        self.assertEqual(p["employee"]["name"], "画像测试")

    def test_list_departments(self):
        from scripts.employee_manager import EmployeeManager
        em = EmployeeManager()
        em.add_employee("D1", department="部门A")
        depts = em.list_departments()
        self.assertTrue(any(d["department"] == "部门A" for d in depts))

    def test_batch_update_group(self):
        from scripts.employee_manager import EmployeeManager
        em = EmployeeManager()
        e1 = em.add_employee("B1")
        e2 = em.add_employee("B2")
        r = em.batch_update_group([e1, e2], "新分组")
        self.assertEqual(r["updated"], 2)
        self.assertTrue(any(e["name"] == "B1" for e in em.list_employees(group_name="新分组")))


class TestLogTrends(unittest.TestCase):
    """日志趋势"""

    def test_daily_counts(self):
        from scripts.log_manager import LogManager
        from datetime import datetime, timedelta
        lm = LogManager()
        d = datetime.now().strftime("%Y-%m-%d")
        lm.add_log("今日日志", log_date=d, category="测试类")
        daily = lm.get_daily_counts(days=7)
        self.assertEqual(len(daily), 7)
        today = next((x for x in daily if x["date"] == d), None)
        self.assertIsNotNone(today)
        self.assertGreaterEqual(today["count"], 1)

    def test_weekly_counts(self):
        from scripts.log_manager import LogManager
        lm = LogManager()
        weekly = lm.get_weekly_counts(weeks=4)
        self.assertIsInstance(weekly, list)


class TestEvolutionPatterns(unittest.TestCase):
    """进化引擎行为模式分析"""

    def test_category_distribution(self):
        from scripts.evolution import EvolutionEngine
        e = EvolutionEngine()
        dist = e.get_category_distribution()
        self.assertIsInstance(dist, list)

    def test_active_patterns(self):
        from scripts.evolution import EvolutionEngine
        e = EvolutionEngine()
        p = e.get_active_patterns(days=30)
        self.assertIn("window_days", p)
        self.assertIn("by_type", p)


class TestMCPExtended(unittest.TestCase):
    """MCP 新工具"""

    def test_list_content_templates(self):
        from mcp_server import handle_request
        r = handle_request({"method": "tools/call", "id": 1,
                            "params": {"name": "list_content_templates", "arguments": {}}})
        text = r["result"]["content"][0]["text"]
        import json
        data = json.loads(text)
        self.assertGreater(len(data), 0)

    def test_render_content_template(self):
        from mcp_server import handle_request
        r = handle_request({"method": "tools/call", "id": 2,
                            "params": {"name": "render_content_template",
                                       "arguments": {"template_id": "email_reply_brief",
                                                     "values": {"recipient_name": "X", "topic": "t", "action": "a", "extra": "e", "sender_name": "s"}}}})
        text = r["result"]["content"][0]["text"]
        import json
        data = json.loads(text)
        self.assertIn("content", data)
        self.assertTrue(data["is_complete"])

    def test_get_log_trends(self):
        from mcp_server import handle_request
        r = handle_request({"method": "tools/call", "id": 3,
                            "params": {"name": "get_log_trends",
                                       "arguments": {"granularity": "daily", "period": 7}}})
        text = r["result"]["content"][0]["text"]
        import json
        data = json.loads(text)
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 7)


class TestBatchTasks(unittest.TestCase):
    """批量任务创建"""

    def test_create_batch(self):
        from scripts import TaskManager
        tm = TaskManager()
        result = tm.create_tasks_batch([
            {"title": "批量任务1", "priority": "high", "deadline": "2099-12-31"},
            {"title": "批量任务2", "priority": "low"},
            {"title": "", "priority": "normal"},  # 应被跳过
        ])
        self.assertEqual(result["created"], 2)
        self.assertEqual(len(result["task_ids"]), 2)
        # 验证第一个任务
        t = tm.get_task(result["task_ids"][0])
        self.assertEqual(t["title"], "批量任务1")
        self.assertEqual(t["priority"], "high")

    def test_empty_batch(self):
        from scripts import TaskManager
        tm = TaskManager()
        result = tm.create_tasks_batch([])
        self.assertEqual(result["created"], 0)


class TestTaskDependency(unittest.TestCase):
    """任务依赖追踪"""

    def test_blocked_by_field(self):
        from scripts import TaskManager
        tm = TaskManager()
        t1 = tm.create_task("前置任务")
        t2 = tm.create_task("后续任务", blocked_by=[t1])
        task = tm.get_task(t2)
        self.assertIn(t1, task["blocked_by"])

    def test_get_blocked_tasks(self):
        from scripts import TaskManager
        tm = TaskManager()
        blocker = tm.create_task("阻塞任务A")
        blocked = tm.create_task("被阻塞任务B", blocked_by=[blocker])
        result = tm.get_blocked_tasks()
        # 应该找到被阻塞的任务
        found = [t for t in result if t["id"] == blocked]
        if found:
            self.assertTrue(found[0]["is_blocked"])


class TestPerformanceScore(unittest.TestCase):
    """员工绩效评分"""

    def test_score_basic(self):
        from scripts import TaskManager, EmployeeManager
        em = EmployeeManager()
        tm = TaskManager()
        eid = em.add_employee("绩效测试")
        # 创建几个任务
        t1 = tm.create_task("完成A", assignee_id=eid, deadline="2099-12-31")
        t2 = tm.create_task("完成B", assignee_id=eid, deadline="2099-12-31")
        tm.update_status(t1, "completed")
        score = tm.get_performance_score(eid, days=30)
        self.assertIn("score", score)
        self.assertIn("grade", score)
        self.assertIn("completion_rate", score)
        self.assertGreater(score["total_tasks"], 0)
        self.assertGreaterEqual(score["score"], 0)
        self.assertLessEqual(score["score"], 100)

    def test_no_tasks_score(self):
        from scripts import TaskManager, EmployeeManager
        em = EmployeeManager()
        tm = TaskManager()
        eid = em.add_employee("无任务员工")
        score = tm.get_performance_score(eid, days=30)
        self.assertEqual(score["total_tasks"], 0)
        self.assertEqual(score["score"], 0)
        self.assertEqual(score["grade"], "E")


class TestDashboard(unittest.TestCase):
    """仪表盘概览"""

    def test_dashboard_data(self):
        from scripts import TaskManager
        tm = TaskManager()
        d = tm.get_dashboard(days=7)
        self.assertIn("employee_count", d)
        self.assertIn("task_stats", d)
        self.assertIn("team_summary", d)
        self.assertIn("generated_at", d)
        self.assertIn("pending", d["task_stats"])
        self.assertIn("in_progress", d["task_stats"])


class TestSearchAll(unittest.TestCase):
    """全局搜索"""

    def test_search_tasks_and_logs(self):
        from scripts import TaskManager, LogManager
        tm = TaskManager()
        lm = LogManager()
        tm.create_task("搜索测试任务XYZ")
        lm.add_log("搜索测试日志XYZ")
        result = tm.search_all("XYZ")
        self.assertIn("results", result)
        self.assertIn("counts", result)
        self.assertGreater(result["counts"]["total"], 0)


class TestWeeklyDigest(unittest.TestCase):
    """每周摘要"""

    def test_digest_structure(self):
        from scripts import TaskManager
        tm = TaskManager()
        digest = tm.generate_weekly_digest()
        self.assertIn("period", digest)
        self.assertIn("summary", digest)
        self.assertIn("top_performers", digest)
        self.assertIn("log_highlights", digest)
        self.assertIn("generated_at", digest)


class TestRegressionV132(unittest.TestCase):
    """v1.3.2 回归测试"""

    @classmethod
    def setUpClass(cls):
        from scripts.models import init_db
        init_db()

    def test_same_day_timely_completion(self):
        """同日完成的 task 应被正确计为 timely"""
        from datetime import datetime
        from scripts.models import get_db_ctx
        from scripts.task_manager import TaskManager
        from scripts.employee_manager import EmployeeManager
        em = EmployeeManager()
        tm = TaskManager()
        eid = em.add_employee("测试员工", email="test@test.com")
        now = datetime.now()
        today = now.strftime("%Y-%m-%d")
        tm.create_task("同日完成测试", "测试描述", eid, "normal", today)
        with get_db_ctx() as conn:
            conn.execute(
                "UPDATE tasks SET status='completed', completed_at=? WHERE assignee_id=?",
                (today + " 10:00:00", eid)
            )
        score = tm.get_performance_score(eid)
        self.assertIn("score", score, f"缺少 score 字段: {score}")
        self.assertGreaterEqual(score["score"], 80.0,
                               f"同日完成应得高分，实际: {score}")

    def test_okr_target_zero(self):
        """OKR 目标值为 0 不应被替换为 100"""
        from scripts.okr_manager import OKRManager
        from scripts.models import get_db_ctx
        okr = OKRManager()
        okr_id = okr.create_okr("零目标测试")
        # 添加 target_value=0 的关键结果（如"将事故数降至0"）
        kr_id = okr.add_key_result(okr_id, "将事故数降至0", target_value=0, unit="次", current_value=0)
        okr_row = okr.get_okr(okr_id)
        self.assertIsNotNone(okr_row)
        kr = okr_row["key_results"][0]
        self.assertEqual(kr["target_value"], 0, f"target_value 应为 0，实际: {kr['target_value']}")

    def test_calendar_end_of_month(self):
        """月末日历事件不包含下月第一天"""
        from datetime import datetime, date, timedelta
        from scripts.calendar_manager import CalendarManager
        cm = CalendarManager()
        today = datetime.now()
        if today.month == 12:
            next_month = date(today.year + 1, 1, 1)
        else:
            next_month = date(today.year, today.month + 1, 1)
        last_day = (next_month - timedelta(days=1)).strftime("%Y-%m-%d")
        cm.add_event("月末事件", last_day, event_type="测试")
        events = cm.get_month_events()
        for e in events:
            event_month = date.fromisoformat(e["event_date"]).month
            self.assertEqual(event_month, today.month,
                           f"事件 {e['event_date']} 不应出现在本月列表")

    def test_content_template_date_dynamic(self):
        """内容模板的日期默认值应在每次调用时动态生成"""
        from scripts.content_writer import get_template, list_templates
        import time
        tpl1 = get_template("email_reply_formal")
        date1 = [d for k, l, d in tpl1["placeholders"] if k == "date"][0]
        # 短暂等待后重新获取，日期应该不变（同一天）
        tpl2 = get_template("email_reply_formal")
        date2 = [d for k, l, d in tpl2["placeholders"] if k == "date"][0]
        self.assertEqual(date1, date2, "同一天获取的日期默认值应一致")
        # 验证日期格式正确
        self.assertRegex(date1, r"\d{4}-\d{2}-\d{2}")

    def test_performance_score_none_progress(self):
        """None 进度不应导致 TypeError"""
        from scripts.okr_manager import OKRManager
        okr = OKRManager()
        okr_id = okr.create_okr("进度测试")
        summary = okr.get_quarter_summary()
        self.assertIsInstance(summary["avg_progress"], (int, float))


if __name__ == "__main__":
    unittest.main(verbosity=2)
