# 🎯 CNC CRM 受控清單分類系統 - 完整實施指南

**版本**: 1.0  
**日期**: 2026-05-05  
**狀態**: ✅ 系統部署完成

---

## 📌 概述

本系統為 CNC CRM Analyzer 引入**受控清單分類機制**，規範「加工問題」與「問題工件」的詞彙使用，降低數據碎片化，提升報表準確度。

### 核心特性

1. **Tier 1 + Tier 2 受控清單** - 共 44 個規範詞彙
2. **自動同義詞映射** - 簡化/繁體、地區變體統一
3. **新詞頻次追蹤** - 月內自動累計，≥3 次標記待審核
4. **分類狀態標籤** - 每筆記錄的分類來源透明追蹤
5. **審計日誌生成** - JSON + Markdown 雙格式報告

---

## 📁 系統架構

### 核心模組

| 模組 | 位置 | 功能 |
|------|------|------|
| **ControlledListClassifier** | `utils/taxonomy_classifier.py` | 詞彙分類與狀態判定 |
| **ClassificationPromptGenerator** | `generate_classified_prompts.py` | 批量生成分類 Prompt |
| **ClassificationAuditor** | `utils/classification_auditor.py` | 回應驗證與審計 |
| **prompts_with_taxonomy** | `ai_pipeline/prompts_with_taxonomy.py` | 分類感知的 Prompt 生成 |

### 輔助文件

```
data/
├── raw/
│   ├── prompt_YYYY-MM_batchNNN.txt          # AI Prompt（含分類清單）
│   ├── response_YYYY-MM_batchNNN.txt        # AI 回應（含 _classification_status）
│   ├── CONTROLLED_LIST_YYYY-MM.md           # 月份清單參考
│   └── classification_metadata_YYYY-MM.json # 元數據與頻次預覽
│
├── processed/
│   └── YYYY-MM_processed.json               # 最終規範化結果
│
└── taxonomy/
    ├── problem_taxonomy.json                # 加工問題清單
    ├── artifact_taxonomy.json               # 問題工件清單
    ├── synonyms.json                        # 同義詞映射表
    ├── classification_audit_YYYY-MM.json    # 審計報告（JSON）
    └── classification_audit_YYYY-MM.md      # 審計報告（Markdown）
```

---

## 🚀 快速開始 - 三步工作流

### 步驟 1: 生成分類 Prompt

```bash
python generate_classified_prompts.py 2026-03
# 或（未來月份）
python generate_classified_prompts.py 2026-05
```

**輸出**:
- ✓ 10 個 `prompt_2026-03_batchXXX.txt`（含受控清單與分類規則）
- ✓ `CONTROLLED_LIST_2026-03.md`（人類參考文檔）
- ✓ `classification_metadata_2026-03.json`（元數據）

### 步驟 2: 複製 Prompt → 取得 AI 回應

1. **打開第一個 Prompt**
   ```
   data/raw/prompt_2026-03_batch001.txt
   ```

2. **複製內容到 Copilot Chat**
   ```
   Ctrl+Shift+I  # 開啟 Copilot Chat
   Ctrl+A        # 全選 prompt 文本
   Ctrl+C        # 複製
   Ctrl+V        # 粘貼到 Chat
   ```

3. **等待 AI 分析完成**（通常 30-60 秒）

4. **複製 JSON 結果**
   - 在 Chat 中點擊「Copy」或 `Ctrl+C`
   - **重要**: 複製的必須是純 JSON 陣列，不含其他文字

5. **保存回應**
   ```
   data/raw/response_2026-03_batch001.txt
   # 粘貼 JSON 內容並保存
   ```

6. **重複步驟 1-5**，直到處理完 batch010

### 步驟 3: 驗證 & 審計

```bash
# （待實現）執行審計驗證
python validate_classification_responses.py 2026-03

# 生成審計報告
# → data/taxonomy/classification_audit_2026-03.json
# → data/taxonomy/classification_audit_2026-03.md
```

---

## 📋 受控清單詳解

### Tier 1 - 高優先（11 個加工問題）

| 詞彙 | 描述 | 同義詞 |
|------|------|--------|
| **豎紋** | 垂直方向的規則/不規則紋路 | 竪紋、竖纹、不規律豎紋 |
| **尺寸不良** | 超出公差範圍的尺寸 | 尺寸異常、尺寸偏差、超差 |
| **過切** | 刀具深度過深導致的過度切削 | — |
| **換向紋** | X/Y/Z 軸換向時留下的紋路 | 换向纹、換向痕、換向NG |
| **振動** | 機台或刀具的振動/共振現象 | 震動、共振 |
| **拉絲紋** | 進給方向產生的連續拖曳紋路 | 拉丝纹 |
| **拐角刀痕** | 圓弧與直線交接處的缺陷 | 拐角現象、尖角現象 |
| **撞刀** | 刀具與工件或機台碰撞 | — |
| **圓弧紋路** | 旋轉進給產生的弧形紋路 | — |
| **圈紋** | 環形紋路缺陷 | 圈纹、圈印、底面圈紋 |
| **刀紋** | 刀具進給留下的明顯紋路 | 过深刀紋、刀纹 |

