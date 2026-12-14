# -*- coding: utf-8 -*-
"""从 scripts/models.py 的 DDL 生成 references/data-schemas.md（零依赖）。

覆盖 CREATE TABLE 定义 + 历史 ALTER TABLE 追加列；一致性闸会比对生成结果，
避免文档字段与真实表结构漂移。

用法：python scripts/gen_schema_docs.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

TYPE_MAP = {"INTEGER": "int", "TEXT": "text", "REAL": "float",
            "DATETIME": "datetime", "DATE": "date", "BLOB": "blob"}
SKIP_PREFIX = ("FOREIGN KEY", "UNIQUE", "PRIMARY KEY", "CONSTRAINT", "CHECK", "--")


def _column(name: str, sql_type: str, line: str) -> tuple:
    upper = line.upper()
    required = "✅" if "NOT NULL" in upper else ("自动" if "PRIMARY KEY" in upper else "")
    notes = []
    if "PRIMARY KEY" in upper:
        notes.append("主键")
    if "REFERENCES" in upper:
        notes.append("外键")
    if re.search(r"\bUNIQUE\b", upper):
        notes.append("唯一")
    typ = TYPE_MAP.get(sql_type.upper(), sql_type.lower())
    return (name, typ, required, " / ".join(notes))


def build(root: Path) -> str:
    ddl = (root / "scripts" / "models.py").read_text(encoding="utf-8")
    meta = json.loads((root / "_meta.json").read_text(encoding="utf-8"))

    tables: dict = {}
    for m in re.finditer(
            r"CREATE TABLE IF NOT EXISTS\s+(\w+)\s*\((.*?)\)\s*\"\"\"",
            ddl, re.S | re.I):
        name = m.group(1)
        cols: dict = {}
        for raw in m.group(2).splitlines():
            line = raw.strip().rstrip(",")
            if not line or line.upper().startswith(SKIP_PREFIX):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            col_name, col_type = parts[0], parts[1].split("(")[0]
            cols[col_name] = _column(col_name, col_type, line)
        tables[name] = cols

    # 历史 ALTER 追加列（含 calendar_events 的循环写法）
    for m in re.finditer(
            r"ALTER TABLE\s+(\w+)\s+ADD COLUMN\s+(\w+)\s+(\w+)", ddl, re.I):
        table, col, typ = m.group(1), m.group(2), m.group(3)
        if table in tables and col not in tables[table]:
            tables[table][col] = _column(col, typ, f"{col} {typ}")

    loop = re.search(r"for _col, _type in \[(.*?)\]:.*?ALTER TABLE (\w+)",
                     ddl, re.S)
    if loop:
        table = loop.group(2)
        for col, typ in re.findall(r'\("(\w+)",\s*"(\w+)"\)', loop.group(1)):
            if table in tables and col not in tables[table]:
                tables[table][col] = _column(col, typ, f"{col} {typ}")

    order = meta.get("database", {}).get("tables") or sorted(tables)
    lines = [
        "# 数据模型定义", "",
        "本文档由 `scripts/gen_schema_docs.py` 从 `scripts/models.py` 的 DDL 自动生成，",
        f"覆盖 {len(order)} 张表；Mode A 使用 JSON 文件存储，Mode B 使用 SQLite。",
        "字段类型以 SQLite DDL 为准，历史 ALTER 追加列已合并进对应表。", "",
    ]
    for name in order:
        cols = tables.get(name)
        if not cols:
            raise AssertionError(f"models.py 未找到表 {name}")
        lines += [f"## {name} 表", "",
                  "| 字段 | 类型 | 必填 | 说明 |",
                  "|------|------|------|------|"]
        for col_name, typ, required, note in cols.values():
            lines.append(f"| {col_name} | {typ} | {required} | {note} |")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    target = root / "references" / "data-schemas.md"
    target.write_text(build(root), encoding="utf-8")
    print(f"生成 {target.relative_to(root)}（{len(build(root).splitlines())} 行）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
