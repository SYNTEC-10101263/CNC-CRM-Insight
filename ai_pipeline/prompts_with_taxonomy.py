"""
prompts_with_taxonomy.py
增強版 Prompt 生成模組：整合受控清單分類與新詞追蹤。
支援 _classification_status 欄位自動生成。
"""

from typing import List, Dict
from utils.taxonomy_classifier import ControlledListClassifier


# ────────────────────────────────────────────────────────────────
#  Controlled List Classification Prompt
# ────────────────────────────────────────────────────────────────
_SYSTEM_INSTRUCTION_WITH_CLASSIFICATION = """\
你是一位 CNC 加工問題 CRM 分析助手，具備受控清單分類功能。
以下有 {n} 筆 CRM 記錄，每筆包含「議題索引鍵」、「摘要」與「處理說明」。
請逐筆分析「處理說明」，提取結構化資訊，並根據受控清單進行「加工問題」與「問題工件」分類。

【受控清單 - Tier 1 加工問題】（高優先）
豎紋、尺寸不良、過切、換向紋、振動、拉絲紋、拐角刀痕、撞刀、圓弧紋路、圈紋、刀紋

【受控清單 - Tier 1 問題工件】（高優先）
工件、S件、主軸、機台、A軸、Z軸、導套、平面、球面、圓弧產品、夾治具

【受控清單 - Tier 2 加工問題】（補充）
光潔度不良、精度不良、台階刀痕、均勻性不良、座標異常、聯動誤差、攻牙異常、
主軸異響、主軸跳動、效率不足、刀具損耗

【受控清單 - Tier 2 問題工件】（補充）
方件、孔位、刀具、底面、工作台面、模具、X軸、Y軸、葉輪、齒輪、轉台

【同義詞自動映射】
- 竪紋、竖纹 → 豎紋
- 尺寸異常、尺寸偏差、超差 → 尺寸不良
- 拉丝纹 → 拉絲紋
- 圈纹、圈印 → 圈紋
- 换向纹、換向痕 → 換向紋
- 震動、共振 → 振動
- S样件 → S件
- 工作台面 → 底面

【分類規則】
1. 檢查清單：精確匹配 → 直接用
2. 檢查同義詞：映射到 canonical
3. 都不符 → 進入新詞評估：
   - 1 次出現 → "new_term_observed"
   - 2 次出現 → "low_frequency"
   - ≥3 次出現 → "deferred"（待月底審核）

【輸出規則】
1. 必須輸出一個合法的 JSON 陣列，長度與輸入筆數完全相同（{n} 個物件）。
2. 陣列中每個物件嚴格遵守下方 Schema。
3. 不要輸出任何 JSON 以外的文字（不要有說明、前後言、markdown 代碼塊符號）。
4. 如果「處理說明」為空或資訊不足，各欄位填入 null 或空陣列，不要猜測。

【每筆物件 Schema】
{{
  "議題索引鍵": "原樣複製輸入的索引鍵，字串",
  "問題工件": ["工件列表，必須使用清單詞彙或同義詞映射。無則空陣列 []"],
  "加工問題": ["問題列表，必須使用清單詞彙或同義詞映射。無則空陣列 []"],
  "處理方式": "採取的處理措施，用條列文字（1. 2. 3. ...）。無則 null",
  "處理結果": {{
    "已解決": true 或 false 或 null（不明確時填 null）,
    "客戶接受": true 或 false 或 null（未提及時填 null）
  }},
  "後續追蹤": "問題未完全解決時的後續計畫或待辦事項。無則 null",
  "未解決原因": "問題未被解決的原因；若是因功能不到位，請具體說明是哪個功能。無則 null",
  "_classification_status": {{
    "加工問題_status": "known_tier1 | known_tier2 | known_synonym | new_term_observed | low_frequency | deferred",
    "問題工件_status": "known_tier1 | known_tier2 | known_synonym | new_term_observed | low_frequency | deferred"
  }}
}}

【_classification_status 欄位說明】
- known_tier1: Tier 1 清單內（高優先詞彙）
- known_tier2: Tier 2 清單內（補充詞彙）
- known_synonym: 同義詞已自動映射到 canonical
- new_term_observed: 新詞彙（首次出現）
- low_frequency: 新詞彙（第二次出現）
- deferred: 新詞彙（≥3 次出現，待月底 PM 審核）

【輸入資料】
"""

_RECORD_TEMPLATE = """\
--- 第 {idx} 筆 ---
議題索引鍵: {key}
摘要: {summary}
處理說明:
{description}
"""


