"""
csv_reader.py
讀取 CRM CSV，處理重複欄位「自訂欄位 (研發三階分類)」（最多 4 個）。
回傳標準化的 list[dict]。
"""
import csv
from pathlib import Path
from typing import List, Dict


# CSV 原始欄位名稱 → 程式內部鍵值對照
_COLUMN_ALIAS = {
    "議題類型":                   "議題類型",
    "議題索引鍵":                  "議題索引鍵",
    "議題 ID":                    "議題ID",
    "摘要":                       "摘要",
    "受託人":                     "受託人",
    "受託人 ID":                  "受託人ID",
    "自訂欄位 (使用期)":           "使用期",
    "自訂欄位 (研發一階分類)":     "研發一階分類",
    "自訂欄位 (研發二階分類)":     "研發二階分類",
    "自訂欄位 (機械廠)":           "機械廠",
    "自訂欄位 (處理說明)":         "處理說明",
}


def load_csv(file_path: Path) -> List[Dict]:
    """
    載入 CRM CSV，回傳標準化 list[dict]。
    重複的「自訂欄位 (研發三階分類)」欄位依序命名為
    研發三階分類_1、研發三階分類_2、研發三階分類_3、研發三階分類_4。
    """
    records = []
    with open(file_path, encoding="utf-8-sig", newline="") as f:
        raw_header_line = f.readline()
        raw_headers = list(csv.reader([raw_header_line]))[0]

        # 處理重複欄位
        seen_third = 0
        normalized_headers = []
        for col in raw_headers:
            if col == "自訂欄位 (研發三階分類)":
                seen_third += 1
                normalized_headers.append(f"研發三階分類_{seen_third}")
            else:
                normalized_headers.append(_COLUMN_ALIAS.get(col, col))

        reader = csv.reader(f)
        for row in reader:
            if not any(row):          # 跳過完全空白行
                continue
            # 對齊欄位長度
            while len(row) < len(normalized_headers):
                row.append("")
            record = dict(zip(normalized_headers, row))
            records.append(record)

    return records
