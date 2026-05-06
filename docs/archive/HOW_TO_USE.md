# GitHub Copilot Agent 模式 - 使用指南

## 系統說明

目前主流程為 prepare-only + finalize-report：

```text
1. 把 YYYY-MM_CRM.csv 放進 data/raw/
2. 執行 python process_with_agent.py
3. 把輸出的 task 指令貼給 Copilot Agent
4. Copilot Agent 讀 prompt 檔並寫 response 檔
5. 執行 python main_ai_pipeline.py --finalize-report
6. 系統驗證 response、產出 processed JSON 與 Excel
7. python main_analysis.py 仍可單獨重跑報表
```

---

## 第一次使用

### 1. 準備 CSV
將 CRM 資料匯出為 CSV，放入 `data/raw/`：

```text
data/raw/
  2026-01_CRM.csv
  2026-02_CRM.csv
  2026-03_CRM.csv
```

檔名格式必須為 `YYYY-MM_CRM.csv`。

### 2. 執行 prepare-only
```bash
python process_with_agent.py
```

或指定月份：
```bash
python process_with_agent.py --month 2026-01
```

程式會自動：
1. 掃描未完成月份
2. 一次只準備一個月份
3. 產生 `prompt_YYYY-MM_batchNNN.txt`
4. 產生 `agent_task_YYYY-MM.md`
5. 在終端輸出下一步指令

範例輸出：
```text
本次準備月份：2026-01
批次數：7
Task 說明檔：agent_task_2026-01.md

【 請貼給 Copilot Agent 的指令 】
請讀取 data/raw/agent_task_2026-01.md 的內容，並依照說明完成 2026-01 月份的分析。
```

### 3. 交給 Copilot Agent
把上一步的指令貼給 Copilot Agent。

Copilot Agent 會依 task 檔要求：
1. 讀取指定月份的 prompt 檔
2. 逐批分析 CRM 記錄
3. 將每批結果寫入 `response_YYYY-MM_batchNNN.txt`

所有 response 檔都必須：
- 是純 JSON 陣列
- 筆數與對應 batch 完全相同
- 不包含 markdown code block 或額外說明

### 4. Finalize 並產出報表
```bash
python main_ai_pipeline.py --finalize-report
```

或指定月份：
```bash
python main_ai_pipeline.py --finalize-report 2026-01
```

此命令會：
1. 找出已準備且可 finalize 的月份
2. 驗證所有 response 檔
3. 合併為 `data/processed/YYYY-MM_processed.json`
4. 自動產出 Excel 報表

### 5. 只重跑報表
若 processed JSON 已存在，可單獨重跑：

```bash
python main_analysis.py
python main_analysis.py --year 2026 --month 3
```

---

## CSV 格式要求

### 檔名格式
```text
YYYY-MM_CRM.csv
```

### 必要欄位
- 議題類型
- 議題索引鍵
- 議題 ID
- 摘要
- 受託人
- 受託人 ID
- 自訂欄位 (使用期)
- 自訂欄位 (研發一階分類)
- 自訂欄位 (研發二階分類)
- 自訂欄位 (研發三階分類)
- 自訂欄位 (機械廠)
- 自訂欄位 (處理說明)

---

## Prompt 與 Response 規則

### Prompt 檔
程式會生成：
- `prompt_YYYY-MM_batch001.txt`
- `prompt_YYYY-MM_batch002.txt`
- ...

每個 prompt 檔包含：
- 批次內所有 CRM 記錄
- 必要的 JSON Schema 要求
- 明確的回傳格式約束

### Response 檔
Copilot Agent 需寫出：
- `response_YYYY-MM_batch001.txt`
- `response_YYYY-MM_batch002.txt`
- ...

每個 response 檔內容必須像這樣：

```json
[
  {
    "議題索引鍵": "ISSUE-001",
    "問題工件": ["工件A"],
    "加工問題": ["刀具磨損"],
    "處理方式": "更換刀具，增加檢查頻率",
    "處理結果": {
      "已解決": true,
      "客戶接受": true
    },
    "後續追蹤": "定期檢查",
    "未解決原因": null
  }
]
```

---

## 常見操作

### 檢查待準備月份
```bash
python -c "
from process_with_agent import _collect_unfinished_csvs
for csv in _collect_unfinished_csvs():
    print(csv.name)
"
```

### 查看進度
```bash
type data\processing_log.json
```

### 查看 processed 結果
```bash
dir data\processed
```

### 重新處理某月份
```text
1. 刪除 data/processed/YYYY-MM_processed.json
2. 修改 data/processing_log.json，移除該月份記錄
3. 刪除舊的 response_YYYY-MM_batchNNN.txt
4. 重新執行 python process_with_agent.py --month YYYY-MM
5. 再執行 python main_ai_pipeline.py --finalize-report YYYY-MM
```

---

## 常見問題

### Q: finalize 時顯示缺檔
代表某些 `response_YYYY-MM_batchNNN.txt` 尚未由 Copilot Agent 寫出。補齊後再執行 finalize。

### Q: finalize 時顯示 JSON 解析失敗
代表 response 檔包含額外文字或格式錯誤。response 內容必須只保留 JSON 陣列。

### Q: finalize 時顯示筆數不符
代表 response 陣列長度與該批 prompt 的記錄數不一致。需要讓 Agent 重新生成該批。

### Q: `main_analysis.py` 要不要負責 finalize？
不要。`main_analysis.py` 只讀取 processed JSON 並產出 Excel，不處理 response 驗證或合併。

### Q: 還能用舊的 `--generate` / `--parse` 嗎？
可以，但建議以 `process_with_agent.py` + `--finalize-report` 為主流程。

---

## 端對端流程

```text
【步驟 1】放入 CSV
  → data/raw/YYYY-MM_CRM.csv

【步驟 2】prepare-only
  $ python process_with_agent.py
  → prompt_*.txt
  → agent_task_*.md

【步驟 3】Copilot Agent 執行 task
  → response_*.txt

【步驟 4】finalize
  $ python main_ai_pipeline.py --finalize-report
  → data/processed/YYYY-MM_processed.json
  → output/mom_yoy_report.xlsx
  → output/problem_analysis_report.xlsx

【步驟 5】可選重跑報表
  $ python main_analysis.py
```

---

## 立即開始

```bash
python process_with_agent.py
python main_ai_pipeline.py --finalize-report
python main_analysis.py
```

`main_analysis.py` 不是 finalize 必要步驟；它是 processed JSON 已存在時的重跑報表入口。
