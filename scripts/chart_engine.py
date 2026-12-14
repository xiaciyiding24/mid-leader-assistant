# -*- coding: utf-8 -*-
"""matplotlib 图表生成引擎 (v3.0)

为 Word / PPT / PDF 报告提供统一的图表生成能力，输出 PNG（位图嵌入）。
遵循官方 document-skills 图表铁律：
  - 中文字体回退链（rcParams sans-serif）
  - 饼图默认转环形图（hole 60-70%），切片<5% 引导线，<3% 合并「其他」
  - 柱状图标签平均>5 个 CJK 字符时自动转横向
  - 折线只标注首/末/最大/最小
  - 低饱和填充，高饱和仅用于边框
  - 字号在输出尺寸下可读（PNG≥10pt）

6 类图表：bar / line / pie(→doughnut) / radar / heatmap / combo（组合图）
4 套配色：business / modern / minimal / tech（与 ppt_generator 对齐）

依赖：matplotlib（缺失时返回 {"error": ...}，不抛异常）。

v3.1 修复：默认输出目录改到 tempdir（与 stock-valuation-screener 修复同步，
避免 PNG 二进制文件在 skill 包内触发上传被拒）。可通过环境变量
MID_LEADER_CHARTS_DIR 自定义路径。
"""
from __future__ import annotations

# v3.1: 禁止 .pyc 生成（避免二进制文件上传被拒）
import sys as _sys
_sys.dont_write_bytecode = True

from datetime import datetime
from pathlib import Path
from typing import Any

from .utils import resolve_charts_dir


def _resolve_charts_dir() -> Path:
    """解析图表输出目录（统一走 utils.resolve_charts_dir，v3.4.0）。"""
    return resolve_charts_dir()


_DEFAULT_CHARTS_DIR = _resolve_charts_dir()


# ============= 配色方案（与 ppt_generator 4 模板对齐）=============
PALETTES = {
    "business": {
        "accent": "#003366",      # 深蓝（主色，仅边框/点缀）
        "fill": "#EFF6FF",        # 淡蓝填充
        "series": ["#003366", "#3B82F6", "#60A5FA", "#93C5FD", "#BFDBFE",
                   "#1E40AF", "#2563EB", "#7DD3FC"],
    },
    "modern": {
        "accent": "#2E86C1",
        "fill": "#FAFAFA",
        "series": ["#2E86C1", "#3498DB", "#5DADE2", "#85C1E2", "#AED6F1",
                   "#1F618D", "#2874A6", "#D6EAF8"],
    },
    "minimal": {
        "accent": "#333333",
        "fill": "#FFFFFF",
        "series": ["#333333", "#666666", "#999999", "#BBBBBB", "#DDDDDD",
                   "#222222", "#555555", "#777777"],
    },
    "tech": {
        "accent": "#109CB8",
        "fill": "#F0F8FC",
        "series": ["#109CB8", "#16C0D8", "#48D6E8", "#7DE3EF", "#B0EEF5",
                   "#0E7A8E", "#12A9C2", "#D0F2F8"],
    },
}

# CJK 字符判断（用于柱状图标签宽度判定）
def _is_cjk(ch: str) -> bool:
    return "\u4e00" <= ch <= "\u9fff" or "\u3000" <= ch <= "\u303f"


def _cjk_len(s: str) -> int:
    """计算 CJK 加权长度（CJK 字符算 2，其余算 1）。"""
    return sum(2 if _is_cjk(c) else 1 for c in s)


