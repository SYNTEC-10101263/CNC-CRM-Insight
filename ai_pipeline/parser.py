"""
parser.py
解析使用者從 AI 聊天介面取回的 response 文字（response_YYYY-MM_batchNNN.txt）。
抽取 JSON 陣列，驗證 Schema，回傳 list[dict]。
"""
import json
from pathlib import Path
from typing import List, Dict, Tuple

# AI 回傳物件的必要欄位
_REQUIRED_KEYS = {
    "議題索引鍵",
    "問題工件",
    "加工問題",
    "處理方式",
    "處理結果",
    "後續追蹤",
    "未解決原因",
}

_RESULT_KEYS = {"已解決", "客戶接受"}


def _extract_json_array(text: str) -> str:
    """從可能含有說明文字的回應中抽取第一個 JSON 陣列字串。"""
    # 嘗試找到 [ ... ] 最外層陣列
    start = text.find("[")
    if start == -1:
        raise ValueError("回應中找不到 JSON 陣列（缺少 '[' ）")
    # 反向從結尾找最後一個 ]
    end = text.rfind("]")
    if end == -1 or end < start:
        raise ValueError("回應中找不到 JSON 陣列結尾（缺少 ']' ）")
    return text[start: end + 1]


def _validate_record(record: dict, idx: int) -> List[str]:
    """檢查單筆回傳物件的欄位完整性，回傳警告清單。"""
    warnings = []
    missing = _REQUIRED_KEYS - set(record.keys())
    if missing:
        warnings.append(f"  第{idx}筆 缺少欄位: {missing}")
    result = record.get("處理結果")
    if result is not None and isinstance(result, dict):
        missing_r = _RESULT_KEYS - set(result.keys())
        if missing_r:
            warnings.append(f"  第{idx}筆 處理結果缺少欄位: {missing_r}")
    return warnings


def parse_response_file(response_path: Path, source_name: str = "") -> Tuple[List[Dict], List[str]]:
    """
    讀取 response 檔，解析並驗證 JSON。
    source_name: 用於錯誤訊息中標示來源檔名（預設使用 response_path.name）。
    回傳 (records, warnings)。
    拋出 ValueError 表示致命錯誤（無法解析）。
    """
    label = source_name or response_path.name
    text = response_path.read_text(encoding="utf-8-sig")

    try:
        json_str = _extract_json_array(text)
    except ValueError as e:
        raise ValueError(f"{label}: {e}") from e

    try:
        records = json.loads(json_str)
    except json.JSONDecodeError as e:
        raise ValueError(f"{label}: JSON 解析失敗: {e}  片段: {json_str[:200]}")

    if not isinstance(records, list):
        raise ValueError(f"{label}: AI 回傳的不是 JSON 陣列")

    all_warnings = []
    for i, rec in enumerate(records, start=1):
        all_warnings.extend(_validate_record(rec, i))

    return records, all_warnings
