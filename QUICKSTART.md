# 快速開始 - 單一入口工作流

## 三個步驟完成

### 1. 放置 CSV 檔案
```text
data/raw/2026-01_CRM.csv
data/raw/2026-02_CRM.csv
...
```

### 2. 執行同一個命令推進下一步
```bash
d:/Python/CNC_CRM_Analyzer_hybrid/.venv/Scripts/python.exe workflow_next.py
```

程式會自動判斷目前該做哪一步：
- 尚未 prepare：產生 `prompt_YYYY-MM_batchNNN.txt` 與 `agent_task_YYYY-MM.md`
- response 未齊：顯示一行要貼給 Copilot Chat 的指令
- response 已齊：直接 finalize 並產出 processed JSON + Excel 報表

如需指定月份：
```bash
d:/Python/CNC_CRM_Analyzer_hybrid/.venv/Scripts/python.exe workflow_next.py --month 2026-02
```

### 3. 把終端輸出的單行指令貼給 Copilot Chat

把終端顯示的一行指令貼給 Copilot Chat。Agent 會：
- 讀取 `data/raw/agent_task_YYYY-MM.md`
- 逐一讀取 `prompt_YYYY-MM_batchNNN.txt`
- 將每批結果寫入對應的 `response_YYYY-MM_batchNNN.txt`

Response 檔要求：
- 內容必須是純 JSON 陣列
- 筆數必須與該批 prompt 記錄數一致
- 不可混入 markdown、說明文字或額外前後文

完成 response 後，回到終端再執行一次同一個命令：

```bash
d:/Python/CNC_CRM_Analyzer_hybrid/.venv/Scripts/python.exe workflow_next.py
```

此時若 response 已齊，程式會：
- 驗證該月份所有 `response_*.txt` 是否齊全
- 檢查每個 response 是否可解析
- 檢查每批筆數是否正確
- 合併為 `data/processed/YYYY-MM_processed.json`
- 自動產出 Excel 報表

**輸出檔案：**
- `output/mom_yoy_report.xlsx` - MOM/YOY 統計
- `output/problem_analysis_report.xlsx` - 問題分析

---

## 完整流程示例

```text
$ d:/Python/CNC_CRM_Analyzer_hybrid/.venv/Scripts/python.exe workflow_next.py

======================================================================
【 單一入口 CRM 工作流 】
======================================================================

[INFO] 目前處理月份：2026-01
[OK] 2026-01 已準備完成，共 7 批

下一步：把下面這一行貼到 Copilot Chat
請讀取 data/raw/agent_task_2026-01.md，依照說明完成全部批次，並直接寫入對應的 response 檔案。
```

接著：
```text
1. 把上面的單行指令貼給 Copilot Chat
2. 等待 Agent 寫完 response_2026-01_batch001.txt ~ batch007.txt
3. 再執行同一個 `workflow_next.py` 命令
```

---

## 關鍵特性

✅ **單月準備** - 一次只準備一個月份
✅ **不再貼回 JSON** - `process_with_agent.py` 不等待 stdin
✅ **嚴格 finalize** - 缺檔、解析失敗、筆數不符會中止
✅ **相容舊分析流程** - 保留既有 processed JSON 格式
✅ **可重跑報表** - `main_analysis.py` 仍只負責從 processed JSON 產出 Excel

---

## 支持的 CSV 格式

檔名：`YYYY-MM_CRM.csv`

必要欄位：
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

## 常見操作

### 檢查待準備月份
```bash
python -c "
from process_with_agent import _collect_unfinished_csvs
for csv in _collect_unfinished_csvs():
    print(csv.name)
"
```

### 只處理指定月份
```bash
d:/Python/CNC_CRM_Analyzer_hybrid/.venv/Scripts/python.exe workflow_next.py --month 2026-03
```

### 舊流程：只準備指定月份
```bash
python process_with_agent.py --month 2026-03
```

### 舊流程：只 finalize 指定月份
```bash
python main_ai_pipeline.py --finalize-report 2026-03
```

### 重跑報表
```bash
python main_analysis.py
python main_analysis.py --year 2026 --month 3
```

### 重新處理某個月份
1. 刪除 `data/processed/YYYY-MM_processed.json`
2. 修改 `data/processing_log.json`，移除該月份記錄
3. 刪除該月份舊的 `response_YYYY-MM_batchNNN.txt`
4. 重新執行 `workflow_next.py --month YYYY-MM`

---

## 進階用法

詳見 [AGENT_WORKFLOW.md](AGENT_WORKFLOW.md)。舊流程說明與歷史文件將移到 `docs/archive/`。
