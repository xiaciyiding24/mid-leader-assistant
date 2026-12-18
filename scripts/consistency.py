# -*- coding: utf-8 -*-
"""跨文件一致性闸（v3.4.0，零依赖）。

对账版本链、MCP 工具清单、测试数量、数据库表/索引、Web 页面、文档引用
与交付卫生。供 `python cli.py consistency` 使用。
"""
from __future__ import annotations

import ast
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_PACKAGES = ("flask", "python-docx", "python-pptx", "openpyxl",
                     "requests", "matplotlib", "numpy", "reportlab", "pytest")

BYCODE_EXTS = {".pyc", ".pyo"}
BINARY_EXTS = {".docx", ".xlsx", ".pptx", ".pdf", ".zip", ".rar", ".7z",
               ".db", ".db-wal", ".db-shm", ".sqlite", ".sqlite3",
               ".png", ".jpg", ".jpeg", ".gif"} | BYCODE_EXTS


def _read(rel: str) -> str:
    p = ROOT / rel
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def _json(rel: str) -> Dict[str, Any]:
    try:
        return json.loads(_read(rel))
    except ValueError:
        return {}


def _literal(rel: str, name: str) -> Any:
    tree = ast.parse(_read(rel))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == name for t in node.targets):
            try:
                return ast.literal_eval(node.value)
            except (ValueError, TypeError):
                return None
    return None


def _versions() -> Dict[str, str]:
    src: Dict[str, str] = {}
    m = re.search(r'^version:\s*["\']?([\d.]+)', _read("SKILL.md"), re.M)
    if m:
        src["SKILL.md"] = m.group(1)
    if _json("_meta.json").get("version"):
        src["_meta.json"] = str(_json("_meta.json")["version"])
    m = re.search(r'"version"\s*:\s*"([\d.]+)"', _read("mcp_server.py"))
    if m:
        src["mcp_server.py"] = m.group(1)
    for rel in ("scripts/__init__.py", "cli.py", "web_app.py"):
        m = re.search(r'__version__\s*=\s*["\']([\d.]+)', _read(rel))
        if m:
            src[rel] = m.group(1)
    m = re.search(r"^\|\s*\*\*v([\d.]+)\*\*\s*\|", _read("README.md"), re.M)
    if m:
        src["README.md"] = m.group(1)
    return src


def _dict_keys(rel: str, name: str) -> List[str]:
    """取字典字面量的键（CALL_MAP 的值是 lambda，不能用 literal_eval）。"""
    tree = ast.parse(_read(rel))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == name for t in node.targets):
            if isinstance(node.value, ast.Dict):
                return [k.value for k in node.value.keys
                        if isinstance(k, ast.Constant) and isinstance(k.value, str)]
    return []


def _current_doc(rel: str) -> str:
    """截掉文末版本历史/更新日志，避免把历史数字当成当前声明。"""
    text = _read(rel)
    for marker in ("## 版本历史", "## 更新日志"):
        if marker in text:
            text = text[:text.index(marker)]
    return text


def _mcp_counts() -> Dict[str, Any]:
    tools = _literal("mcp_server.py", "TOOLS") or []
    names = [t.get("name") for t in tools if isinstance(t, dict)]
    return {
        "tools": names,
        "declared": len(names),
        "call_map": sorted(_dict_keys("mcp_server.py", "CALL_MAP")),
    }


def _declared_numbers(text: str, pattern: str) -> set:
    return {int(n) for n in re.findall(pattern, text)}


def _schema_doc(base: Path) -> str:
    """调用生成器拿期望文本，比对落盘的 data-schemas.md。"""
    if str(base) not in sys.path:
        sys.path.insert(0, str(base))
    from scripts.gen_schema_docs import build
    return build(base)


def _catalog_section_drift(catalog: str) -> List[str]:
    """工具目录各分节声明数 vs 实际条目数。"""
    parts = re.split(r"(?m)^## (.+?)（(?:.*?共\s*)?(\d+)\s*个）\s*$", catalog)
    drift = []
    for i in range(1, len(parts), 3):
        title, declared, body = parts[i], int(parts[i + 1]), parts[i + 2]
        names = set(re.findall(r"^###\s+([a-z0-9_]+)\s*$", body, re.M))
        names |= set(re.findall(r"^\|\s*`([a-z0-9_]+)`\s*\|", body, re.M))
        names |= set(re.findall(r"^-\s+`([a-z0-9_]+)`", body, re.M))
        if len(names) != declared:
            drift.append(f"{title}: 声明 {declared} / 实列 {len(names)}")
    return drift


