# -*- coding: utf-8 -*-
"""Mode A（零依赖模式）测试 — 验证 JSON 文件结构和操作逻辑 (v1.4)"""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from datetime import datetime


class TestModeAZeroDep(unittest.TestCase):
    """测试 Mode A 零依赖模式的文件结构和操作"""

    @classmethod
    def setUpClass(cls):
        cls.tmpdir = Path(tempfile.mkdtemp(prefix="leader_test_"))
        cls.data_dir = cls.tmpdir / "leader-data"
        # 创建目录结构
        for sub in ["logs", "calendar", "tasks", "employees", "reports",
                     "presentations", "one_on_one", "okrs", "meetings", "backups"]:
            (cls.data_dir / sub).mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmpdir, ignore_errors=True)

    def _read_json(self, path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _write_json(self, path, data):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    # ========== 员工管理 ==========

    def test_01_employee_crud(self):
        """测试员工 JSON 文件 CRUD"""
        path = self.data_dir / "employees" / "employees.json"
        employees = {"employees": [
            {"id": 1, "name": "张三", "email": "zs@test.com", "department": "技术部",
             "position": "工程师", "status": "active"}
        ]}
        self._write_json(path, employees)

        # 读取验证
        data = self._read_json(path)
        self.assertEqual(len(data["employees"]), 1)
        self.assertEqual(data["employees"][0]["name"], "张三")

        # 追加新员工
        data["employees"].append({"id": 2, "name": "李四", "department": "产品部", "status": "active"})
        self._write_json(path, data)
        data2 = self._read_json(path)
        self.assertEqual(len(data2["employees"]), 2)

    # ========== 任务管理 ==========

    def test_02_task_crud(self):
        """测试任务 JSON 文件 CRUD 和看板视图"""
        path = self.data_dir / "tasks" / "tasks.json"
        tasks = {"tasks": [
            {"id": 1, "title": "完成 Q3 方案", "assignee_id": 1,
             "priority": "high", "status": "in_progress", "deadline": "2026-07-15"},
            {"id": 2, "title": "修复登录 Bug", "assignee_id": 1,
             "priority": "urgent", "status": "pending", "deadline": "2026-07-08"},
            {"id": 3, "title": "优化首页速度", "assignee_id": 2,
             "priority": "normal", "status": "completed", "deadline": "2026-06-30"},
        ]}
        self._write_json(path, tasks)

        data = self._read_json(path)
        self.assertEqual(len(data["tasks"]), 3)

        # 看板视图：按状态分组
        board = {"pending": [], "in_progress": [], "completed": [], "overdue": []}
        for t in data["tasks"]:
            board.setdefault(t["status"], []).append(t)
        self.assertEqual(len(board["in_progress"]), 1)
        self.assertEqual(len(board["pending"]), 1)
        self.assertEqual(len(board["completed"]), 1)

        # 逾期自动标记
        today = "2026-07-15"
        for t in data["tasks"]:
            if t["deadline"] < today and t["status"] not in ("completed", "cancelled"):
                t["status"] = "overdue"
        self._write_json(path, data)
        data2 = self._read_json(path)
        overdue = [t for t in data2["tasks"] if t["status"] == "overdue"]
        self.assertEqual(len(overdue), 1)

    # ========== 日志管理 ==========

    def test_03_work_log(self):
        """测试日志 Markdown 文件创建和搜索"""
        log_dir = self.data_dir / "logs"
        today_str = datetime.now().strftime("%Y-%m-%d")

        # 创建日志
        log_content = f"""# {today_str} 工作日志

## 今日完成
- 完成 Q3 技术方案初稿
- 与产品部对齐需求

## 明日计划
- 评审前端架构方案

## 遇到的问题
- 数据库迁移脚本需要 review
"""
        log_path = log_dir / f"{today_str}.md"
        log_path.write_text(log_content, encoding="utf-8")

        self.assertTrue(log_path.exists())

        # 搜索关键词
        content = log_path.read_text(encoding="utf-8")
        self.assertIn("Q3 技术方案", content)
        self.assertIn("前端架构", content)

        # 搜索不存在的关键词
        self.assertNotIn("不存在的任务", content)

    # ========== 日历管理 ==========

    def test_04_calendar_events(self):
        """测试日历事件 JSON"""
        path = self.data_dir / "calendar" / "events.json"
        events = {"events": [
            {"id": 1, "title": "Q3 规划评审会", "event_date": "2026-07-10",
             "event_type": "会议", "is_done": False, "reminder_days": 1},
            {"id": 2, "title": "提交周报", "event_date": "2026-07-05",
             "event_type": "提醒", "is_done": True, "reminder_days": 0},
        ]}
        self._write_json(path, events)

        data = self._read_json(path)
        self.assertEqual(len(data["events"]), 2)

        # 提醒检查：未来3天内未完成的事件
        today = "2026-07-08"
        upcoming = [e for e in data["events"]
                    if e["event_date"] >= today
                    and e["event_date"] <= "2026-07-11"
                    and not e["is_done"]]
        self.assertEqual(len(upcoming), 1)
        self.assertEqual(upcoming[0]["title"], "Q3 规划评审会")

    # ========== 1对1 谈话 ==========

    def test_05_one_on_one(self):
        """测试 1对1 谈话记录"""
        path = self.data_dir / "one_on_one" / "records.json"
        records = {"records": [
            {"id": 1, "employee_id": 1, "meeting_date": "2026-07-01",
             "mood": "good", "rating": 4, "content": "讨论了 Q3 目标"},
            {"id": 2, "employee_id": 1, "meeting_date": "2026-07-08",
             "mood": "neutral", "rating": 3, "content": "反馈了项目进度"},
            {"id": 3, "employee_id": 2, "meeting_date": "2026-07-05",
             "mood": "great", "rating": 5, "content": "表现优秀"},
        ]}
        self._write_json(path, records)

        data = self._read_json(path)
        self.assertEqual(len(data["records"]), 3)

        # 按员工筛选
        emp1 = [r for r in data["records"] if r["employee_id"] == 1]
        self.assertEqual(len(emp1), 2)

        # 统计总结
        mood_dist = {}
        total_rating = 0
        for r in data["records"]:
            mood_dist[r["mood"]] = mood_dist.get(r["mood"], 0) + 1
            total_rating += r.get("rating", 0)
        self.assertEqual(total_rating, 12)

    # ========== OKR 管理 ==========

    def test_06_okr_management(self):
        """测试 OKR JSON 结构和进度计算"""
        path = self.data_dir / "okrs" / "okrs.json"
        okrs = {"okrs": [
            {"id": 1, "title": "提升系统稳定性", "quarter": "Q3", "year": 2026,
             "progress": 0, "status": "on_track", "owner_id": 1,
             "key_results": [
                 {"id": 1, "title": "P99 延迟降至 200ms", "target_value": 200,
                  "current_value": 180, "unit": "ms", "status": "completed"},
                 {"id": 2, "title": "错误率降至 0.1%", "target_value": 0.1,
                  "current_value": 0.05, "unit": "%", "status": "completed"},
             ]},
            {"id": 2, "title": "提升用户体验", "quarter": "Q3", "year": 2026,
             "progress": 0, "status": "on_track", "owner_id": 2,
             "key_results": [
                 {"id": 3, "title": "NPS 提升到 75", "target_value": 75,
                  "current_value": 60, "unit": "分", "status": "on_track"},
             ]},
        ]}
        self._write_json(path, okrs)

        data = self._read_json(path)

        # 自动计算进度
        for okr in data["okrs"]:
            krs = okr.get("key_results", [])
            if krs:
                progresses = [min(100, kr["current_value"] / kr["target_value"] * 100)
                              for kr in krs]
                okr["progress"] = round(sum(progresses) / len(progresses), 1)

        self.assertEqual(data["okrs"][0]["progress"], 70.0)  # KR1: 180/200=90%, KR2: 0.05/0.1=50%, avg=70%
        self.assertEqual(data["okrs"][1]["progress"], 80.0)  # 60/75*100

        # 季度汇总
        q3 = [o for o in data["okrs"] if o["quarter"] == "Q3" and o["year"] == 2026]
        self.assertEqual(len(q3), 2)

    # ========== 腾讯会议 (v1.5) ==========

    def test_07_tencent_meetings(self):
        """测试腾讯会议 JSON 结构与纪要状态流转"""
        path = self.data_dir / "meetings" / "meetings.json"
        meetings = {"meetings": [
            {"id": 1, "topic": "Q3工作布置", "meeting_type": "work_assignment",
             "start_time": "2026-08-01 10:00", "duration_minutes": 60,
             "meeting_code": "MANUAL-20260801-0001", "status": "ended",
             "attendees": [{"id": 1, "name": "张三"}, {"id": 2, "name": "李四"}],
             "transcript": "张三：负责在7月25日前完成方案",
             "minutes_doc_path": "leader-data/meetings/Q3工作布置.docx",
             "config_mode": "manual"},
            {"id": 2, "topic": "李四工作汇报", "meeting_type": "employee_report",
             "start_time": "2026-08-02 14:00", "duration_minutes": 30,
             "meeting_code": "MANUAL-20260802-0002", "status": "scheduled",
             "attendees": [{"id": 2, "name": "李四"}], "config_mode": "manual"},
        ]}
        self._write_json(path, meetings)

        data = self._read_json(path)
        self.assertEqual(len(data["meetings"]), 2)

        # 按类型筛选
        work = [m for m in data["meetings"] if m["meeting_type"] == "work_assignment"]
        self.assertEqual(len(work), 1)
        self.assertEqual(work[0]["status"], "ended")

        # 状态流转：scheduled -> ended
        for m in data["meetings"]:
            if m["meeting_type"] == "employee_report" and m["status"] == "scheduled":
                m["status"] = "ended"
        self._write_json(path, data)
        data2 = self._read_json(path)
        self.assertEqual(data2["meetings"][1]["status"], "ended")

        # 已生成纪要的会议可分发
        with_minutes = [m for m in data2["meetings"] if m.get("minutes_doc_path")]
        self.assertEqual(len(with_minutes), 1)

    # ========== 备份机制 ==========

    def test_07_backup(self):
        """测试 Mode A 备份机制"""
        src = self.data_dir / "employees" / "employees.json"
        employees = {"employees": [{"id": 1, "name": "测试员工"}]}
        self._write_json(src, employees)

        backup_dir = self.data_dir / "backups"
        dst = backup_dir / "employees_backup.json"
        shutil.copy2(src, dst)

        self.assertTrue(dst.exists())
        backup_data = self._read_json(dst)
        self.assertEqual(backup_data["employees"][0]["name"], "测试员工")

    # ========== 边界条件 ==========

    def test_08_empty_file_handling(self):
        """测试空文件/缺失文件处理"""
        missing = self.data_dir / "tasks" / "nonexistent.json"

        # 文件不存在时应创建空结构
        if not missing.exists():
            self._write_json(missing, {"tasks": []})

        data = self._read_json(missing)
        self.assertEqual(data["tasks"], [])

    def test_09_id_auto_increment(self):
        """测试 ID 自增逻辑"""
        path = self.data_dir / "tasks" / "tasks.json"
        tasks = {"tasks": [{"id": 5, "title": "任务5"}]}
        self._write_json(path, tasks)

        data = self._read_json(path)
        max_id = max(t["id"] for t in data["tasks"])
        self.assertEqual(max_id, 5)

        # 新任务 ID = max_id + 1
        new_id = max_id + 1
        self.assertEqual(new_id, 6)


if __name__ == "__main__":
    unittest.main()