class ChartEngine:
    """图表生成引擎。

    用法：
        engine = ChartEngine()
        result = engine.generate_chart(
            chart_type="bar",
            title="团队任务完成率",
            labels=["张三", "李四", "王五"],
            values=[0.85, 0.92, 0.78],
            palette="business",
        )
        # result = {"file": ".../data/charts/xxx.png", "warnings": [...]}
    """

    def __init__(self, output_dir: str | None = None):
        # v2.0: 默认输出到 skill 外部 tempdir（避免 PNG 上传被拒）
        self.output_dir = Path(output_dir) if output_dir else _DEFAULT_CHARTS_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)

    # ---------- 公共入口 ----------
    def generate_chart(
        self,
        chart_type: str,
        title: str,
        labels: list[str],
        values: list | None = None,
        series: dict[str, list] | None = None,
        palette: str = "business",
        width: float = 8.0,
        height: float = 5.0,
        dpi: int = 150,
        unit: str = "",
        y_label: str = "",
        x_label: str = "",
    ) -> dict:
        """生成图表 PNG。

        参数：
            chart_type: bar / line / pie / radar / heatmap / combo
            title: 图表标题
            labels: 类别标签（X轴或饼图切片）
            values: 单系列数值（bar/line/pie）
            series: 多系列 {系列名: [值...]}（combo/多系列line）
            palette: business / modern / minimal / tech
            unit: 数值单位（如 "%"、"个"）
        返回：
            {"file": png路径, "warnings": [...]} 或 {"error": "..."}
        """
        try:
            import matplotlib
            matplotlib.use("Agg")  # 无 GUI 后端
            import matplotlib.pyplot as plt
            import numpy as np
        except ImportError:
            return {"error": "需要安装 matplotlib: pip install matplotlib"}

        self._setup_fonts()
        pal = PALETTES.get(palette, PALETTES["business"])
        warnings: list[str] = []

        handlers = {
            "bar": self._draw_bar,
            "line": self._draw_line,
            "pie": self._draw_pie,
            "radar": self._draw_radar,
            "heatmap": self._draw_heatmap,
            "combo": self._draw_combo,
        }
        handler = handlers.get(chart_type)
        if handler is None:
            return {"error": f"不支持的图表类型: {chart_type}，支持: {list(handlers.keys())}"}

        fig, ax = plt.subplots(figsize=(width, height), dpi=dpi,
                              subplot_kw={"projection": "polar"} if chart_type == "radar" else {})
        try:
            handler(ax, fig, title, labels, values, series, pal, unit, y_label, x_label, warnings)
            fig.tight_layout()
            fname = self._safe_filename(title)
            path = self.output_dir / fname
            fig.savefig(str(path), bbox_inches="tight", facecolor="white")
            result = {"file": str(path), "type": chart_type, "palette": palette}
            if warnings:
                result["warnings"] = warnings
            return result
        except Exception as exc:
            return {"error": f"图表生成失败({chart_type}): {exc}"}
        finally:
            plt.close(fig)

    def get_palette(self, name: str = "business") -> dict:
        """获取配色方案（供外部调用）。"""
        return PALETTES.get(name, PALETTES["business"])

    def list_palettes(self) -> dict:
        """列出所有配色方案。"""
        return {k: v["accent"] for k, v in PALETTES.items()}

    # ---------- 字体设置 ----------
    def _setup_fonts(self):
        """设置 matplotlib 中文字体回退链（铁律：必须带通用 fallback）。"""
        import matplotlib
        # 字体候选链（跨 Win/Mac/Linux）
        candidates = [
            "Microsoft YaHei", "微软雅黑", "SimHei", "黑体", "SimSun", "宋体",
            "PingFang SC", "Hiragino Sans GB", "Source Han Sans CN",
            "Noto Sans CJK SC", "Noto Sans SC", "WenQuanYi Micro Hei",
            "Arial Unicode MS", "Arial",
        ]
        matplotlib.rcParams["font.sans-serif"] = candidates
        matplotlib.rcParams["axes.unicode_minus"] = False  # 负号正常显示
        matplotlib.rcParams["font.size"] = 11  # PNG 最小可读字号

    # ---------- 6 类图表实现 ----------
    def _draw_bar(self, ax, fig, title, labels, values, series, pal, unit, y_label, x_label, warnings):
        """柱状图（铁律：标签 CJK 加权>5 → 自动转横向）。"""
        if not values:
            warnings.append("bar: values 为空，未绘制数据")
            values = []
        avg_cjk = sum(_cjk_len(l) for l in labels) / max(1, len(labels))
        colors = pal["series"]
        bar_colors = [colors[i % len(colors)] for i in range(len(labels))]

        if avg_cjk > 5:
            # 自动转横向柱状图
            ax.barh(labels, values, color=bar_colors, edgecolor=pal["accent"], linewidth=0.5)
            ax.set_xlabel(y_label or unit or "数值")
            warnings.append(f"bar: 标签平均CJK宽度{avg_cjk:.1f}>5，已自动转横向柱状图")
        else:
            ax.bar(labels, values, color=bar_colors, edgecolor=pal["accent"], linewidth=0.5)
            ax.set_ylabel(y_label or unit or "数值")
            # 长标签倾斜
            max_label_len = max((len(l) for l in labels), default=0)
            if max_label_len > 4:
                ax.tick_params(axis="x", rotation=30)

        ax.set_title(title, fontsize=14, color=pal["accent"], pad=12)
        if unit:
            for i, v in enumerate(values):
                ax.text(i if avg_cjk <= 5 else v, v if avg_cjk <= 5 else i,
                        f"{v}{unit}", ha="center" if avg_cjk <= 5 else "left",
                        va="bottom" if avg_cjk <= 5 else "center", fontsize=9)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    def _draw_line(self, ax, fig, title, labels, values, series, pal, unit, y_label, x_label, warnings):
        """折线图（铁律：只标首/末/最大/最小）。"""
        import numpy as np
        if series:
            # 多系列
            for idx, (sname, svals) in enumerate(series.items()):
                color = pal["series"][idx % len(pal["series"])]
                ax.plot(labels[:len(svals)], svals, marker="o", color=color, label=sname, linewidth=2)
            ax.legend(loc="best", framealpha=0.9)
        else:
            if not values:
                warnings.append("line: values 为空")
                values = []
            ax.plot(labels, values, marker="o", color=pal["accent"], linewidth=2)
            # 只标首/末/最大/最小
            if values:
                idxs = {0, len(values) - 1, int(np.argmax(values)), int(np.argmin(values))}
                for i in sorted(idxs):
                    if i < len(labels):
                        ax.annotate(f"{values[i]}{unit}", (labels[i], values[i]),
                                    textcoords="offset points", xytext=(0, 8),
                                    ha="center", fontsize=9, color=pal["accent"])
        ax.set_title(title, fontsize=14, color=pal["accent"], pad=12)
        ax.set_ylabel(y_label or unit or "数值")
        ax.set_xlabel(x_label)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(axis="y", alpha=0.3)

    def _draw_pie(self, ax, fig, title, labels, values, series, pal, unit, y_label, x_label, warnings):
        """饼图（铁律：转环形 hole 65%；切片<3% 合并「其他」；<5% 引导线）。"""
        if not values or not labels:
            warnings.append("pie: 数据为空")
            ax.text(0.5, 0.5, "无数据", ha="center", va="center")
            return
        total = sum(values)
        if total <= 0:
            warnings.append("pie: 总和为0")
            return

        # 切片<3% 合并到「其他」
        merged_labels, merged_values, small_idx = [], [], []
        other_sum = 0
        for l, v in zip(labels, values):
            pct = v / total * 100
            if pct < 3:
                other_sum += v
                small_idx.append(l)
            else:
                merged_labels.append(l)
                merged_values.append(v)
        if other_sum > 0:
            merged_labels.append("其他")
            merged_values.append(other_sum)
            if small_idx:
                warnings.append(f"pie: 切片<{3}% 合并到「其他」: {small_idx}")

        colors = pal["series"][:len(merged_labels)]
        # 环形图（hole 65%）
        wedges, texts, autotexts = ax.pie(
            merged_values, labels=merged_labels, colors=colors,
            autopct=lambda p: f"{p:.1f}%" if p >= 5 else "",
            startangle=90, pctdistance=0.78,
            wedgeprops=dict(width=0.35, edgecolor="white", linewidth=1.5),
        )
        for t in autotexts:
            t.set_fontsize(9)
        # 中心标题
        ax.text(0, 0, title[:8] + ("…" if len(title) > 8 else ""),
                ha="center", va="center", fontsize=11, color=pal["accent"])
        warnings.append("pie: 已转为环形图(hole 65%)")
        # 清除默认 title（中心已放）
        ax.set_title("", visible=False)

    def _draw_radar(self, ax, fig, title, labels, values, series, pal, unit, y_label, x_label, warnings):
        """雷达图（技能矩阵 / 能力评估）。"""
        import numpy as np
        if not labels:
            warnings.append("radar: labels 为空")
            return
        n = len(labels)
        angles = np.linspace(0, 2 * np.pi, n, endpoint=False).tolist()
        angles += angles[:1]  # 闭合

        ax.set_theta_offset(np.pi / 2)
        ax.set_theta_direction(-1)
        ax.set_thetagrids(np.degrees(angles[:-1]), labels)
        ax.set_ylim(0, 5.5)

        if series:
            for idx, (sname, svals) in enumerate(series.items()):
                vals = (svals + [0] * (n - len(svals)))[:n] + [svals[0] if svals else 0]
                color = pal["series"][idx % len(pal["series"])]
                ax.plot(angles, vals, marker="o", color=color, label=sname, linewidth=2)
                ax.fill(angles, vals, color=color, alpha=0.15)
            ax.legend(loc="upper right", bbox_to_anchor=(1.3, 1.1), framealpha=0.9)
        else:
            vals = (values or [0] * n)[:n]
            vals_closed = vals + [vals[0]]
            ax.plot(angles, vals_closed, marker="o", color=pal["accent"], linewidth=2)
            ax.fill(angles, vals_closed, color=pal["accent"], alpha=0.2)

        fig.suptitle(title, fontsize=14, color=pal["accent"], y=0.98)
        warnings.append("radar: 评分范围 0-5")

    def _draw_heatmap(self, ax, fig, title, labels, values, series, pal, unit, y_label, x_label, warnings):
        """热力图（人才九宫格 / 协作矩阵）。

        values 为二维数组 rows×cols，labels[0]=行标签，labels[1]=列标签。
        """
        import numpy as np
        if not values or not isinstance(values[0], (list, tuple)):
            warnings.append("heatmap: values 需为二维数组")
            ax.text(0.5, 0.5, "需要二维数据", ha="center", va="center", transform=ax.transAxes)
            return
        data = np.array(values, dtype=float)
        row_labels = labels if isinstance(labels[0], str) else labels[0]
        col_labels = labels[1] if len(labels) > 1 and isinstance(labels[1], list) else [f"C{i}" for i in range(data.shape[1])]

        im = ax.imshow(data, cmap="Blues", aspect="auto", vmin=0, vmax=max(1, data.max()))
        ax.set_xticks(range(len(col_labels)))
        ax.set_xticklabels(col_labels, fontsize=9)
        ax.set_yticks(range(len(row_labels)))
        ax.set_yticklabels(row_labels, fontsize=9)
        # 单元格数值标注
        for i in range(data.shape[0]):
            for j in range(data.shape[1]):
                val = data[i, j]
                color = "white" if val > data.max() * 0.6 else "black"
                ax.text(j, i, f"{val:.0f}" if val == int(val) else f"{val:.1f}",
                        ha="center", va="center", fontsize=9, color=color)
        ax.set_title(title, fontsize=14, color=pal["accent"], pad=12)
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    def _draw_combo(self, ax, fig, title, labels, values, series, pal, unit, y_label, x_label, warnings):
        """组合图（柱状+折线，如：任务数+完成率）。"""
        import numpy as np
        if not series or len(series) < 2:
            warnings.append("combo: 需要 series 至少 2 个系列（第1个柱状，第2个折线）")
            if values:
                series = {"数值": values, "趋势": values}
            else:
                return self._draw_bar(ax, fig, title, labels, values, series, pal, unit, y_label, x_label, warnings)

        items = list(series.items())
        bar_name, bar_vals = items[0]
        line_name, line_vals = items[1]
        x = np.arange(len(labels))
        bars = ax.bar(x, bar_vals, color=pal["fill"], edgecolor=pal["accent"], linewidth=1, label=bar_name)
        ax.set_ylabel(bar_name, color=pal["accent"])

        ax2 = ax.twinx()
        ax2.plot(x, line_vals, marker="s", color=pal["series"][1], linewidth=2, label=line_name)
        ax2.set_ylabel(line_name, color=pal["series"][1])
        ax2.spines["top"].set_visible(False)

        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=9)
        ax.set_title(title, fontsize=14, color=pal["accent"], pad=12)
        ax.spines["top"].set_visible(False)
        # 合并图例
        lines1, labels1 = ax.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax.legend(lines1 + lines2, labels1 + labels2, loc="upper left", framealpha=0.9)

    # ---------- 辅助 ----------
    def _safe_filename(self, title: str) -> str:
        cleaned = "".join(
            c if (c.isalnum() or "\u4e00" <= c <= "\u9fff") else "_"
            for c in title[:30]
        )
        return f"{cleaned}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
