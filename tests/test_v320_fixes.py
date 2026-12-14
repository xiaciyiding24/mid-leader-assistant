# -*- coding: utf-8 -*-
"""v3.2.0 修复回归测试

覆盖 5 处修复：
1. models.list_backups 缺失 datetime 导入（NameError）
2. team_analytics 协作网络笛卡尔积（边计数虚高 N 倍）
3. team_analytics 情绪趋势小样本 older_avg 误算为 0（假"上升"）
4. work_logs 新增 employee_id + turnover_alert 按员工过滤日志活跃度
5. export_manager 默认输出到 tempdir（支持 MID_LEADER_EXPORTS_DIR 环境变量）

DB/输出隔离由 conftest.py autouse fixture 提供，本文件无需额外处理。
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timedelta

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class TestBackupFix(unittest.TestCase):
    """修复1：list_backups 曾因 datetime 未导入而 NameError"""

    def test_backup_then_list(self):
        from scripts.models import backup_db, list_backups
        r = backup_db()
        self.assertIn("backup_path", r)
        listing = list_backups()  # 修复前此处抛 NameError: name 'datetime' is not defined
        self.assertIn("backups", listing)
        self.assertGreaterEqual(listing["count"], 1)
        first = listing["backups"][0]
        for key in ("name", "size", "modified"):
            self.assertIn(key, first)

    def test_list_backups_empty_dir(self):
        from scripts import models
        # 将 DB_PATH 指到一个无 backups 子目录的临时位置
        backup_dir = models.DB_PATH.parent / "backups"
        if backup_dir.exists():
            for f in backup_dir.glob("*.db"):
                f.unlink()
        listing = models.list_backups()
        self.assertEqual(listing["count"], 0)


class TestCollaborationNetworkFix(unittest.TestCase):
    """修复2：LEFT JOIN employees e1 ON 1=1 笛卡尔积导致边计数虚高"""

    def test_edge_count_not_inflated(self):
        from scripts.employee_manager import EmployeeManager
        from scripts.task_manager import TaskManager
        from scripts.team_analytics import TeamAnalyticsManager
        em = EmployeeManager()
        tm = TaskManager()
        ids = [em.add_employee(f"协作修复{i}") for i in range(3)]
        tm.create_task("协作任务A", assignee_id=ids[0])
        tm.create_task("协作任务B", assignee_id=ids[1])

        result = TeamAnalyticsManager().analyze_collaboration_network()
        # 2 条任务 → 恰好 2 条协作边；修复前为 2 * 员工数
        self.assertEqual(result["total_connections"], 2)
        weights = [e["weight"] for e in result["edges"]]
        self.assertTrue(all(w == 1 for w in weights),
                        f"边权重被笛卡尔积放大: {weights}")

    def test_hubs_degree_correct(self):
        from scripts.employee_manager import EmployeeManager
        from scripts.task_manager import TaskManager
        from scripts.team_analytics import TeamAnalyticsManager
        em = EmployeeManager()
        tm = TaskManager()
        eid = em.add_employee("枢纽员工")
        tm.create_task("枢纽任务1", assignee_id=eid)
        tm.create_task("枢纽任务2", assignee_id=eid)

        result = TeamAnalyticsManager().analyze_collaboration_network()
        hub = next(h for h in result["hubs"] if h["name"] == "领导")
        # 领导发出2条任务 → 度数为2，修复前被放大 N 倍
        self.assertEqual(hub["connections"], 2)


class TestMoodTrendFix(unittest.TestCase):
    """修复3：记录≤3条时 older_avg 误算为 0 导致假"上升" """

    def _add_oono(self, conn, eid, date_str, mood):
        conn.execute(
            "INSERT INTO one_on_one (employee_id, meeting_date, content, mood) VALUES (?,?,?,?)",
            (eid, date_str, "测试谈话", mood)
        )
        conn.commit()

    def test_small_sample_not_rising(self):
        from scripts.employee_manager import EmployeeManager
        from scripts.team_analytics import TeamAnalyticsManager
        from scripts.models import get_db
        em = EmployeeManager()
        eid = em.add_employee("小样本员工")
        conn = get_db()
        try:
            today = datetime.now()
            for i in range(2):
                self._add_oono(conn, eid, (today - timedelta(days=i * 3)).strftime("%Y-%m-%d"), "good")
        finally:
            conn.close()

        result = TeamAnalyticsManager().analyze_mood_trend(employee_id=eid)
        trend = result["trends"][eid]
        # 仅2条记录无对比基准 → 应判定平稳，修复前误判"上升"
        self.assertIn("平稳", trend["trend"])
        self.assertEqual(result["alerts"], [])

    def test_declining_still_detected(self):
        from scripts.employee_manager import EmployeeManager
        from scripts.team_analytics import TeamAnalyticsManager
        from scripts.models import get_db
        em = EmployeeManager()
        eid = em.add_employee("情绪下降员工")
        conn = get_db()
        try:
            today = datetime.now()
            moods = ["great", "great", "great", "bad", "bad", "bad"]
            for i, mood in enumerate(moods):
                self._add_oono(conn, eid, (today - timedelta(days=(len(moods) - i) * 5)).strftime("%Y-%m-%d"), mood)
        finally:
            conn.close()

        result = TeamAnalyticsManager().analyze_mood_trend(employee_id=eid)
        self.assertEqual(len(result["alerts"]), 1)
        self.assertIn("下降", result["alerts"][0])

    def test_team_wide_query_no_sql_hack(self):
        """全团队查询路径（原 .replace() hack 处）正常返回"""
        from scripts.employee_manager import EmployeeManager
        from scripts.team_analytics import TeamAnalyticsManager
        from scripts.models import get_db
        em = EmployeeManager()
        eid = em.add_employee("全团队查询员工")
        conn = get_db()
        try:
            self._add_oono(conn, eid, datetime.now().strftime("%Y-%m-%d"), "neutral")
        finally:
            conn.close()

        result = TeamAnalyticsManager().analyze_mood_trend()
        self.assertIn("trends", result)
        self.assertIn("alerts", result)
        self.assertIn(eid, result["trends"])


class TestLogActivityPerEmployee(unittest.TestCase):
    """修复4：work_logs.employee_id + 离职预警按员工过滤日志活跃度"""

    def test_add_log_with_employee_id(self):
        from scripts.log_manager import LogManager
        from scripts.models import get_db
        lm = LogManager()
        log_id = lm.add_log("员工专属日志", employee_id=42)
        conn = get_db()
        try:
            row = conn.execute("SELECT employee_id FROM work_logs WHERE id=?", (log_id,)).fetchone()
        finally:
            conn.close()
        self.assertEqual(row["employee_id"], 42)

    def test_add_log_backward_compatible(self):
        from scripts.log_manager import LogManager
        from scripts.models import get_db
        lm = LogManager()
        log_id = lm.add_log("无归属日志")
        conn = get_db()
        try:
            row = conn.execute("SELECT employee_id FROM work_logs WHERE id=?", (log_id,)).fetchone()
        finally:
            conn.close()
        self.assertIsNone(row["employee_id"])

    def test_turnover_uses_employee_own_logs(self):
        """有近期日志的员工 → 正常分；无归属日志的员工 → 中性分，互不干扰"""
        from scripts.employee_manager import EmployeeManager
        from scripts.log_manager import LogManager
        from scripts.turnover_alert import TurnoverAlertManager
        em = EmployeeManager()
        lm = LogManager()
        eid_active = em.add_employee("日志活跃员工")
        eid_silent = em.add_employee("日志静默员工")
        lm.add_log("今天推进了任务", employee_id=eid_active)

        tam = TurnoverAlertManager()
        active = tam.assess_employee(eid_active)
        silent = tam.assess_employee(eid_silent)
        # 活跃员工：近14天有日志 → 15 正常
        self.assertEqual(active["dimensions"]["log_activity"]["score"], 15)
        # 静默员工：从未有归属日志 → 30 无数据（而非修复前的全团队误判）
        self.assertEqual(silent["dimensions"]["log_activity"]["score"], 30)
        self.assertIn("无数据", silent["dimensions"]["log_activity"]["signal"])

    def test_turnover_history_but_recent_silent(self):
        """有历史日志但近14天静默 → 活跃度极低（60分）"""
        from scripts.employee_manager import EmployeeManager
        from scripts.log_manager import LogManager
        from scripts.turnover_alert import TurnoverAlertManager
        em = EmployeeManager()
        lm = LogManager()
        eid = em.add_employee("近期静默员工")
        lm.add_log("三个月前的日志", log_date="2020-01-01", employee_id=eid)

        result = TurnoverAlertManager().assess_employee(eid)
        self.assertEqual(result["dimensions"]["log_activity"]["score"], 60)


class TestExportTempdir(unittest.TestCase):
    """修复5：导出默认输出到 tempdir，支持 MID_LEADER_EXPORTS_DIR"""

    def test_resolve_default_dir(self):
        from scripts.export_manager import _resolve_exports_dir
        old = os.environ.pop("MID_LEADER_EXPORTS_DIR", None)
        try:
            d = _resolve_exports_dir()
        finally:
            if old is not None:
                os.environ["MID_LEADER_EXPORTS_DIR"] = old
        self.assertIn("mid-leader-assistant", str(d))
        self.assertIn("exports", str(d))
        self.assertTrue(str(d).startswith(tempfile.gettempdir()))

    def test_env_var_overrides_dir(self):
        from scripts.export_manager import _resolve_exports_dir
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("MID_LEADER_EXPORTS_DIR")
            os.environ["MID_LEADER_EXPORTS_DIR"] = tmp
            try:
                self.assertEqual(str(_resolve_exports_dir()), tmp)
            finally:
                if old is None:
                    del os.environ["MID_LEADER_EXPORTS_DIR"]
                else:
                    os.environ["MID_LEADER_EXPORTS_DIR"] = old

    def test_export_employees_default_path_in_env_dir(self):
        from scripts.export_manager import export_employees
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("MID_LEADER_EXPORTS_DIR")
            os.environ["MID_LEADER_EXPORTS_DIR"] = tmp
            try:
                r = export_employees()  # 不传路径 → 走环境变量目录
            finally:
                if old is None:
                    del os.environ["MID_LEADER_EXPORTS_DIR"]
                else:
                    os.environ["MID_LEADER_EXPORTS_DIR"] = old
            self.assertIn("file", r)
            self.assertTrue(os.path.exists(r["file"]))
            self.assertEqual(str(Path(r["file"]).parent), tmp)
            self.assertFalse(r["file"].startswith("data/"))


if __name__ == "__main__":
    unittest.main()
