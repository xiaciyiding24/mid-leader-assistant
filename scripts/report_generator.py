# -*- coding: utf-8 -*-
"""汇报材料生成模块 — 周报/月报/季度汇报 (v1.3)
增强：趋势对比、亮点自动生成、OKR进度、改进分析
"""
from datetime import datetime, timedelta
from pathlib import Path
import re
from .task_manager import TaskManager
from .log_manager import LogManager
from .models import get_db_ctx


# ============= Word/HTML 渲染辅助函数 =============
def _add_para_spacing(paragraph, before: int = 0, after: int = 0):
    """设置段落前后间距（pt）"""
    try:
        from docx.shared import Pt
        pf = paragraph.paragraph_format
        if before:
            pf.space_before = Pt(before)
        if after:
            pf.space_after = Pt(after)
    except Exception:
        pass


def _add_inline_bold(paragraph, text: str):
    """为段落添加带 **加粗** 内联标记的 run"""
    import re
    parts = re.split(r"(\*\*[^*]+\*\*)", text)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        else:
            paragraph.add_run(part)


def _set_cell_bg(cell, hex_color: str):
    """设置 Word 表格单元格背景色（v2.0 表格斑马纹用）"""
    try:
        from docx.oxml.ns import qn
        from docx.oxml import OxmlElement
        tcPr = cell._tc.get_or_add_tcPr()
        for sh in tcPr.findall(qn('w:shd')):
            tcPr.remove(sh)
        shd = OxmlElement('w:shd')
        shd.set(qn('w:val'), 'clear')
        shd.set(qn('w:color'), 'auto')
        shd.set(qn('w:fill'), hex_color)
        tcPr.append(shd)
    except Exception:
        pass


