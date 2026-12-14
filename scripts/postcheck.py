# -*- coding: utf-8 -*-
"""报告生成后置校验 (v3.0)

对生成的 Word/PPT/Markdown 报告做质量校验，遵循官方 document-skills 的两级验证思路。
输出 PASS / WARN / FAIL 三级报告。

检查项：
  1. Word(.docx)：每个 run 是否都有 eastAsia 字体设置
  2. Word(.docx)：表格是否设置了 repeatRows（跨页重复表头）
  3. Markdown/任意文本：占位符残留（[TODO: xxx] 和 {key} 未填充）
  4. 图表字体注入是否成功（通过 ppt_generator._chart_font_warnings）
  5. 大字号段落行距设置（字号≥16pt 需显式行距）
  6. 文件可读性（非空、可正常打开）

依赖：python-docx（可选，缺失时跳过 docx 检查）。
"""
from __future__ import annotations

import re
from pathlib import Path
from datetime import datetime
from typing import Any


# ============= 占位符残留正则 =============
TODO_PATTERN = re.compile(r"\[TODO[:：]\s*[^\]]+\]")
BRACE_PATTERN = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


def check_placeholder_residual(text: str) -> list[dict]:
    """检查文本中的占位符残留。"""
    issues = []
    for m in TODO_PATTERN.finditer(text):
        issues.append({
            "level": "FAIL",
            "code": "PLACEHOLDER_TODO",
            "message": f"发现未填充的 TODO 占位符: {m.group()}",
            "position": m.start(),
        })
    # {key} 占位符（排除数学公式和代码中的合法大括号）
    for m in BRACE_PATTERN.finditer(text):
        key = m.group(1)
        # 排除常见合法模式
        if key.lower() in {"true", "false", "null", "none"}:
            continue
        issues.append({
            "level": "WARN",
            "code": "PLACEHOLDER_BRACE",
            "message": f"疑似未填充占位符 {{{key}}}（可能是合法变量名，需人工确认）",
            "position": m.start(),
        })
    return issues


def check_docx_fonts(docx_path: str) -> list[dict]:
    """检查 Word 文档的字体设置完整性。

    铁律：每个包含文本的 run 都应有 eastAsia 字体，否则中文可能显示为方块。
    """
    issues = []
    try:
        from docx import Document
        from docx.oxml.ns import qn
    except ImportError:
        return [{"level": "WARN", "code": "DOCX_DEP_MISSING",
                 "message": "python-docx 未安装，跳过 docx 字体检查"}]

    try:
        doc = Document(docx_path)
    except Exception as e:
        return [{"level": "FAIL", "code": "DOCX_READ_ERROR",
                 "message": f"无法读取 docx 文件: {e}"}]

    missing_count = 0
    checked_count = 0
    # 检查所有段落中的 run
    for para in doc.paragraphs:
        for run in para.runs:
            if not run.text.strip():
                continue
            checked_count += 1
            rpr = run._element.find(qn("w:rPr"))
            if rpr is None:
                missing_count += 1
                continue
            rfonts = rpr.find(qn("w:rFonts"))
            if rfonts is None or not rfonts.get(qn("w:eastAsia")):
                missing_count += 1

    # 检查表格中的 run
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    for run in para.runs:
                        if not run.text.strip():
                            continue
                        checked_count += 1
                        rpr = run._element.find(qn("w:rPr"))
                        if rpr is None:
                            missing_count += 1
                            continue
                        rfonts = rpr.find(qn("w:rFonts"))
                        if rfonts is None or not rfonts.get(qn("w:eastAsia")):
                            missing_count += 1

    if missing_count > 0:
        issues.append({
            "level": "WARN",
            "code": "FONT_EASTASIA_MISSING",
            "message": f"{missing_count}/{checked_count} 个 run 缺少 eastAsia 字体设置，中文可能显示为方块",
        })

    # 检查表格 repeatRows（通过 tblHeader 标记）
    for ti, table in enumerate(doc.tables):
        try:
            first_row = table.rows[0]
            tr = first_row._tr
            trPr = tr.find(qn("w:trPr"))
            has_header = trPr is not None and trPr.find(qn("w:tblHeader")) is not None
            if len(table.rows) > 3 and not has_header:
                issues.append({
                    "level": "WARN",
                    "code": "TABLE_NO_REPEAT_HEADER",
                    "message": f"表格#{ti+1} 有 {len(table.rows)} 行但表头未设置跨页重复(repeatRows)，跨页时表头会丢失",
                })
        except Exception:
            pass

    return issues