### Tier 1 - 高優先（11 個問題工件）

| 詞彙 | 描述 | 同義詞 |
|------|------|--------|
| **工件** | 籠統但高頻的工件稱呼 | 工件表面 |
| **S件** | 五軸標準樣件/測試件 | S样件、S件侧面 |
| **主軸** | 機台主軸系統 | — |
| **機台** | CNC 加工機台 | — |
| **A軸** | 五軸 A 旋轉軸 | — |
| **Z軸** | 垂直軸（高度軸） | — |
| **導套** | 刀具導引套 | — |
| **平面** | 平面加工面 | 平面圈紋 |
| **球面** | 球形加工表面 | — |
| **圓弧產品** | 圓弧型工件 | — |
| **夾治具** | 夾持和定位工具 | — |

### Tier 2 - 補充（11 個加工問題 + 11 個工件）

**加工問題**: 光潔度不良、精度不良、台階刀痕、均勻性不良、座標異常、聯動誤差、攻牙異常、主軸異響、主軸跳動、效率不足、刀具損耗

**問題工件**: 方件、孔位、刀具、底面、工作台面、模具、X軸、Y軸、葉輪、齒輪、轉台

---

## 🔄 分類規則詳解

### 規則流程

```
輸入詞彙
    ↓
[檢查 Tier 1 清單] → 是 → "known_tier1"
    ↓
[檢查 Tier 2 清單] → 是 → "known_tier2"
    ↓
[檢查同義詞映射] → 是 → "known_synonym" + 映射到 canonical
    ↓
[新詞 - 本月頻次] → 1 次 → "new_term_observed"
                    → 2 次 → "low_frequency"
                    → ≥3 次 → "deferred"（標記待審核）
```

### 狀態詳解

| 狀態 | 含義 | 動作 |
|------|------|------|
| **known_tier1** | 在 Tier 1 清單內 | ✅ 直接通過，無需改動 |
| **known_tier2** | 在 Tier 2 清單內 | ✅ 通過，標記為補充詞彙 |
| **known_synonym** | 同義詞已自動映射 | ✅ 自動轉換為 canonical，無損失 |
| **new_term_observed** | 新詞首次出現 | ⚠️ 記錄，繼續觀察 |
| **low_frequency** | 新詞第二次出現 | ⚠️ 進入觀察池，可能升級為 deferred |
| **deferred** | 新詞≥3 次出現 | 🔴 **待月底 PM 審核**，決定是否納入清單 |

---

## 📊 分類狀態輸出範例

### 例子 1: Tier 1 精確匹配

```json
{
  "議題索引鍵": "CRM-001",
  "加工問題": ["豎紋"],
  "問題工件": ["S件"],
  "處理方式": "1. 更換刀具\n2. 調整進給速度",
  "處理結果": {"已解決": true, "客戶接受": true},
  "後續追蹤": null,
  "未解決原因": null,
  "_classification_status": {
    "加工問題_status": "known_tier1",
    "問題工件_status": "known_tier1"
  }
}
```

### 例子 2: 同義詞自動映射

```json
{
  "議題索引鍵": "CRM-002",
  "加工問題": ["竖纹"],      // ← AI 自動改為豎紋
  "問題工件": ["S样件"],     // ← AI 自動改為S件
  "處理方式": "...",
  "處理結果": {"已解決": false, "客戶接受": null},
  "後續追蹤": "等待新刀具到貨",
  "未解決原因": null,
  "_classification_status": {
    "加工問題_status": "known_synonym",
    "問題工件_status": "known_synonym"
  }
}
```

### 例子 3: 新詞（首次）

```json
{
  "議題索引鍵": "CRM-003",
  "加工問題": ["象限紋"],      // ← 清單外新詞
  "問題工件": ["銅工小圓弧"], // ← 清單外新詞
  "處理方式": "調查根本原因",
  "處理結果": {"已解決": null, "客戶接受": null},
  "後續追蹤": "等待進一步信息",
  "未解決原因": "尚未確定原因",
  "_classification_status": {
    "加工問題_status": "new_term_observed",
    "問題工件_status": "new_term_observed"
  }
}
```

### 例子 4: 新詞（≥3 次 - 待審核）

```json
{
  "議題索引鍵": "CRM-005",
  "加工問題": ["斜向紋"],
  "問題工件": ["工件"],
  "處理方式": "...",
  "處理結果": {...},
  "後續追蹤": null,
  "未解決原因": null,
  "_classification_status": {
    "加工問題_status": "deferred",      // ← 標記為待審核
    "問題工件_status": "known_tier1"
  }
}
```

---

## ✅ AI 回應驗證清單

在複製 AI 回應前，請檢查：

- [ ] **JSON 格式合法** 
  - [ ] 以 `[` 開頭，`]` 結尾
  - [ ] 所有字符串都用雙引號
  - [ ] 沒有結尾逗號
  - 驗證工具: https://jsonlint.com/

- [ ] **筆數符合**
  - [ ] 記錄數 = Prompt 中的輸入筆數（通常 15）

