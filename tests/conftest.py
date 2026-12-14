# -*- coding: utf-8 -*-
"""测试全局隔离（v1.6）。

为所有测试自动提供：
1. 独立临时 SQLite 库（monkeypatch models.DB_PATH），消除共享 data/leader_assistant.db 污染；
2. 三个文档生成器默认输出到临时目录，消除对 data/meetings、data/presentations、data/reports 的文件污染。

autouse fixture 对 unittest.TestCase 同样生效（pytest 兼容）。现有测试无需改动即自动隔离。
所有导入均为懒导入，避免在收集阶段触发可选依赖。
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def _isolate_db(tmp_path, monkeypatch):
    """每个测试用独立临时 SQLite 库，消除共享 DB 污染。

    get_db() 每次读取模块级 DB_PATH，patch 后所有连接指向临时库。
    """
    from scripts import models
    monkeypatch.setattr(models, "DB_PATH", tmp_path / "test.db")
    models.init_db()
    yield


@pytest.fixture(autouse=True)
def _isolate_outputs(tmp_path, monkeypatch):
    """三个生成器默认输出到临时目录，避免污染 data/ 下目录。

    通过包装 __init__ 强制 output_dir 指向临时目录；测试显式传 output_dir 也会被重定向到临时目录。
    """
    from scripts.tencent_meeting import MeetingManager
    from scripts.ppt_generator import PPTGenerator
    from scripts.report_generator import ReportGenerator

    dirs = {
        "meetings": tmp_path / "meetings",
        "presentations": tmp_path / "presentations",
        "reports": tmp_path / "reports",
    }
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)

    _orig_mm = MeetingManager.__init__
    _orig_ppt = PPTGenerator.__init__
    _orig_rpt = ReportGenerator.__init__

    def _mm_init(self, client=None, output_dir=None):
        _orig_mm(self, client=client, output_dir=dirs["meetings"])

    def _ppt_init(self, output_dir=None):
        _orig_ppt(self, output_dir=dirs["presentations"])

    def _rpt_init(self, output_dir=None):
        _orig_rpt(self, output_dir=dirs["reports"])

    monkeypatch.setattr(MeetingManager, "__init__", _mm_init)
    monkeypatch.setattr(PPTGenerator, "__init__", _ppt_init)
    monkeypatch.setattr(ReportGenerator, "__init__", _rpt_init)
    yield


@pytest.fixture
def tmp_meeting_mgr():
    """已注入临时 output_dir 的 MeetingManager（供新 md 测试使用）。"""
    from scripts.tencent_meeting import MeetingManager
    return MeetingManager()


@pytest.fixture
def tmp_report_gen():
    """已注入临时 output_dir 的 ReportGenerator。"""
    from scripts.report_generator import ReportGenerator
    return ReportGenerator()
