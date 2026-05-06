# 窗口交接文檔

**日期：** 2026 年 4 月 30 日  
**狀態：** ✅ prepare-only + finalize-report 流程可用  
**項目：** GitHub Copilot Agent 模式 - CRM 數據分析

---

## 快速狀態

### 核心命令
```bash
python process_with_agent.py                 # ⭐ 準備單月份 prompt + task
python main_ai_pipeline.py --finalize-report # 驗證 response、產出 processed JSON + Excel
python main_analysis.py                      # 重跑 Excel 報表
```

### 工作流程
```text
CSV → prompt/task → Copilot Agent 寫 response → finalize-report → processed JSON → Excel 報表
```

### 已驗證
- ✅ `process_with_agent.py` 不再等待 stdin
- ✅ 空的 `processing_log.json` 不會再崩潰
- ✅ `--finalize-report` 會檢查缺檔與筆數不符
- ✅ `openpyxl` 已安裝並能成功產出 Excel

---

## 立即執行

```bash
# 1. 準備下一個未完成月份
python process_with_agent.py

# 2. 把終端輸出的 task 指令貼給 Copilot Agent
#    Agent 會寫出 response_YYYY-MM_batchNNN.txt

# 3. finalize 並產出報表
python main_ai_pipeline.py --finalize-report

# 4. 若需要重跑報表
python main_analysis.py
```

---

## 目前檔案角色

```text
data/raw/                      # CSV + prompt + response + agent task
data/processed/                # processed JSON
data/processing_log.json       # prepare / finalize 狀態追蹤
output/                        # Excel 報表
process_with_agent.py          # prepare-only 主腳本
main_ai_pipeline.py            # finalize-report 入口
main_analysis.py               # 純報表生成
```

---

## 注意事項

- 一次只準備一個月份
- `main_analysis.py` 不負責 finalize
- finalize 失敗時不應產出新的 processed JSON
- response 檔必須是純 JSON 陣列且筆數正確

---

## 常見檢查

### 查看待準備月份
```bash
python -c "from process_with_agent import _collect_unfinished_csvs; [print(c.name) for c in _collect_unfinished_csvs()]"
```

### 查看進度
```bash
type data\processing_log.json
```

### 查看結果
```bash
dir data\processed
dir output
```

---

## 詳細文件

| 文件 | 用途 |
|------|------|
| HOW_TO_USE.md | 最完整使用指南 |
| QUICKSTART.md | 快速啟動 |
| AGENT_WORKFLOW.md | 工作流說明 |
| README.md | 專案總覽 |

---

**新窗口接手時，先執行 `python process_with_agent.py`。**
