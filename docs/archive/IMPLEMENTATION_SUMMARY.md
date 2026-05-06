# 實作總結 - Prepare-Only + Finalize Report

**日期：2026 年 4 月 30 日**

---

## 核心實作

### 1. Prepare-Only 單月入口
- **文件：** `process_with_agent.py`
- **功能：**
  - 掃描 `data/raw/` 下尚未完成的 `YYYY-MM_CRM.csv`
  - 預設只準備一個月份
  - 支援 `--month YYYY-MM` 指定月份
  - 產生 `prompt_YYYY-MM_batchNNN.txt`
  - 產生 `agent_task_YYYY-MM.md`
  - 在終端輸出可直接貼給 Copilot Agent 的指令
  - 不再讀取 stdin，不再等待使用者貼回 JSON

### 2. Prompt 與 Agent Task 生成
- **文件：** `ai_pipeline/prompts.py`
- **功能：**
  - 保留既有 CRM 分析 prompt 生成功能
  - 新增 Copilot Agent 任務說明文字生成
  - task 內容明確列出：
    - 月份
    - 要讀取的 prompt 檔
    - 要寫入的 response 檔
    - response 必須為純 JSON 陣列
    - 不可修改 CSV、`data/processed/`、`data/processing_log.json`

### 3. Finalize 驗證與合併
- **文件：** `ai_pipeline/processor.py`
- **功能：**
  - 重用既有 prompt 生成與 parse/merge 邏輯
  - 新增單月份 helper：
    - `generate_agent_task()`
    - `check_responses_for_month()`
    - `finalize_month()`
  - finalize 前強制檢查：
    - 應有幾個 batch
    - response 檔是否齊全
    - 每個 response 是否可解析
    - 每個 response 的筆數是否符合該批預期
  - 任一檢查失敗即中止，不產出 processed JSON

### 4. Response JSON 解析與驗證
- **文件：** `ai_pipeline/parser.py`
- **功能：**
  - 保留 JSON 陣列抽取與欄位驗證
  - 錯誤訊息會指出失敗檔名與原因
  - 作為 finalize 階段的批次驗證入口

### 5. 進度追蹤
- **文件：** `utils/file_tracker.py`
- **功能：**
  - 保持相容既有 `processing_log.json` 結構
  - 追蹤 `prompt_generated`、`batch_count`、`record_count`、`parse_complete`、`output`
  - 只有 finalize 成功後才標記 `parse_complete`
  - 對空白的 `processing_log.json` 有防護，不會因空檔崩潰

### 6. Finalize 主入口
- **文件：** `main_ai_pipeline.py`
- **功能：**
  - 新增 `--finalize-report [YYYY-MM]`
  - 找出已準備且可 finalize 的月份，或 finalize 指定月份
  - 驗證 response 檔完整性
  - finalize 為 `data/processed/YYYY-MM_processed.json`
  - 成功後自動呼叫本地分析流程產出 Excel

### 7. 純報表入口
- **文件：** `main_analysis.py`
- **功能：**
  - 維持只讀取 processed JSON 並輸出 Excel 報表
  - 不承擔 response 驗證或 finalize 邏輯

---

## 工作流程

### 完整端對端流程

```text
CSV 放入 data/raw/
    ↓
python process_with_agent.py
    ↓
【選定一個月份】
    ↓
【產生 prompt_YYYY-MM_batchNNN.txt】
【產生 agent_task_YYYY-MM.md】
    ↓
【把 task 指令貼給 Copilot Agent】
    ↓
【Copilot Agent 讀 prompt 檔並寫 response_YYYY-MM_batchNNN.txt】
    ↓
python main_ai_pipeline.py --finalize-report
    ↓
【驗證 response 檔完整性】
  ├─ 缺檔 → 中止
  ├─ JSON 解析失敗 → 中止
  ├─ 不是 JSON 陣列 → 中止
  └─ 筆數不符 → 中止
    ↓
data/processed/YYYY-MM_processed.json
    ↓
output/mom_yoy_report.xlsx
output/problem_analysis_report.xlsx
```

### 新流程與舊流程差異

| 階段 | 舊互動式流程 | 目前主流程 |
|------|--------------|------------|
| 1. 準備 | `python process_with_agent.py` | `python process_with_agent.py` |
| 2. prompt 來源 | 終端直接展示 prompt | 寫入 `prompt_*.txt` |
| 3. task 指令 | 無 | 寫入 `agent_task_*.md` |
| 4. AI 回傳 | 使用者貼回終端 | Copilot Agent 寫 `response_*.txt` |
| 5. 驗證與合併 | `process_with_agent.py` 內完成 | `python main_ai_pipeline.py --finalize-report` |
| 6. 報表 | `python main_analysis.py` | finalize 成功後自動產出；也可再用 `main_analysis.py` 重跑 |

**目前主流程優勢：**
- ✅ 一次只準備一個月份，降低手動負擔
- ✅ 不需要把 JSON 手動貼回終端
- ✅ response 驗證集中在 finalize 階段
- ✅ 缺檔、格式錯誤、筆數不符都會明確中止
- ✅ 保留既有 processed JSON 格式與分析流程

---

## 資料流轉

### 輸入格式（CSV）

```text
議題類型,議題索引鍵,議題 ID,摘要,受託人,...,自訂欄位 (研發三階分類),...
問題,ISSUE-001,ID-001,刀具磨損,...,工件A,...
...
```

### 中間格式（Prompt）

```text
你是一位 CNC 加工問題 CRM 分析助手。
以下是 15 筆 CRM 記錄...

[完整的 15 筆記錄詳細訊息]

請回傳純 JSON 陣列...
```

