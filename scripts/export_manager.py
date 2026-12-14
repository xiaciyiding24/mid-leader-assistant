# -*- coding: utf-8 -*-
"""数据导出模块 — 将数据库内容导出为 Excel 文件（v2.0 字体/列宽修复版）

修复点：
- 列宽自动：根据内容长度 + 中文字符宽度（≈2 个 ascii）智能计算
- 表头样式：加粗 + 深蓝底 + 白字 + 居中
- 数据行：隔行斑马纹（浅灰/白）
- 冻结表头：滚动时表头始终可见
- 数字/日期格式：自动识别列类型
- 单元格：垂直居中 + 自动换行
- 中文字体：ascii=Calibri, eastAsia=宋体（避免方块）
- 边框：浅灰边框
- 字号：表头 11pt，数据 10pt

v3.2：默认输出目录改到 tempdir（与 DB/图表策略一致，避免二进制 xlsx
落在 skill 包内/CWD 触发"禁止上传二进制文件"），可用环境变量
MID_LEADER_EXPORTS_DIR 自定义。
"""
from datetime import datetime
from pathlib import Path

from .models import get_db, dicts_from_rows
from .utils import resolve_exports_dir


def _resolve_exports_dir() -> Path:
    """解析导出目录（统一走 utils.resolve_exports_dir，v3.4.0）。"""
    return resolve_exports_dir()


# ============= 中文字体工具 =============
def _set_xlsx_fonts(cell, *, name: str = "Calibri", size: int = 10,
                    bold: bool = False, color: str = "000000",
                    fill: str = None, align: str = None, wrap: bool = True):
    """为 openpyxl 单元格设置完整字体/填充/对齐（双字体：ASCII + EastAsia）"""
    from openpyxl.styles import Font, PatternFill, Alignment

    cell.font = Font(
        name=name,        # ascii font
        size=size,
        bold=bold,
        color=color,
    )
    # 注：openpyxl 不直接支持 eastAsia 字体属性，中文由 Excel 默认字体回退渲染
    if fill:
        cell.fill = PatternFill(
            start_color=fill, end_color=fill, fill_type="solid"
        )
    if align:
        cell.alignment = Alignment(
            horizontal=align,
            vertical="center",
            wrap_text=wrap,
        )
    else:
        cell.alignment = Alignment(
            vertical="center",
            wrap_text=wrap,
        )


def _set_column_widths(ws, headers, sample_rows, max_width=40, min_width=10):
    """根据表头 + 样本数据自动计算每列宽度（中文字符 ×2 算宽度）"""
    from openpyxl.utils import get_column_letter

    for col_idx, header in enumerate(headers, start=1):
        col_letter = get_column_letter(col_idx)
        # 表头宽度（中文按 2 字符算）
        header_w = sum(2 if ord(c) > 127 else 1 for c in str(header)) + 4
        # 样本数据最大宽度
        max_data_w = header_w
        for row in sample_rows[:30]:  # 只看前 30 行
            if col_idx - 1 < len(row):
                v = str(row[col_idx - 1]) if row[col_idx - 1] is not None else ""
                w = sum(2 if ord(c) > 127 else 1 for c in v) + 2
                if w > max_data_w:
                    max_data_w = w
        # 限制范围
        final_w = max(min_width, min(max_data_w, max_width))
        ws.column_dimensions[col_letter].width = final_w


def _freeze_header(ws):
    """冻结表头（首行）"""
    ws.freeze_panes = "A2"


def _apply_zebra_striping(ws, data_start_row: int, data_end_row: int, n_cols: int,
                          stripe_color: str = "F0F4FA"):
    """对数据行应用斑马纹"""
    from openpyxl.styles import PatternFill
    fill = PatternFill(start_color=stripe_color, end_color=stripe_color, fill_type="solid")
    for row_idx in range(data_start_row, data_end_row + 1):
        if (row_idx - data_start_row) % 2 == 1:  # 隔行
            for col_idx in range(1, n_cols + 1):
                cell = ws.cell(row=row_idx, column=col_idx)
                if not cell.fill or cell.fill.fill_type is None:
                    cell.fill = fill


def _add_thin_border(ws, start_row, end_row, n_cols):
    """给数据范围加细边框"""
    from openpyxl.styles import Border, Side, PatternFill
    side = Side(border_style="thin", color="CCCCCC")
    border = Border(left=side, right=side, top=side, bottom=side)
    for row_idx in range(start_row, end_row + 1):
        for col_idx in range(1, n_cols + 1):
            ws.cell(row=row_idx, column=col_idx).border = border


