"""
processor.py
主要工作：
  generate_prompts(csv_path)        → 分批寫出 prompt_YYYY-MM_batchNNN.txt 到 data/raw/
  generate_agent_task(csv_path)     → 寫出 agent_task_YYYY-MM.md 到 data/raw/
  check_responses_for_month(csv_path) → 驗證 response 檔完整性，回傳 error list
  finalize_month(csv_path)          → 嚴格合併 response → processed JSON
  parse_responses(csv_path)         → 舊版非嚴格解析（保留相容）
"""
import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict

from config.settings import RAW_DIR, PROCESSED_DIR, BATCH_SIZE, MIN_DESCRIPTION_LEN
from utils.csv_reader import load_csv
from utils.file_tracker import (
    is_prompt_generated, is_fully_processed,
    mark_prompt_generated, mark_parse_complete,
)
from ai_pipeline.prompts import build_batch_prompt, build_agent_task
from ai_pipeline.parser import parse_response_file


# ── 從 CSV 檔名解析 year_month，例如 2026-01_CRM.csv → "2026-01" ──
def _extract_year_month(csv_filename: str) -> str:
    return csv_filename.replace("_CRM.csv", "")


def _prompt_filename(year_month: str, batch_idx: int) -> str:
    return f"prompt_{year_month}_batch{batch_idx:03d}.txt"


def _response_filename(year_month: str, batch_idx: int) -> str:
    return f"response_{year_month}_batch{batch_idx:03d}.txt"


def _output_filename(year_month: str) -> str:
    return f"{year_month}_processed.json"


# ────────────────────────────────────────────────────────────────
#  STEP 1：產生 Prompt 檔
# ────────────────────────────────────────────────────────────────
def generate_prompts(csv_path: Path) -> int:
    """
    讀取 CSV，將每筆記錄分批寫成 prompt_*.txt 放在 data/raw/。
    回傳產生的批次數。
    若已產生過則跳過（除非強制）。
    """
    csv_filename = csv_path.name
    year_month = _extract_year_month(csv_filename)

    if is_prompt_generated(csv_filename):
        print(f"[SKIP] {csv_filename} 已產生過 prompt，若要重新產生請先清除 log。")
        return 0

    print(f"\n  [READ] 載入 {csv_filename} ...")
    records = load_csv(csv_path)
    total = len(records)
    print(f"         共 {total} 筆")

    # 分批
    batches: List[List[Dict]] = []
    for i in range(0, total, BATCH_SIZE):
        batches.append(records[i: i + BATCH_SIZE])

    for batch_idx, batch in enumerate(batches, start=1):
        prompt_text = build_batch_prompt(batch, batch_idx, year_month)
        out_path = RAW_DIR / _prompt_filename(year_month, batch_idx)
        out_path.write_text(prompt_text, encoding="utf-8")
        print(f"  [WRITE] {out_path.name}  ({len(batch)} 筆)")

    mark_prompt_generated(csv_filename, len(batches), total)
    print(f"  [DONE]  共產生 {len(batches)} 個 prompt 檔 → data/raw/")
    return len(batches)


