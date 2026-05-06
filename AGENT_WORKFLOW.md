# GitHub Copilot Agent 工作流

## 目標流程

```text
CSV → workflow_next.py → prompt/task 檔 → Copilot Agent 寫 response 檔 → workflow_next.py → processed JSON → Excel 報表
```

這個流程不使用任何外部 LLM API，也不需要把 JSON 貼回 Python 終端。建議重複執行同一個命令，由程式自動判斷下一步。

---

## 標準操作

### 步驟 1：放入單月 CSV
將 CRM CSV 放入 `data/raw/`，檔名必須為 `YYYY-MM_CRM.csv`。

```text
data/raw/
  2026-01_CRM.csv
  2026-02_CRM.csv
  2026-03_CRM.csv
```

### 步驟 2：執行單一入口命令
```bash
d:/Python/CNC_CRM_Analyzer_hybrid/.venv/Scripts/python.exe workflow_next.py
```

或指定月份：
```bash
d:/Python/CNC_CRM_Analyzer_hybrid/.venv/Scripts/python.exe workflow_next.py --month 2026-02
```

此步驟會自動判斷：
1. 從未完成月份中選一個月份
2. 若尚未 prepare，產生 `prompt_YYYY-MM_batchNNN.txt` 與 `agent_task_YYYY-MM.md`
3. 若 response 尚未齊全，顯示可直接貼給 Copilot Chat 的單行指令
4. 若 response 已齊，直接 finalize 並產出報表

### 步驟 3：Copilot Agent 寫 response 檔
把終端輸出的指令貼給 Copilot Agent。

Agent 必須：
1. 讀取 `data/raw/agent_task_YYYY-MM.md`
2. 依序讀取該月份所有 `prompt_YYYY-MM_batchNNN.txt`
3. 將每批分析結果寫入對應的 `response_YYYY-MM_batchNNN.txt`
4. 每個 response 檔只包含純 JSON 陣列
5. 不修改 CSV、`data/processed/`、`data/processing_log.json`

### 步驟 4：回到終端再執行同一個命令
```bash
d:/Python/CNC_CRM_Analyzer_hybrid/.venv/Scripts/python.exe workflow_next.py
```

舊流程如仍需分開執行：
```bash
python main_ai_pipeline.py --finalize-report 2026-02
```

此步驟會：
1. 檢查 response 檔是否齊全
2. 檢查每個 response 是否為可解析 JSON 陣列
3. 檢查每個 response 的筆數是否與該批預期一致
4. 驗證通過後合併為 `data/processed/YYYY-MM_processed.json`
5. 自動產出 Excel 報表

### 步驟 5：可選重跑報表
`main_analysis.py` 只負責讀取 processed JSON 並輸出報表。

```bash
python main_analysis.py
python main_analysis.py --year 2026 --month 3
```

---

## 檔案命名規則

- `prompt_YYYY-MM_batchNNN.txt`
- `response_YYYY-MM_batchNNN.txt`
- `agent_task_YYYY-MM.md`
- `YYYY-MM_processed.json`

---

## Copilot Agent 任務要求

`agent_task_YYYY-MM.md` 已包含以下約束：
- 本月份是哪一個月份
- 要讀哪些 prompt 檔
- 要寫哪些 response 檔
- response 內容必須是純 JSON 陣列
- 不可修改 CSV、processed、processing_log
- 完成後只需簡短回報已完成的 response 檔

---

## 失敗條件

`python main_ai_pipeline.py --finalize-report` 只要遇到以下任一問題就會中止該月份：
- 缺少任何 `response_YYYY-MM_batchNNN.txt`
- JSON 解析失敗
- 回傳不是 JSON 陣列
- response 筆數與對應 batch 預期不符

中止時不會產出新的 processed JSON。

---

## 主要命令

```bash
# 推薦：單一入口，自動推進下一步
d:/Python/CNC_CRM_Analyzer_hybrid/.venv/Scripts/python.exe workflow_next.py

# 推薦：指定月份
d:/Python/CNC_CRM_Analyzer_hybrid/.venv/Scripts/python.exe workflow_next.py --month 2026-03

# 舊流程：準備第一個未完成月份
python process_with_agent.py

# 舊流程：準備指定月份
python process_with_agent.py --month 2026-03

# finalize 所有可 finalize 月份
python main_ai_pipeline.py --finalize-report

# finalize 指定月份
python main_ai_pipeline.py --finalize-report 2026-03

# 重跑報表
python main_analysis.py
```

---

## 檔案結構

```text
CNC_CRM_Analyzer_hybrid/
├── data/
│   ├── raw/                    # CSV + prompt + response + agent task
│   ├── processed/              # processed JSON
│   └── processing_log.json     # 進度追蹤
├── ai_pipeline/
│   ├── prompts.py              # prompt 與 agent task 文字組裝
│   ├── parser.py               # response JSON 解析與驗證
│   └── processor.py            # prepare / finalize 核心流程
├── local_analysis/
│   ├── mom_yoy.py
│   └── problem_analysis.py
├── workflow_next.py          # ⭐ 推薦單一入口
├── process_with_agent.py       # ⭐ prepare-only 主入口
├── main_ai_pipeline.py         # finalize-report / 舊 generate-parse 入口
├── main_analysis.py            # 純報表入口
└── requirements.txt
```

---

## 常見問題

### 為什麼現在推薦 `workflow_next.py`？
因為它把 prepare、等待 response、finalize 三個狀態收斂成同一個命令，使用者只要手動執行下一行命令，不需要自己判斷該跑哪一支腳本。

### 如何只處理某個月份？
```bash
d:/Python/CNC_CRM_Analyzer_hybrid/.venv/Scripts/python.exe workflow_next.py --month 2026-02
```

### 如何重新處理某個月份？
1. 刪除 `data/processed/YYYY-MM_processed.json`
2. 修改 `data/processing_log.json` 移除該月份記錄
3. 刪除該月份舊的 `response_YYYY-MM_batchNNN.txt`
4. 重新執行 prepare 與 finalize

### 如何驗證結果？
查看 `data/processed/YYYY-MM_processed.json`，或直接打開 `output/` 內的 Excel 報表。

---

## 工作流總結

| 步驟 | 操作 | 產出 |
|------|------|------|
| 1 | 放入 CSV | `data/raw/YYYY-MM_CRM.csv` |
| 2 | `workflow_next.py` | `prompt_*.txt` + `agent_task_*.md` 或下一步指令 |
| 3 | Copilot Agent 執行 task | `response_*.txt` |
| 4 | `workflow_next.py` | `data/processed/YYYY-MM_processed.json` + Excel |
| 5 | `python main_analysis.py` | 重跑 Excel 報表 |
