"""
file_tracker.py
讀寫 processing_log.json，追蹤哪些 CSV 已產生 prompt、哪些已完成 parse。
"""
import json
from pathlib import Path
from datetime import datetime

from config.settings import LOG_FILE


def _load() -> dict:
    if LOG_FILE.exists():
        text = LOG_FILE.read_text(encoding="utf-8").strip()
        if text:
            return json.loads(text)
    return {"processed_files": {}}


def _save(data: dict):
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def is_prompt_generated(csv_filename: str) -> bool:
    data = _load()
    return data["processed_files"].get(csv_filename, {}).get("prompt_generated", False)


def is_fully_processed(csv_filename: str) -> bool:
    data = _load()
    return data["processed_files"].get(csv_filename, {}).get("parse_complete", False)


def mark_prompt_generated(csv_filename: str, batch_count: int, record_count: int):
    data = _load()
    data["processed_files"].setdefault(csv_filename, {})
    data["processed_files"][csv_filename].update({
        "prompt_generated": True,
        "prompt_generated_at": datetime.now().isoformat(timespec="seconds"),
        "batch_count": batch_count,
        "record_count": record_count,
        "parse_complete": False,
    })
    _save(data)


def mark_parse_complete(csv_filename: str, output_file: str, parsed_count: int):
    data = _load()
    data["processed_files"].setdefault(csv_filename, {})
    data["processed_files"][csv_filename].update({
        "parse_complete": True,
        "parsed_at": datetime.now().isoformat(timespec="seconds"),
        "parsed_record_count": parsed_count,
        "output": output_file,
    })
    _save(data)


def get_all_log_entries() -> dict:
    """回傳 processing_log.json 中所有 processed_files 條目（key=csv_filename）。"""
    return _load().get("processed_files", {})

