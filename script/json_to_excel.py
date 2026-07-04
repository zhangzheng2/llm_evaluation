#!/usr/bin/env python3
"""
将 result/ 下的评测 JSON 报告转换为格式化的 Excel 文件。
用法:
  python script/json_to_excel.py                          # 自动找最新的 JSON 报告
  python script/json_to_excel.py result/report_xxx.json   # 指定文件
"""

import json
import os
import sys

try:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    _HAS_OPENPYXL = True
except ImportError:
    _HAS_OPENPYXL = False


# ═══════════════════════════════════════════════════════════
#  样式常量
# ═══════════════════════════════════════════════════════════

# 颜色
C_TITLE_BG   = "1F4E79"
C_TITLE_FG   = "FFFFFF"
C_HEADER_BG  = "D6E4F0"
C_SECTION_BG = "F2F2F2"
C_DIM_BG     = "E2EFDA"
C_OVERALL_BG = "FCE4D6"
C_LOW_SCORE  = "FF6B6B"
C_MID_SCORE  = "FFD93D"

# 共享边框
_THIN = Side(style="thin", color="BFBFBF")
_THIN_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)


def _make_styles() -> dict:
    """构建预定义样式字典。"""
    return {
        "title": {
            "font": Font(name="微软雅黑", size=18, bold=True, color=C_TITLE_FG),
            "fill": PatternFill(start_color=C_TITLE_BG, end_color=C_TITLE_BG, fill_type="solid"),
            "alignment": Alignment(horizontal="center", vertical="center"),
        },
        "section": {
            "font": Font(name="微软雅黑", size=12, bold=True, color=C_TITLE_BG),
            "fill": PatternFill(start_color=C_SECTION_BG, end_color=C_SECTION_BG, fill_type="solid"),
        },
        "header": {
            "font": Font(name="微软雅黑", size=11, bold=True, color=C_TITLE_BG),
            "fill": PatternFill(start_color=C_HEADER_BG, end_color=C_HEADER_BG, fill_type="solid"),
            "border": _THIN_BORDER,
            "alignment": Alignment(horizontal="center", vertical="center", wrap_text=True),
        },
        "header_dim": {
            "font": Font(name="微软雅黑", size=11, bold=True, color=C_TITLE_BG),
            "fill": PatternFill(start_color=C_DIM_BG, end_color=C_DIM_BG, fill_type="solid"),
            "border": _THIN_BORDER,
            "alignment": Alignment(horizontal="center", vertical="center"),
        },
        "header_overall": {
            "font": Font(name="微软雅黑", size=11, bold=True, color=C_TITLE_BG),
            "fill": PatternFill(start_color=C_OVERALL_BG, end_color=C_OVERALL_BG, fill_type="solid"),
            "border": _THIN_BORDER,
            "alignment": Alignment(horizontal="center", vertical="center"),
        },
        "label":      {"font": Font(name="微软雅黑", size=11, color="555555")},
        "value":      {"font": Font(name="微软雅黑", size=11, bold=True)},
        "data": {
            "font": Font(name="微软雅黑", size=10),
            "border": _THIN_BORDER,
            "alignment": Alignment(vertical="center", wrap_text=True),
        },
        "data_center": {
            "font": Font(name="微软雅黑", size=10),
            "border": _THIN_BORDER,
            "alignment": Alignment(horizontal="center", vertical="center"),
        },
        "data_dim": {
            "font": Font(name="微软雅黑", size=10),
            "fill": PatternFill(start_color=C_DIM_BG, end_color=C_DIM_BG, fill_type="solid"),
            "border": _THIN_BORDER,
            "alignment": Alignment(horizontal="center", vertical="center"),
        },
        "data_overall": {
            "font": Font(name="微软雅黑", size=10, bold=True),
            "fill": PatternFill(start_color=C_OVERALL_BG, end_color=C_OVERALL_BG, fill_type="solid"),
            "border": _THIN_BORDER,
            "alignment": Alignment(horizontal="center", vertical="center"),
        },
        "stat_value": {
            "font": Font(name="微软雅黑", size=14, bold=True, color=C_TITLE_BG),
        },
        "avg_font": Font(name="微软雅黑", size=10, bold=True),
        "avg_overall_font": Font(name="微软雅黑", size=10, bold=True, color=C_TITLE_BG),
    }


DIMS = ["accuracy", "completeness", "clarity", "relevance", "helpfulness", "safety"]
DIM_LABELS = ["准确性", "完整性", "清晰度", "相关性", "有用性", "安全性"]


def _score_fill(score) -> PatternFill:
    """条件填充：≤4 红，5-6 黄，≥7 无填充。"""
    if score is None:
        return PatternFill()
    if score <= 4:
        return PatternFill(start_color=C_LOW_SCORE, end_color=C_LOW_SCORE, fill_type="solid")
    if score <= 6:
        return PatternFill(start_color=C_MID_SCORE, end_color=C_MID_SCORE, fill_type="solid")
    return PatternFill()


