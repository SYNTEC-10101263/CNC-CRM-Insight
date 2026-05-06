# CNC CRM 受控清單流程改造 - 程式碼修改清單

**日期**: 2026-05-05  
**狀態**: 準備就緒  
**估計工時**: ~3-4 小時（含測試）  

---

## 📋 修改清單概覽

| # | 檔案 | 修改項目 | 優先級 | 難度 |
|---|------|---------|--------|------|
| 1 | `config/settings.py` | 加入 TAXONOMY 設定旗標 | HIGH | ⭐ |
| 2 | `ai_pipeline/prompts.py` | 注入清單規則到系統指令 | HIGH | ⭐⭐ |
| 3 | `ai_pipeline/parser.py` | 加入 taxonomy 驗證與正規化 | HIGH | ⭐⭐⭐ |
| 4 | `ai_pipeline/processor.py` | finalize 時寫入 *_norm 欄位與審計 | HIGH | ⭐⭐⭐ |
| 5 | `local_analysis/problem_analysis.py` | 改用正規化欄位做聚合 | MEDIUM | ⭐⭐ |
| 6 | `utils/taxonomy.py` | （新檔）載入器模組 | HIGH | ⭐ |

---

## 🔧 詳細修改步驟

### **1️⃣ config/settings.py** - 加入 TAXONOMY 設定

**修改位置**: 第 ~20 行（BATCH_SIZE 後面）

**新增代碼**：
```python
# ── Taxonomy 設定 ────────────────────────────────────────────
TAXONOMY_ENABLED = True                                    # 啟用受控清單
TAXONOMY_DIR = BASE_DIR / "data" / "taxonomy"             # 清單目錄
TAXONOMY_AUDIT_ENABLED = True                             # 啟用審計記錄
TAXONOMY_AUDIT_FILE = BASE_DIR / "data" / "taxonomy_audit.json"

# Tier 晉升門檻
TAXONOMY_NEW_TERM_THRESHOLD = 3                           # 新詞 ≥3 次才列候選（中門檻）
TAXONOMY_NEW_LABEL_RATE_THRESHOLD = 0.15                  # 新詞率 ≤15% 目標
```

**完整修改範圍**：
```python
# ── 批次設定 ──────────────────────────────────────────────────
# 每個 prompt 檔包含幾筆記錄（建議 10~20，避免 AI 輸出超出 context）
BATCH_SIZE = 15

# ── 處理說明最小長度：低於此值視為空白，不送 AI 分析 ──────────
MIN_DESCRIPTION_LEN = 10

# ── Taxonomy 設定 ────────────────────────────────────────────
TAXONOMY_ENABLED = True
TAXONOMY_DIR = BASE_DIR / "data" / "taxonomy"
TAXONOMY_AUDIT_ENABLED = True
TAXONOMY_AUDIT_FILE = BASE_DIR / "data" / "taxonomy_audit.json"
TAXONOMY_NEW_TERM_THRESHOLD = 3
TAXONOMY_NEW_LABEL_RATE_THRESHOLD = 0.15

# ── 歷史彙總檔名（需先拆分為單月才能處理）────────────────────
HISTORICAL_FILE = "202501-2026-03_CRM.csv"
```

---

### **2️⃣ ai_pipeline/prompts.py** - 注入清單規則

**修改位置**: `_SYSTEM_INSTRUCTION` 第 ~13-30 行

**修改策略**: 在原有 Schema 說明後、輸入資料前，加入「優先用清單」的提示

