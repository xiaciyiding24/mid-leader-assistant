# -*- coding: utf-8 -*-
"""新功能测试 (v1.3) — Dashboard、SearchEngine、Task扩展、Employee扩展、MCP工具"""
import os
import sys
import json
import unittest
from pathlib import Path
from datetime import datetime, timedelta

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class TestDashboardModule(unittest.TestCase):
    """scripts/dashboard.py — Dashboard 类测试"""

    @classmethod
    def setUpClass(cls):
        from scripts.models import init_db
        init_db()

    def test_overview_returns_all_keys(self):
        from scripts.dashboard import Dashboard
        d = Dashboard()
        result = d.get_overview()
        for key in ("team_size", "active_tasks", "completion_rate",
                     "upcoming_events", "recent_logs", "total_tasks", "completed_tasks"):
            self.assertIn(key, result)
        self.assertIsInstance(result["upcoming_events"], list)
        self.assertIsInstance(result["recent_logs"], list)

    def test_health_returns_all_keys(self):
        from scripts.dashboard import Dashboard
        d = Dashboard()
        result = d.get_team_health()
        for key in ("avg_completion_days", "overdue_count", "overdue_rate",
                     "avg_1on1_per_person_30d", "team_1on1_details"):
            self.assertIn(key, result)
        self.assertIsInstance(result["team_1on1_details"], list)

    def test_alerts_returns_all_keys(self):
        from scripts.dashboard import Dashboard
        d = Dashboard()
        result = d.get_alerts()
        for key in ("overdue_tasks", "upcoming_deadlines_3d",
                     "employees_without_recent_1on1", "alert_summary"):
            self.assertIn(key, result)
        for sub in ("overdue_count", "upcoming_count", "no_1on1_count"):
            self.assertIn(sub, result["alert_summary"])

    def test_alerts_detects_overdue(self):
        from scripts.dashboard import Dashboard
        from scripts.employee_manager import EmployeeManager
        from scripts.task_manager import TaskManager
        em = EmployeeManager()
        tm = TaskManager()
        eid = em.add_employee("DashAlertTest")
        tm.create_task("逾期Dash", assignee_id=eid, deadline="2020-01-01")
        d = Dashboard()
        r = d.get_alerts()
        self.assertGreaterEqual(len(r["overdue_tasks"]), 1)

    def test_alerts_detects_no_1on1(self):
        from scripts.dashboard import Dashboard
        from scripts.employee_manager import EmployeeManager
        em = EmployeeManager()
        em.add_employee("DashNo1on1")
        d = Dashboard()
        r = d.get_alerts()
        names = [e["name"] for e in r["employees_without_recent_1on1"]]
        self.assertIn("DashNo1on1", names)