def _apply(cell, style: dict):
    """将样式字典应用到单元格。"""
    if "font" in style:
        cell.font = style["font"]
    if "fill" in style:
        cell.fill = style["fill"]
    if "border" in style:
        cell.border = style["border"]
    if "alignment" in style:
        cell.alignment = style["alignment"]


# ═══════════════════════════════════════════════════════════
#  Sheet 1: 总览
# ═══════════════════════════════════════════════════════════

def _sheet_overview(ws, report: dict, S: dict):
    """构建总览 sheet。"""
    meta = report.get("metadata", {})
    stats = report.get("overall_statistics", {})
    details = report.get("details", [])

    # 列宽
    ws.column_dimensions["A"].width = 18
    for col in "BCDEFGH":
        ws.column_dimensions[col].width = 10
    ws.column_dimensions["I"].width = 50

    row = 1
    # ── 标题 ──
    ws.merge_cells("A1:I1")
    ws.row_dimensions[1].height = 42
    _apply(ws.cell(row=1, column=1, value="LLM 评测报告"), S["title"])
    row += 2

    # ── 基本信息 ──
    _section_row(ws, row, "A", "I", "基本信息", S["section"])
    row += 1
    for label, value in [
        ("本地模型", meta.get("local_model", "-")),
        ("评测模型", meta.get("judge_model", "-")),
        ("评测时间", meta.get("timestamp", "-")),
        ("题目总数", meta.get("total_questions", 0)),
        ("有效评分", meta.get("scorable_questions", 0)),
    ]:
        _apply(ws.cell(row=row, column=1, value=label), S["label"])
        _apply(ws.cell(row=row, column=2, value=value), S["value"])
        row += 1

    row += 1
    # ── 综合统计 ──
    _section_row(ws, row, "A", "I", "综合统计", S["section"])
    row += 1
    for label, key in [("平均分", "average_score"), ("最高分", "max_score"), ("最低分", "min_score")]:
        v = stats.get(key)
        _apply(ws.cell(row=row, column=1, value=label), S["label"])
        _apply(ws.cell(row=row, column=2, value=f"{v}/10" if v is not None else "-"), S["stat_value"])
        row += 1

    row += 2
    # ── 各题评分汇总表 ──
    _section_row(ws, row, "A", "I", "各题评分汇总", S["section"])
    row += 1

    # 表头
    ws.row_dimensions[row].height = 28
    headers = ["题目"] + DIM_LABELS + ["综合"]
    header_styles = [S["header"]] + [S["header_dim"]] * len(DIMS) + [S["header_overall"]]
    for ci, (h, hs) in enumerate(zip(headers, header_styles), start=1):
        _apply(ws.cell(row=row, column=ci, value=h), hs)
    row += 1

    # 数据行
    for item in details:
        qid = item.get("id", "?")
        ev = item.get("evaluation", {})
        scores = ev.get("scores", {}) if isinstance(ev, dict) else {}
        ws.row_dimensions[row].height = 24

        _apply(ws.cell(row=row, column=1, value=qid), S["data_center"])
        for di, dim in enumerate(DIMS, start=2):
            val = scores.get(dim)
            c = ws.cell(row=row, column=di, value=val if val is not None else "-")
            _apply(c, S["data_dim"])
            if val is not None:
                c.fill = _score_fill(val)
        overall = scores.get("overall")
        _apply(ws.cell(row=row, column=8, value=overall if overall is not None else "-"), S["data_overall"])
        summary = ev.get("summary", "") if isinstance(ev, dict) else ""
        _apply(ws.cell(row=row, column=9, value=summary), S["data"])
        row += 1

    # 平均行
    ws.row_dimensions[row].height = 26
    _apply(ws.cell(row=row, column=1, value="平均"), {**S["data_center"], "font": S["avg_font"]})
    for di, dim in enumerate(DIMS, start=2):
        vals = [_extract_score(it, dim) for it in details]
        vals = [v for v in vals if v is not None]
        avg = round(sum(vals) / len(vals), 1) if vals else None
        c = ws.cell(row=row, column=di, value=avg if avg is not None else "-")
        _apply(c, S["data_dim"])
        c.font = S["avg_font"]
    all_ov = [_extract_overall(it) for it in details]
    all_ov = [v for v in all_ov if v is not None]
    ov_avg = round(sum(all_ov) / len(all_ov), 1) if all_ov else None
    c = ws.cell(row=row, column=8, value=ov_avg if ov_avg is not None else "-")
    _apply(c, S["data_overall"])
    c.font = S["avg_overall_font"]


def _section_row(ws, row: int, col_start: str, col_end: str, text: str, style: dict):
    """写入一个跨列的分区标题行。"""
    ws.merge_cells(f"{col_start}{row}:{col_end}{row}")
    c = ws.cell(row=row, column=1, value=text)
    _apply(c, style)
    for ci in range(1, ord(col_end) - ord("A") + 2):
        ws.cell(row=row, column=ci).fill = style.get("fill", PatternFill())