- [ ] **欄位完整**
  - [ ] 所有 7 個必要欄位都存在
  - [ ] 每筆記錄都有 `_classification_status`

- [ ] **詞彙規範**
  - [ ] 加工問題只使用清單詞彙（或已映射的同義詞）
  - [ ] 問題工件只使用清單詞彙（或已映射的同義詞）

- [ ] **狀態合理**
  - [ ] `加工問題_status` 和 `問題工件_status` 都是有效值
  - [ ] 有效值: known_tier1, known_tier2, known_synonym, new_term_observed, low_frequency, deferred

---

## 📈 審計報告閱讀指南

### JSON 格式審計報告 (`classification_audit_YYYY-MM.json`)

```json
{
  "month_year": "2026-03",
  "audit_timestamp": "2026-05-05T...",
  "summary": {
    "total_records": 146,
    "classification_status_distribution": {
      "known_tier1": 95,
      "known_synonym": 32,
      "new_term_observed": 15,
      "low_frequency": 3,
      "deferred": 1
    },
    "deferred_for_review": {
      "problems": ["象限紋"],           // 待 PM 審核的新詞
      "artifacts": ["銅工小圓弧"]
    }
  }
}
```

### Markdown 格式審計報告 (`classification_audit_YYYY-MM.md`)

人類可讀的報告，包含：
- 統計表
- 分類分布圖表
- 待審核詞彙清單（可直接打勾確認）

---

## 🔐 禁止事項

❌ **不要**:
1. 創造清單外新詞彙（應標記為 new_term 讓系統追蹤）
2. 分拆複合詞（「堵轉/警報」要保持完整）
3. 誤合併不同概念（「豎紋」≠「拉絲紋」）
4. 手動改動詞彙（同義詞由系統自動映射）
5. 跳過 `_classification_status` 欄位

✅ **要**:
1. 使用 Tier 1/2 清單詞彙優先
2. 遇到同義詞，報告原始詞，系統會映射
3. 遇到無法判斷的情況，填 `null` 或 `[]` 空陣列
4. 確保每筆記錄的分類狀態清晰

---

## 🛠️ 故障排除

### 問題: 生成 Prompt 時出錯

```bash
# 檢查 CSV 檔案存在
ls data/raw/2026-03_CRM.csv

# 檢查 Python 環境
python --version  # 應為 3.11+

# 重新運行
python generate_classified_prompts.py 2026-03 --verbose
```

### 問題: AI 忘記包含 `_classification_status`

**解決方案**: 
1. 複製 response 中的 JSON 部分
2. 運行 auto-correct 腳本（待實現）
3. 或手動補充缺失的欄位

### 問題: 某個詞彙反覆出現，想立即加入清單

**流程**:
1. 等該月結束，統計器會自動標記為 `deferred`（≥3 次）
2. 提交給 PM 審核
3. PM 決定是否納入下個月的清單

---

## 📞 常見問題

**Q: 如果無法判斷加工問題或工件？**  
A: 根據摘要推斷；若仍無法判斷，填 `null` 或 `[]` 空陣列，不要猜測。AI 會附註 `_classification_status: unknown`。

**Q: 新詞太合理，能直接加入嗎？**  
A: 不行。必須等該月出現 ≥3 次，系統才會給 PM 審核。這是品質控制。

**Q: 同義詞需要我手動映射嗎？**  
A: 不用。系統會自動映射。你只需寫出「清單詞彙」或「新詞」即可。AI 會標記為 `known_synonym`。

**Q: 可以修改控制列表嗎？**  
A: Tier 1/2 清單由系統維護。要修改，聯絡 PM。下個月會更新。

---

## 📚 相關文檔

| 文檔 | 用途 |
|------|------|
| [README.md](README.md) | 項目總覽 |
| [QUICKSTART.md](QUICKSTART.md) | 最短操作路徑 |
| [AGENT_WORKFLOW.md](AGENT_WORKFLOW.md) | Agent 交互詳解 |
| `data/raw/CONTROLLED_LIST_YYYY-MM.md` | 當月清單參考 |
| `data/taxonomy/classification_audit_YYYY-MM.md` | 審計報告 |

---

## 🎓 下一步

1. **本月（2026-03）**: 
   - [ ] 運行 `python generate_classified_prompts.py 2026-03` ✓ 完成
   - [ ] 複製 10 個 prompt，取得 AI 回應
   - [ ] 保存到對應 response 檔案
   - [ ] 運行審計驗證

2. **未來月份**:
   - [ ] 新月份的 CSV 到達時，運行相同流程
   - [ ] 審計報告會自動生成新詞列表
   - [ ] PM 月底審核待審核詞彙
   - [ ] 確認後納入下月清單

3. **持續優化**:
   - [ ] 監控新詞趨勢
   - [ ] 定期更新同義詞映射
   - [ ] 收集使用反饋

---

**祝分類順利！** 🎉

如有問題，請聯絡項目經理（PM）。

---

**版本歷史**

| 版本 | 日期 | 更新 |
|------|------|------|
| 1.0 | 2026-05-05 | 初始發布，支援 2026-03 及後續月份 |

