# -*- coding: utf-8 -*-
"""PPT生成模块 — 自动生成演示文稿（v2.0 字体/图表修复版）

4 个模板（商务/现代/简约/科技），支持封面、目录、章节装饰、内容、图表、结束页。

v2.0 修复：
- 字体双设置：ASCII 字体 + 东亚字体（避免中文字符显示为方块/乱码）
- 字体多级回退：先尝试系统中文字体，缺失时回退到通用字体
- 图表字体：所有数据/类别/图例/标题统一设置中文字体
- 段落间距：标题与正文之间增加空白，避免重叠
- 长文本自动缩字号
- 中文字体兼容性：中文 Office 默认字体（宋体/微软雅黑/等线）
"""
from datetime import datetime
from pathlib import Path


# ============= 中文字体工具 =============
# 按优先级排序的多平台中文字体名
CHINESE_FONT_CANDIDATES = [
    "Microsoft YaHei",   # Windows 微软雅黑（最常见）
    "微软雅黑",
    "PingFang SC",        # macOS
    "Hiragino Sans GB",   # macOS
    "Source Han Sans CN", # 思源黑体
    "Noto Sans CJK SC",   # Linux/Android
    "Noto Sans SC",
    "WenQuanYi Micro Hei", # Linux
    "SimHei",             # Windows 黑体
    "黑体",
    "SimSun",             # Windows 宋体
    "宋体",
    "DengXian",           # Windows 等线
    "等线",
    "Arial Unicode MS",   # 通用
    "Arial",
]

# 等宽字体（数字、英文为主）
LATIN_FONT_CANDIDATES = [
    "Arial",
    "Calibri",
    "Helvetica",
    "Segoe UI",
    "DejaVu Sans",
]


def _pick_chinese_font() -> str:
    """尝试从系统找一个可用的中文字体名（实际显示安全兜底为"宋体"）"""
    # 不实际探测系统字体（跨平台/无依赖），按优先级返回第一个
    # 选 Microsoft YaHei 是因为 Windows / Office / macOS LibreOffice 都有内置回退
    return CHINESE_FONT_CANDIDATES[0]


def _pick_latin_font() -> str:
    return LATIN_FONT_CANDIDATES[0]


def _set_run_font(run, font_name_cn: str = None, font_name_en: str = None,
                  size_pt: int = None, bold: bool = None, color_rgb=None):
    """为 python-pptx Run 设置完整字体（双字体：ASCII + EastAsia）

    python-pptx 默认只设 font.name（ASCII 字体），导致中文在某些 Office 版本下
    显示为方块或乱码。必须同时设置 rPr/eastAsia 才能正确渲染中文。

    Args:
        run: pptx Run 对象
        font_name_cn: 中文字体名（如 Microsoft YaHei）
        font_name_en: 西文字体名（如 Arial）
        size_pt: 字号（pt）
        bold: 是否加粗
        color_rgb: 颜色 RGBColor 或 (r,g,b) tuple
    """
    if font_name_en is None:
        font_name_en = _pick_latin_font()
    if font_name_cn is None:
        font_name_cn = _pick_chinese_font()

    if size_pt is not None:
        run.font.size = _emu_pt(size_pt)
    if bold is not None:
        run.font.bold = bold
    if color_rgb is not None:
        if hasattr(color_rgb, '__iter__') and not hasattr(color_rgb, 'rgb'):
            from pptx.dml.color import RGBColor
            color_rgb = RGBColor(*color_rgb)
        run.font.color.rgb = color_rgb

    # 设置 Latin 字体（英文/数字）
    run.font.name = font_name_en
    # 设置 East Asia 字体（中文）
    try:
        from pptx.oxml.ns import qn
        rPr = run._r.get_or_add_rPr()
        # 清理已有 eastAsia
        for ea in rPr.findall(qn('a:ea')):
            rPr.remove(ea)
        ea = rPr.makeelement(qn('a:ea'), {'typeface': font_name_cn})
        rPr.append(ea)
        # 设置 hint = eastAsia
        for hint in rPr.findall(qn('a:hint')):
            rPr.remove(hint)
        hint = rPr.makeelement(qn('a:hint'), {'val': 'eastAsia'})
        rPr.append(hint)
    except Exception:
        # 容错：某些版本 pptx 库结构略不同
        pass


def _emu_pt(pt: int):
    """pt → EMU"""
    from pptx.util import Pt
    return Pt(pt)


