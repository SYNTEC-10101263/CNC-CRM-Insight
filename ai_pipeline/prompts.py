"""
prompts.py
組裝給 AI Agent 對話使用的 prompt 文字。
每個 prompt 檔包含一批記錄，使用者複製後貼入任意 AI 聊天介面（ChatGPT / Claude 等），
取得回應後另存為對應的 response 檔，再執行 parse 步驟。
"""
from typing import List, Dict


# ────────────────────────────────────────────────────────────────
#  Prompt 系統說明（每個 prompt 檔的開頭）
# ────────────────────────────────────────────────────────────────
_SYSTEM_INSTRUCTION = """\
你是一位 CNC 加工問題 CRM 分析助手。
以下有 {n} 筆 CRM 記錄，每筆包含「議題索引鍵」、「摘要」與「處理說明」。
請逐筆分析「處理說明」，提取結構化資訊。

【輸出規則】
1. 必須輸出一個合法的 JSON 陣列，長度與輸入筆數完全相同（{n} 個物件）。
2. 陣列中每個物件嚴格遵守下方 Schema。
3. 不要輸出任何 JSON 以外的文字（不要有說明、前後言、markdown 代碼塊符號）。
4. 如果「處理說明」為空或資訊不足，各欄位填入 null 或空陣列，不要猜測。

【每筆物件 Schema】
{{
  "議題索引鍵": "原樣複製輸入的索引鍵，字串",
  "問題工件": ["出現問題的工件，例如：S件、模具、底面、工作台面、夾治具。無則空陣列 []"],
  "加工問題": ["具體加工問題類型，例如：中央豎紋、均勻豎紋、圈纹、拉絲紋、尺寸不良、過切、震刀紋。無則空陣列 []"],
  "處理方式": "採取的處理措施，用條列文字（1. 2. 3. ...）。無則 null",
  "處理結果": {{
    "已解決": true 或 false 或 null（不明確時填 null）,
    "客戶接受": true 或 false 或 null（未提及時填 null）
  }},
  "後續追蹤": "問題未完全解決時的後續計畫或待辦事項。無則 null",
  "未解決原因": "問題未被解決的原因；若是因功能不到位，請具體說明是哪個功能。無則 null"
}}

【輸入資料】
"""

_RECORD_TEMPLATE = """\
--- 第 {idx} 筆 ---
議題索引鍵: {key}
摘要: {summary}
處理說明:
{description}
"""


def build_batch_prompt(records: List[Dict], batch_index: int, year_month: str) -> str:
    """
    將一批 record dict 組成完整 prompt 文字。
    records 必須包含鍵：議題索引鍵、摘要、處理說明
    """
    n = len(records)
    header = _SYSTEM_INSTRUCTION.format(n=n)

    body_parts = []
    for i, rec in enumerate(records, start=1):
        desc = rec.get("處理說明", "").strip() or "(無處理說明)"
        body_parts.append(_RECORD_TEMPLATE.format(
            idx=i,
            key=rec.get("議題索引鍵", ""),
            summary=rec.get("摘要", ""),
            description=desc,
        ))

    footer = (
        f"\n--- END OF INPUT ({n} 筆) ---\n"
        f"# 批次資訊（供你核對，不影響輸出）: {year_month} batch{batch_index:03d}\n"
        f"# 請輸出長度為 {n} 的 JSON 陣列，從 [ 開始，到 ] 結束，中間不要有任何其他文字。\n"
    )

    return header + "\n".join(body_parts) + footer


# ────────────────────────────────────────────────────────────────
#  Copilot Agent 任務說明（agent_task_YYYY-MM.md）
# ────────────────────────────────────────────────────────────────
def build_agent_task(
    year_month: str,
    batch_count: int,
    prompt_files: List[str],
    response_files: List[str],
) -> str:
    """
    產生 Copilot Agent 任務說明文件內容。
    使用者可直接把此文件內容貼給 Copilot Agent。
    """
    prompt_list = "\n".join(f"- data/raw/{f}" for f in prompt_files)
    response_list = "\n".join(f"- data/raw/{f}" for f in response_files)

    return f"""\
# CRM 分析任務 - {year_month}

## 任務說明

請依序讀取以下 {batch_count} 個 prompt 檔案，對每個檔案中的 CNC CRM 記錄進行分析，
並將結果寫入對應的 response 檔案。

## 本月份

**{year_month}**（共 {batch_count} 批）

## 要讀取的 Prompt 檔案

{prompt_list}

## 要寫入的 Response 檔案

{response_list}

## Response 格式要求

- 每個 response 檔案的內容**必須是純 JSON 陣列**，格式為 `[{{...}}, {{...}}]`
- 陣列長度必須與對應 prompt 檔案中的記錄筆數**完全相同**
- **不要加入任何說明文字、markdown 符號或前後言**
- 陣列從 `[` 開始，到 `]` 結束，中間不含其他文字

## 禁止事項

- **嚴禁讀取**任何 `.py` 程式碼檔案（包含但不限於 `main_ai_pipeline.py`、`process_with_agent.py`、`ai_pipeline/*.py`）
- **嚴禁為了確認規則而額外探索**其他程式碼檔案
- **僅允許讀取**本任務指定的 `data/raw/agent_task_{year_month}.md` 與 `data/raw/prompt_{year_month}_batchNNN.txt`
- **不可修改**任何 CSV 檔案
- **不可修改** data/processed/ 資料夾內的任何檔案
- **不可修改** data/processing_log.json
- **不可修改** prompt_*.txt 檔案

## 執行步驟

1. 讀取第一個 prompt 檔：`data/raw/{prompt_files[0] if prompt_files else "prompt_*.txt"}`
2. 根據 prompt 內容逐筆分析 CRM 記錄
3. 將結果（純 JSON 陣列）寫入：`data/raw/{response_files[0] if response_files else "response_*.txt"}`
4. 對每個批次重複以上步驟，直到所有 {batch_count} 批完成
5. 完成後，請簡短回報：已寫入哪些 response 檔案，以及是否有無法分析的記錄

---

**全部完成後，使用者需執行：**

```
python main_ai_pipeline.py --finalize-report
```
"""