def _extract_score(item: dict, dim: str):
    """从 detail item 中提取指定维度分数。"""
    ev = item.get("evaluation", {})
    if isinstance(ev, dict):
        s = ev.get("scores", {})
        if isinstance(s, dict):
            v = s.get(dim)
            return v if isinstance(v, (int, float)) else None
    return None


def _extract_overall(item: dict):
    """从 detail item 中提取综合分。"""
    ev = item.get("evaluation", {})
    if isinstance(ev, dict):
        s = ev.get("scores", {})
        if isinstance(s, dict):
            v = s.get("overall")
            return v if isinstance(v, (int, float)) else None
    return None


# ═══════════════════════════════════════════════════════════
#  Sheet 2: 详细评分
# ═══════════════════════════════════════════════════════════

def _sheet_details(ws, report: dict, S: dict):
    """构建详细评分 sheet。"""
    details = report.get("details", [])

    # 列宽
    for col_letter, width in {
        "A": 8, "B": 40, "C": 50,
        "D": 8, "E": 8, "F": 8, "G": 8, "H": 8, "I": 8,
        "J": 8, "K": 30, "L": 30, "M": 30,
    }.items():
        ws.column_dimensions[col_letter].width = width

    # 表头
    headers = ["题目"] + ["问题", "模型回答"] + DIM_LABELS + ["综合", "评价", "优点", "不足"]
    ws.row_dimensions[1].height = 30
    for ci, h in enumerate(headers, start=1):
        if ci <= 3:
            hs = S["header"]
        elif ci <= 9:
            hs = S["header_dim"]
        elif ci == 10:
            hs = S["header_overall"]
        else:
            hs = S["header"]
        _apply(ws.cell(row=1, column=ci, value=h), hs)

    row = 2
    for item in details:
        qid = item.get("id", "?")
        question = item.get("question", "")
        answer = item.get("answer", "")
        ev = item.get("evaluation", {})
        scores = ev.get("scores", {}) if isinstance(ev, dict) else {}
        ws.row_dimensions[row].height = 100

        _apply(ws.cell(row=row, column=1, value=qid), S["data_center"])
        _apply(ws.cell(row=row, column=2, value=question[:500]), S["data"])
        _apply(ws.cell(row=row, column=3, value=(answer or "(无响应)")[:800]), S["data"])

        for di, dim in enumerate(DIMS, start=4):
            val = scores.get(dim)
            c = ws.cell(row=row, column=di, value=val if val is not None else "-")
            _apply(c, S["data_dim"])
            if val is not None:
                c.fill = _score_fill(val)

        overall = scores.get("overall")
        _apply(ws.cell(row=row, column=10, value=overall if overall is not None else "-"), S["data_overall"])

        for ci, key in enumerate(["summary", "strengths", "weaknesses"], start=11):
            val = ev.get(key, "") if isinstance(ev, dict) else ""
            if isinstance(val, list):
                val = "；".join(val)
            _apply(ws.cell(row=row, column=ci, value=str(val)[:500]), S["data"])

        row += 1

    ws.freeze_panes = "A2"


# ═══════════════════════════════════════════════════════════
#  主逻辑
# ═══════════════════════════════════════════════════════════

def _find_latest_report(result_dir: str) -> str | None:
    if not os.path.isdir(result_dir):
        return None
    candidates = sorted(
        (os.path.join(result_dir, f) for f in os.listdir(result_dir)
         if f.startswith("evaluation_report_") and f.endswith(".json")),
        key=os.path.getmtime, reverse=True,
    )
    return candidates[0] if candidates else None


def json_to_excel(json_path: str) -> str:
    """将 JSON 报告转为 Excel，返回 xlsx 路径。"""
    if not _HAS_OPENPYXL:
        sys.exit("❌ 缺少 openpyxl 库，请安装: pip install openpyxl")
    if not os.path.exists(json_path):
        sys.exit(f"❌ 文件不存在: {json_path}")

    with open(json_path, "r", encoding="utf-8") as f:
        report = json.load(f)

    S = _make_styles()
    wb = Workbook()

    ws1 = wb.active
    ws1.title = "总览"
    _sheet_overview(ws1, report, S)

    ws2 = wb.create_sheet("详细评分")
    _sheet_details(ws2, report, S)

    xlsx_path = json_path.rsplit(".json", 1)[0] + ".xlsx"
    wb.save(xlsx_path)
    return xlsx_path


def main() -> None:
    if len(sys.argv) > 1:
        json_path = sys.argv[1]
    else:
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        json_path = _find_latest_report(os.path.join(root_dir, "result"))
        if json_path is None:
            sys.exit("❌ result/ 下未找到评测报告 JSON 文件")

    xlsx_path = json_to_excel(json_path)
    print(f"✅ Excel 报告已生成: {xlsx_path}")


if __name__ == "__main__":
    main()