**插入點**（在 `【輸入資料】` 前）：
```python
_SYSTEM_INSTRUCTION = """\
你是一位 CNC 加工問題 CRM 分析助手。
以下有 {n} 筆 CRM 記錄，每筆包含「議題索引鍵」、「摘要」與「處理說明」。
請逐筆分析「處理說明」，提取結構化資訊。

【輸出規則】
1. 必須輸出一個合法的 JSON 陣列，長度與輸入筆數完全相同（{n} 個物件）。
2. 陣列中每個物件嚴格遵守下方 Schema。
3. 不要輸出任何 JSON 以外的文字（不要有說明、前後言、markdown 代碼塊符號）。
4. 如果「處理說明」為空或資訊不足，各欄位填入 null 或空陣列，不要猜測。

【分類優先順序】⭐ 新增部分開始
對「問題工件」和「加工問題」進行分類時，優先參考下列標準詞彙：

高優先級（Tier 1）問題工件：S件、主軸、機台、工件、平面、底面、A軸、Z軸、導套、夾治具
高優先級（Tier 1）加工問題：豎紋、尺寸不良、過切、換向紋、振動、拉絲紋、拐角刀痕、撞刀、圓弧紋路、圈紋、刀紋

如果實際詞彙不完全符合上列，嘗試映射：
  - 簡繁變體（竖纹 → 豎紋、圈纹 → 圈紋）
  - 同義詞（尺寸異常、尺寸超差 → 尺寸不良）
  - 相近描述（加工時間過久 → 效率不足）

【處理新詞的原則】
若遇到清單未涵蓋的詞彙：
  1. 確認無映射規則後，直接使用該新詞
  2. 新詞會被系統自動記錄，待該月出現 ≥3 次時，系統才會列為候選
  3. 無需擔心新詞會被拒絕，系統全部通過；月底會有人工審核
⭐ 新增部分結束

【每筆物件 Schema】
{{
  "議題索引鍵": "原樣複製輸入的索引鍵，字串",
  "問題工件": ["出現問題的工件，例如：S件、模具、底面、工作台面、夾治具。優先用上述 Tier 1 詞彙。無則空陣列 []"],
  "加工問題": ["具體加工問題類型，例如：豎紋、尺寸不良、過切、換向紋、振動。優先用上述 Tier 1 詞彙。無則空陣列 []"],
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
```

---

### **3️⃣ ai_pipeline/parser.py** - 加入 taxonomy 驗證與正規化

**修改位置**: `_validate_record()` 函式（第 ~37 行後）

**新增：在 import 區加入**
```python
from config.settings import TAXONOMY_ENABLED
from utils.taxonomy import get_taxonomy_loader, get_taxonomy_auditor
```

**修改 `_validate_record()` 函式**：
```python
def _validate_record(record: dict, idx: int, year_month: str = "") -> List[str]:
    """檢查單筆回傳物件的欄位完整性，回傳警告清單。"""
    warnings = []
    missing = _REQUIRED_KEYS - set(record.keys())
    if missing:
        warnings.append(f"  第{idx}筆 缺少欄位: {missing}")
    
    result = record.get("處理結果")
    if result is not None and isinstance(result, dict):
        missing_r = _RESULT_KEYS - set(result.keys())
        if missing_r:
            warnings.append(f"  第{idx}筆 處理結果缺少欄位: {missing_r}")
    
    # 新增：Taxonomy 驗證 ─────────────────────────────
    if TAXONOMY_ENABLED:
        try:
            taxonomy = get_taxonomy_loader()
            auditor = get_taxonomy_auditor()
            
            # 驗證問題工件
            artifacts = record.get("問題工件", [])
            if isinstance(artifacts, list):
                for artifact in artifacts:
                    if artifact:
                        _, is_known = taxonomy.normalize_artifact(artifact)
                        if not is_known:
                            auditor.record_unknown_artifact(artifact, record.get("議題索引鍵", ""), year_month)
                            warnings.append(f"  第{idx}筆 未知工件: {artifact}")
            
            # 驗證加工問題
            problems = record.get("加工問題", [])
            if isinstance(problems, list):
                for problem in problems:
                    if problem:
                        _, is_known = taxonomy.normalize_problem(problem)
                        if not is_known:
                            auditor.record_unknown_problem(problem, record.get("議題索引鍵", ""), year_month)
                            warnings.append(f"  第{idx}筆 未知加工問題: {problem}")
        except Exception as e:
            warnings.append(f"  第{idx}筆 Taxonomy 驗證失敗: {e}")
    # 新增：Taxonomy 驗證 結束 ──────────────────────
    
    return warnings


def parse_response_file(response_path: Path, source_name: str = "", year_month: str = "") -> Tuple[List[Dict], List[str]]:
    """
    讀取 response 檔，解析並驗證 JSON。
    year_month: 用於 taxonomy 審計（格式：YYYY-MM）
    """
    label = source_name or response_path.name
    text = response_path.read_text(encoding="utf-8-sig")

    try:
        json_str = _extract_json_array(text)
    except ValueError as e:
        raise ValueError(f"{label}: {e}") from e

    try:
        records = json.loads(json_str)
    except json.JSONDecodeError as e:
        raise ValueError(f"{label}: JSON 解析失敗: {e}  片段: {json_str[:200]}")

    if not isinstance(records, list):
        raise ValueError(f"{label}: AI 回傳的不是 JSON 陣列")

    all_warnings = []
    for i, rec in enumerate(records, start=1):
        all_warnings.extend(_validate_record(rec, i, year_month))

    return records, all_warnings
```

