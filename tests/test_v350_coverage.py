# -*- coding: utf-8 -*-
"""v3.5.0 补漏回归：DDL 文档同步、元数据去重、图表/校验/seed/环境覆盖。"""
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class TestDocIntegrity:
    def test_schema_doc_matches_ddl(self):
        from scripts.gen_schema_docs import build
        doc = (ROOT / "references" / "data-schemas.md").read_text(encoding="utf-8")
        assert doc.strip() == build(ROOT).strip()

    def test_changelog_versions_unique(self):
        meta = json.loads((ROOT / "_meta.json").read_text(encoding="utf-8"))
        versions = [i["version"] for i in meta["changelog"]]
        assert len(versions) == len(set(versions))

    def test_catalog_section_counts(self):
        from scripts import consistency as CS
        catalog = (ROOT / "references" / "mcp-tools-catalog.md").read_text(encoding="utf-8")
        assert CS._catalog_section_drift(catalog) == []


class TestRuntimeCoverage:
    def test_init_db_idempotent(self, tmp_path, monkeypatch):
        from scripts import models
        monkeypatch.setattr(models, "DB_PATH", tmp_path / "idem.db")
        models.init_db()
        models.init_db()
        with models.get_db_ctx() as conn:
            tables = {r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%'")}
            indexes = {r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index' "
                "AND name NOT LIKE 'sqlite_%'")}
        assert len(tables) == 24
        assert len(indexes) == 47

    def test_db_dir_env_override(self, tmp_path, monkeypatch):
        monkeypatch.setenv("MID_LEADER_DB_DIR", str(tmp_path / "custom-db"))
        from scripts.utils import resolve_db_dir
        assert resolve_db_dir() == tmp_path / "custom-db"

    def test_seed_uses_relative_dates(self):
        import cli
        from scripts.task_manager import TaskManager
        captured = []
        with patch.object(TaskManager, "create_task",
                          side_effect=lambda *a, **kw: captured.append(a) or 1):
            with patch("builtins.print"):
                cli.cmd_seed()
        assert len(captured) == 4
        today = date.today()
        for args in captured:
            deadline = date.fromisoformat(args[4])
            assert today <= deadline <= today + timedelta(days=30)

    def test_chart_engine_six_types(self, tmp_path):
        pytest.importorskip("matplotlib")
        from scripts.chart_engine import ChartEngine
        engine = ChartEngine(output_dir=str(tmp_path))
        labels = ["技术部", "产品部", "设计部"]
        for kind in ("bar", "line", "pie", "radar", "heatmap", "combo"):
            result = engine.generate_chart(
                kind, f"测试{kind}", labels, values=[3, 5, 2],
                series={"完成": [3, 5, 2], "计划": [4, 4, 3]})
            assert "error" not in result, (kind, result)
            assert Path(result["file"]).is_file()
        assert len(list(tmp_path.glob("*.png"))) >= 6

    def test_postcheck_detects_placeholders(self, tmp_path):
        from scripts.postcheck import check_placeholder_residual, postcheck_report
        issues = check_placeholder_residual("待办 [TODO: 补数据]，负责人 {owner}")
        assert {i["code"] for i in issues} >= {"PLACEHOLDER_TODO"}
        target = tmp_path / "report.md"
        target.write_text("周报\n[TODO: 补数字]\n", encoding="utf-8")
        report = postcheck_report(str(target))
        assert report["overall"] in {"FAIL", "WARN", "PASS"}
        assert any(i["level"] == "FAIL" for i in report["issues"])
