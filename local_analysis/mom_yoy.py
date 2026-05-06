"""
mom_yoy.py
以「研發一階分類」×「研發二階分類」統計各月份案件數，
計算 MOM（月增率）與 YOY（年增率），輸出 Excel 報表。
"""
from collections import defaultdict
from typing import List, Dict, Optional
import pandas as pd
from pathlib import Path

from config.settings import BASE_DIR

OUTPUT_DIR = BASE_DIR / "output"


def _build_pivot(records: List[Dict]) -> pd.DataFrame:
    """建立 (一階, 二階) × (YYYY-MM) 的計數樞紐表。"""
    rows = []
    for rec in records:
        y = rec.get("year")
        m = rec.get("month")
        if not (y and m):
            continue
        rows.append({
            "year_month":   f"{y}-{m:02d}",
            "研發一階分類": rec.get("研發一階分類", "(未分類)") or "(未分類)",
            "研發二階分類": rec.get("研發二階分類", "(未分類)") or "(未分類)",
        })
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    pivot = (
        df.groupby(["研發一階分類", "研發二階分類", "year_month"])
        .size()
        .unstack("year_month", fill_value=0)
        .sort_index()
    )
    return pivot


def _calc_mom(pivot: pd.DataFrame) -> pd.DataFrame:
    """計算逐月 MOM（%），NaN 表示無前月資料。"""
    months = sorted(pivot.columns)
    mom = pd.DataFrame(index=pivot.index, columns=months, dtype=float)
    for i, m in enumerate(months):
        if i == 0:
            mom[m] = float("nan")
        else:
            prev = months[i - 1]
            mom[m] = ((pivot[m] - pivot[prev]) / pivot[prev].replace(0, float("nan"))) * 100
    return mom.round(1)


def _calc_yoy(pivot: pd.DataFrame) -> pd.DataFrame:
    """計算逐月 YOY（%），需同月份前一年資料。"""
    months = sorted(pivot.columns)
    yoy = pd.DataFrame(index=pivot.index, columns=months, dtype=float)
    month_map = {m: m for m in months}
    for m in months:
        y, mo = m.split("-")
        prev_year_m = f"{int(y)-1}-{mo}"
        if prev_year_m in pivot.columns:
            yoy[m] = ((pivot[m] - pivot[prev_year_m]) / pivot[prev_year_m].replace(0, float("nan"))) * 100
        else:
            yoy[m] = float("nan")
    return yoy.round(1)


def run(records: List[Dict], output_filename: Optional[str] = None) -> Path:
    """
    計算 MOM/YOY 並輸出 Excel。
    回傳輸出檔路徑。
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    pivot = _build_pivot(records)
    if pivot.empty:
        raise ValueError("無法建立樞紐表：資料為空或缺少 year/month 欄位")

    mom = _calc_mom(pivot)
    yoy = _calc_yoy(pivot)

    fname = output_filename or "mom_yoy_report.xlsx"
    out_path = OUTPUT_DIR / fname

    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        pivot.to_excel(writer, sheet_name="案件數_月份")
        mom.to_excel(writer, sheet_name="MOM%")
        yoy.to_excel(writer, sheet_name="YOY%")

        # 條件格式：MOM/YOY 熱力圖（綠=正成長，紅=負成長）
        from openpyxl.formatting.rule import ColorScaleRule
        for sheet_name in ["MOM%", "YOY%"]:
            ws = writer.sheets[sheet_name]
            max_col_letter = ws.cell(row=1, column=ws.max_column).column_letter
            cell_range = f"C2:{max_col_letter}{ws.max_row}"
            ws.conditional_formatting.add(
                cell_range,
                ColorScaleRule(
                    start_type="num", start_value=-50, start_color="FF4444",
                    mid_type="num",   mid_value=0,    mid_color="FFFFFF",
                    end_type="num",   end_value=50,   end_color="44BB44",
                ),
            )

    print(f"[MOM/YOY] 報表已輸出 → {out_path}")
    return out_path