class TestSearchEngineModule(unittest.TestCase):
    """scripts/search_engine.py — SearchEngine 类测试"""

    def test_empty_query(self):
        from scripts.search_engine import SearchEngine
        se = SearchEngine()
        self.assertEqual(se.search(""), [])
        self.assertEqual(se.search("   "), [])
        self.assertEqual(se.search(None), [])

    def test_search_tasks(self):
        from scripts.search_engine import SearchEngine
        from scripts.task_manager import TaskManager
        tm = TaskManager()
        tm.create_task("SE测试Task搜索", "描述内容")
        se = SearchEngine()
        results = se.search("SE测试Task")
        task_hits = [r for r in results if r["source"] == "task"]
        self.assertGreaterEqual(len(task_hits), 1)
        self.assertGreater(task_hits[0]["score"], 0)

    def test_search_employees(self):
        from scripts.search_engine import SearchEngine
        from scripts.employee_manager import EmployeeManager
        em = EmployeeManager()
        em.add_employee("SE测试Employee", department="搜索部")
        se = SearchEngine()
        results = se.search("SE测试Employee")
        emp_hits = [r for r in results if r["source"] == "employee"]
        self.assertGreaterEqual(len(emp_hits), 1)

    def test_search_logs(self):
        from scripts.search_engine import SearchEngine
        from scripts.log_manager import LogManager
        lm = LogManager()
        lm.add_log("SE测试Log日志内容")
        se = SearchEngine()
        results = se.search("SE测试Log")
        log_hits = [r for r in results if r["source"] == "log"]
        self.assertGreaterEqual(len(log_hits), 1)

    def test_search_meetings(self):
        from scripts.search_engine import SearchEngine
        from scripts.calendar_manager import CalendarManager
        cm = CalendarManager()
        cm.add_event("SE测试会议", "2099-12-31")
        se = SearchEngine()
        results = se.search("SE测试会议")
        meeting_hits = [r for r in results if r["source"] == "meeting"]
        self.assertGreaterEqual(len(meeting_hits), 1)

    def test_results_ranked_by_score(self):
        from scripts.search_engine import SearchEngine
        from scripts.task_manager import TaskManager
        from scripts.employee_manager import EmployeeManager
        tm = TaskManager()
        em = EmployeeManager()
        tm.create_task("RankScoreTest")
        em.add_employee("RankScoreTest")
        se = SearchEngine()
        results = se.search("RankScoreTest")
        scores = [r["score"] for r in results]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_result_structure(self):
        from scripts.search_engine import SearchEngine
        from scripts.task_manager import TaskManager
        tm = TaskManager()
        tm.create_task("StructTestSE")
        se = SearchEngine()
        results = se.search("StructTestSE")
        self.assertGreater(len(results), 0)
        for r in results:
            for key in ("source", "id", "title", "summary", "score"):
                self.assertIn(key, r)


class TestBatchCreateNew(unittest.TestCase):
    """TaskManager.batch_create 测试"""

    def test_batch_create(self):
        from scripts.task_manager import TaskManager
        tm = TaskManager()
        ids = tm.batch_create([
            {"title": "新批量1", "priority": "high"},
            {"title": "新批量2"},
            {"title": "新批量3", "deadline": "2099-12-31"},
        ])
        self.assertEqual(len(ids), 3)
        for tid in ids:
            self.assertIsNotNone(tm.get_task(tid))

    def test_batch_create_empty(self):
        from scripts.task_manager import TaskManager
        tm = TaskManager()
        self.assertEqual(tm.batch_create([]), [])

    def test_batch_create_skips_no_title(self):
        from scripts.task_manager import TaskManager
        tm = TaskManager()
        ids = tm.batch_create([
            {"title": "有效"},
            {"description": "无标题"},
            {"title": "有效2"},
        ])
        self.assertEqual(len(ids), 2)


class TestAddDependency(unittest.TestCase):
    """TaskManager.add_dependency 测试"""

    def test_add_dependency(self):
        from scripts.task_manager import TaskManager
        tm = TaskManager()
        t1 = tm.create_task("Dep上游")
        t2 = tm.create_task("Dep下游")
        r = tm.add_dependency(t2, t1)
        self.assertTrue(r["added"])
        self.assertEqual(r["task_id"], t2)
        self.assertEqual(r["blocked_by"], t1)

    def test_cannot_depend_self(self):
        from scripts.task_manager import TaskManager
        tm = TaskManager()
        t = tm.create_task("自依赖")
        r = tm.add_dependency(t, t)
        self.assertIn("error", r)

    def test_nonexistent_task(self):
        from scripts.task_manager import TaskManager
        tm = TaskManager()
        r = tm.add_dependency(999999, 999998)
        self.assertIn("error", r)

    def test_get_blocked_after_dep(self):
        from scripts.task_manager import TaskManager
        tm = TaskManager()
        up = tm.create_task("DepBlock上游")
        down = tm.create_task("DepBlock下游")
        tm.add_dependency(down, up)
        blocked = tm.get_blocked_tasks()
        ids = [t["id"] for t in blocked]
        self.assertIn(down, ids)

    def test_not_blocked_when_upstream_done(self):
        from scripts.task_manager import TaskManager
        tm = TaskManager()
        up = tm.create_task("DepDone上游")
        down = tm.create_task("DepDone下游")
        tm.add_dependency(down, up)
        tm.update_status(up, "completed")
        blocked = tm.get_blocked_tasks()
        # The task may still appear in the list but with is_blocked=False
        found = [t for t in blocked if t["id"] == down]
        if found:
            self.assertFalse(found[0]["is_blocked"])


