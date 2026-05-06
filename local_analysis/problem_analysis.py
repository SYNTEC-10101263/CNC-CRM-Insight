"""
problem_analysis.py
四維問題集中性分析：
  研發一階分類 × 加工工件 × 加工問題 × 功能不到位項目
輸出 Excel 多 sheet 報表。
"""
import re
from collections import Counter
from typing import List, Dict, Optional
from pathlib import Path

import pandas as pd

from config.settings import BASE_DIR

OUTPUT_DIR = BASE_DIR / "output"


def _extract_feature_gap(reason: Optional[str]) -> List[str]:
    """
    從「未解決原因」抽取「功能不到位」關鍵詞。
    若原文直接含「功能不到位」後跟著冒號或逗號，取後方文字；
    否則整段作為一個 gap 項目。
    """
    if not reason:
        return []
    # 嘗試比對「功能不到位：XXX」或「功能不到位，XXX」
    match = re.search(r"功能不到位[：:，,]?\s*(.+)", reason)
    if match:
        raw = match.group(1).strip()
        # 以頓號、逗號、分號切分多個功能缺口
        items = re.split(r"[、，,；;]", raw)
        return [i.strip() for i in items if i.strip()]
    # 整段原因作為 gap
    return [reason.strip()]


def _flatten(records: List[Dict]) -> List[Dict]:
    """將每筆記錄的多值欄位展開為多行。"""
    rows = []
    for rec in records:
        ai = rec.get("ai_分析") or {}
        一階 = rec.get("研發一階分類", "(未分類)") or "(未分類)"
        工件_list = ai.get("問題工件") or ["(未提及)"]
        問題_list = ai.get("加工問題") or ["(未提及)"]
        缺口_list = _extract_feature_gap(ai.get("未解決原因")) or ["(無/已解決)"]
        已解決 = (ai.get("處理結果") or {}).get("已解決")

        for 工件 in 工件_list:
            for 問題 in 問題_list:
                for 缺口 in 缺口_list:
                    rows.append({
                        "研發一階分類":    一階,
                        "加工工件":        工件 or "(未提及)",
                        "加工問題":        問題 or "(未提及)",
                        "功能缺口":        缺口,
                        "已解決":          已解決,
                        "year_month":      f"{rec.get('year', '?')}-{rec.get('month', 0):02d}",
                    })
    return rows


def run(records: List[Dict], output_filename: Optional[str] = None) -> Path:
    """
    執行四維問題集中性分析，輸出 Excel 報表。
    回傳輸出檔路徑。
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = _flatten(records)
    if not rows:
        raise ValueError("無可分析的記錄，請確認 processed JSON 已含 ai_分析 欄位。")

    df = pd.DataFrame(rows)

    fname = output_filename or "problem_analysis_report.xlsx"
    out_path = OUTPUT_DIR / fname

    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:

        # Sheet 1：加工問題頻率排行（全量）
        top_problems = (
            df[df["加工問題"] != "(未提及)"]
            .groupby(["研發一階分類", "加工問題"])
            .size()
            .reset_index(name="出現次數")
            .sort_values("出現次數", ascending=False)
        )
        top_problems.to_excel(writer, sheet_name="加工問題頻率", index=False)

        # Sheet 2：工件 × 問題 交叉統計
        cross = (
            df[
                (df["加工工件"] != "(未提及)") &
                (df["加工問題"] != "(未提及)")
            ]
            .groupby(["研發一階分類", "加工工件", "加工問題"])
            .size()
            .unstack("加工問題", fill_value=0)
        )
        cross.to_excel(writer, sheet_name="工件x問題交叉")

        # Sheet 3：未解決率 by 一階分類
        df["已解決_bool"] = df["已解決"].map({True: 1, False: 0, None: None})
        unresolved = (
            df.groupby("研發一階分類")
            .agg(
                總案件數=("已解決_bool", "count"),
                已解決數=("已解決_bool", "sum"),
            )
            .assign(未解決率=lambda x: (1 - x["已解決數"] / x["總案件數"]).round(3) * 100)
            .reset_index()
        )
        unresolved.to_excel(writer, sheet_name="未解決率", index=False)

        # Sheet 4：功能缺口統計
        gap_df = (
            df[~df["功能缺口"].isin(["(無/已解決)"])]
            .groupby(["研發一階分類", "功能缺口"])
            .size()
            .reset_index(name="出現次數")
            .sort_values("出現次數", ascending=False)
        )
        gap_df.to_excel(writer, sheet_name="功能缺口統計", index=False)

    print(f"[問題分析] 報表已輸出 → {out_path}")
    return out_path