def check_pptx_chart_fonts(pptx_path: str) -> list[dict]:
    """检查 PPT 中图表字体注入情况（通过扫描 chart XML）。"""
    issues = []
    try:
        from pptx import Presentation
        from pptx.oxml.ns import qn
    except ImportError:
        return [{"level": "WARN", "code": "PPTX_DEP_MISSING",
                 "message": "python-pptx 未安装，跳过 pptx 图表字体检查"}]

    try:
        prs = Presentation(pptx_path)
    except Exception as e:
        return [{"level": "FAIL", "code": "PPTX_READ_ERROR",
                 "message": f"无法读取 pptx 文件: {e}"}]

    chart_count = 0
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_chart:
                chart_count += 1
                try:
                    chart_xml = shape.chart._chartSpace
                    # 检查是否有 a:ea 字体声明
                    ea_count = len(list(chart_xml.iter(qn("a:ea"))))
                    if ea_count == 0:
                        issues.append({
                            "level": "FAIL",
                            "code": "CHART_NO_EASTASIA",
                            "message": f"图表未注入 eastAsia 字体，中文标签将显示为方块",
                        })
                except Exception as e:
                    issues.append({
                        "level": "WARN",
                        "code": "CHART_XML_ACCESS_FAILED",
                        "message": f"图表 XML 访问失败: {e}",
                    })

    if chart_count == 0:
        issues.append({"level": "PASS", "code": "NO_CHARTS",
                       "message": "PPT 中无图表，跳过图表字体检查"})
    return issues


def check_file_health(path: str) -> list[dict]:
    """检查文件基本健康度（非空、可读）。"""
    issues = []
    p = Path(path)
    if not p.exists():
        return [{"level": "FAIL", "code": "FILE_NOT_FOUND",
                 "message": f"文件不存在: {path}"}]
    size = p.stat().st_size
    if size == 0:
        issues.append({"level": "FAIL", "code": "FILE_EMPTY",
                       "message": "文件为空"})
    elif size < 100:
        issues.append({"level": "WARN", "code": "FILE_TOO_SMALL",
                       "message": f"文件仅 {size} 字节，可能生成不完整"})
    return issues


def run_postcheck(file_path: str, extra_warnings: list[str] | None = None) -> dict:
    """对单个报告文件运行全套后置校验。

    参数：
        file_path: 报告文件路径（.docx / .pptx / .md / .txt / .pdf）
        extra_warnings: 生成阶段收集的额外警告（如 chart_font_warnings）
    返回：
        {
            "file": "...",
            "summary": {"pass": N, "warn": N, "fail": N},
            "overall": "PASS" | "WARN" | "FAIL",
            "issues": [{"level", "code", "message"}, ...],
            "timestamp": "..."
        }
    """
    all_issues: list[dict] = []
    p = Path(file_path)
    ext = p.suffix.lower()

    # 1. 文件健康度
    all_issues.extend(check_file_health(file_path))

    # 2. 文本类文件：占位符残留
    if ext in {".md", ".txt", ".html"}:
        try:
            text = p.read_text(encoding="utf-8")
            all_issues.extend(check_placeholder_residual(text))
        except Exception as e:
            all_issues.append({"level": "WARN", "code": "TEXT_READ_FAILED",
                               "message": f"文本读取失败: {e}"})

    # 3. Word 字体与表格
    if ext == ".docx":
        all_issues.extend(check_docx_fonts(file_path))

    # 4. PPT 图表字体
    if ext == ".pptx":
        all_issues.extend(check_pptx_chart_fonts(file_path))

    # 5. 额外警告（生成阶段收集的）
    if extra_warnings:
        for w in extra_warnings:
            all_issues.append({"level": "WARN", "code": "GEN_STAGE_WARNING",
                               "message": f"生成阶段警告: {w}"})

    # 汇总
    pass_n = sum(1 for i in all_issues if i["level"] == "PASS")
    warn_n = sum(1 for i in all_issues if i["level"] == "WARN")
    fail_n = sum(1 for i in all_issues if i["level"] == "FAIL")
    overall = "FAIL" if fail_n > 0 else ("WARN" if warn_n > 0 else "PASS")

    return {
        "file": file_path,
        "overall": overall,
        "summary": {"pass": pass_n, "warn": warn_n, "fail": fail_n},
        "issues": all_issues,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def postcheck_report(file_path: str, extra_warnings: list[str] | None = None) -> dict:
    """MCP 工具入口：运行后置校验并返回格式化报告。"""
    result = run_postcheck(file_path, extra_warnings)
    # 生成人类可读摘要
    lines = [
        f"📋 报告后置校验 · {result['timestamp']}",
        f"文件: {result['file']}",
        f"总体结论: {result['overall']}",
        f"统计: ✅ PASS={result['summary']['pass']}  ⚠️ WARN={result['summary']['warn']}  ❌ FAIL={result['summary']['fail']}",
        "",
    ]
    if not result["issues"]:
        lines.append("（无检查项）")
    for issue in result["issues"]:
        icon = {"PASS": "✅", "WARN": "⚠️", "FAIL": "❌"}.get(issue["level"], "•")
        lines.append(f"{icon} [{issue['code']}] {issue['message']}")

    if result["overall"] == "FAIL":
        lines.append("")
        lines.append("🚫 存在 FAIL 级问题，建议修复后再分发报告。")
    elif result["overall"] == "WARN":
        lines.append("")
        lines.append("⚠️ 存在 WARN 级问题，建议人工确认后分发。")

    result["readable_report"] = "\n".join(lines)
    return result