# ────────────────────────────────────────────────────────────────
#  STEP 2：解析 Response 檔，合併存 processed/
# ────────────────────────────────────────────────────────────────
def parse_responses(csv_path: Path) -> int:
    """
    掃描 data/raw/ 中對應的 response_*.txt，解析後與原始 CSV 資料合併，
    存為 data/processed/YYYY-MM_processed.json。
    回傳成功合併的筆數。
    """
    csv_filename = csv_path.name
    year_month = _extract_year_month(csv_filename)

    if is_fully_processed(csv_filename):
        print(f"[SKIP] {csv_filename} 已完成 parse，若要重新處理請先清除 log。")
        return 0

    # 載入原始 CSV（建立 key → record 的索引）
    raw_records = load_csv(csv_path)
    raw_index: Dict[str, Dict] = {r["議題索引鍵"]: r for r in raw_records}

    # 找出所有對應的 response 檔，依批次號排序
    response_files = sorted(RAW_DIR.glob(f"response_{year_month}_batch*.txt"))
    if not response_files:
        print(f"  [WARN] 找不到任何 response_{year_month}_batch*.txt，請先完成 AI 對話步驟。")
        return 0

    all_ai_results: Dict[str, Dict] = {}
    total_warnings = []

    for resp_path in response_files:
        print(f"  [PARSE] {resp_path.name} ...")
        try:
            ai_records, warnings = parse_response_file(resp_path)
        except ValueError as e:
            print(f"    [ERROR] {e}")
            continue

        if warnings:
            total_warnings.extend(warnings)

        for ai_rec in ai_records:
            key = ai_rec.get("議題索引鍵", "")
            if key:
                all_ai_results[key] = ai_rec

    if not all_ai_results:
        print("  [ERROR] 沒有成功解析任何 AI 回傳記錄，請檢查 response 檔內容。")
        return 0

    # 合併：原始欄位 + AI 分析結果
    merged = []
    for rec in raw_records:
        key = rec["議題索引鍵"]
        ai_data = all_ai_results.get(key)
        # 動態收集所有研發三階分類欄位（研發三階分類_1、_2、...）
        third_cats = [
            v for k, v in sorted(rec.items())
            if k.startswith("研發三階分類_") and v
        ]
        merged_rec = {
            "議題類型":    rec.get("議題類型", ""),
            "議題索引鍵":  key,
            "議題ID":      rec.get("議題ID", ""),
            "摘要":        rec.get("摘要", ""),
            "受託人":      rec.get("受託人", ""),
            "受託人ID":    rec.get("受託人ID", ""),
            "使用期":      rec.get("使用期", ""),
            "研發一階分類": rec.get("研發一階分類", ""),
            "研發二階分類": rec.get("研發二階分類", ""),
            "研發三階分類": third_cats,
            "機械廠":      rec.get("機械廠", ""),
            "處理說明原文": rec.get("處理說明", ""),
            "ai_分析":     {
                "問題工件":   ai_data.get("問題工件", [])   if ai_data else [],
                "加工問題":   ai_data.get("加工問題", [])   if ai_data else [],
                "處理方式":   ai_data.get("處理方式")       if ai_data else None,
                "處理結果":   ai_data.get("處理結果", {"已解決": None, "客戶接受": None}) if ai_data else {"已解決": None, "客戶接受": None},
                "後續追蹤":   ai_data.get("後續追蹤")       if ai_data else None,
                "未解決原因": ai_data.get("未解決原因")     if ai_data else None,
                "ai_覆蓋":    ai_data is not None,
            },
        }
        merged.append(merged_rec)

    # 輸出
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    year, month = year_month.split("-")
    output = {
        "year":         int(year),
        "month":        int(month),
        "year_month":   year_month,
        "source_file":  csv_filename,
        "processed_at": datetime.now().isoformat(timespec="seconds"),
        "record_count": len(merged),
        "ai_covered":   sum(1 for r in merged if r["ai_分析"]["ai_覆蓋"]),
        "records":      merged,
    }
    out_path = PROCESSED_DIR / _output_filename(year_month)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    mark_parse_complete(csv_filename, str(out_path.relative_to(out_path.parent.parent)), len(merged))

    if total_warnings:
        print(f"  [WARN] 共 {len(total_warnings)} 個欄位警告：")
        for w in total_warnings:
            print(w)

    print(f"  [DONE]  已合併 {len(merged)} 筆 → {out_path}")
    return len(merged)


# ────────────────────────────────────────────────────────────────
#  新增：產生 Agent Task 說明檔
# ────────────────────────────────────────────────────────────────
def generate_agent_task(csv_path: Path) -> Path:
    """
    產生 agent_task_YYYY-MM.md，供 Copilot Agent 使用。
    回傳產生的檔案路徑。
    """
    csv_filename = csv_path.name
    year_month = _extract_year_month(csv_filename)
    records = load_csv(csv_path)
    total = len(records)
    batch_count = (total + BATCH_SIZE - 1) // BATCH_SIZE

    prompt_files = [_prompt_filename(year_month, i) for i in range(1, batch_count + 1)]
    response_files = [_response_filename(year_month, i) for i in range(1, batch_count + 1)]

    task_text = build_agent_task(year_month, batch_count, prompt_files, response_files)
    task_path = RAW_DIR / f"agent_task_{year_month}.md"
    task_path.write_text(task_text, encoding="utf-8")
    return task_path


