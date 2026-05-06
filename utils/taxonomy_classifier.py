"""
taxonomy_classifier.py
受控清單分類模組：根據 Tier 1/2 清單對加工問題和工件進行分類。
追蹤新詞頻次，實現月份內自動狀態判定。
"""

import json
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from collections import defaultdict
from datetime import datetime

BASE_DIR = Path(__file__).parent.parent
TAXONOMY_DIR = BASE_DIR / "data" / "taxonomy"


class ControlledListClassifier:
    """根據受控清單進行分類，支援新詞頻次追蹤"""
    
    # Tier 1 加工問題清單（高優先）
    TIER1_PROBLEMS = {
        "豎紋",       # 含竪紋、竖纹變體
        "尺寸不良",   # 含尺寸異常、超差等
        "過切",
        "換向紋",
        "振動",       # 含震動、共振
        "拉絲紋",
        "拐角刀痕",
        "撞刀",
        "圓弧紋路",
        "圈紋",
        "刀紋"
    }
    
    # Tier 1 問題工件清單（高優先）
    TIER1_ARTIFACTS = {
        "工件",       # 籠統但高頻
        "S件",
        "主軸",
        "機台",
        "A軸",
        "Z軸",
        "導套",
        "平面",
        "球面",
        "圓弧產品",
        "夾治具"
    }
    
    # Tier 2 補充詞彙 - 加工問題
    TIER2_PROBLEMS = {
        "光潔度不良",
        "精度不良",
        "台階刀痕",
        "均勻性不良",
        "座標異常",
        "聯動誤差",
        "攻牙異常",
        "主軸異響",
        "主軸跳動",
        "效率不足",
        "刀具損耗"
    }
    
    # Tier 2 補充詞彙 - 問題工件
    TIER2_ARTIFACTS = {
        "方件",
        "孔位",
        "刀具",
        "底面",
        "工作台面",
        "模具",
        "X軸",
        "Y軸",
        "葉輪",
        "齒輪",
        "轉台"
    }
    
    # 同義詞映射 - 簡化/繁體統一、地區變體等
    PROBLEM_SYNONYMS = {
        # 竪/豎/竖 統一為豎紋
        "竪紋": "豎紋",
        "竖纹": "豎紋",
        "不規律豎紋": "豎紋",
        "均勻豎紋": "豎紋",
        
        # 尺寸相關
        "尺寸異常": "尺寸不良",
        "尺寸偏差": "尺寸不良",
        "尺寸偶發不良": "尺寸不良",
        "超差": "尺寸不良",
        
        # 拉絲相關
        "拉丝纹": "拉絲紋",
        
        # 圈紋
        "圈纹": "圈紋",
        "圈印": "圈紋",
        "底面圈紋": "圈紋",
        
        # 換向
        "换向纹": "換向紋",
        "換向痕": "換向紋",
        "换向痕": "換向紋",
        "換向NG": "換向紋",
        "換向處紋路": "換向紋",
        "換向紋路": "換向紋",
        
        # 振動
        "震動": "振動",
        "共振": "振動",
        
        # 拐角
        "拐角現象": "拐角刀痕",
        "尖角現象": "拐角刀痕",
        
        # 刀具相關
        "過深刀紋": "刀紋",
        "刀纹": "刀紋",
    }
    
    ARTIFACT_SYNONYMS = {
        # S件相關
        "S样件": "S件",
        "S件侧面": "S件",
        
        # 工作台面 → 底面
        "工作台面": "底面",
        
        # 簡體化統一
        "铜件": "銅件",
        "銅件": "銅件",
    }
    
    def __init__(self, month_year: str = None):
        """
        初始化分類器
        month_year: "2026-05" 格式，用於追蹤本月新詞頻次
        """
        self.month_year = month_year or datetime.now().strftime("%Y-%m")
        self.new_term_frequency = defaultdict(lambda: {"problem": defaultdict(int), "artifact": defaultdict(int)})
        self.audit_path = TAXONOMY_DIR / f"classification_audit_{self.month_year}.json"
    
    def classify_problem(self, term: str) -> Tuple[str, str]:
        """
        分類單個加工問題詞彙
        回傳: (canonical_term, status)
        
        status 可能值:
        - known_tier1: Tier 1 清單內
        - known_tier2: Tier 2 清單內
        - known_synonym: 同義詞自動映射
        - new_term_observed: 新詞（首次）
        - low_frequency: 新詞（第 2 次）
        - deferred: 新詞（≥3 次，待月底審核）
        """
        if not term or not isinstance(term, str):
            return ("", "unknown")
        
        term = term.strip()
        
        # 嘗試同義詞映射
        if term in self.PROBLEM_SYNONYMS:
            canonical = self.PROBLEM_SYNONYMS[term]
            return (canonical, "known_synonym")
        
        # Tier 1 直接匹配
        if term in self.TIER1_PROBLEMS:
            return (term, "known_tier1")
        
        # Tier 2 直接匹配
        if term in self.TIER2_PROBLEMS:
            return (term, "known_tier2")
        
        # 新詞：追蹤頻次
        self.new_term_frequency[self.month_year]["problem"][term] += 1
        frequency = self.new_term_frequency[self.month_year]["problem"][term]
        
        if frequency == 1:
            return (term, "new_term_observed")
        elif frequency == 2:
            return (term, "low_frequency")
        else:  # >= 3
            return (term, "deferred")
    
    def classify_artifact(self, term: str) -> Tuple[str, str]:
        """
        分類單個問題工件詞彙
        回傳: (canonical_term, status)
        """
        if not term or not isinstance(term, str):
            return ("", "unknown")
        
        term = term.strip()
        
        # 嘗試同義詞映射
        if term in self.ARTIFACT_SYNONYMS:
            canonical = self.ARTIFACT_SYNONYMS[term]
            return (canonical, "known_synonym")
        
        # Tier 1 直接匹配
        if term in self.TIER1_ARTIFACTS:
            return (term, "known_tier1")
        
        # Tier 2 直接匹配
        if term in self.TIER2_ARTIFACTS:
            return (term, "known_tier2")
        
        # 新詞：追蹤頻次
        self.new_term_frequency[self.month_year]["artifact"][term] += 1
        frequency = self.new_term_frequency[self.month_year]["artifact"][term]
        
        if frequency == 1:
            return (term, "new_term_observed")
        elif frequency == 2:
            return (term, "low_frequency")
        else:  # >= 3
            return (term, "deferred")
    
    def classify_record(self, record: Dict) -> Dict:
        """
        對完整記錄進行分類
        輸入: {
            "議題索引鍵": "...",
            "加工問題": [...],  # 可能是列表或字符串
            "問題工件": [...],  # 可能是列表或字符串
            ...
        }
        
        輸出: 在原記錄基礎上添加 _classification_status 欄位
        """
        result = record.copy()
        
        # 確保問題和工件是列表
        problems = record.get("加工問題") or []
        artifacts = record.get("問題工件") or []
        
        if isinstance(problems, str):
            problems = [problems]
        if isinstance(artifacts, str):
            artifacts = [artifacts]
        
        # 分類問題
        classified_problems = []
        problem_statuses = []
        for problem in problems:
            if problem:
                canonical, status = self.classify_problem(problem)
                if canonical:
                    classified_problems.append(canonical)
                    problem_statuses.append(status)
        
        # 分類工件
        classified_artifacts = []
        artifact_statuses = []
        for artifact in artifacts:
            if artifact:
                canonical, status = self.classify_artifact(artifact)
                if canonical:
                    classified_artifacts.append(canonical)
                    artifact_statuses.append(status)
        
        # 更新記錄
        result["加工問題"] = classified_problems
        result["問題工件"] = classified_artifacts
        
        # 添加分類狀態
        result["_classification_status"] = {
            "加工問題_status": problem_statuses[0] if problem_statuses else "unknown",
            "問題工件_status": artifact_statuses[0] if artifact_statuses else "unknown",
            "加工問題_all_statuses": problem_statuses,
            "問題工件_all_statuses": artifact_statuses,
            "classified_at": datetime.now().isoformat(),
            "month_year": self.month_year
        }
        
        return result
    
    def get_audit_report(self) -> Dict:
        """
        生成審計報告，列出本月的新詞和頻次
        """
        report = {
            "month_year": self.month_year,
            "generated_at": datetime.now().isoformat(),
            "new_terms": {
                "problems": {},
                "artifacts": {}
            },
            "summary": {
                "total_new_problem_terms": 0,
                "total_new_artifact_terms": 0,
                "deferred_for_review_count": 0
            }
        }
        
        # 統計新詞
        for term, count in self.new_term_frequency[self.month_year]["problem"].items():
            if count == 1:
                status = "new_term_observed"
            elif count == 2:
                status = "low_frequency"
            else:
                status = "deferred"
            
            report["new_terms"]["problems"][term] = {
                "frequency": count,
                "status": status
            }
            report["summary"]["total_new_problem_terms"] += 1
            if status == "deferred":
                report["summary"]["deferred_for_review_count"] += 1
        
        for term, count in self.new_term_frequency[self.month_year]["artifact"].items():
            if count == 1:
                status = "new_term_observed"
            elif count == 2:
                status = "low_frequency"
            else:
                status = "deferred"
            
            report["new_terms"]["artifacts"][term] = {
                "frequency": count,
                "status": status
            }
            report["summary"]["total_new_artifact_terms"] += 1
            if status == "deferred":
                report["summary"]["deferred_for_review_count"] += 1
        
        return report
    
    def save_audit_report(self):
        """
        將審計報告保存為 JSON
        """
        report = self.get_audit_report()
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.audit_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        return self.audit_path
    
    def get_controlled_list_summary(self) -> Dict:
        """
        返回受控清單摘要
        """
        return {
            "tier1_problems": sorted(list(self.TIER1_PROBLEMS)),
            "tier1_artifacts": sorted(list(self.TIER1_ARTIFACTS)),
            "tier2_problems": sorted(list(self.TIER2_PROBLEMS)),
            "tier2_artifacts": sorted(list(self.TIER2_ARTIFACTS)),
            "problem_synonyms": self.PROBLEM_SYNONYMS,
            "artifact_synonyms": self.ARTIFACT_SYNONYMS
        }