class ReportGenerator:
    """汇报材料生成器"""

    def __init__(self, output_dir=None):
        self.task_mgr = TaskManager()
        self.log_mgr = LogManager()
        self.output_dir = Path(output_dir) if output_dir else (
            Path(__file__).resolve().parent.parent / "data" / "reports")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_weekly_report(self, week_offset=0):
        """生成周报 (v1.2 增强：趋势对比、亮点识别)"""
        today = datetime.now()
        monday = today - timedelta(days=today.weekday() + 7 * week_offset)
        sunday = monday + timedelta(days=6)
        period = f"{monday.strftime('%Y-%m-%d')} ~ {sunday.strftime('%Y-%m-%d')}"

        # 收集本周数据
        logs = self.log_mgr.get_logs(start_date=monday.strftime("%Y-%m-%d"), end_date=sunday.strftime("%Y-%m-%d"))
        team = self.task_mgr.get_team_summary(days=7)
        overdue = self.task_mgr.get_overdue_tasks()

        # 上周数据（用于趋势对比）
        prev_monday = monday - timedelta(days=7)
        prev_sunday = prev_monday + timedelta(days=6)
        # 获取上周日志和任务数据用于趋势对比
        prev_logs = self.log_mgr.get_logs(
            start_date=prev_monday.strftime("%Y-%m-%d"),
            end_date=prev_sunday.strftime("%Y-%m-%d")
        )
        prev_team = self.task_mgr.get_team_summary(days=7)  # 相对于当天往前7天
        prev_total_tasks = sum(m["total_tasks"] for m in prev_team)
        prev_total_completed = sum(m["completed"] for m in prev_team)
        prev_overall_rate = round(prev_total_completed / prev_total_tasks * 100, 1) if prev_total_tasks > 0 else 0

        # 统计
        total_tasks = sum(m["total_tasks"] for m in team)
        total_completed = sum(m["completed"] for m in team)
        total_overdue = sum(m["overdue"] for m in team)
        overall_rate = round(total_completed / total_tasks * 100, 1) if total_tasks > 0 else 0

        # 识别亮点成员（完成率最高）
        top_performers = sorted(
            [m for m in team if m["total_tasks"] > 0],
            key=lambda x: x["completion_rate"],
            reverse=True
        )[:3]

        report = f"""# 部门工作周报

**报告期间**: {period}
**生成时间**: {datetime.now().strftime("%Y-%m-%d %H:%M")}

---

## 一、本周核心数据

| 指标 | 数值 |
|------|------|
| 总任务数 | {total_tasks} |
| 已完成 | {total_completed} |
| 逾期任务 | {total_overdue} |
| 整体完成率 | {overall_rate}% |
| 工作日志 | {len(logs)} 条 |

"""
        # 亮点成员
        if top_performers:
            report += "**本周表现突出**："
            report += "、".join(f"{m['name']}({m['completion_rate']}%)" for m in top_performers)
            report += "\n\n"

        report += "## 二、本周工作概要\n\n"
        if logs:
            # 按分类分组
            by_category = {}
            for log in logs:
                cat = log.get("category", "日常")
                if cat not in by_category:
                    by_category[cat] = []
                by_category[cat].append(log)
            for cat, cat_logs in by_category.items():
                report += f"**{cat}**：\n"
                for log in cat_logs[:5]:
                    report += f"- [{log['log_date']}] {log['content'][:100]}\n"
                report += "\n"
        else:
            report += "- 本周暂无工作日志记录\n"

        report += """
## 三、团队任务完成情况

| 姓名 | 总任务 | 已完成 | 进行中 | 待处理 | 逾期 | 完成率 |
|------|--------|--------|--------|--------|------|--------|
"""
        for member in team:
            if member["total_tasks"] > 0:
                # 完成率标记
                rate = member["completion_rate"]
                marker = "🟢" if rate >= 80 else "🟡" if rate >= 50 else "🔴"
                report += f"| {member['name']} | {member['total_tasks']} | {member['completed']} | {member['in_progress']} | {member['pending']} | {member['overdue']} | {marker} {rate}% |\n"

        if overdue:
            report += "\n## 四、逾期任务（需关注）\n\n"
            for t in overdue:
                days_overdue = 0
                if t.get("deadline"):
                    try:
                        dl = datetime.strptime(t["deadline"], "%Y-%m-%d")
                        days_overdue = (datetime.now() - dl).days
                    except ValueError:
                        pass
                urgency = f"逾期{days_overdue}天" if days_overdue > 0 else ""
                report += f"- **{t['title']}** (负责人: {t.get('assignee_name', '未分配')}, 截止: {t['deadline']}, {urgency})\n"

        report += f"""
## 五、下周工作计划

1. （请填写下周重点工作）
2. （请填写）
3. （请填写）

---
*由中层领导工作助理 v1.6 自动生成*
"""
        return report

    def generate_monthly_report(self, year=None, month=None):
        """生成月报 (v1.2 增强：月度趋势、TOP3成员、风险项)"""
        if year is None:
            today = datetime.now()
            year = today.year
            month = today.month
        period = f"{year}年{month}月"

        team = self.task_mgr.get_team_summary(days=30)
        log_stats = self.log_mgr.get_log_stats(days=30)
        overdue = self.task_mgr.get_overdue_tasks()
        log_trends = self.log_mgr.get_daily_counts(days=30)

        # 统计
        total_tasks = sum(m["total_tasks"] for m in team)
        total_completed = sum(m["completed"] for m in team)
        total_overdue = sum(m["overdue"] for m in team)
        overall_rate = round(total_completed / total_tasks * 100, 1) if total_tasks > 0 else 0

        # 活跃高峰日
        peak_day = max(log_trends, key=lambda x: x["count"]) if log_trends else None

        # TOP3 成员
        top3 = sorted(
            [m for m in team if m["total_tasks"] > 0],
            key=lambda x: x["completion_rate"],
            reverse=True
        )[:3]

        report = f"""# 部门工作月报

**报告期间**: {period}
**生成时间**: {datetime.now().strftime("%Y-%m-%d %H:%M")}

---

## 一、本月核心指标

| 指标 | 数值 |
|------|------|
| 工作日志总数 | {log_stats['total_logs']} 条 |
| 活跃工作日 | {log_stats['active_days']} 天 |
| 任务总数 | {total_tasks} |
| 已完成任务 | {total_completed} |
| 逾期任务 | {total_overdue} |
| 整体完成率 | {overall_rate}% |
"""
        if peak_day:
            report += f"| 日志高峰日 | {peak_day['date']} ({peak_day['count']}条) |\n"

        report += "\n"
        if log_stats.get("categories"):
            report += "**工作分类分布**："
            report += "、".join(f"{c['category']}({c['cnt']}次)" for c in log_stats["categories"][:6])
            report += "\n\n"

        # TOP3
        if top3:
            report += "**本月表现突出**：\n"
            for i, m in enumerate(top3, 1):
                medal = ["🥇", "🥈", "🥉"][i-1]
                report += f"{medal} {m['name']} — 完成率 {m['completion_rate']}%，完成 {m['completed']} 项任务\n"
            report += "\n"

        report += """## 二、团队绩效分析

| 姓名 | 部门 | 岗位 | 总任务 | 已完成 | 进行中 | 逾期 | 完成率 |
|------|------|------|--------|--------|--------|------|--------|
"""
        for m in team:
            if m["total_tasks"] > 0:
                rate = m["completion_rate"]
                marker = "🟢" if rate >= 80 else "🟡" if rate >= 50 else "🔴"
                report += f"| {m['name']} | {m.get('department', '-')} | {m.get('position', '-')} | {m['total_tasks']} | {m['completed']} | {m['in_progress']} | {m['overdue']} | {marker} {rate}% |\n"

        if overdue:
            report += "\n## 三、逾期任务（风险项）\n\n"
            for t in overdue:
                report += f"- ⚠️ {t['title']} ({t.get('assignee_name', '未分配')}) — 截止 {t['deadline']}\n"

        report += f"""
## 四、下月工作重点

1. （请填写下月重点工作方向）
2. （请填写）
3. （请填写）

---
*由中层领导工作助理 v1.6 自动生成*
"""
        return report

    def generate_quarterly_report(self, year=None, quarter=None):
        """生成季度汇报 (v1.2 增强：OKR进度、季度趋势、能力矩阵)"""
        today = datetime.now()
        if year is None:
            year = today.year
        if quarter is None:
            quarter = (today.month - 1) // 3 + 1
        start_month = (quarter - 1) * 3 + 1
        period = f"{year}年第{quarter}季度 ({start_month}月-{start_month+2}月)"

        team = self.task_mgr.get_team_summary(days=90)
        log_stats = self.log_mgr.get_log_stats(days=90)
        weekly_trends = self.log_mgr.get_weekly_counts(weeks=12)

        total_all = sum(m["total_tasks"] for m in team)
        completed_all = sum(m["completed"] for m in team)
        overdue_all = sum(m["overdue"] for m in team)
        overall_rate = round(completed_all / total_all * 100, 1) if total_all > 0 else 0

        # 季度之星
        stars = sorted(
            [m for m in team if m["total_tasks"] > 0],
            key=lambda x: x["completion_rate"],
            reverse=True
        )[:3]

        # 周趋势摘要
        trend_summary = ""
        if weekly_trends and len(weekly_trends) >= 4:
            recent_4 = weekly_trends[-4:]
            avg_recent = sum(w["count"] for w in recent_4) / 4
            trend_summary = f"近4周平均日志 {avg_recent:.0f} 条/周"

        report = f"""# 部门季度工作汇报

**报告期间**: {period}
**生成时间**: {datetime.now().strftime("%Y-%m-%d %H:%M")}

---

## 一、季度核心指标

| 指标 | 数值 |
|------|------|
| 工作日志总数 | {log_stats['total_logs']} 条 |
| 活跃工作天数 | {log_stats['active_days']} 天 |
| 任务总数 | {total_all} |
| 已完成任务 | {completed_all} |
| 逾期任务 | {overdue_all} |
| 部门整体完成率 | {overall_rate}% |
"""
        if trend_summary:
            report += f"| 工作趋势 | {trend_summary} |\n"

        report += "\n"

        # 季度之星
        if stars:
            report += "**季度之星**：\n"
            for i, m in enumerate(stars, 1):
                medal = ["🥇", "🥈", "🥉"][i-1]
                report += f"{medal} {m['name']} — 完成 {m['completed']} 项，完成率 {m['completion_rate']}%\n"
            report += "\n"

        # 分类分布
        if log_stats.get("categories"):
            report += "**工作分类分布**："
            report += "、".join(f"{c['category']}({c['cnt']}次)" for c in log_stats["categories"][:8])
            report += "\n\n"

        report += """## 二、团队季度绩效

| 姓名 | 岗位 | 总任务 | 已完成 | 进行中 | 逾期 | 完成率 |
|------|------|--------|--------|--------|------|--------|
"""
        for m in team:
            if m["total_tasks"] > 0:
                rate = m["completion_rate"]
                marker = "🟢" if rate >= 80 else "🟡" if rate >= 50 else "🔴"
                report += f"| {m['name']} | {m.get('position', '-')} | {m['total_tasks']} | {m['completed']} | {m['in_progress']} | {m['overdue']} | {marker} {rate}% |\n"

        report += f"""
**部门整体完成率**: {overall_rate}% ({completed_all}/{total_all})

## 三、重点工作回顾

1. （请填写本季度重点工作成果）
2. （请填写）
3. （请填写）

## 四、存在问题与改进方向

1. （请填写）
2. （请填写）

## 五、下季度工作规划

1. （请填写）
2. （请填写）
3. （请填写）

---
*由中层领导工作助理 v1.6 自动生成*
"""
        return report

    def render_html(self, content):
        # 将 Markdown 报告转成结构化 HTML（避免前端脆弱的 regex 替换）
        import re
        import html as _html
        lines = content.split(chr(10))
        out = []
        i = 0
        while i < len(lines):
            line = lines[i].rstrip()
            # 表格块：连续以 | 起始的行
            if line.startswith("|"):
                tbl_rows = []
                while i < len(lines) and lines[i].lstrip().startswith("|"):
                    raw = lines[i].strip()
                    if not raw:
                        break
                    cells = [c.strip() for c in raw.strip("|").split("|")]
                    tbl_rows.append(cells)
                    i += 1
                # 过滤分隔行 |---|
                clean = []
                for r in tbl_rows:
                    if all(set(c) <= set("-: ") for c in r):
                        continue
                    clean.append(r)
                if clean:
                    out.append('<table class="table table-bordered table-sm">')
                    for idx, r in enumerate(clean):
                        tag = "th" if idx == 0 else "td"
                        out.append("<tr>" + "".join(f"<{tag}>{_html.escape(c)}</{tag}>" for c in r) + "</tr>")
                    out.append("</table>")
                continue
            # 标题
            if line.startswith("### "):
                out.append(f"<h5>{_html.escape(line[4:])}</h5>")
            elif line.startswith("## "):
                out.append(f"<h4 class='mt-3 text-primary'>{_html.escape(line[3:])}</h4>")
            elif line.startswith("# "):
                out.append(f"<h3 class='mb-3'>{_html.escape(line[2:])}</h3>")
            elif line.startswith("- "):
                out.append(f"<li>{_html.escape(line[2:])}</li>")
            elif re.match(r"^\d+\. ", line):
                _m = re.sub(r"^\d+\. ", "", line); out.append(f"<li>{_html.escape(_m)}</li>")
            elif line == "---":
                out.append("<hr>")
            elif line.startswith("**") and line.endswith("**"):
                _stripped = line.strip(chr(42)*2); out.append(f"<p><strong>{_html.escape(_stripped)}</strong></p>")
            elif line:
                # 简单内联 ** 加粗
                inline = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", _html.escape(line))
                out.append(f"<p>{inline}</p>")
            i += 1
        return chr(10).join(out)

    def export_to_word(self, content, filename=None):
        """导出报告为Word文档（v2.0 字体/表格修复版）

        修复点：
        - 字体双设置：西文 + 东亚字体（避免中文显示为方块）
        - 标题分级：H1 用 16pt 加粗深蓝，H2 用 14pt 加粗，H3 用 12pt
        - 表格真表格：用 python-docx add_table() API 而非文本拼接
        - 表格样式：自动斑马纹、表头加粗底色
        - 列表样式：项目符号 + 编号
        - 段落间距：标题/正文之间留白
        """
        try:
            from docx import Document
            from docx.shared import Pt, RGBColor, Cm
            from docx.enum.text import WD_ALIGN_PARAGRAPH
            from docx.enum.table import WD_TABLE_ALIGNMENT
            from docx.oxml.ns import qn
            from docx.oxml import OxmlElement
        except ImportError:
            return {"error": "需要安装 python-docx"}

        if filename is None:
            filename = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"

        doc = Document()

        # ===== 全局默认样式 =====
        style = doc.styles['Normal']
        style.font.name = 'Calibri'  # ASCII
        style.font.size = Pt(11)
        # 设置东亚字体（宋体）
        try:
            rpr = style.element.get_or_add_rPr()
            for ea in rpr.findall(qn('w:rFonts')):
                rpr.remove(ea)
            rfonts = OxmlElement('w:rFonts')
            rfonts.set(qn('w:ascii'), 'Calibri')
            rfonts.set(qn('w:hAnsi'), 'Calibri')
            rfonts.set(qn('w:eastAsia'), '宋体')
            rfonts.set(qn('w:cs'), 'Calibri')
            rpr.append(rfonts)
        except Exception:
            pass

        # ===== 标题样式统一设置 =====
        for h_idx, h_size, h_color in [
            (1, 18, (0, 51, 102)),   # 深蓝
            (2, 14, (0, 51, 102)),
            (3, 12, (51, 51, 51)),
        ]:
            try:
                heading_style = doc.styles[f'Heading {h_idx}']
                heading_style.font.name = 'Calibri'
                heading_style.font.size = Pt(h_size)
                heading_style.font.bold = True
                heading_style.font.color.rgb = RGBColor(*h_color)
                rpr = heading_style.element.get_or_add_rPr()
                for ea in rpr.findall(qn('w:rFonts')):
                    rpr.remove(ea)
                rfonts = OxmlElement('w:rFonts')
                rfonts.set(qn('w:ascii'), 'Calibri')
                rfonts.set(qn('w:hAnsi'), 'Calibri')
                rfonts.set(qn('w:eastAsia'), '微软雅黑')
                rfonts.set(qn('w:cs'), 'Calibri')
                rpr.append(rfonts)
            except KeyError:
                pass

        # ===== 解析 markdown 内容 =====
        lines = content.split("\n")
        i = 0
        while i < len(lines):
            line = lines[i].rstrip()

            # 表格块：连续以 | 起始的行
            if line.startswith("|") and not line.startswith("|--") and "---" not in line:
                # 收集整个表格
                tbl_rows = []
                while i < len(lines) and lines[i].lstrip().startswith("|"):
                    raw = lines[i].strip()
                    if not raw:
                        i += 1
                        break
                    cells = [c.strip() for c in raw.strip("|").split("|")]
                    tbl_rows.append(cells)
                    i += 1
                # 过滤分隔行
                clean = [r for r in tbl_rows if not all(set(c) <= set("-: ") for c in r)]
                if clean and len(clean) >= 1:
                    self._add_word_table(doc, clean)
                continue

            # 标题
            if line.startswith("### "):
                p = doc.add_heading(line[4:], level=3)
                _add_para_spacing(p, before=4, after=4)
            elif line.startswith("## "):
                p = doc.add_heading(line[3:], level=2)
                _add_para_spacing(p, before=8, after=4)
            elif line.startswith("# "):
                p = doc.add_heading(line[2:], level=1)
                _add_para_spacing(p, before=12, after=8)
            elif line.startswith("- "):
                p = doc.add_paragraph(line[2:], style='List Bullet')
                _add_para_spacing(p, before=0, after=2)
            elif re.match(r"^\d+\. ", line):
                p = doc.add_paragraph(re.sub(r"^\d+\. ", "", line), style='List Number')
                _add_para_spacing(p, before=0, after=2)
            elif line == "---":
                # 水平线
                p = doc.add_paragraph("─" * 30)
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif line.startswith("**") and line.endswith("**"):
                # 整行加粗
                p = doc.add_paragraph()
                run = p.add_run(line.strip("**"))
                run.bold = True
            elif line:
                # 普通段落，支持 **加粗** 内联
                p = doc.add_paragraph()
                _add_inline_bold(p, line)
                _add_para_spacing(p, before=0, after=2)
            i += 1

        output_path = self.output_dir / filename
        doc.save(str(output_path))
        return {"file": str(output_path)}

    def _add_word_table(self, doc, rows):
        """添加 Word 真表格（v2.0 字体+斑马纹）"""
        from docx.shared import Pt, RGBColor
        from docx.oxml.ns import qn
        from docx.oxml import OxmlElement
        if not rows:
            return
        n_cols = max(len(r) for r in rows)
        # 规范列数
        rows = [r + [""] * (n_cols - len(r)) for r in rows]
        n_rows = len(rows)

        table = doc.add_table(rows=n_rows, cols=n_cols)
        table.style = 'Light Grid Accent 1'  # 内置美观样式
        table.alignment = 1  # 居中

        for ri, row in enumerate(rows):
            for ci, cell_text in enumerate(row):
                cell = table.cell(ri, ci)
                cell.text = ""
                p = cell.paragraphs[0]
                run = p.add_run(cell_text)
                run.font.size = Pt(10)
                run.font.name = 'Calibri'
                # 东亚字体
                rpr = run._element.get_or_add_rPr()
                for ea in rpr.findall(qn('w:rFonts')):
                    rpr.remove(ea)
                rfonts = OxmlElement('w:rFonts')
                rfonts.set(qn('w:ascii'), 'Calibri')
                rfonts.set(qn('w:hAnsi'), 'Calibri')
                rfonts.set(qn('w:eastAsia'), '宋体')
                rpr.append(rfonts)
                if ri == 0:
                    # 表头：加粗 + 白字 + 深蓝底
                    run.bold = True
                    run.font.color.rgb = RGBColor(255, 255, 255)
                    _set_cell_bg(cell, "003366")
                else:
                    # 斑马纹
                    if ri % 2 == 0:
                        _set_cell_bg(cell, "F0F4FA")
                    # 数据行：黑色字
                    run.font.color.rgb = RGBColor(40, 40, 40)

    def export_to_markdown(self, content, filename=None):
        """导出报告为 Markdown 文件（纯文本，便于上传分享）。"""
        if filename is None:
            filename = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        if not filename.endswith(".md"):
            filename = filename.rsplit(".", 1)[0] + ".md"
        output_path = self.output_dir / filename
        output_path.write_text(content, encoding="utf-8")
        return {"file": str(output_path), "format": "md"}

    def export_to_pdf(self, content, filename=None):
        """导出报告为 PDF 文件（v2.0 新增）

        使用 reportlab 实现，支持：
        - 中文字体（系统字体 + 内置 STSong-Light CID 字体兜底）
        - 标题分级（H1/H2/H3 不同字号+颜色）
        - 表格（用 platypus Table 真表格，非文本拼接）
        - 列表/段落/分隔线
        - 自动分页
        """
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import cm
            from reportlab.lib.colors import HexColor
            from reportlab.lib.enums import TA_LEFT, TA_CENTER
            from reportlab.platypus import (
                SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
            )
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.cidfonts import UnicodeCIDFont
        except ImportError:
            return {"error": "需要安装 reportlab: pip install reportlab"}

        if filename is None:
            filename = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        if not filename.endswith(".pdf"):
            filename = filename.rsplit(".", 1)[0] + ".pdf"

        output_path = self.output_dir / filename

        # 注册中文字体（CID 字体，内置于 reportlab，无需外部字体文件）
        pdf_font_fallback = False
        try:
            pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
            cn_font = "STSong-Light"
        except Exception:
            cn_font = "Helvetica"  # 兜底（中文会显示为方块）
            pdf_font_fallback = True  # v3.0：透明化标注

        # 样式
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "TitleCN", parent=styles["Title"],
            fontName=cn_font, fontSize=22, leading=28,
            textColor=HexColor("#003366"), spaceAfter=12, alignment=TA_CENTER,
        )
        h2_style = ParagraphStyle(
            "H2CN", parent=styles["Heading2"],
            fontName=cn_font, fontSize=16, leading=22,
            textColor=HexColor("#003366"), spaceBefore=12, spaceAfter=6,
        )
        h3_style = ParagraphStyle(
            "H3CN", parent=styles["Heading3"],
            fontName=cn_font, fontSize=13, leading=18,
            textColor=HexColor("#333333"), spaceBefore=8, spaceAfter=4,
        )
        body_style = ParagraphStyle(
            "BodyCN", parent=styles["Normal"],
            fontName=cn_font, fontSize=10.5, leading=16,
            textColor=HexColor("#222222"), spaceAfter=4,
        )
        li_style = ParagraphStyle(
            "LiCN", parent=body_style,
            leftIndent=18, bulletIndent=4, spaceAfter=2,
        )
        bold_style = ParagraphStyle(
            "BoldCN", parent=body_style, fontName=cn_font,
        )
        meta_style = ParagraphStyle(
            "MetaCN", parent=body_style,
            textColor=HexColor("#888888"), fontSize=9, alignment=TA_CENTER,
            spaceAfter=12,
        )

        doc = SimpleDocTemplate(
            str(output_path), pagesize=A4,
            leftMargin=2 * cm, rightMargin=2 * cm,
            topMargin=2 * cm, bottomMargin=2 * cm,
            title="部门工作汇报",
        )

        # 解析 markdown → flowables
        story = []
        lines = content.split("\n")
        i = 0
        while i < len(lines):
            line = lines[i].rstrip()

            # 表格块
            if line.startswith("|") and "---" not in line:
                tbl_rows = []
                while i < len(lines) and lines[i].lstrip().startswith("|"):
                    raw = lines[i].strip()
                    if not raw:
                        i += 1
                        break
                    cells = [c.strip() for c in raw.strip("|").split("|")]
                    tbl_rows.append(cells)
                    i += 1
                clean = [r for r in tbl_rows if not all(set(c) <= set("-: ") for c in r)]
                if clean:
                    story.append(self._pdf_table(clean, cn_font, body_style))
                    story.append(Spacer(1, 8))
                continue

            # 标题
            if line.startswith("### "):
                story.append(Paragraph(self._pdf_escape(line[4:]), h3_style))
            elif line.startswith("## "):
                story.append(Paragraph(self._pdf_escape(line[3:]), h2_style))
            elif line.startswith("# "):
                story.append(Paragraph(self._pdf_escape(line[2:]), title_style))
            elif line.startswith("- "):
                story.append(Paragraph("• " + self._pdf_escape(line[2:]), li_style))
            elif re.match(r"^\d+\. ", line):
                text = re.sub(r"^\d+\. ", "", line)
                story.append(Paragraph("• " + self._pdf_escape(text), li_style))
            elif line == "---":
                story.append(Spacer(1, 8))
                story.append(Paragraph("─" * 30, meta_style))
                story.append(Spacer(1, 8))
            elif line.startswith("**") and line.endswith("**"):
                story.append(Paragraph(f"<b>{self._pdf_escape(line.strip('**'))}</b>", body_style))
            elif line:
                # 普通段落（含内联 **加粗**）
                safe = self._pdf_escape(line)
                safe = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", safe)
                story.append(Paragraph(safe, body_style))
            i += 1

        # 元信息（底部）
        story.append(Spacer(1, 20))
        story.append(Paragraph(
            f"由中层领导工作助理 v3.0 自动生成 · {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            meta_style,
        ))

        try:
            doc.build(story)
        except Exception as e:
            return {"error": f"PDF 生成失败: {e}"}

        result = {"file": str(output_path), "format": "pdf"}
        if pdf_font_fallback:
            result["pdf_font_fallback"] = True
            result["warning"] = "PDF 中文字体 STSong-Light 注册失败，已回退 Helvetica，中文可能显示为方块。建议确认 reportlab 版本与 CID 字体支持。"
        return result

    @staticmethod
    def _pdf_escape(text: str) -> str:
        """转义 reportlab Paragraph 特殊字符"""
        return (text.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;"))

    def _pdf_table(self, rows, cn_font: str, body_style):
        """构造 reportlab 真表格（v2.0 字体+斑马纹）"""
        from reportlab.lib.units import cm
        from reportlab.platypus import Table, TableStyle, Paragraph
        from reportlab.lib.colors import HexColor
        from reportlab.lib.styles import ParagraphStyle

        if not rows:
            return Spacer(1, 0)
        n_cols = max(len(r) for r in rows)
        rows = [r + [""] * (n_cols - len(r)) for r in rows]

        cell_style = ParagraphStyle(
            "Cell", parent=body_style, fontName=cn_font, fontSize=9.5,
            leading=13, spaceAfter=0,
        )
        header_style = ParagraphStyle(
            "CellHeader", parent=cell_style, fontName=cn_font, fontSize=10,
            textColor=HexColor("#FFFFFF"), leading=14,
        )

        data = []
        for ri, row in enumerate(rows):
            new_row = []
            for c in row:
                style = header_style if ri == 0 else cell_style
                new_row.append(Paragraph(self._pdf_escape(c) or " ", style))
            data.append(new_row)

        # 估算列宽（中文 2 倍宽）
        col_widths = []
        for ci in range(n_cols):
            max_w = 0
            for row in rows:
                if ci < len(row):
                    w = sum(2 if ord(ch) > 127 else 1 for ch in row[ci])
                    max_w = max(max_w, w)
            col_widths.append(max(2, max_w * 0.6) * cm)

        # 总宽度适配 A4 (16cm 可用)
        total = sum(col_widths)
        if total > 16 * cm:
            scale = 16 * cm / total
            col_widths = [w * scale for w in col_widths]

        tbl = Table(data, colWidths=col_widths, repeatRows=1)
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HexColor("#003366")),
            ("TEXTCOLOR", (0, 0), (-1, 0), HexColor("#FFFFFF")),
            ("FONTNAME", (0, 0), (-1, -1), cn_font),
            ("FONTSIZE", (0, 0), (-1, -1), 9.5),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("GRID", (0, 0), (-1, -1), 0.4, HexColor("#CCCCCC")),
            # 斑马纹
            *[("BACKGROUND", (0, r), (-1, r), HexColor("#F0F4FA"))
              for r in range(2, len(rows), 2)],
        ]))
        return tbl

    # ============= v3.0 D4: 汇报要点智能提炼 =============
    def extract_highlights(self, days=30):
        """从任务/OKR/日志数据中自动提炼「业绩亮点」

        返回结构化的亮点句式列表，带具体数据支撑。
        """
        highlights = []
        # 1. 完成率 TOP performer
        try:
            team = self.task_mgr.get_team_summary(days=days)
            top3 = sorted(team, key=lambda x: x.get("completion_rate", 0), reverse=True)[:3]
            for i, m in enumerate(top3):
                if m.get("completion_rate", 0) >= 80:
                    medal = ["🥇", "🥈", "🥉"][i] if i < 3 else "⭐"
                    highlights.append(
                        f"{medal} {m['name']} 任务完成率 {m['completion_rate']}%"
                        f"（完成{m['completed']}/{m['total_tasks']}项）"
                    )
        except Exception:
            pass

        # 2. 团队整体完成率
        try:
            team = self.task_mgr.get_team_summary(days=days)
            total_all = sum(m.get("total_tasks", 0) for m in team)
            done_all = sum(m.get("completed", 0) for m in team)
            if total_all > 0:
                rate = round(done_all / total_all * 100, 1)
                highlights.append(f"📊 团队整体任务完成率 {rate}%（{done_all}/{total_all}）")
        except Exception:
            pass

        # 3. 关键里程碑/高优先级任务完成
        try:
            with get_db_ctx() as conn:
                rows = conn.execute(
                    """SELECT title, assignee_id FROM tasks
                       WHERE priority='high' AND status='completed'
                       AND created_at >= date('now','localtime', ?)
                       ORDER BY completed_at DESC LIMIT 5""",
                    (f"-{days} days",)
                ).fetchall()
                for r in rows:
                    highlights.append(f"✅ 顺利完成高优任务：{r['title']}")
        except Exception:
            pass

        return {"highlights": highlights, "count": len(highlights), "period_days": days}

    def extract_risks(self, days=30):
        """自动提炼「风险预警」（逾期、进度滞后、依赖阻塞）"""
        risks = []
        # 1. 逾期任务
        try:
            overdue = self.task_mgr.get_overdue_tasks()
            if overdue:
                names = [t.get("title", "") for t in overdue[:5]]
                risks.append(f"⚠️ {len(overdue)} 个任务已逾期：{', '.join(names)}")
        except Exception:
            pass

        # 2. 3天内截止的待处理任务
        try:
            soon = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%d")
            today = datetime.now().strftime("%Y-%m-%d")
            with get_db_ctx() as conn:
                rows = conn.execute(
                    """SELECT title, deadline, assignee_id FROM tasks
                       WHERE status IN ('pending','in_progress')
                       AND deadline BETWEEN ? AND ?""",
                    (today, soon)
                ).fetchall()
                if rows:
                    risks.append(f"⏰ {len(rows)} 个任务3天内到期需关注")
        except Exception:
            pass

        # 3. 任务依赖阻塞
        try:
            blocked = self.task_mgr.get_blocked_tasks()
            if blocked:
                risks.append(f"🚫 {len(blocked)} 个任务因依赖未完成而被阻塞")
        except Exception:
            pass

        return {"risks": risks, "count": len(risks), "period_days": days}

    def generate_data_driven_phrases(self, days=30):
        """生成带数据支撑的措辞，供报告直接引用"""
        highlights = self.extract_highlights(days=days)
        risks = self.extract_risks(days=days)
        # 组合成可直接使用的报告段落
        phrases = []
        if highlights["highlights"]:
            phrases.append("### 本期亮点\n" + "\n".join(f"- {h}" for h in highlights["highlights"]))
        if risks["risks"]:
            phrases.append("### 风险预警\n" + "\n".join(f"- {r}" for r in risks["risks"]))
        return {
            "phrases": "\n\n".join(phrases),
            "highlight_count": highlights["count"],
            "risk_count": risks["count"],
            "is_empty": not phrases,
        }

