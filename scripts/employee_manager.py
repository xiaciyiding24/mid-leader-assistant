# -*- coding: utf-8 -*-
"""员工管理模块 — 导入/查询/编辑员工信息"""
from datetime import datetime, timedelta
from .models import get_db, get_db_ctx, dict_from_row, dicts_from_rows


class EmployeeManager:
    """员工信息管理器"""

    def __init__(self):
        pass

    def add_employee(self, name, email="", phone="", department="",
                     position="", work_content="", group_name="默认组"):
        """添加单个员工"""
        conn = get_db()
        c = conn.execute(
            """INSERT INTO employees (name, email, phone, department, position, work_content, group_name)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (name, email, phone, department, position, work_content, group_name)
        )
        emp_id = c.lastrowid
        conn.commit()
        conn.close()
        return emp_id

    def import_from_excel(self, file_path):
        """从Excel文件批量导入员工"""
        try:
            import openpyxl
        except ImportError:
            return {"error": "需要安装 openpyxl: pip install openpyxl"}

        wb = openpyxl.load_workbook(file_path, read_only=True)
        ws = wb.active
        headers = [str(cell.value or "").strip().lower() for cell in ws[1]]

        # 字段映射
        field_map = {
            "姓名": "name", "name": "name",
            "邮箱": "email", "email": "email",
            "电话": "phone", "phone": "phone", "手机": "phone",
            "部门": "department", "department": "department",
            "岗位": "position", "position": "position", "职位": "position",
            "工作内容": "work_content", "work_content": "work_content", "职责": "work_content",
            "分组": "group_name", "group_name": "group_name", "组别": "group_name",
        }

        col_map = {}
        for i, h in enumerate(headers):
            if h in field_map:
                col_map[field_map[h]] = i

        if "name" not in col_map:
            return {"error": "Excel中未找到'姓名'列"}

        conn = get_db()
        imported = 0
        for row in ws.iter_rows(min_row=2, values_only=True):
            row = list(row)
            name = str(row[col_map["name"]] or "").strip()
            if not name:
                continue
            data = {"name": name}
            for field, idx in col_map.items():
                if field != "name" and idx < len(row):
                    data[field] = str(row[idx] or "").strip()
            conn.execute(
                """INSERT INTO employees (name, email, phone, department, position, work_content, group_name)
                   VALUES (:name, :email, :phone, :department, :position, :work_content, :group_name)""",
                {**{"email": "", "phone": "", "department": "", "position": "",
                    "work_content": "", "group_name": "默认组"}, **data}
            )
            imported += 1

        conn.commit()
        conn.close()
        wb.close()
        return {"imported": imported, "file": str(file_path)}

    def import_from_word(self, file_path):
        """从Word文档导入员工信息"""
        try:
            from docx import Document
        except ImportError:
            return {"error": "需要安装 python-docx: pip install python-docx"}

        doc = Document(file_path)
        employees = []

        # 尝试从表格中提取
        for table in doc.tables:
            headers = [cell.text.strip().lower() for cell in table.rows[0].cells]
            if "姓名" in headers or "name" in headers:
                name_idx = headers.index("姓名") if "姓名" in headers else headers.index("name")
                for row in table.rows[1:]:
                    cells = [cell.text.strip() for cell in row.cells]
                    if name_idx < len(cells) and cells[name_idx]:
                        emp = {"name": cells[name_idx]}
                        for i, h in enumerate(headers):
                            if h != "姓名" and h != "name" and i < len(cells):
                                emp[h] = cells[i]
                        employees.append(emp)

        if not employees:
            # 尝试从文本中提取（格式：姓名 xxx 邮箱 xxx）
            for para in doc.paragraphs:
                text = para.text.strip()
                if "姓名" in text and len(text) > 3:
                    parts = text.split()
                    if len(parts) >= 2:
                        employees.append({"name": parts[1] if parts[0] == "姓名" else parts[0]})

        conn = get_db()
        imported = 0
        for emp in employees:
            conn.execute(
                """INSERT INTO employees (name, email, phone, department, position, work_content, group_name)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (emp.get("name", ""), emp.get("邮箱", emp.get("email", "")),
                 emp.get("电话", emp.get("phone", "")),
                 emp.get("部门", emp.get("department", "")),
                 emp.get("岗位", emp.get("position", "")),
                 emp.get("工作内容", emp.get("work_content", "")),
                 emp.get("分组", emp.get("group_name", "默认组")))
            )
            imported += 1

        conn.commit()
        conn.close()
        return {"imported": imported, "file": str(file_path)}

    def import_from_text(self, text):
        """从文本导入员工信息（支持多种格式）"""
        lines = text.strip().split("\n")
        conn = get_db()
        imported = 0
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            # 尝试解析: 姓名 邮箱 岗位
            parts = line.replace("\t", " ").split()
            if len(parts) >= 1:
                name = parts[0]
                email = ""
                position = ""
                for p in parts[1:]:
                    if "@" in p:
                        email = p
                    elif any(kw in p for kw in ["经理", "主管", "工程师", "专员", "总监", "组长"]):
                        position = p
                conn.execute(
                    """INSERT INTO employees (name, email, position) VALUES (?, ?, ?)""",
                    (name, email, position)
                )
                imported += 1
        conn.commit()
        conn.close()
        return {"imported": imported}

    def list_employees(self, group_name=None, status="active"):
        """列出所有员工"""
        conn = get_db()
        if group_name:
            rows = conn.execute(
                "SELECT * FROM employees WHERE group_name=? AND status=? ORDER BY name",
                (group_name, status)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM employees WHERE status=? ORDER BY group_name, name",
                (status,)
            ).fetchall()
        conn.close()
        return dicts_from_rows(rows)

    def search_employee(self, keyword):
        """搜索员工（v3.3：扩展工作内容/分组的搜索）"""
        conn = get_db()
        rows = conn.execute(
            """SELECT * FROM employees WHERE status='active'
               AND (name LIKE ? OR email LIKE ? OR department LIKE ?
                    OR position LIKE ? OR work_content LIKE ? OR group_name LIKE ?)""",
            (f"%{keyword}%",) * 6
        ).fetchall()
        conn.close()
        return dicts_from_rows(rows)

    def get_employee(self, emp_id):
        """获取单个员工详情"""
        conn = get_db()
        row = conn.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
        conn.close()
        return dict_from_row(row)

    def update_employee(self, emp_id, **kwargs):
        """更新员工信息"""
        allowed = ["name", "email", "phone", "department", "position", "work_content", "group_name", "status"]
        updates = {k: v for k, v in kwargs.items() if k in allowed}
        if not updates:
            return {"error": "无有效更新字段"}
        updates["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        set_clause = ", ".join(f"{k}=?" for k in updates)
        conn = get_db()
        conn.execute(f"UPDATE employees SET {set_clause} WHERE id=?", (*updates.values(), emp_id))
        conn.commit()
        conn.close()
        return {"updated": emp_id}

    def delete_employee(self, emp_id):
        """软删除员工"""
        conn = get_db()
        conn.execute(
            "UPDATE employees SET status='deleted', updated_at=? WHERE id=?",
            (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), emp_id)
        )
        conn.commit()
        conn.close()
        return {"deleted": emp_id}

    def get_groups(self):
        """获取所有分组"""
        conn = get_db()
        rows = conn.execute(
            "SELECT DISTINCT group_name, COUNT(*) as cnt FROM employees WHERE status='active' GROUP BY group_name"
        ).fetchall()
        conn.close()
        return dicts_from_rows(rows)


    # ============= 员工画像（详情页用） =============

    def get_employee_profile(self, emp_id, days=30):
        """获取员工完整画像 — 详情页用"""
        emp = self.get_employee(emp_id)
        if not emp:
            return None

        # 任务统计
        from .task_manager import TaskManager
        tm = TaskManager()
        workload = tm.get_employee_workload(emp_id, days)

        # 最近任务
        recent_tasks = tm.list_tasks(assignee_id=emp_id, limit=10)

        # 1对1 谈话
        from .one_on_one import OneOnOneManager
        oom = OneOnOneManager()
        ooo_summary = oom.get_summary(emp_id, days=days * 3)
        ooo_recent = oom.list_records(emp_id, limit=5)

        # 日志统计
        from .log_manager import LogManager
        lm = LogManager()
        logs_30d = lm.get_logs(start_date=(datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d"))
        emp_logs = [l for l in logs_30d if self._log_belongs_to_emp(l, emp)]
        log_stats = {
            "total_30d": len(emp_logs),
            "categories_30d": {}
        }
        for l in emp_logs:
            cat = l.get("category", "日常")
            log_stats["categories_30d"][cat] = log_stats["categories_30d"].get(cat, 0) + 1

        return {
            "employee": emp,
            "workload": workload,
            "recent_tasks": recent_tasks,
            "ooo_summary": ooo_summary,
            "ooo_recent": ooo_recent,
            "log_stats_30d": log_stats,
            "generated_at": datetime.now().isoformat(),
        }

    def _log_belongs_to_emp(self, log, emp):
        """检查日志是否属于该员工。
        优先级: 1) employee_id 字段匹配 2) 内容中包含员工姓名 3) 同组匹配"""
        if not emp:
            return False
        # 方式1：日志表有 employee_id 字段时直接匹配
        log_emp_id = log.get("employee_id")
        if log_emp_id is not None:
            return log_emp_id == emp["id"]
        # 方式2：日志内容包含员工姓名
        emp_name = emp.get("name", "")
        log_content = log.get("content", "")
        if emp_name and emp_name in log_content:
            return True
        # 方式3：同组员工（弱匹配，仅当日志无明确归属时使用）
        log_group = log.get("group_name", "")
        emp_group = emp.get("group_name", "")
        if log_group and emp_group and log_group == emp_group:
            return True
        return False

    def list_departments(self):
        """获取所有部门（去重）"""
        conn = get_db()
        rows = conn.execute(
            "SELECT DISTINCT department, COUNT(*) as cnt FROM employees "
            "WHERE status='active' AND department IS NOT NULL AND department<>'' "
            "GROUP BY department ORDER BY cnt DESC"
        ).fetchall()
        conn.close()
        return dicts_from_rows(rows)

    def list_positions(self):
        """获取所有岗位（去重）"""
        conn = get_db()
        rows = conn.execute(
            "SELECT DISTINCT position, COUNT(*) as cnt FROM employees "
            "WHERE status='active' AND position IS NOT NULL AND position<>'' "
            "GROUP BY position ORDER BY cnt DESC"
        ).fetchall()
        conn.close()
        return dicts_from_rows(rows)

    def batch_update_group(self, emp_ids, group_name):
        """批量修改员工分组"""
        if not emp_ids or not group_name:
            return {"error": "emp_ids 和 group_name 必填"}
        conn = get_db()
        placeholders = ",".join("?" * len(emp_ids))
        conn.execute(
            f"UPDATE employees SET group_name=?, updated_at=? WHERE id IN ({placeholders})",
            [group_name, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), *emp_ids]
        )
        conn.commit()
        conn.close()
        return {"updated": len(emp_ids), "group": group_name}

    def get_performance_score(self, employee_id, days=90):
        """计算员工绩效综合评分 (0-100)
        优先使用 TaskManager 的评分算法（完成率 50% + 及时率 30% + 逾期扣分 20%），
        同时附加 1对1 谈话频率作为辅助指标。
        """
        from .task_manager import TaskManager
        from .one_on_one import OneOnOneManager

        tm = TaskManager()
        task_score = tm.get_performance_score(employee_id, days)

        oom = OneOnOneManager()
        summary = oom.get_summary(employee_id, days=days)
        meeting_count = summary.get("count", 0)
        ooo_score = min(100, meeting_count / 3 * 100)

        return {
            "employee_id": employee_id,
            "overall_score": task_score["score"],
            "grade": task_score["grade"],
            "weights": {"completion": 0.5, "timely": 0.3, "overdue_penalty": 0.2},
            "breakdown": {
                "completion_rate": task_score["completion_rate"],
                "completion_score": round(task_score["completion_rate"] * 0.5, 1),
                "overdue_count": task_score["overdue"],
                "overdue_score": round(max(0, 100 - task_score["overdue_rate"]) * 0.2, 1),
                "timely_rate": task_score["timely_rate"],
                "one_on_one_count": meeting_count,
                "one_on_one_score": round(ooo_score, 1),
            },
            "period_days": days,
        }

    def get_team_ranking(self, days=90):
        """获取团队绩效排名"""
        employees = self.list_employees(status="active")
        rankings = []
        for emp in employees:
            score_data = self.get_performance_score(emp["id"], days)
            rankings.append({
                "employee_id": emp["id"],
                "name": emp["name"],
                "department": emp.get("department", ""),
                "position": emp.get("position", ""),
                "overall_score": score_data["overall_score"],
                "score": score_data["overall_score"],  # 兼容旧字段名
                "grade": score_data["grade"],
                "breakdown": score_data["breakdown"],
            })
        # 按总分降序排列
        rankings.sort(key=lambda x: x["overall_score"], reverse=True)
        # 添加排名
        for i, r in enumerate(rankings):
            r["rank"] = i + 1
        return rankings
