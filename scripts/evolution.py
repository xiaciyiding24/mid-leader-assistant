# -*- coding: utf-8 -*-
"""自我进化引擎 — 记录用户偏好和行为模式"""
import json
from datetime import datetime
from pathlib import Path
from .models import get_db, get_db_ctx, dicts_from_rows


class EvolutionEngine:
    """自我进化引擎 — 学习用户偏好和工作模式"""

    def __init__(self):
        self.data_dir = Path(__file__).resolve().parent.parent / "data"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.prefs_file = self.data_dir / "evolution.json"
        self._load_prefs()

    def _load_prefs(self):
        """加载进化数据，损坏时自动恢复"""
        if self.prefs_file.exists():
            try:
                with open(self.prefs_file, "r", encoding="utf-8") as f:
                    self.prefs = json.load(f)
            except (json.JSONDecodeError, IOError):
                # JSON 损坏时备份并重建
                backup = self.prefs_file.with_suffix(".json.bak")
                try:
                    self.prefs_file.rename(backup)
                except Exception:
                    pass
                self.prefs = self._default_prefs()
        else:
            self.prefs = self._default_prefs()

    def _default_prefs(self):
        """返回默认偏好配置"""
        return {
            "report_style": {},
            "ppt_template": "business",
            "common_phrases": [],
            "task_priority_hints": {},
            "work_patterns": {},
            "created_at": datetime.now().isoformat(),
        }

    def _save_prefs(self):
        """保存进化数据（原子写入，避免损坏）"""
        tmp = self.prefs_file.with_suffix(".json.tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.prefs, f, ensure_ascii=False, indent=2)
            tmp.replace(self.prefs_file)
        except IOError:
            pass

    def record_action(self, action_type, details):
        """记录用户行为"""
        with get_db_ctx() as conn:
            conn.execute(
                """INSERT INTO evolution_log (pattern_type, pattern_data)
                   VALUES (?, ?)""",
                (action_type, json.dumps(details, ensure_ascii=False))
            )

    def learn_report_style(self, report_content):
        """学习汇报写作风格"""
        # 提取常用词汇和句式
        lines = [l.strip() for l in report_content.split("\n") if l.strip() and not l.startswith("#")]
        phrases = []
        for line in lines:
            if len(line) > 10 and len(line) < 100:
                phrases.append(line)

        if phrases:
            existing = self.prefs.get("common_phrases", [])
            existing.extend(phrases[:5])
            # 保留最近50个
            self.prefs["common_phrases"] = existing[-50:]
            self._save_prefs()

    def learn_task_pattern(self, task_title, priority, deadline_gap_days):
        """学习任务模式"""
        key = task_title[:10]
        patterns = self.prefs.get("task_priority_hints", {})
        if key not in patterns:
            patterns[key] = {"count": 0, "avg_priority": 0, "avg_deadline_gap": 0}
        p = patterns[key]
        p["count"] += 1
        # 移动平均
        p["avg_priority"] = (p["avg_priority"] * (p["count"]-1) + (1 if priority == "high" else 0)) / p["count"]
        p["avg_deadline_gap"] = (p["avg_deadline_gap"] * (p["count"]-1) + deadline_gap_days) / p["count"]
        self.prefs["task_priority_hints"] = patterns
        self._save_prefs()

    def suggest_priority(self, task_title):
        """根据历史模式建议优先级"""
        patterns = self.prefs.get("task_priority_hints", {})
        key = task_title[:10]
        if key in patterns:
            p = patterns[key]
            if p["avg_priority"] > 0.7:
                return "high"
            elif p["avg_priority"] > 0.3:
                return "normal"
            else:
                return "low"
        return "normal"

    def get_preferred_template(self):
        """获取用户偏好的PPT模板"""
        return self.prefs.get("ppt_template", "business")

    def set_preferred_template(self, template):
        """设置PPT模板偏好"""
        self.prefs["ppt_template"] = template
        self._save_prefs()

    def get_common_phrases(self):
        """获取常用短语"""
        return self.prefs.get("common_phrases", [])

    def get_work_patterns(self):
        """获取工作模式分析"""
        with get_db_ctx() as conn:
            rows = conn.execute(
                "SELECT pattern_type, COUNT(*) as cnt FROM evolution_log GROUP BY pattern_type ORDER BY cnt DESC"
            ).fetchall()
        return dicts_from_rows(rows)

    def get_stats(self):
        """获取进化统计"""
        with get_db_ctx() as conn:
            total = conn.execute("SELECT COUNT(*) as cnt FROM evolution_log").fetchone()["cnt"]
        return {
            "total_patterns": total,
            "common_phrases_count": len(self.prefs.get("common_phrases", [])),
            "task_patterns_count": len(self.prefs.get("task_priority_hints", {})),
            "preferred_template": self.prefs.get("ppt_template", "business"),
        }


    # ============= 行为模式分析 =============

    def get_category_distribution(self):
        """日志分类使用分布 — 从 work_logs 统计"""
        with get_db_ctx() as conn:
            rows = conn.execute(
                "SELECT category, COUNT(*) as cnt FROM work_logs "
                "GROUP BY category ORDER BY cnt DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_template_usage(self):
        """PPT 模板使用统计 — 从 evolution_log 统计"""
        with get_db_ctx() as conn:
            rows = conn.execute(
                "SELECT pattern_data, COUNT(*) as cnt FROM evolution_log "
                "WHERE pattern_type='ppt_template' "
                "GROUP BY pattern_data ORDER BY cnt DESC"
            ).fetchall()
        return [{"template": r["pattern_data"], "count": r["cnt"]} for r in rows]

    def get_active_patterns(self, days=30):
        """最近活跃模式摘要 — 行为模式分析面板用"""
        from datetime import timedelta
        since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        with get_db_ctx() as conn:
            rows = conn.execute(
                "SELECT pattern_type, COUNT(*) as cnt FROM evolution_log "
                "WHERE created_at >= ? GROUP BY pattern_type ORDER BY cnt DESC",
                (since,)
            ).fetchall()
            last_row = conn.execute(
                "SELECT created_at FROM evolution_log ORDER BY id DESC LIMIT 1"
            ).fetchone()

        return {
            "window_days": days,
            "by_type": [dict(r) for r in rows],
            "last_active": last_row["created_at"] if last_row else None,
        }

    def record_template_usage(self, template):
        """记录模板使用情况"""
        self.record_action("ppt_template", template)

    def record_report_style(self, report_text):
        """记录用户实际写的报告内容 — 用于学习其用词"""
        # 抽取若干有代表性的句子
        lines = [l.strip() for l in report_text.split(chr(10))
                 if l.strip() and not l.startswith("#") and 10 < len(l.strip()) < 80]
        for ln in lines[:5]:
            self.record_action("report_sentence", ln)