def check(root: Optional[Path] = None) -> Dict[str, Any]:
    global ROOT
    base = Path(root) if root else Path(__file__).resolve().parent.parent
    ROOT = base
    checks: List[Dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    # 1) 版本链
    versions = _versions()
    uniq = sorted(set(versions.values()))
    add("版本链一致", len(uniq) == 1 and len(versions) >= 7,
        f"{versions}" if len(uniq) != 1 else f"v{uniq[0]}（{len(versions)} 处）")

    meta = _json("_meta.json")
    mcp = _mcp_counts()
    tools = [t for t in mcp["tools"] if t]
    n_tools = len(tools)

    changelog = [str(item.get("version", "")) for item in meta.get("changelog", [])
                 if isinstance(item, dict)]
    dup_versions = sorted({v for v in changelog if changelog.count(v) > 1})
    add("变更日志版本唯一", not dup_versions, f"重复版本：{dup_versions}")

    # 2) MCP 工具：注册与处理器一一对应
    add("MCP 工具注册一致", n_tools == len(set(tools))
        and sorted(mcp["call_map"]) == sorted(tools),
        f"TOOLS {n_tools} / CALL_MAP {len(mcp['call_map'])}；差集 "
        f"{sorted(set(tools) ^ set(mcp['call_map']))}")

    skill = _current_doc("SKILL.md")
    readme = _current_doc("README.md")
    skill_full = _read("SKILL.md")
    readme_full = _read("README.md")
    catalog = _read("references/mcp-tools-catalog.md")
    declared_tool_nums = {int(n) for n in
                          re.findall(r"(\d+)\s*个\s*MCP\s*工具", skill + readme)}
    declared_tool_nums |= {int(n) for n in
                           re.findall(r"MCP\s*工具\s*[（(]?\s*(\d+)\s*个", skill + readme)}
    add("MCP 工具数声明", declared_tool_nums == {n_tools},
        f"声明 {sorted(declared_tool_nums)} / 实际 {n_tools}")

    missing_catalog = [t for t in tools
                       if not re.search(rf"^###\s+{re.escape(t)}\s*$", catalog, re.M)
                       and f"`{t}`" not in catalog]
    add("工具目录覆盖全部工具", not missing_catalog,
        f"目录缺 {len(missing_catalog)} 个：{missing_catalog[:8]}")
    section_drift = _catalog_section_drift(catalog)
    add("工具目录分节计数", not section_drift, f"分节不符：{section_drift}")

    # 3) 测试数量
    test_files = sorted((base / "tests").glob("test_*.py"))
    n_tests = sum(len(re.findall(r"^\s*def test_", f.read_text(encoding="utf-8"), re.M))
                  for f in test_files)
    declared_tests = {int(n) for n in re.findall(r"(\d+)\s*个?\s*(?:自动化)?测试用例?",
                                                 skill + readme)}
    declared_tests |= _declared_numbers(readme, r"(\d+)\s*个用例")
    declared_tests.add(int(meta.get("testCount", -1)))
    add("测试数量一致", declared_tests == {n_tests},
        f"声明 {sorted(declared_tests)} / 实际 {n_tests}")

    # 4) 数据库表与索引
    models_src = _read("scripts/models.py")
    tables = sorted(set(re.findall(
        r"CREATE TABLE IF NOT EXISTS\s+(\w+)", models_src, re.I)))
    n_index = len(re.findall(r"CREATE INDEX IF NOT EXISTS", models_src, re.I))
    meta_tables = sorted(meta.get("database", {}).get("tables", []))
    add("数据库表一致", tables == meta_tables,
        f"CREATE TABLE {len(tables)} / _meta {len(meta_tables)}；"
        f"差集 {sorted(set(tables) ^ set(meta_tables))}")
    meta_index = meta.get("database", {}).get("indexes")
    doc_index = {int(n) for n in re.findall(r"(\d+)\s*个?索引", skill + readme)}
    add("索引数量一致", meta_index == n_index and doc_index == {n_index},
        f"实际 {n_index} / _meta {meta_index} / 文档 {sorted(doc_index)}")

    # 5) Web 页面
    web_src = _read("web_app.py")
    routes = [r for r in re.findall(r'@app\.route\(\s*["\'](/[^"\']*)["\']', web_src)
              if not r.startswith("/api/")]
    page_nums = {int(n) for n in re.findall(r"(\d+)\s*个页面", skill + readme)}
    add("Web 页面数一致", page_nums == {len(routes)},
        f"声明 {sorted(page_nums)} / 实际路由 {len(routes)}")

    # 6) _meta.features 当前态数字（避开历史 v3.3 的 40->47 等演进叙述）
    features = [str(f) for f in meta.get("features", [])]
    idx_feat = next((f for f in features if "数据库备份/恢复" in f), "")
    tool_feat = next((f for f in features if "MCP 工具" in f), "")
    page_feat = next((f for f in features if "Web UI" in f), "")
    feat_idx = {int(n) for n in re.findall(r"(\d+)\s*个索引", idx_feat)}
    feat_tools = {int(n) for n in re.findall(r"(\d+)\s*个\s*MCP\s*工具", tool_feat)}
    feat_pages = {int(n) for n in re.findall(r"(\d+)\s*个页面路由", page_feat)}
    feat_ok = feat_idx == {n_index} and feat_tools == {n_tools} \
        and feat_pages == {len(routes)}
    add("_meta 功能口径", feat_ok,
        f"索引 {sorted(feat_idx)}/{n_index}，工具 {sorted(feat_tools)}/{n_tools}，"
        f"页面 {sorted(feat_pages)}/{len(routes)}")

    # 7) 数据模型文档必须逐表逐字段与 DDL 同步
    try:
        schema_drift = _read("references/data-schemas.md").strip() \
            != _schema_doc(base).strip()
    except Exception as exc:
        schema_drift = True
        add("数据模型文档与代码一致", False, f"生成失败：{exc}")
    else:
        add("数据模型文档与代码一致", not schema_drift,
            "data-schemas.md 与 models.py DDL 不一致，请运行 gen_schema_docs.py")

    # 8) 文档引用路径
    refs = set(re.findall(r"`?(references/[A-Za-z0-9_.-]+\.md)`?",
                          skill_full + readme_full))
    missing_refs = sorted(r for r in refs if not (base / r).is_file())
    add("参考文档路径存在", not missing_refs, f"失效引用 {missing_refs}")
    scripts_claim = set(re.findall(r"`?(scripts/[A-Za-z0-9_./-]+\.py)`?",
                                  skill_full + readme_full
                                  + _read("references/mode-b-python.md")))
    missing_scripts = sorted(s for s in scripts_claim if not (base / s).is_file())
    add("脚本路径存在", not missing_scripts, f"失效引用 {missing_scripts}")

    # 9) requirements 覆盖实际依赖
    req = _read("requirements.txt").lower()
    missing_pkg = [p for p in REQUIRED_PACKAGES if p not in req]
    add("依赖清单完整", not missing_pkg, f"requirements 缺 {missing_pkg}")

    # 10) 交付卫生
    in_pytest = bool(os.environ.get("PYTEST_CURRENT_TEST"))
    bad: List[str] = []
    for p in base.rglob("*"):
        if not p.is_file():
            continue
        if ".git" in p.relative_to(base).parts:
            continue  # 仓库自身的 Git 元数据不属于交付内容
        if p.suffix.lower() in BYCODE_EXTS and in_pytest:
            continue  # pytest 会话内被强制写入的字节码不算交付残留
        if p.relative_to(base).as_posix() == "assets/cover.png":
            continue  # 仓库封面图，不属于交付产物
        if p.suffix.lower() in BINARY_EXTS:
            bad.append(str(p.relative_to(base)))
        elif not p.suffix and not p.name.startswith(".") and p.name not in (
                "LICENSE", "Makefile"):
            bad.append(str(p.relative_to(base)) + "（无扩展名）")
    if not os.environ.get("PYTEST_CURRENT_TEST"):
        for pat in ("__pycache__", ".pytest_cache"):
            for p in base.rglob(pat):
                if p.is_dir():
                    bad.append(str(p.relative_to(base)))
    add("交付卫生", not bad, f"违规 {sorted(set(bad))[:8]}")

    passed = sum(1 for c in checks if c["ok"])
    return {
        "schema": "mid-leader-assistant/consistency@1",
        "ok": passed == len(checks),
        "passed": passed,
        "failed": len(checks) - passed,
        "checks": checks,
    }


def format_summary(report: Dict[str, Any]) -> str:
    lines = [f"一致性校验: {'通过' if report['ok'] else '失败'} "
             f"({report['passed']}/{report['passed'] + report['failed']})"]
    for item in report["checks"]:
        mark = "OK" if item["ok"] else "FAIL"
        detail = f" — {item['detail']}" if item["detail"] and not item["ok"] else ""
        lines.append(f"  [{mark}] {item['name']}{detail}")
    return "\n".join(lines)