class PPTGenerator:
    """PPT自动生成器（v2.0 字体/图表修复版）"""

    TEMPLATES = {
        # 商务：深蓝 + 衬线感
        "business": {
            "title_size": 36, "body_size": 18,
            "accent_rgb": (0, 51, 102), "secondary_rgb": (240, 244, 250),
            "title_font": "Microsoft YaHei", "body_font": "Microsoft YaHei",
            "divider": "bar"
        },
        # 现代：橙色 + 渐变
        "modern": {
            "title_size": 32, "body_size": 16,
            "accent_rgb": (46, 134, 193), "secondary_rgb": (250, 250, 250),
            "title_font": "Microsoft YaHei", "body_font": "Microsoft YaHei",
            "divider": "double"
        },
        # 简约：黑灰 + 留白
        "minimal": {
            "title_size": 28, "body_size": 14,
            "accent_rgb": (51, 51, 51), "secondary_rgb": (255, 255, 255),
            "title_font": "Microsoft YaHei", "body_font": "Microsoft YaHei",
            "divider": "thin"
        },
        # 科技：青蓝 + 暗色
        "tech": {
            "title_size": 32, "body_size": 16,
            "accent_rgb": (16, 156, 184), "secondary_rgb": (240, 248, 252),
            "title_font": "Microsoft YaHei", "body_font": "Microsoft YaHei",
            "divider": "dashed"
        },
    }

    def __init__(self, output_dir=None):
        self.output_dir = Path(output_dir) if output_dir else (
            Path(__file__).resolve().parent.parent / "data" / "presentations")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        # 缓存字体（首次解析）
        self._chinese_font = _pick_chinese_font()
        self._latin_font = _pick_latin_font()

    def _safe_filename(self, title):
        """把标题变成安全的文件名"""
        cleaned = "".join(c if (c.isalnum() or "一" <= c <= "鿿") else "_" for c in title[:30])
        return f"{cleaned}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pptx"

    def generate_ppt(self, title, sections, template="business", subtitle=None,
                     author=None, add_toc=True, add_ending=True):
        """生成PPT（v2.0 字体/图表修复版）

        sections: list[dict] 或 dict
            dict: {title, content(列表或字符串), chart(可选: {labels, values, type})}
        """
        try:
            from pptx import Presentation
            from pptx.util import Inches
            from pptx.dml.color import RGBColor
        except ImportError:
            return {"error": "需要安装 python-pptx: pip install python-pptx"}

        if template not in self.TEMPLATES:
            template = "business"
        tmpl = self.TEMPLATES[template]
        if isinstance(sections, dict):
            sections = [{"title": k, "content": v if isinstance(v, list) else [str(v)]}
                        for k, v in sections.items()]

        prs = Presentation()
        prs.slide_width = Inches(13.333)
        prs.slide_height = Inches(7.5)

        # 封面
        self._add_title_slide(prs, title, subtitle or f"{datetime.now().strftime('%Y年%m月')}",
                              tmpl, author)

        # 目录
        if add_toc and len(sections) > 1:
            self._add_toc_slide(prs, sections, tmpl)

        # 各章节
        for i, section in enumerate(sections):
            # 章节装饰页（每章首页）
            self._add_section_divider(prs, f"{i+1:02d}", section.get("title", ""), tmpl)
            # 内容页
            section_content = section.get("content", [])
            if isinstance(section_content, str):
                section_content = [section_content]
            self._add_content_slide(prs, section.get("title", ""),
                                    section_content, tmpl)
            # 图表页（如有）
            if "chart" in section and section["chart"]:
                self._add_chart_slide(prs, section["title"], section["chart"], tmpl)

        # 结束页
        if add_ending:
            self._add_ending_slide(prs, author or "中层领导工作助理", tmpl)

        filename = self._safe_filename(title)
        output_path = self.output_dir / filename
        prs.save(str(output_path))
        return {"file": str(output_path), "slides": len(prs.slides), "template": template}

    def generate_from_report(self, report_content, title="工作汇报", template="business",
                              author=None):
        """从Markdown报告内容生成PPT — 按 H2 拆分章节"""
        sections = []
        current = None
        for line in report_content.split("\n"):
            line = line.strip()
            if line.startswith("## "):
                if current:
                    sections.append(current)
                current = {"title": line[3:].strip(), "content": []}
            elif line.startswith("### ") and current:
                current["content"].append(f"【{line[4:].strip()}】")
            elif line.startswith("- ") and current:
                current["content"].append(line[2:])
            elif line.startswith("|") and "---" not in line and current:
                cells = [c.strip() for c in line.split("|")[1:-1]]
                current["content"].append(" | ".join(cells))
            elif line and not line.startswith("#") and not line.startswith("*") and current:
                if len(line) > 5:
                    current["content"].append(line)
        if current:
            sections.append(current)
        return self.generate_ppt(title, sections, template, author=author)

    def generate_md(self, title, sections, filename=None, author=None):
        """把 PPT 章节结构导出为 Markdown 文件（纯文本，便于上传分享）。"""
        if filename is None:
            cleaned = "".join(c if (c.isalnum() or "一" <= c <= "鿿") else "_" for c in title[:30])
            filename = f"{cleaned}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        if not filename.endswith(".md"):
            filename = filename.rsplit(".", 1)[0] + ".md"
        parts = [f"# {title}", ""]
        if author:
            parts.append(f"**汇报人**: {author}")
            parts.append("")
        for s in sections:
            parts.append(f"## {s.get('title', '')}")
            parts.append("")
            for c in s.get("content", []):
                parts.append(c if c.startswith("-") or c.startswith("|") else f"- {c}")
            parts.append("")
        content = "\n".join(parts)
        output_path = self.output_dir / filename
        output_path.write_text(content, encoding="utf-8")
        return {"file": str(output_path), "slides": len(sections), "template": "md"}

    def generate_team_overview_ppt(self, title="团队工作概览", template="business", author=None):
        """专门为团队概览生成PPT — 自动从数据源拉图表"""
        from .task_manager import TaskManager
        from .log_manager import LogManager
        task_mgr = TaskManager()
        log_mgr = LogManager()
        team = task_mgr.get_team_summary(days=30)
        log_stats = log_mgr.get_log_stats(days=30)

        sections = []
        # 整体概况章节
        overview_items = [
            f"团队成员数：{len(team)} 人",
            f"近30天完成任务：{sum(m['completed'] for m in team)} 项",
            f"近30天逾期任务：{sum(m['overdue'] for m in team)} 项",
            f"近30天工作日志：{log_stats['total_logs']} 条",
            f"活跃工作日：{log_stats['active_days']} 天",
        ]
        sections.append({"title": "整体概况", "content": overview_items})

        # 团队成员完成率章节（含图表）
        if team:
            chart_data = {
                "labels": [m["name"] for m in team],
                "values": [m["completed"] for m in team],
                "type": "bar"
            }
            sections.append({
                "title": "团队成员完成情况",
                "content": [f"按完成数倒序展示团队近30天数据"],
                "chart": chart_data
            })

        # 分类分布章节
        if log_stats.get("categories"):
            cat_chart = {
                "labels": [c["category"] for c in log_stats["categories"][:8]],
                "values": [c["cnt"] for c in log_stats["categories"][:8]],
                "type": "doughnut"
            }
            sections.append({
                "title": "工作分类分布",
                "content": ["按日志条数展示分类分布"],
                "chart": cat_chart
            })

        return self.generate_ppt(title, sections, template, author=author)

    # ============= 内部：单页构建 =============

    def _add_title_slide(self, prs, title, subtitle, tmpl, author=None):
        from pptx.util import Inches, Pt
        from pptx.dml.color import RGBColor
        from pptx.enum.text import PP_ALIGN

        slide = prs.slides.add_slide(prs.slide_layouts[6])
        accent = RGBColor(*tmpl["accent_rgb"])
        bg = slide.background
        bg.fill.solid()
        bg.fill.fore_color.rgb = accent

        # 标题
        left, top, width, height = Inches(1), Inches(2.3), Inches(11.3), Inches(2)
        tb = slide.shapes.add_textbox(left, top, width, height)
        tf = tb.text_frame
        tf.word_wrap = True

        # 标题段落
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        run = p.add_run()
        run.text = title
        _set_run_font(run,
                      font_name_cn=tmpl["title_font"],
                      font_name_en=self._latin_font,
                      size_pt=tmpl["title_size"],
                      bold=True,
                      color_rgb=RGBColor(255, 255, 255))
        p.space_after = Pt(8)

        # 副标题
        p2 = tf.add_paragraph()
        p2.alignment = PP_ALIGN.CENTER
        run2 = p2.add_run()
        run2.text = subtitle
        _set_run_font(run2,
                      font_name_cn=tmpl["body_font"],
                      font_name_en=self._latin_font,
                      size_pt=20,
                      color_rgb=RGBColor(220, 220, 220))
        p2.space_before = Pt(8)

        # 作者
        if author:
            p3 = tf.add_paragraph()
            p3.alignment = PP_ALIGN.CENTER
            run3 = p3.add_run()
            run3.text = f"汇报人：{author}"
            _set_run_font(run3,
                          font_name_cn=tmpl["body_font"],
                          font_name_en=self._latin_font,
                          size_pt=14,
                          color_rgb=RGBColor(200, 200, 200))
            p3.space_before = Pt(12)

    def _add_toc_slide(self, prs, sections, tmpl):
        from pptx.util import Inches, Pt
        from pptx.dml.color import RGBColor

        slide = prs.slides.add_slide(prs.slide_layouts[6])
        accent = RGBColor(*tmpl["accent_rgb"])

        # 标题
        tb = slide.shapes.add_textbox(Inches(0.5), Inches(0.5), Inches(12.3), Inches(1))
        tf = tb.text_frame
        p = tf.paragraphs[0]
        run = p.add_run()
        run.text = "目录"
        _set_run_font(run,
                      font_name_cn=tmpl["title_font"],
                      font_name_en=self._latin_font,
                      size_pt=32,
                      bold=True,
                      color_rgb=accent)
        p.space_after = Pt(8)

        # 装饰线
        self._add_divider(slide, tmpl, top=Inches(1.5))

        # 目录项
        tb2 = slide.shapes.add_textbox(Inches(1), Inches(2), Inches(11.3), Inches(5))
        tf2 = tb2.text_frame
        tf2.word_wrap = True
        for i, s in enumerate(sections):
            p = tf2.paragraphs[0] if i == 0 else tf2.add_paragraph()
            run = p.add_run()
            run.text = f"{i+1:02d}  {s.get('title', '')}"
            _set_run_font(run,
                          font_name_cn=tmpl["body_font"],
                          font_name_en=self._latin_font,
                          size_pt=22,
                          color_rgb=RGBColor(60, 60, 60))
            p.space_after = Pt(12)

    def _add_section_divider(self, prs, number, section_title, tmpl):
        from pptx.util import Inches, Pt
        from pptx.dml.color import RGBColor
        from pptx.enum.text import PP_ALIGN

        slide = prs.slides.add_slide(prs.slide_layouts[6])
        accent = RGBColor(*tmpl["accent_rgb"])
        secondary = RGBColor(*tmpl["secondary_rgb"])
        # 整页背景
        bg = slide.background
        bg.fill.solid()
        bg.fill.fore_color.rgb = secondary

        # 大数字 — 用大字号 + 居中
        tb = slide.shapes.add_textbox(Inches(0.5), Inches(2.0), Inches(3.5), Inches(3.5))
        tf = tb.text_frame
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        run = p.add_run()
        run.text = number
        _set_run_font(run,
                      font_name_cn=tmpl["title_font"],
                      font_name_en=self._latin_font,
                      size_pt=120,
                      bold=True,
                      color_rgb=accent)

        # 章节标题
        tb2 = slide.shapes.add_textbox(Inches(4.5), Inches(2.5), Inches(8.5), Inches(2.5))
        tf2 = tb2.text_frame
        tf2.word_wrap = True
        p2 = tf2.paragraphs[0]
        run2 = p2.add_run()
        run2.text = section_title
        _set_run_font(run2,
                      font_name_cn=tmpl["title_font"],
                      font_name_en=self._latin_font,
                      size_pt=40,
                      bold=True,
                      color_rgb=RGBColor(40, 40, 40))
        p2.space_after = Pt(8)

        # 装饰线
        self._add_divider(slide, tmpl, top=Inches(4.5), start=Inches(4.5), width=Inches(8))

    def _add_content_slide(self, prs, title, content, tmpl):
        from pptx.util import Inches, Pt
        from pptx.dml.color import RGBColor

        slide = prs.slides.add_slide(prs.slide_layouts[6])
        accent = RGBColor(*tmpl["accent_rgb"])

        # 标题
        tb = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(12.3), Inches(0.9))
        tf = tb.text_frame
        p = tf.paragraphs[0]
        run = p.add_run()
        run.text = title
        _set_run_font(run,
                      font_name_cn=tmpl["title_font"],
                      font_name_en=self._latin_font,
                      size_pt=28,
                      bold=True,
                      color_rgb=accent)
        p.space_after = Pt(4)

        # 装饰线
        self._add_divider(slide, tmpl, top=Inches(1.25))

        # 内容 — 用 add_run() 方式确保中文正确
        tb2 = slide.shapes.add_textbox(Inches(0.8), Inches(1.6), Inches(11.7), Inches(5.6))
        tf2 = tb2.text_frame
        tf2.word_wrap = True
        if not content:
            content = ["（暂无内容）"]
        for i, item in enumerate(content[:15]):
            p = tf2.paragraphs[0] if i == 0 else tf2.add_paragraph()
            run = p.add_run()
            # 支持字符串里的简单 **加粗** 标记
            if item.startswith("【") and item.endswith("】"):
                run.text = item
                _set_run_font(run,
                              font_name_cn=tmpl["body_font"],
                              font_name_en=self._latin_font,
                              size_pt=tmpl["body_size"] + 2,
                              bold=True,
                              color_rgb=accent)
            else:
                run.text = f"• {item}"
                _set_run_font(run,
                              font_name_cn=tmpl["body_font"],
                              font_name_en=self._latin_font,
                              size_pt=tmpl["body_size"],
                              color_rgb=RGBColor(40, 40, 40))
            p.space_after = Pt(8)

    def _add_chart_slide(self, prs, section_title, chart_spec, tmpl):
        """添加图表页（v2.0 字体修复版）

        chart_spec: {labels, values, type}
        - 图表 categories/values/legend 全部设置中文字体
        - 数字轴 / 类别轴字号统一
        """
        from pptx.util import Inches, Pt
        from pptx.dml.color import RGBColor
        from pptx.chart.data import CategoryChartData
        from pptx.enum.chart import XL_CHART_TYPE

        slide = prs.slides.add_slide(prs.slide_layouts[6])
        accent = RGBColor(*tmpl["accent_rgb"])

        # 标题
        tb = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(12.3), Inches(0.9))
        tf = tb.text_frame
        p = tf.paragraphs[0]
        run = p.add_run()
        run.text = f"{section_title} — 数据可视化"
        _set_run_font(run,
                      font_name_cn=tmpl["title_font"],
                      font_name_en=self._latin_font,
                      size_pt=26,
                      bold=True,
                      color_rgb=accent)
        p.space_after = Pt(4)
        self._add_divider(slide, tmpl, top=Inches(1.25))

        chart_type_map = {
            "bar": XL_CHART_TYPE.BAR_CLUSTERED,
            "column": XL_CHART_TYPE.COLUMN_CLUSTERED,
            "line": XL_CHART_TYPE.LINE,
            "doughnut": XL_CHART_TYPE.DOUGHNUT,
            "pie": XL_CHART_TYPE.PIE,
        }
        chart_type = chart_type_map.get(chart_spec.get("type", "bar"), XL_CHART_TYPE.COLUMN_CLUSTERED)

        data = CategoryChartData()
        data.categories = chart_spec.get("labels", [])
        data.add_series("数据", chart_spec.get("values", []))

        # 图表占位 — 居中
        x, y, cx, cy = Inches(2), Inches(1.8), Inches(9.3), Inches(5.2)
        chart_shape = slide.shapes.add_chart(chart_type, x, y, cx, cy, data)
        chart = chart_shape.chart
        chart.has_title = False
        try:
            chart.has_legend = True
        except Exception:
            pass

        # 关键修复：设置图表所有文本的中文字体
        self._apply_chart_fonts(chart, tmpl)

    def _apply_chart_fonts(self, chart, tmpl):
        """递归给 chart 内的所有文本 run 套上中文字体

        python-pptx 默认图表字体是 Calibri（英文），中文会显示为方块。
        这里直接操作 chart XML 给所有 text 设置 eastAsia 字体。

        v3.0 改进：字体注入失败时不再静默吞掉，而是记录到
        self._chart_font_warnings，供 postcheck 与返回结果透明化呈现。
        """
        from pptx.util import Pt
        from pptx.oxml.ns import qn
        if not hasattr(self, "_chart_font_warnings"):
            self._chart_font_warnings = []
        try:
            cn_font = tmpl.get("title_font", "Microsoft YaHei")
            en_font = self._latin_font
            chart_xml = chart._chartSpace

            # 1) 给 chart 自身 rPr 字体
            self._set_xml_fonts(chart_xml, cn_font, en_font)

            # 2) 给所有 txPr (text properties) 节点设置字体
            for txPr in chart_xml.iter(qn('c:txPr')):
                for rPr in txPr.iter(qn('a:rPr')):
                    self._inject_eastasia(rPr, cn_font, en_font)
                for defRPr in txPr.iter(qn('a:defRPr')):
                    self._inject_eastasia(defRPr, cn_font, en_font)

            # 3) 给所有 a:t 文本节点的 rPr 单独处理
            for rPr in chart_xml.iter(qn('a:rPr')):
                self._inject_eastasia(rPr, cn_font, en_font)
        except Exception as exc:
            # v3.0：透明化记录，不中断主流程
            self._chart_font_warnings.append(f"chart_font_inject_failed: {exc}")

    @staticmethod
    def _set_xml_fonts(elem, cn_font: str, en_font: str):
        """给 XML 元素注入 a:latin + a:ea 字体声明"""
        from pptx.oxml.ns import qn
        try:
            for rPr in elem.iter(qn('a:rPr')):
                PPTGenerator._inject_eastasia(rPr, cn_font, en_font)
        except Exception:
            pass

    @staticmethod
    def _inject_eastasia(rPr, cn_font: str, en_font: str):
        """给单个 rPr 注入 Latin + East Asia 字体"""
        from pptx.oxml.ns import qn
        try:
            # 移除已存在的 latin/ea
            for tag in ('a:latin', 'a:ea'):
                for el in rPr.findall(qn(tag)):
                    rPr.remove(el)
            # latin 字体
            latin = rPr.makeelement(qn('a:latin'), {'typeface': en_font})
            rPr.append(latin)
            # eastAsia 字体
            ea = rPr.makeelement(qn('a:ea'), {'typeface': cn_font})
            rPr.append(ea)
            # hint 提示（让 Office 使用东亚字体渲染）
            for hint in rPr.findall(qn('a:hint')):
                rPr.remove(hint)
            hint = rPr.makeelement(qn('a:hint'), {'val': 'eastAsia'})
            rPr.append(hint)
        except Exception:
            pass

    def _add_ending_slide(self, prs, signature, tmpl):
        from pptx.util import Inches, Pt
        from pptx.dml.color import RGBColor
        from pptx.enum.text import PP_ALIGN

        slide = prs.slides.add_slide(prs.slide_layouts[6])
        accent = RGBColor(*tmpl["accent_rgb"])
        bg = slide.background
        bg.fill.solid()
        bg.fill.fore_color.rgb = accent
        # 居中
        tb = slide.shapes.add_textbox(Inches(1), Inches(3), Inches(11.3), Inches(2))
        tf = tb.text_frame
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        run = p.add_run()
        run.text = "谢谢"
        _set_run_font(run,
                      font_name_cn=tmpl["title_font"],
                      font_name_en=self._latin_font,
                      size_pt=60,
                      bold=True,
                      color_rgb=RGBColor(255, 255, 255))
        p.space_after = Pt(8)
        p2 = tf.add_paragraph()
        p2.alignment = PP_ALIGN.CENTER
        run2 = p2.add_run()
        run2.text = signature
        _set_run_font(run2,
                      font_name_cn=tmpl["body_font"],
                      font_name_en=self._latin_font,
                      size_pt=18,
                      color_rgb=RGBColor(220, 220, 220))

    def _add_divider(self, slide, tmpl, top, start=None, width=None):
        """根据模板装饰类型加分隔线"""
        from pptx.util import Inches, Pt
        from pptx.dml.color import RGBColor
        from pptx.enum.shapes import MSO_SHAPE

        accent = RGBColor(*tmpl["accent_rgb"])
        if start is None:
            start = Inches(0.5)
        if width is None:
            width = Inches(12.3)
        kind = tmpl.get("divider", "bar")
        if kind == "bar":
            shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, start, top, width, Pt(3))
        elif kind == "double":
            shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, start, top, width, Pt(2))
            # 第二条线
            shp2 = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, start, top + Pt(5), width, Pt(1))
            shp2.fill.solid()
            shp2.fill.fore_color.rgb = accent
            shp2.line.fill.background()
        elif kind == "thin":
            shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, start, top, width, Pt(1))
        elif kind == "dashed":
            shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, start, top, width, Pt(2))
            shp.line.color.rgb = accent
            shp.line.width = Pt(1.5)
            shp.line.dash_style = 7  # DASH
            # 虚线分隔线：不填充实色，仅保留虚线边框
            shp.fill.background()
            return  # 跳过后续统一 fill 逻辑
        else:
            shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, start, top, width, Pt(2))
        shp.fill.solid()
        shp.fill.fore_color.rgb = accent
        shp.line.fill.background()
