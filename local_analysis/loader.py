"""
loader.py
載入 data/processed/ 下所有（或指定）的 YYYY-MM_processed.json，
回傳扁平化的 list[dict]，每筆含 year / month 欄位。
"""
import json
from pathlib import Path
from typing import List, Dict, Optional

from config.settings import PROCESSED_DIR


def load_all(year: Optional[int] = None, month: Optional[int] = None) -> List[Dict]:
    """
    載入所有 processed JSON 並扁平化為單一清單。
    可選擇性以 year / month 過濾。
    """
    pattern = "*.json" if not (year and month) else f"{year}-{month:02d}_processed.json"
    files = sorted(PROCESSED_DIR.glob(pattern))

    records = []
    for f in files:
        with open(f, encoding="utf-8") as fp:
            data = json.load(fp)
        y = data.get("year")
        m = data.get("month")
        if year and y != year:
            continue
        if month and m != month:
            continue
        for rec in data.get("records", []):
            rec["year"] = y
            rec["month"] = m
            records.append(rec)

    return records
