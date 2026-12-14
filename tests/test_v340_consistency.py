# -*- coding: utf-8 -*-
"""v3.4.0 一致性闸回归：版本/工具/测试/索引/目录/交付卫生漂移都要被抓到。"""
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import consistency as CS  # noqa: E402


def fixture_root(tmp: Path) -> Path:
    base = tmp / "skill"
    shutil.copytree(ROOT, base, ignore=shutil.ignore_patterns(
        "__pycache__", ".pytest_cache", "*.pyc", "*.pyo"))
    return base


def failing(report, name):
    return [c for c in report["checks"] if c["name"] == name and not c["ok"]]


class TestCleanTree(unittest.TestCase):
    def test_shipped_tree_passes(self):
        report = CS.check(ROOT)
        self.assertTrue(report["ok"], json.dumps(
            [c for c in report["checks"] if not c["ok"]],
            ensure_ascii=False, indent=2))
        self.assertEqual(report["passed"], len(report["checks"]))

    def test_cli_has_docstring(self):
        import cli
        self.assertTrue(cli.__doc__ and "CLI 管理工具" in cli.__doc__)

    def test_requirements_cover_runtime_imports(self):
        req = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
        for pkg in ("matplotlib", "numpy", "reportlab", "pytest", "flask"):
            self.assertIn(pkg, req)


class TestDriftDetection(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = fixture_root(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def test_version_drift(self):
        p = self.base / "README.md"
        p.write_text(re.sub(r"^\|\s*\*\*v[\d.]+\*\*", "| **v9.9.9**",
                            p.read_text(encoding="utf-8"), count=1, flags=re.M),
                     encoding="utf-8")
        self.assertTrue(failing(CS.check(self.base), "版本链一致"))

    def test_tool_count_drift(self):
        p = self.base / "SKILL.md"
        p.write_text(p.read_text(encoding="utf-8").replace(
            "114 个 MCP 工具", "107 个 MCP 工具"), encoding="utf-8")
        self.assertTrue(failing(CS.check(self.base), "MCP 工具数声明"))

    def test_test_count_drift(self):
        p = self.base / "_meta.json"
        meta = json.loads(p.read_text(encoding="utf-8"))
        meta["testCount"] = int(meta.get("testCount", 0)) + 1
        p.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        self.assertTrue(failing(CS.check(self.base), "测试数量一致"))

    def test_index_count_drift(self):
        p = self.base / "scripts" / "models.py"
        text = p.read_text(encoding="utf-8")
        p.write_text(re.sub(r'\n\s*c\.execute\("CREATE INDEX IF NOT EXISTS[^\n]*',
                            "", text, count=1), encoding="utf-8")
        self.assertTrue(failing(CS.check(self.base), "索引数量一致"))

    def test_catalog_coverage_drift(self):
        p = self.base / "references" / "mcp-tools-catalog.md"
        p.write_text(p.read_text(encoding="utf-8").replace(
            "### add_employee", "### add_employee_renamed", 1), encoding="utf-8")
        self.assertTrue(failing(CS.check(self.base), "工具目录覆盖全部工具"))

    def test_delivery_hygiene_drift(self):
        # 用二进制交付物而非 pyc：pytest 会话内字节码会被豁免
        (self.base / "scripts" / "bad.docx").write_bytes(b"binary")
        self.assertTrue(failing(CS.check(self.base), "交付卫生"))