def build_classification_prompt(
    records: List[Dict], 
    batch_index: int, 
    year_month: str,
    classifier: ControlledListClassifier = None
) -> str:
    """
    生成具有受控清單分類的 AI Prompt。
    
    Args:
        records: CRM 記錄列表
        batch_index: 批次編號（如 1, 2, 3...）
        year_month: "2026-05" 格式
        classifier: ControlledListClassifier 實例（可選，用於顯示受控清單摘要）
    
    Returns:
        完整的 prompt 文字
    """
    n = len(records)
    header = _SYSTEM_INSTRUCTION_WITH_CLASSIFICATION.format(n=n)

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
        f"# 重要：務必為每筆記錄的 _classification_status 填正確的狀態值。\n"
    )

    return header + "\n".join(body_parts) + footer


def build_agent_task_with_classification(
    year_month: str,
    batch_count: int,
    prompt_files: List[str],
    response_files: List[str],
) -> str:
    """
    產生整合分類功能的 Copilot Agent 任務說明。
    """
    prompt_list = "\n".join(f"- data/raw/{f}" for f in prompt_files)
    response_list = "\n".join(f"- data/raw/{f}" for f in response_files)

    return f"""\
# CRM 分析任務（含受控清單分類）- {year_month}

## 任務說明

請依序讀取以下 {batch_count} 個 prompt 檔案，對每個檔案中的 CNC CRM 記錄進行分析。
**本次新增：受控清單分類與新詞追蹤功能。**

### 分類重點
1. **優先使用受控清單詞彙** - 將自由文本的加工問題和工件分類到官方清單
2. **同義詞自動映射** - 例如「竖纹」自動轉為「豎紋」
3. **新詞追蹤** - 如果遇到清單外詞彙，記錄出現次數，≥3 次則標記為 "deferred"
4. **填入 _classification_status** - 每筆必填，用於後續審計

### Prompt 檔案清單
{prompt_list}

### 回應檔案清單（您將結果寫入這些檔案）
{response_list}

### 流程
1. 打開第一個 prompt 檔案：{prompt_files[0]}
2. 複製內容，貼入 Copilot Chat（Ctrl+Shift+I）
3. 等待 AI 分析完成
4. 複製 JSON 結果，保存到對應的 response 檔案：{response_files[0]}
5. 重複步驟 1-4，直到處理完所有批次

### 驗證清單
- [ ] 每筆記錄都有 _classification_status 欄位
- [ ] 加工問題和工件都使用清單詞彙（或映射後的同義詞）
- [ ] JSON 格式合法（可用 https://jsonlint.com/ 驗證）
- [ ] 筆數與 prompt 中的輸入數量相符

---
祝分析順利！有任何問題請咨詢 PM。
"""


def post_process_classification_result(
    response_records: List[Dict],
    classifier: ControlledListClassifier
) -> tuple[List[Dict], Dict]:
    """
    對 AI 回應進行後處理：
    1. 驗證 _classification_status
    2. 補充缺失的分類狀態
    3. 生成審計統計
    
    Args:
        response_records: AI 回應的記錄列表
        classifier: ControlledListClassifier 實例
    
    Returns:
        (更正後的記錄列表, 審計報告)
    """
    processed_records = []
    audit_stats = {
        "total_records": len(response_records),
        "records_with_classification_status": 0,
        "records_missing_classification_status": 0,
        "classification_status_distribution": {
            "known_tier1": 0,
            "known_tier2": 0,
            "known_synonym": 0,
            "new_term_observed": 0,
            "low_frequency": 0,
            "deferred": 0,
            "unknown": 0
        }
    }
    
    for record in response_records:
        record_copy = record.copy()
        
        # 檢查是否有 _classification_status
        if "_classification_status" in record_copy:
            audit_stats["records_with_classification_status"] += 1
            status = record_copy["_classification_status"].get("加工問題_status", "unknown")
            audit_stats["classification_status_distribution"][status] = \
                audit_stats["classification_status_distribution"].get(status, 0) + 1
        else:
            audit_stats["records_missing_classification_status"] += 1
            # 自動補充：根據詞彙進行分類
            problems = record_copy.get("加工問題", [])
            artifacts = record_copy.get("問題工件", [])
            
            problem_status = "unknown"
            artifact_status = "unknown"
            
            if problems:
                _, problem_status = classifier.classify_problem(problems[0])
            if artifacts:
                _, artifact_status = classifier.classify_artifact(artifacts[0])
            
            record_copy["_classification_status"] = {
                "加工問題_status": problem_status,
                "問題工件_status": artifact_status,
                "auto_generated": True  # 標記為自動補充
            }
        
        processed_records.append(record_copy)
    
    return processed_records, audit_stats