# ────────────────────────────────────────────────────────────────
#  新增：嚴格驗證 Response 完整性
# ────────────────────────────────────────────────────────────────
def check_responses_for_month(csv_path: Path) -> List[str]:
    """
    驗證某月份的 response 檔完整性。
    回傳 error 清單（空代表全部通過）。
    檢查：
      1. response 檔是否齊全
      2. 每個 response 檔是否可解析成 JSON 陣列
      3. 每個 response 檔筆數是否與對應 batch 預期一致
    """
    csv_filename = csv_path.name
    year_month = _extract_year_month(csv_filename)

    records = load_csv(csv_path)
    total = len(records)
    batch_count = (total + BATCH_SIZE - 1) // BATCH_SIZE

    # 計算每批預期筆數
    expected_per_batch: List[int] = []
    remaining = total
    for _ in range(batch_count):
        n = min(BATCH_SIZE, remaining)
        expected_per_batch.append(n)
        remaining -= n

    errors: List[str] = []
    for batch_idx in range(1, batch_count + 1):
        resp_name = _response_filename(year_month, batch_idx)
        resp_path = RAW_DIR / resp_name
        expected_n = expected_per_batch[batch_idx - 1]

        if not resp_path.exists():
            errors.append(f"[缺檔] {resp_name}")
            continue

        try:
            ai_records, _ = parse_response_file(resp_path, source_name=resp_name)
        except ValueError as e:
            errors.append(f"[解析失敗] {resp_name}: {e}")
            continue

        if len(ai_records) != expected_n:
            errors.append(
                f"[筆數不符] {resp_name}: 期望 {expected_n} 筆，實際 {len(ai_records)} 筆"
            )

    return errors


# ────────────────────────────────────────────────────────────────
#  新增：嚴格 Finalize（驗證通過後才寫出 processed JSON）
# ────────────────────────────────────────────────────────────────
def finalize_month(csv_path: Path) -> int:
    """
    嚴格 finalize：先驗證 response 完整性，再合併存 processed JSON。
    任何檢查失敗都拋出 RuntimeError，不會產生 processed JSON。
    成功後呼叫 mark_parse_complete。
    回傳成功合併的筆數。
    """
    errors = check_responses_for_month(csv_path)
    if errors:
        msg = "\n".join(f"  {e}" for e in errors)
        raise RuntimeError(f"Response 檔驗證失敗，中止 finalize：\n{msg}")

    csv_filename = csv_path.name
    year_month = _extract_year_month(csv_filename)

    raw_records = load_csv(csv_path)
    total = len(raw_records)
    batch_count = (total + BATCH_SIZE - 1) // BATCH_SIZE

    # 解析所有 response（驗證已通過，不再 try/except）
    all_ai_results: Dict[str, Dict] = {}
    for batch_idx in range(1, batch_count + 1):
        resp_path = RAW_DIR / _response_filename(year_month, batch_idx)
        ai_records, _ = parse_response_file(resp_path, source_name=resp_path.name)
        for ai_rec in ai_records:
            key = ai_rec.get("議題索引鍵", "")
            if key:
                all_ai_results[key] = ai_rec

    # 合併原始欄位 + AI 分析結果
    merged = []
    for rec in raw_records:
        key = rec["議題索引鍵"]
        ai_data = all_ai_results.get(key)
        third_cats = [
            v for k, v in sorted(rec.items())
            if k.startswith("研發三階分類_") and v
        ]
        merged.append({
            "議題類型":    rec.get("議題類型", ""),
            "議題索引鍵":  key,
            "議題ID":      rec.get("議題ID", ""),
            "摘要":        rec.get("摘要", ""),
            "受託人":      rec.get("受託人", ""),
            "受託人ID":    rec.get("受託人ID", ""),
            "使用期":      rec.get("使用期", ""),
            "研發一階分類": rec.get("研發一階分類", ""),
            "研發二階分類": rec.get("研發二階分類", ""),
            "研發三階分類": third_cats,
            "機械廠":      rec.get("機械廠", ""),
            "處理說明原文": rec.get("處理說明", ""),
            "ai_分析": {
                "問題工件":   ai_data.get("問題工件", [])   if ai_data else [],
                "加工問題":   ai_data.get("加工問題", [])   if ai_data else [],
                "處理方式":   ai_data.get("處理方式")       if ai_data else None,
                "處理結果":   ai_data.get("處理結果", {"已解決": None, "客戶接受": None}) if ai_data else {"已解決": None, "客戶接受": None},
                "後續追蹤":   ai_data.get("後續追蹤")       if ai_data else None,
                "未解決原因": ai_data.get("未解決原因")     if ai_data else None,
                "ai_覆蓋":    ai_data is not None,
            },
        })

    # 寫出 processed JSON
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    year, month = year_month.split("-")
    output = {
        "year":         int(year),
        "month":        int(month),
        "year_month":   year_month,
        "source_file":  csv_filename,
        "processed_at": datetime.now().isoformat(timespec="seconds"),
        "record_count": len(merged),
        "ai_covered":   sum(1 for r in merged if r["ai_分析"]["ai_覆蓋"]),
        "records":      merged,
    }
    out_path = PROCESSED_DIR / _output_filename(year_month)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    mark_parse_complete(csv_filename, out_path.name, len(merged))
    print(f"  [DONE]  已合併 {len(merged)} 筆 → {out_path}")
    return len(merged)