---

### **4️⃣ ai_pipeline/processor.py** - finalize_month 加入正規化邏輯

**修改位置**: `finalize_month()` 函式中的「合併原始欄位 + AI 分析結果」部分（第 ~280-300 行）

**新增：在 import 區加入**
```python
from config.settings import TAXONOMY_ENABLED
from utils.taxonomy import get_taxonomy_loader, get_taxonomy_auditor
```

**修改合併邏輯**（在 `for rec in raw_records` 迴圈內）：
```python
    # 解析所有 response（驗證已通過，不再 try/except）
    all_ai_results: Dict[str, Dict] = {}
    year_month = _extract_year_month(csv_filename)
    
    for batch_idx in range(1, batch_count + 1):
        resp_path = RAW_DIR / _response_filename(year_month, batch_idx)
        # 修改：傳入 year_month 供審計
        ai_records, _ = parse_response_file(resp_path, source_name=resp_path.name, year_month=year_month)
        for ai_rec in ai_records:
            key = ai_rec.get("議題索引鍵", "")
            if key:
                all_ai_results[key] = ai_rec

    # 合併原始欄位 + AI 分析結果
    merged = []
    taxonomy = get_taxonomy_loader() if TAXONOMY_ENABLED else None
    
    for rec in raw_records:
        key = rec["議題索引鍵"]
        ai_data = all_ai_results.get(key)
        third_cats = [
            v for k, v in sorted(rec.items())
            if k.startswith("研發三階分類_") and v
        ]
        
        # 新增：正規化邏輯 ──────────────────────────────
        artifacts = ai_data.get("問題工件", []) if ai_data else []
        artifacts_norm = []
        if taxonomy and isinstance(artifacts, list):
            for art in artifacts:
                norm_art, _ = taxonomy.normalize_artifact(art)
                artifacts_norm.append(norm_art)
        else:
            artifacts_norm = artifacts
        
        problems = ai_data.get("加工問題", []) if ai_data else []
        problems_norm = []
        if taxonomy and isinstance(problems, list):
            for prob in problems:
                norm_prob, _ = taxonomy.normalize_problem(prob)
                problems_norm.append(norm_prob)
        else:
            problems_norm = problems
        # 新增：正規化邏輯 結束 ──────────────────────
        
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
                # 新增：正規化欄位
                "問題工件_norm": artifacts_norm,
                "加工問題_norm": problems_norm,
            },
        })
    
    # 新增：審計儲存 ─────────────────────────────────────
    if TAXONOMY_ENABLED and config.TAXONOMY_AUDIT_ENABLED:
        auditor = get_taxonomy_auditor()
        norm_rate = sum(1 for r in merged if r["ai_分析"].get("問題工件_norm") or r["ai_分析"].get("加工問題_norm")) / len(merged) if merged else 0
        new_label_count = sum(
            len([p for p in r["ai_分析"].get("加工問題", []) if p not in (r["ai_分析"].get("加工問題_norm", []) or [])])
            for r in merged
        )
        new_label_rate = new_label_count / sum(len(r["ai_分析"].get("加工問題", [])) for r in merged) if merged else 0
        auditor.save_audit(year_month, norm_rate, new_label_rate)
    # 新增：審計儲存 結束 ────────────────────────────
```