### Copilot Agent 輸出（Response）

```json
[
  {
    "議題索引鍵": "ISSUE-001",
    "問題工件": ["工件A"],
    "加工問題": ["磨損"],
    "處理方式": "更換刀具",
    "處理結果": {"已解決": true, "客戶接受": true},
    "後續追蹤": "定期檢查",
    "未解決原因": null
  }
]
```

### 輸出格式（Processed JSON）

```json
{
  "year": 2026,
  "month": 1,
  "year_month": "2026-01",
  "source_file": "2026-01_CRM.csv",
  "processed_at": "2026-04-30T10:30:45",
  "record_count": 94,
  "ai_covered": 94,
  "records": [
    {
      "議題類型": "問題",
      "議題索引鍵": "ISSUE-001",
      "處理說明原文": "...",
      "ai_分析": {
        "問題工件": ["工件A"],
        "加工問題": ["磨損"],
        "處理方式": "更換刀具"
      }
    }
  ]
}
```

### 報表輸出（Excel）

**mom_yoy_report.xlsx**
- Sheet: `案件數_月份`
- Sheet: `MOM%`
- Sheet: `YOY%`

**problem_analysis_report.xlsx**
- Sheet: `加工問題頻率`
- Sheet: `工件x問題交叉`
- Sheet: `未解決率`
- Sheet: `功能缺口統計`

---

## 技術架構

### 模組結構

```text
config/
  └─ settings.py            # 全域配置

utils/
  ├─ csv_reader.py          # CSV 讀取（含重複欄位處理）
  └─ file_tracker.py        # 進度狀態管理

ai_pipeline/
  ├─ prompts.py             # Prompt / Agent Task 生成
  ├─ parser.py              # Response JSON 驗證解析
  └─ processor.py           # Prepare / Finalize 核心處理

local_analysis/
  ├─ loader.py              # 資料載入
  ├─ mom_yoy.py             # 統計分析
  └─ problem_analysis.py    # 問題分析

process_with_agent.py       # ⭐ prepare-only 主入口
main_ai_pipeline.py         # finalize-report / generate / parse
main_analysis.py            # 純報表入口
```

### 核心函數

#### `process_with_agent.py`

```python
def _collect_unfinished_csvs() -> list[Path]
  # 掃描尚未完成 parse 的 CSV


def prepare_month(csv_path: Path) -> None
  # 單月份 prepare-only
  # 產生 prompt 檔與 task 檔


def main() -> None
  # 預設選第一個未完成月份
  # 或使用 --month 指定月份
```

#### `ai_pipeline/prompts.py`

```python
def build_batch_prompt(records: List[Dict], batch_index: int, year_month: str) -> str
  # 生成單批 prompt


def build_agent_task(year_month: str, batch_count: int, prompt_files: List[str], response_files: List[str]) -> str
  # 生成 Copilot Agent 任務說明
```

#### `ai_pipeline/parser.py`

```python
def parse_response_file(response_path: Path, source_name: str = "") -> tuple[List[Dict], List[str]]
  # 驗證並解析 response JSON


def _validate_record(record: dict, idx: int) -> List[str]
  # 驗證單條記錄欄位完整性
```

#### `ai_pipeline/processor.py`

```python
def generate_prompts(csv_path: Path) -> int
  # 生成單月份 prompt 檔


def generate_agent_task(csv_path: Path) -> Path
  # 生成單月份 task 檔


def check_responses_for_month(csv_path: Path) -> List[str]
  # 驗證 response 缺檔 / 解析 / 筆數


def finalize_month(csv_path: Path) -> int
  # 驗證通過後合併並寫出 processed JSON
```

---

## 支持的 CSV 結構

### 必要欄位

| 欄位 | 說明 | 備註 |
|------|------|------|
| 議題類型 | 問題/建議 | 字串 |
| 議題索引鍵 | 唯一識別碼 | 必須唯一 |
| 議題 ID | 外部系統 ID | 字串 |
| 摘要 | 簡短描述 | 字串 |
| 受託人 | 負責人名稱 | 字串 |
| 受託人 ID | 負責人編號 | 字串 |
| 自訂欄位 (使用期) | 使用期段 | 字串 |
| 自訂欄位 (研發一階分類) | 一級分類 | 字串 |
| 自訂欄位 (研發二階分類) | 二級分類 | 字串 |
| 自訂欄位 (研發三階分類) | 三級分類 | 可重複 4 次 |
| 自訂欄位 (機械廠) | 機械廠商 | 字串 |
| 自訂欄位 (處理說明) | 處理方式原文 | 字串 |

---

## 驗證狀態

- ✅ `process_with_agent.py` 改為 prepare-only，已驗證不等待 stdin
- ✅ `main_ai_pipeline.py --finalize-report` 已可驗證缺檔、解析失敗、筆數不符
- ✅ 空的 `processing_log.json` 已修正，不再觸發 JSONDecodeError
- ✅ `openpyxl` 已安裝，finalize 後可成功輸出 Excel
- ✅ 文件已同步更新為新流程

---

## 使用建議

1. **放入 CSV：** 將 `YYYY-MM_CRM.csv` 放入 `data/raw/`
2. **準備月份：** 執行 `python process_with_agent.py`
3. **交給 Agent：** 把終端顯示的 task 指令貼給 Copilot Agent
4. **完成 finalize：** 執行 `python main_ai_pipeline.py --finalize-report`
5. **重跑報表（可選）：** 執行 `python main_analysis.py`
