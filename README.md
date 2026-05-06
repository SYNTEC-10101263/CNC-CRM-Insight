# CNC CRM 分析系統

**GitHub Copilot Agent 模式** - 以單一入口 workflow_next.py 推進 CRM 資料處理流程

![Python](https://img.shields.io/badge/python-3.11-blue)
![License](https://img.shields.io/badge/license-MIT-green)

---

## 概述

本專案用於將 CRM 系統中的 CNC 加工問題資料結構化，並產出 Excel 分析報表。

特點：
- 不使用任何外部 LLM API
- 保留既有 processed JSON 格式與分析流程
- 一次只準備一個月份
- finalize 前嚴格驗證 response 檔完整性

**核心流程：**
```text
CSV → workflow_next.py → prompt/task 檔 → Copilot Agent 寫 response 檔 → workflow_next.py → processed JSON → Excel 報表
```

---

## 快速開始

### 1. 準備環境
```bash
cd CNC_CRM_Analyzer_hybrid
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. 放入 CSV
將 `YYYY-MM_CRM.csv` 放入 `data/raw/`。

### 3. 推薦流程：只用同一個命令往下一步走
```bash
python workflow_next.py
```

或指定月份：
```bash
python workflow_next.py --month 2026-01
```

這個命令會自動判斷目前該做哪一步：
- 尚未 prepare：自動產生 `prompt_YYYY-MM_batchNNN.txt` 與 `agent_task_YYYY-MM.md`
- response 已齊：自動執行 finalize 並產出 processed JSON + Excel 報表
- response 未齊：只輸出一行要貼到 Copilot Chat 的指令

### 4. 交給 Copilot Agent
終端只會顯示一行指令，例如：

```text
請讀取 data/raw/agent_task_2026-01.md，依照說明完成全部批次，並直接寫入對應的 response 檔案。
```

把這一行貼給 Copilot Agent 即可，不需要再手動開啟或複製 `prompt_*.txt` 內容。

### 5. 回到終端再執行同一個命令
```bash
python workflow_next.py
```

或指定月份：
```bash
python workflow_next.py --month 2026-01
```

當 response 檔已齊全時，這次執行會自動 finalize，並產生：
- `data/processed/YYYY-MM_processed.json`
- `output/mom_yoy_report.xlsx`
- `output/problem_analysis_report.xlsx`

### 6. 重跑報表
```bash
python main_analysis.py
python main_analysis.py --year 2026 --month 3
```

---

## 專案結構

```text
CNC_CRM_Analyzer_hybrid/
├── data/
│   ├── raw/                  # CSV、prompt、response、agent task
│   ├── processed/            # processed JSON
│   └── processing_log.json   # 進度追蹤
├── ai_pipeline/
│   ├── prompts.py            # 生成 CRM prompt 與 agent task
│   ├── parser.py             # 解析與驗證 response JSON
│   └── processor.py          # prepare / finalize 核心邏輯
├── local_analysis/
│   ├── loader.py             # 載入 processed JSON
│   ├── mom_yoy.py            # MOM/YOY 分析
│   └── problem_analysis.py   # 問題分析
├── workflow_next.py          # ⭐ 推薦單一入口（自動判斷下一步）
├── process_with_agent.py     # ⭐ prepare-only 主入口
├── main_ai_pipeline.py       # finalize-report / generate / parse
├── main_analysis.py          # 純報表入口
├── QUICKSTART.md             # 快速開始指南
├── AGENT_WORKFLOW.md         # 詳細工作流
├── docs/
│   ├── architecture/         # 架構與技術文件
│   └── archive/              # 歷史文件與交接文件
└── requirements.txt
```

---

## 主要命令

```bash
# 推薦：單一入口，自動推進下一步
python workflow_next.py

# 推薦：只處理指定月份
python workflow_next.py --month 2026-03

# 舊流程：只準備第一個未完成月份
python process_with_agent.py

# 舊流程：只準備指定月份
python process_with_agent.py --month 2026-03

# 舊流程：finalize 所有可 finalize 月份
python main_ai_pipeline.py --finalize-report

# 舊流程：finalize 指定月份
python main_ai_pipeline.py --finalize-report 2026-03

# 重跑所有報表
python main_analysis.py

# 重跑指定月份報表
python main_analysis.py --year 2026 --month 3
```

---

## 檔案規則

- `prompt_YYYY-MM_batchNNN.txt`
- `response_YYYY-MM_batchNNN.txt`
- `agent_task_YYYY-MM.md`
- `YYYY-MM_processed.json`

---

## 驗證規則

`main_ai_pipeline.py --finalize-report` 在寫出 processed JSON 前，必須全部通過：
- response 檔是否齊全
- 每個 response 是否可解析
- 每個 response 是否為 JSON 陣列
- 每個 response 筆數是否符合該批預期

任一檢查失敗就中止，不產出新的 processed JSON。

---

## Excel 報表

### MOM/YOY 報表
- `案件數_月份`
- `MOM%`
- `YOY%`

### 問題分析報表
- `加工問題頻率`
- `工件x問題交叉`
- `未解決率`
- `功能缺口統計`

---

## 常見問題

### 如何把操作壓到最少？
直接重複執行同一個命令即可：

```bash
python workflow_next.py
```

它會自動判斷目前應該 prepare、等待 Copilot Agent 回寫 response，或直接 finalize；你不需要手動複製 `prompt_*.txt` 內容。

### 如何重新處理某個月份？
1. 刪除 `data/processed/YYYY-MM_processed.json`
2. 修改 `data/processing_log.json`，移除該月份記錄
3. 刪除舊的 `response_YYYY-MM_batchNNN.txt`
4. 重新執行 prepare 與 finalize

### 支援哪些 AI？
任何能依 prompt 內容輸出純 JSON 陣列的 AI 都可以，包含 GitHub Copilot Chat、ChatGPT、Claude、Gemini 或本地模型。

### `main_analysis.py` 會不會處理 finalize？
不會。它只讀取 processed JSON，並產出 Excel 報表。

---

## 相關文件

- [QUICKSTART.md](QUICKSTART.md) - 5 分鐘快速入門
- [AGENT_WORKFLOW.md](AGENT_WORKFLOW.md) - 詳細工作流與例外處理
- [CLASSIFICATION_SYSTEM_GUIDE.md](CLASSIFICATION_SYSTEM_GUIDE.md) - 受控清單分類主文檔
- [CONTROLLED_LIST_QUICK_REFERENCE.md](CONTROLLED_LIST_QUICK_REFERENCE.md) - 分類速查表
- [docs/archive/README.md](docs/archive/README.md) - 歷史流程文件與交接文件