---

### **5️⃣ local_analysis/problem_analysis.py** - 改用正規化欄位

**修改位置**: `_flatten()` 函式（第 ~36 行）

**修改策略**: 優先用 `*_norm` 欄位，沒有則回退原欄位

**修改代碼**：
```python
def _flatten(records: List[Dict]) -> List[Dict]:
    """將每筆記錄的多值欄位展開為多行。優先使用正規化欄位。"""
    rows = []
    for rec in records:
        ai = rec.get("ai_分析") or {}
        一階 = rec.get("研發一階分類", "(未分類)") or "(未分類)"
        
        # 優先用正規化欄位，沒有則回退原欄位
        工件_list = ai.get("問題工件_norm") or ai.get("問題工件") or ["(未提及)"]
        問題_list = ai.get("加工問題_norm") or ai.get("加工問題") or ["(未提及)"]
        
        缺口_list = _extract_feature_gap(ai.get("未解決原因")) or ["(無/已解決)"]
        已解決 = (ai.get("處理結果") or {}).get("已解決")

        for 工件 in 工件_list:
            for 問題 in 問題_list:
                for 缺口 in 缺口_list:
                    rows.append({
                        "研發一階分類":    一階,
                        "加工工件":        工件 or "(未提及)",
                        "加工問題":        問題 or "(未提及)",
                        "功能缺口":        缺口,
                        "已解決":          已解決,
                        "year_month":      f"{rec.get('year', '?')}-{rec.get('month', 0):02d}",
                    })
    return rows
```

---

### **6️⃣ utils/taxonomy.py** - （已建立）

✅ 此檔案已在前面步驟建立，無需修改。

---

## 🧪 測試檢查清單

### **Phase 1: 單元測試**
- [ ] `utils/taxonomy.py` 能正確載入 JSON 清單
- [ ] `normalize_problem()` 與 `normalize_artifact()` 正確映射
- [ ] `TaxonomyAuditor` 能正確記錄未知詞

### **Phase 2: 整合測試**
- [ ] `prompts.py` 的系統指令含清單規則
- [ ] `parser.py` 驗證時能標記未知詞
- [ ] `processor.py` finalize 時寫入 `*_norm` 欄位
- [ ] `problem_analysis.py` 能用 `*_norm` 做聚合

### **Phase 3: 端對端測試**
- [ ] 執行 `python process_with_agent.py --month 2026-05` 產生 prompt
- [ ] 人工準備小樣本 response（含已知詞、同義詞、新詞）
- [ ] 執行 `python main_ai_pipeline.py --finalize-report 2026-05`
- [ ] 檢查 `data/processed/2026-05_processed.json` 含 `*_norm` 欄位
- [ ] 檢查 `data/taxonomy_audit.json` 有新詞記錄

---

## 📌 重點提醒

1. **不要改動既有的 processed JSON**（歷史資料）；只在新 finalize 時附加新欄位
2. **taxonomy.py 的單例模式**能避免重複載入，節省效能
3. **審計檔會逐月累積**，月底可從 history 裡追蹤趨勢
4. **新詞映射是 optional** —— 若 taxonomy 不存在，系統仍可正常運作（降級模式）

---

## 🚀 上線步驟

1. **套用上述 6 個修改點**
2. **測試：單月小樣本** (`python process_with_agent.py --month 2026-05`)
3. **給 Agent 指定 prompt**：貼上 `data/raw/AGENT_CLASSIFICATION_GUIDE.md` 內容
4. **Agent 完成分析**後，執行 finalize
5. **檢查審計檔** `taxonomy_audit.json` 確認無誤
6. **下月開始正式運用** (2026-06 起)

---

**準備就緒！** 🎉