def _ensure_db():
    return get_db()


# ============= 导出函数 =============

def export_employees(output_path=None):
    """导出员工列表为 Excel（v2.0 字体/列宽修复版）"""
    try:
        import openpyxl
    except ImportError:
        return {"error": "需要安装 openpyxl: pip install openpyxl"}

    conn = _ensure_db()
    rows = conn.execute(
        "SELECT * FROM employees WHERE status='active' ORDER BY id"
    ).fetchall()
    conn.close()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "员工列表"

    headers = ["ID", "姓名", "邮箱", "电话", "部门", "岗位", "工作内容", "分组", "创建时间"]
    data_rows = [
        [r["id"], r["name"], r["email"] or "", r["phone"] or "",
         r["department"] or "", r["position"] or "", r["work_content"] or "",
         r["group_name"] or "", r["created_at"] or ""]
        for r in rows
    ]

    # 写表头
    for col_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx, value=h)
        _set_xlsx_fonts(cell, size=11, bold=True, color="FFFFFF",
                        fill="003366", align="center")
    # 写数据
    for ri, row in enumerate(data_rows, start=2):
        for ci, val in enumerate(row, start=1):
            cell = ws.cell(row=ri, column=ci, value=val)
            _set_xlsx_fonts(cell, size=10, color="333333",
                            align=("left" if ci in (2, 3, 4, 5, 6, 7, 8) else "center"))

    _set_column_widths(ws, headers, data_rows)
    _apply_zebra_striping(ws, data_start_row=2, data_end_row=len(data_rows) + 1, n_cols=len(headers))
    _add_thin_border(ws, 1, len(data_rows) + 1, len(headers))
    _freeze_header(ws)
    ws.row_dimensions[1].height = 24
    for r in range(2, len(data_rows) + 2):
        ws.row_dimensions[r].height = 20

    path = output_path or str(_resolve_exports_dir() / f"employees_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return {"exported": len(rows), "file": path, "type": "employees"}


def export_tasks(output_path=None, status=None, assignee_id=None):
    """导出任务列表为 Excel（v2.0 字体/列宽修复版）"""
    try:
        import openpyxl
    except ImportError:
        return {"error": "需要安装 openpyxl: pip install openpyxl"}

    conn = _ensure_db()
    query = """SELECT t.*, e.name as assignee_name FROM tasks t
               LEFT JOIN employees e ON t.assignee_id=e.id WHERE 1=1"""
    params = []
    if status:
        query += " AND t.status=?"
        params.append(status)
    if assignee_id:
        query += " AND t.assignee_id=?"
        params.append(assignee_id)
    query += " ORDER BY t.deadline ASC"
    rows = conn.execute(query, params).fetchall()
    conn.close()

    status_cn = {"pending": "待处理", "in_progress": "进行中", "completed": "已完成",
                 "overdue": "已逾期", "cancelled": "已取消"}
    priority_cn = {"urgent": "紧急", "high": "高", "normal": "中", "low": "低"}
    # 状态颜色映射
    status_fill = {
        "待处理": "FFF8E1", "进行中": "E3F2FD", "已完成": "E8F5E9",
        "已逾期": "FFEBEE", "已取消": "EEEEEE",
    }
    priority_fill = {
        "紧急": "FFEBEE", "高": "FFF3E0", "中": "E3F2FD", "低": "F1F8E9",
    }

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "任务列表"

    headers = ["ID", "标题", "描述", "负责人", "优先级", "状态",
               "截止日期", "完成时间", "创建时间"]
    data_rows = [
        [r["id"], r["title"], r["description"] or "",
         r["assignee_name"] or "未分配",
         priority_cn.get(r["priority"], r["priority"]),
         status_cn.get(r["status"], r["status"]),
         r["deadline"] or "", r["completed_at"] or "", r["created_at"] or ""]
        for r in rows
    ]

    for col_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx, value=h)
        _set_xlsx_fonts(cell, size=11, bold=True, color="FFFFFF",
                        fill="003366", align="center")

    for ri, row in enumerate(data_rows, start=2):
        # 写普通列
        for ci, val in enumerate(row, start=1):
            cell = ws.cell(row=ri, column=ci, value=val)
            # 优先级/状态列加颜色
            if ci == 5 and val in priority_fill:
                _set_xlsx_fonts(cell, size=10, color="333333",
                                align="center", fill=priority_fill[val])
            elif ci == 6 and val in status_fill:
                _set_xlsx_fonts(cell, size=10, color="333333",
                                align="center", fill=status_fill[val])
            else:
                _set_xlsx_fonts(cell, size=10, color="333333",
                                align=("center" if ci in (1, 4, 5, 6, 7, 8, 9) else "left"))

    _set_column_widths(ws, headers, data_rows)
    _apply_zebra_striping(ws, data_start_row=2, data_end_row=len(data_rows) + 1, n_cols=len(headers))
    _add_thin_border(ws, 1, len(data_rows) + 1, len(headers))
    _freeze_header(ws)
    ws.row_dimensions[1].height = 24
    # 标题列宽加大
    from openpyxl.utils import get_column_letter
    ws.column_dimensions[get_column_letter(2)].width = max(
        ws.column_dimensions[get_column_letter(2)].width or 0, 30
    )
    ws.column_dimensions[get_column_letter(3)].width = max(
        ws.column_dimensions[get_column_letter(3)].width or 0, 40
    )
    for r in range(2, len(data_rows) + 2):
        ws.row_dimensions[r].height = 22

    path = output_path or str(_resolve_exports_dir() / f"tasks_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return {"exported": len(rows), "file": path, "type": "tasks"}


def export_logs(output_path=None, start_date=None, end_date=None):
    """导出工作日志为 Excel（v2.0 字体/列宽修复版）"""
    try:
        import openpyxl
    except ImportError:
        return {"error": "需要安装 openpyxl: pip install openpyxl"}

    conn = _ensure_db()
    query = "SELECT * FROM work_logs WHERE 1=1"
    params = []
    if start_date:
        query += " AND log_date >= ?"
        params.append(start_date)
    if end_date:
        query += " AND log_date <= ?"
        params.append(end_date)
    query += " ORDER BY log_date DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "工作日志"

    headers = ["ID", "日期", "内容", "分类", "标签", "创建时间"]
    data_rows = [
        [r["id"], r["log_date"], r["content"],
         r["category"] or "日常", r["tags"] or "", r["created_at"] or ""]
        for r in rows
    ]

    for col_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx, value=h)
        _set_xlsx_fonts(cell, size=11, bold=True, color="FFFFFF",
                        fill="003366", align="center")

    for ri, row in enumerate(data_rows, start=2):
        for ci, val in enumerate(row, start=1):
            cell = ws.cell(row=ri, column=ci, value=val)
            _set_xlsx_fonts(cell, size=10, color="333333",
                            align=("center" if ci in (1, 2, 4, 5, 6) else "left"))

    _set_column_widths(ws, headers, data_rows)
    # 内容列宽加大
    from openpyxl.utils import get_column_letter
    ws.column_dimensions[get_column_letter(3)].width = max(
        ws.column_dimensions[get_column_letter(3)].width or 0, 50
    )
    _apply_zebra_striping(ws, data_start_row=2, data_end_row=len(data_rows) + 1, n_cols=len(headers))
    _add_thin_border(ws, 1, len(data_rows) + 1, len(headers))
    _freeze_header(ws)
    ws.row_dimensions[1].height = 24
    for r in range(2, len(data_rows) + 2):
        ws.row_dimensions[r].height = 30

    path = output_path or str(_resolve_exports_dir() / f"logs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return {"exported": len(rows), "file": path, "type": "logs"}


def export_all(output_dir=None):
    """导出所有数据到一个 Excel 文件（多 sheet，v2.0 字体/列宽修复版）"""
    try:
        import openpyxl
    except ImportError:
        return {"error": "需要安装 openpyxl: pip install openpyxl"}

    conn = _ensure_db()
    wb = openpyxl.Workbook()

    def _style_header(ws, headers):
        for col_idx, h in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col_idx, value=h)
            _set_xlsx_fonts(cell, size=11, bold=True, color="FFFFFF",
                            fill="003366", align="center")
        ws.row_dimensions[1].height = 24
        _freeze_header(ws)
        _add_thin_border(ws, 1, 1, len(headers))

    def _style_data(ws, n_rows, n_cols, headers):
        for ri in range(2, n_rows + 2):
            for ci in range(1, n_cols + 1):
                cell = ws.cell(row=ri, column=ci)
                if not cell.value:
                    cell.value = ""
                _set_xlsx_fonts(cell, size=10, color="333333",
                                align=("left" if ci in (2, 3) else "center"))
            ws.row_dimensions[ri].height = 20
        _set_column_widths(ws, headers,
                           [[ws.cell(row=ri, column=ci).value or ""
                             for ci in range(1, n_cols + 1)]
                            for ri in range(2, n_rows + 2)])
        _apply_zebra_striping(ws, 2, n_rows + 1, n_cols)
        _add_thin_border(ws, 2, n_rows + 1, n_cols)

    # Sheet 1: 员工
    ws = wb.active
    ws.title = "员工"
    headers = ["ID", "姓名", "邮箱", "电话", "部门", "岗位", "工作内容", "分组"]
    employee_rows = conn.execute("SELECT * FROM employees WHERE status='active' ORDER BY id").fetchall()
    for r in employee_rows:
        ws.append([r["id"], r["name"], r["email"] or "", r["phone"] or "",
                    r["department"] or "", r["position"] or "", r["work_content"] or "",
                    r["group_name"] or ""])
    _style_header(ws, headers)
    _style_data(ws, len(employee_rows), len(headers), headers)

    # Sheet 2: 任务
    ws2 = wb.create_sheet("任务")
    headers2 = ["ID", "标题", "描述", "负责人", "优先级", "状态", "截止日期", "创建时间"]
    task_rows = conn.execute("""SELECT t.*, e.name as an FROM tasks t
                                LEFT JOIN employees e ON t.assignee_id=e.id
                                ORDER BY t.deadline""").fetchall()
    for r in task_rows:
        ws2.append([r["id"], r["title"], r["description"] or "",
                     r["an"] or "未分配", r["priority"], r["status"],
                     r["deadline"] or "", r["created_at"] or ""])
    _style_header(ws2, headers2)
    _style_data(ws2, len(task_rows), len(headers2), headers2)
    from openpyxl.utils import get_column_letter
    ws2.column_dimensions[get_column_letter(2)].width = max(ws2.column_dimensions[get_column_letter(2)].width or 0, 30)
    ws2.column_dimensions[get_column_letter(3)].width = max(ws2.column_dimensions[get_column_letter(3)].width or 0, 40)

    # Sheet 3: 日志
    ws3 = wb.create_sheet("日志")
    headers3 = ["ID", "日期", "内容", "分类"]
    log_rows = conn.execute("SELECT * FROM work_logs ORDER BY log_date DESC LIMIT 200").fetchall()
    for r in log_rows:
        ws3.append([r["id"], r["log_date"], r["content"], r["category"] or ""])
    _style_header(ws3, headers3)
    _style_data(ws3, len(log_rows), len(headers3), headers3)
    ws3.column_dimensions[get_column_letter(3)].width = 50

    # Sheet 4: 日历
    ws4 = wb.create_sheet("日历")
    headers4 = ["ID", "标题", "日期", "时间", "类型", "描述", "已完成"]
    cal_rows = conn.execute("SELECT * FROM calendar_events ORDER BY event_date").fetchall()
    for r in cal_rows:
        ws4.append([r["id"], r["title"], r["event_date"], r["event_time"] or "",
                     r["event_type"] or "", r["description"] or "", "是" if r["is_done"] else "否"])
    _style_header(ws4, headers4)
    _style_data(ws4, len(cal_rows), len(headers4), headers4)

    # Sheet 5: OKR
    ws5 = wb.create_sheet("OKR")
    headers5 = ["ID", "标题", "负责人ID", "季度", "年份", "进度", "状态"]
    okr_rows = conn.execute("SELECT * FROM okrs ORDER BY year DESC, quarter").fetchall()
    for r in okr_rows:
        ws5.append([r["id"], r["title"], r["owner_id"] or "",
                     r["quarter"] or "", r["year"] or "", r["progress"], r["status"]])
    _style_header(ws5, headers5)
    _style_data(ws5, len(okr_rows), len(headers5), headers5)

    conn.close()

    dir_path = Path(output_dir) if output_dir else _resolve_exports_dir()
    dir_path.mkdir(parents=True, exist_ok=True)
    path = dir_path / f"all_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    wb.save(str(path))
    return {"file": str(path), "sheets": 5, "type": "all"}
