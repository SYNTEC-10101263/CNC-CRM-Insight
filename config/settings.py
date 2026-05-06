import os
from pathlib import Path

# ── 專案根目錄 ────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent

# ── 資料路徑 ──────────────────────────────────────────────────
RAW_DIR       = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
LOG_FILE      = BASE_DIR / "data" / "processing_log.json"

# ── 批次設定 ──────────────────────────────────────────────────
# 每個 prompt 檔包含幾筆記錄（建議 10~20，避免 AI 輸出超出 context）
BATCH_SIZE = 15

# ── 處理說明最小長度：低於此值視為空白，不送 AI 分析 ──────────
MIN_DESCRIPTION_LEN = 10

# ── 歷史彙總檔名（需先拆分為單月才能處理）────────────────────
HISTORICAL_FILE = "202501-2026-03_CRM.csv"
