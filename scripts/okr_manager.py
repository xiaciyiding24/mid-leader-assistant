# -*- coding: utf-8 -*-
"""
OKR/目标管理模块 — 目标设定、关键结果追踪、进度更新
为中层领导提供团队目标对齐和进度可视化能力。
"""
from datetime import datetime
from .models import get_db, get_db_ctx, dict_from_row, dicts_from_rows


class OKRManager:
    """OKR目标管理器"""

    STATUS_MAP = {
        "on_track": "正常推进",
        "at_risk": "有风险",
        "behind": "滞后",
        "completed": "已完成",
        "cancelled": "已取消",
    }

    # ============= OKR CRUD =============

    def create_okr(self, title, description="", owner_id=None,
                   quarter=None, year=None):
        """创建OKR目标"""
        now = datetime.now()
        if year is None:
            year = now.year
        if quarter is None:
            quarter = f"Q{(now.month - 1) // 3 + 1}"

        with get_db_ctx() as conn:
            c = conn.execute(
                """INSERT INTO okrs (title, description, owner_id, quarter, year)
                   VALUES (?, ?, ?, ?, ?)""",
                (title, description, owner_id, quarter, year)
            )
            okr_id = c.lastrowid
        return okr_id

    def add_key_result(self, okr_id, title, target_value=100,
                       unit="%", current_value=0):
        """为OKR添加关键结果"""
        with get_db_ctx() as conn:
            c = conn.execute(
                """INSERT INTO key_results (okr_id, title, target_value, current_value, unit)
                   VALUES (?, ?, ?, ?, ?)""",
                (okr_id, title, target_value, current_value, unit)
            )
            kr_id = c.lastrowid
        # 自动更新OKR进度（同一事务外部单独调用，保持兼容）
        self._update_okr_progress(okr_id)
        return kr_id

    def update_key_result(self, kr_id, **kwargs):
        """更新关键结果"""
        allowed = ["title", "target_value", "current_value", "unit", "status"]
        updates = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
        if not updates:
            return {"error": "无有效更新"}
        updates["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        set_clause = ", ".join(f"{k}=?" for k in updates)
        with get_db_ctx() as conn:
            conn.execute(f"UPDATE key_results SET {set_clause} WHERE id=?",
                         (*updates.values(), kr_id))
            row = conn.execute("SELECT okr_id FROM key_results WHERE id=?", (kr_id,)).fetchone()

        if row:
            self._update_okr_progress(row["okr_id"])
        return {"updated": kr_id}

    def update_okr(self, okr_id, **kwargs):
        """更新OKR"""
        allowed = ["title", "description", "owner_id", "quarter", "year", "status"]
        updates = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
        if not updates:
            return {"error": "无有效更新"}
        updates["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        set_clause = ", ".join(f"{k}=?" for k in updates)
        with get_db_ctx() as conn:
            conn.execute(f"UPDATE okrs SET {set_clause} WHERE id=?",
                         (*updates.values(), okr_id))
        return {"updated": okr_id}

    def delete_okr(self, okr_id):
        """删除OKR及其关键结果"""
        with get_db_ctx() as conn:
            conn.execute("DELETE FROM key_results WHERE okr_id=?", (okr_id,))
            conn.execute("DELETE FROM okrs WHERE id=?", (okr_id,))
        return {"deleted": okr_id}

    def delete_key_result(self, kr_id):
        """删除关键结果"""
        with get_db_ctx() as conn:
            row = conn.execute("SELECT okr_id FROM key_results WHERE id=?", (kr_id,)).fetchone()
            conn.execute("DELETE FROM key_results WHERE id=?", (kr_id,))
        if row:
            self._update_okr_progress(row["okr_id"])
        return {"deleted": kr_id}

    # ============= 查询 =============

    def get_okr(self, okr_id):
        """获取单个OKR及其关键结果"""
        with get_db_ctx() as conn:
            row = conn.execute(
                """SELECT o.*, e.name as owner_name
                   FROM okrs o LEFT JOIN employees e ON o.owner_id=e.id
                   WHERE o.id=?""",
                (okr_id,)
            ).fetchone()
            if not row:
                return None

            okr = dict_from_row(row)
            kr_rows = conn.execute(
                "SELECT * FROM key_results WHERE okr_id=? ORDER BY id",
                (okr_id,)
            ).fetchall()
            okr["key_results"] = dicts_from_rows(kr_rows)
        return okr

    def list_okrs(self, quarter=None, year=None, owner_id=None, status=None):
        """列出OKR"""
        with get_db_ctx() as conn:
            query = """SELECT o.*, e.name as owner_name,
                       (SELECT COUNT(*) FROM key_results WHERE okr_id=o.id) as kr_count,
                       (SELECT COUNT(*) FROM key_results WHERE okr_id=o.id AND status='completed') as kr_completed
                       FROM okrs o LEFT JOIN employees e ON o.owner_id=e.id WHERE 1=1"""
            params = []
            if quarter:
                query += " AND o.quarter=?"
                params.append(quarter)
            if year:
                query += " AND o.year=?"
                params.append(year)
            if owner_id:
                query += " AND o.owner_id=?"
                params.append(owner_id)
            if status:
                query += " AND o.status=?"
                params.append(status)
            query += " ORDER BY o.year DESC, o.quarter DESC, o.id"
            rows = conn.execute(query, params).fetchall()
        return dicts_from_rows(rows)

    def get_quarter_summary(self, quarter=None, year=None):
        """获取季度OKR汇总"""
        now = datetime.now()
        if year is None:
            year = now.year
        if quarter is None:
            quarter = f"Q{(now.month - 1) // 3 + 1}"

        okrs = self.list_okrs(quarter=quarter, year=year)
        total = len(okrs)
        completed = sum(1 for o in okrs if o["status"] == "completed")
        on_track = sum(1 for o in okrs if o["status"] == "on_track")
        at_risk = sum(1 for o in okrs if o["status"] == "at_risk")
        behind = sum(1 for o in okrs if o["status"] == "behind")
        avg_progress = round(sum(o["progress"] or 0 for o in okrs) / total, 1) if total > 0 else 0

        return {
            "quarter": quarter,
            "year": year,
            "total_okrs": total,
            "completed": completed,
            "on_track": on_track,
            "at_risk": at_risk,
            "behind": behind,
            "avg_progress": avg_progress,
            "okrs": okrs,
        }

    def get_my_okrs(self, owner_id, quarter=None, year=None):
        """获取某人的OKR"""
        return self.list_okrs(quarter=quarter, year=year, owner_id=owner_id)

    # ============= 进度管理 =============

    def update_progress(self, okr_id, progress):
        """手动更新OKR进度"""
        progress = max(0, min(100, progress))
        status = "on_track"
        if progress >= 100:
            status = "completed"
        elif progress >= 70:
            status = "on_track"
        elif progress >= 40:
            status = "at_risk"
        else:
            status = "behind"

        with get_db_ctx() as conn:
            conn.execute(
                "UPDATE okrs SET progress=?, status=?, updated_at=? WHERE id=?",
                (progress, status, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), okr_id)
            )
        return {"okr_id": okr_id, "progress": progress, "status": status}

    def _update_okr_progress(self, okr_id):
        """根据关键结果自动计算OKR进度"""
        with get_db_ctx() as conn:
            krs = conn.execute(
                "SELECT target_value, current_value FROM key_results WHERE okr_id=?",
                (okr_id,)
            ).fetchall()

        if not krs:
            return

        total_progress = 0
        for kr in krs:
            target = kr["target_value"] if kr["target_value"] is not None else 100
            current = kr["current_value"] if kr["current_value"] is not None else 0
            if target is not None and target > 0:
                total_progress += min(100, (current / target) * 100)

        avg_progress = round(total_progress / len(krs), 1)

        # 自动判断状态
        status = "on_track"
        if avg_progress >= 100:
            status = "completed"
        elif avg_progress >= 70:
            status = "on_track"
        elif avg_progress >= 40:
            status = "at_risk"
        else:
            status = "behind"

        with get_db_ctx() as conn:
            conn.execute(
                "UPDATE okrs SET progress=?, status=?, updated_at=? WHERE id=?",
                (avg_progress, status, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), okr_id)
            )

    # ============= 看板/对齐视图 =============

    def get_alignment_view(self, quarter=None, year=None):
        """获取OKR对齐视图 — 按负责人分组"""
        okrs = self.list_okrs(quarter=quarter, year=year)
        by_owner = {}
        for okr in okrs:
            owner = okr.get("owner_name") or "未分配"
            if owner not in by_owner:
                by_owner[owner] = []
            by_owner[owner].append(okr)

        return {
            "quarter": quarter or f"Q{(datetime.now().month - 1) // 3 + 1}",
            "year": year or datetime.now().year,
            "by_owner": by_owner,
            "total_okrs": len(okrs),
        }

    def get_progress_distribution(self, quarter=None, year=None):
        """获取进度分布 — 给图表用"""
        okrs = self.list_okrs(quarter=quarter, year=year)
        buckets = {"0-25%": 0, "26-50%": 0, "51-75%": 0, "76-99%": 0, "100%": 0}
        for okr in okrs:
            p = okr["progress"]
            if p is None:
                p = 0
            if p >= 100:
                buckets["100%"] += 1
            elif p >= 76:
                buckets["76-99%"] += 1
            elif p >= 51:
                buckets["51-75%"] += 1
            elif p >= 26:
                buckets["26-50%"] += 1
            else:
                buckets["0-25%"] += 1

        return {
            "labels": list(buckets.keys()),
            "values": list(buckets.values()),
            "total": len(okrs),
        }