class TestPerformanceScoreNew(unittest.TestCase):
    """EmployeeManager.get_performance_score 测试"""

    def test_score_keys(self):
        from scripts.employee_manager import EmployeeManager
        em = EmployeeManager()
        eid = em.add_employee("PSNewTest")
        score = em.get_performance_score(eid)
        self.assertIn("overall_score", score)
        self.assertIn("breakdown", score)
        self.assertIn("weights", score)

    def test_score_range(self):
        from scripts.employee_manager import EmployeeManager
        em = EmployeeManager()
        eid = em.add_employee("PSRange")
        score = em.get_performance_score(eid)
        self.assertGreaterEqual(score["overall_score"], 0)
        self.assertLessEqual(score["overall_score"], 100)

    def test_score_with_good_performance(self):
        from scripts.employee_manager import EmployeeManager
        from scripts.task_manager import TaskManager
        from scripts.one_on_one import OneOnOneManager
        em = EmployeeManager()
        tm = TaskManager()
        oom = OneOnOneManager()
        eid = em.add_employee("PSGood")
        for i in range(5):
            tid = tm.create_task(f"好绩效New-{i}", assignee_id=eid, deadline="2099-12-31")
            tm.update_status(tid, "completed")
        for i in range(3):
            oom.add_record(eid, f"1on1-{i}", mood="good")
        score = em.get_performance_score(eid)
        self.assertGreater(score["overall_score"], 50)


class TestTeamRankingNew(unittest.TestCase):
    """EmployeeManager.get_team_ranking 测试"""

    def test_ranking_basic(self):
        from scripts.employee_manager import EmployeeManager
        from scripts.task_manager import TaskManager
        from scripts.one_on_one import OneOnOneManager
        em = EmployeeManager()
        tm = TaskManager()
        oom = OneOnOneManager()

        e1 = em.add_employee("RankNewA")
        e2 = em.add_employee("RankNewB")
        for i in range(3):
            tid = tm.create_task(f"RNA-{i}", assignee_id=e1, deadline="2099-12-31")
            tm.update_status(tid, "completed")
        oom.add_record(e1, "R1", mood="good")
        oom.add_record(e1, "R2", mood="great")
        tm.create_task("RNB-0", assignee_id=e2)

        rankings = em.get_team_ranking()
        self.assertIsInstance(rankings, list)
        self.assertGreaterEqual(len(rankings), 2)
        for r in rankings:
            self.assertIn("rank", r)
            self.assertIn("overall_score", r)
        r1 = next(r for r in rankings if r["employee_id"] == e1)
        r2 = next(r for r in rankings if r["employee_id"] == e2)
        self.assertLess(r1["rank"], r2["rank"])


class TestMCPNewToolsV3(unittest.TestCase):
    """MCP新工具测试 — 使用新模块"""

    def test_dashboard_overview(self):
        from mcp_server import handle_request
        r = handle_request({"method": "tools/call", "id": 200,
                            "params": {"name": "get_dashboard_overview", "arguments": {}}})
        data = json.loads(r["result"]["content"][0]["text"])
        self.assertIn("team_size", data)
        self.assertIn("completion_rate", data)

    def test_team_health(self):
        from mcp_server import handle_request
        r = handle_request({"method": "tools/call", "id": 201,
                            "params": {"name": "get_team_health", "arguments": {}}})
        data = json.loads(r["result"]["content"][0]["text"])
        self.assertIn("overdue_rate", data)
        self.assertIn("avg_1on1_per_person_30d", data)

    def test_alerts(self):
        from mcp_server import handle_request
        r = handle_request({"method": "tools/call", "id": 202,
                            "params": {"name": "get_alerts", "arguments": {}}})
        data = json.loads(r["result"]["content"][0]["text"])
        self.assertIn("overdue_tasks", data)
        self.assertIn("alert_summary", data)

    def test_global_search(self):
        from mcp_server import handle_request
        from scripts.task_manager import TaskManager
        tm = TaskManager()
        tm.create_task("MCPv3搜索Target")
        r = handle_request({"method": "tools/call", "id": 203,
                            "params": {"name": "global_search", "arguments": {"query": "MCPv3搜索Target"}}})
        data = json.loads(r["result"]["content"][0]["text"])
        self.assertIsInstance(data, list)
        self.assertGreater(len(data), 0)
        self.assertEqual(data[0]["source"], "task")

    def test_batch_create_tasks(self):
        from mcp_server import handle_request
        r = handle_request({"method": "tools/call", "id": 204,
                            "params": {"name": "batch_create_tasks", "arguments": {
                                "tasks": [{"title": "MCPv3批量A"}, {"title": "MCPv3批量B"}]
                            }}})
        data = json.loads(r["result"]["content"][0]["text"])
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 2)

    def test_add_task_dependency(self):
        from mcp_server import handle_request
        from scripts.task_manager import TaskManager
        tm = TaskManager()
        t1 = tm.create_task("MCPv3上游")
        t2 = tm.create_task("MCPv3下游")
        r = handle_request({"method": "tools/call", "id": 205,
                            "params": {"name": "add_task_dependency", "arguments": {
                                "task_id": t2, "blocked_by_task_id": t1
                            }}})
        data = json.loads(r["result"]["content"][0]["text"])
        self.assertTrue(data["added"])

    def test_get_blocked_tasks(self):
        from mcp_server import handle_request
        r = handle_request({"method": "tools/call", "id": 206,
                            "params": {"name": "get_blocked_tasks", "arguments": {}}})
        data = json.loads(r["result"]["content"][0]["text"])
        self.assertIsInstance(data, list)

    def test_performance_score(self):
        from mcp_server import handle_request
        from scripts.employee_manager import EmployeeManager
        em = EmployeeManager()
        eid = em.add_employee("MCPv3Perf")
        r = handle_request({"method": "tools/call", "id": 207,
                            "params": {"name": "get_performance_score", "arguments": {"employee_id": eid}}})
        data = json.loads(r["result"]["content"][0]["text"])
        self.assertIn("overall_score", data)
        self.assertIn("breakdown", data)

    def test_team_ranking(self):
        from mcp_server import handle_request
        r = handle_request({"method": "tools/call", "id": 208,
                            "params": {"name": "get_team_ranking", "arguments": {}}})
        data = json.loads(r["result"]["content"][0]["text"])
        self.assertIsInstance(data, list)


class TestNewImports(unittest.TestCase):
    """测试 __init__.py 导出新模块"""

    def test_import_dashboard(self):
        from scripts import Dashboard
        self.assertIsNotNone(Dashboard())

    def test_import_search_engine(self):
        from scripts import SearchEngine
        self.assertIsNotNone(SearchEngine())


class TestReportMarkdown(unittest.TestCase):
    """v1.6: ReportGenerator.export_to_markdown 测试。"""

    def test_export_to_markdown(self):
        from scripts.report_generator import ReportGenerator
        rg = ReportGenerator()
        content = "# 周报\n\n## 本周工作\n- 完成A\n- 完成B\n"
        r = rg.export_to_markdown(content)
        self.assertNotIn("error", r)
        self.assertEqual(r["format"], "md")
        self.assertTrue(r["file"].endswith(".md"))
        from pathlib import Path
        self.assertTrue(Path(r["file"]).exists())
        text = Path(r["file"]).read_text(encoding="utf-8")
        self.assertIn("周报", text)

    def test_export_to_markdown_custom_filename(self):
        from scripts.report_generator import ReportGenerator
        rg = ReportGenerator()
        r = rg.export_to_markdown("# 月报\n", filename="custom.json")
        self.assertTrue(r["file"].endswith(".md"))
        self.assertIn("custom", r["file"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
