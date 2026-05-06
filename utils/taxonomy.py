"""
taxonomy.py
受控清單管理模組：加載問題工件與加工問題分類，提供正規化與審計功能。
"""
import json
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from collections import defaultdict

BASE_DIR = Path(__file__).parent.parent
TAXONOMY_DIR = BASE_DIR / "data" / "taxonomy"


class TaxonomyLoader:
    """載入並緩存 taxonomy JSON 檔案"""
    
    def __init__(self):
        self.problem_taxonomy = None
        self.artifact_taxonomy = None
        self.problem_synonyms = None
        self.artifact_synonyms = None
        self._load_all()
    
    def _load_all(self):
        """一次性載入所有 taxonomy 檔案"""
        try:
            problem_path = TAXONOMY_DIR / "problem_taxonomy.json"
            if problem_path.exists():
                with open(problem_path, 'r', encoding='utf-8') as f:
                    self.problem_taxonomy = json.load(f)
        except Exception as e:
            print(f"Warning: Failed to load problem_taxonomy.json: {e}")
        
        try:
            artifact_path = TAXONOMY_DIR / "artifact_taxonomy.json"
            if artifact_path.exists():
                with open(artifact_path, 'r', encoding='utf-8') as f:
                    self.artifact_taxonomy = json.load(f)
        except Exception as e:
            print(f"Warning: Failed to load artifact_taxonomy.json: {e}")
        
        try:
            synonyms_path = TAXONOMY_DIR / "synonyms.json"
            if synonyms_path.exists():
                with open(synonyms_path, 'r', encoding='utf-8') as f:
                    synmap = json.load(f)
                    self.problem_synonyms = synmap.get("problem_synonyms", {})
                    self.artifact_synonyms = synmap.get("artifact_synonyms", {})
        except Exception as e:
            print(f"Warning: Failed to load synonyms.json: {e}")
    
    def get_problem_canonical_forms(self) -> List[str]:
        """取得所有加工問題的 canonical 形式"""
        if not self.problem_taxonomy:
            return []
        forms = set()
        for category in self.problem_taxonomy.get("categories", {}).values():
            for item in category.get("items", []):
                forms.add(item.get("canonical", ""))
        return sorted(list(forms))
    
    def get_artifact_canonical_forms(self) -> List[str]:
        """取得所有問題工件的 canonical 形式"""
        if not self.artifact_taxonomy:
            return []
        forms = set()
        for category in self.artifact_taxonomy.get("categories", {}).values():
            for item in category.get("items", []):
                forms.add(item.get("canonical", ""))
        return sorted(list(forms))
    
    def normalize_problem(self, text: str) -> Tuple[str, bool]:
        """
        正規化加工問題詞彙。
        回傳 (canonical_form, is_known)
        is_known: True 表示在清單內或已映射；False 表示未知新詞
        """
        if not text:
            return ("", False)
        
        text = text.strip()
        
        # 嘗試同義詞映射
        if self.problem_synonyms and text in self.problem_synonyms:
            return (self.problem_synonyms[text], True)
        
        # 嘗試 canonical 直接匹配
        if self._is_canonical_problem(text):
            return (text, True)
        
        # 未知詞
        return (text, False)
    
    def normalize_artifact(self, text: str) -> Tuple[str, bool]:
        """
        正規化問題工件詞彙。
        回傳 (canonical_form, is_known)
        """
        if not text:
            return ("", False)
        
        text = text.strip()
        
        # 嘗試同義詞映射
        if self.artifact_synonyms and text in self.artifact_synonyms:
            return (self.artifact_synonyms[text], True)
        
        # 嘗試 canonical 直接匹配
        if self._is_canonical_artifact(text):
            return (text, True)
        
        # 未知詞
        return (text, False)
    
    def _is_canonical_problem(self, text: str) -> bool:
        """檢查是否為 canonical 加工問題形式"""
        canonical_forms = self.get_problem_canonical_forms()
        return text in canonical_forms
    
    def _is_canonical_artifact(self, text: str) -> bool:
        """檢查是否為 canonical 問題工件形式"""
        canonical_forms = self.get_artifact_canonical_forms()
        return text in canonical_forms
    
    def get_problem_tier(self, canonical: str) -> Optional[int]:
        """取得加工問題的 tier（1, 2, 3）"""
        if not self.problem_taxonomy:
            return None
        for category in self.problem_taxonomy.get("categories", {}).values():
            for item in category.get("items", []):
                if item.get("canonical") == canonical:
                    return item.get("tier")
        return None
    
    def get_artifact_tier(self, canonical: str) -> Optional[int]:
        """取得問題工件的 tier"""
        if not self.artifact_taxonomy:
            return None
        for category in self.artifact_taxonomy.get("categories", {}).values():
            for item in category.get("items", []):
                if item.get("canonical") == canonical:
                    return item.get("tier")
        return None


class TaxonomyAuditor:
    """審計與記錄未知詞"""
    
    def __init__(self, audit_file_path: Optional[Path] = None):
        self.audit_file = audit_file_path or (BASE_DIR / "data" / "taxonomy_audit.json")
        self.unknown_problems = defaultdict(lambda: {"count": 0, "samples": []})
        self.unknown_artifacts = defaultdict(lambda: {"count": 0, "samples": []})
        self._load_existing()
    
    def _load_existing(self):
        """載入既有的審計檔"""
        if self.audit_file.exists():
            try:
                with open(self.audit_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.unknown_problems = defaultdict(lambda: {"count": 0, "samples": []}, 
                                                       data.get("unknown_problems", {}))
                    self.unknown_artifacts = defaultdict(lambda: {"count": 0, "samples": []},
                                                        data.get("unknown_artifacts", {}))
            except Exception as e:
                print(f"Warning: Failed to load audit file: {e}")
    
    def record_unknown_problem(self, unknown_term: str, record_key: str, month: str):
        """記錄未知加工問題"""
        entry = self.unknown_problems[unknown_term]
        entry["count"] += 1
        # 保留最多 3 個樣本以避免檔案過大
        if len(entry["samples"]) < 3:
            entry["samples"].append({"record_key": record_key, "month": month})
    
    def record_unknown_artifact(self, unknown_term: str, record_key: str, month: str):
        """記錄未知問題工件"""
        entry = self.unknown_artifacts[unknown_term]
        entry["count"] += 1
        if len(entry["samples"]) < 3:
            entry["samples"].append({"record_key": record_key, "month": month})
    
    def save_audit(self, year_month: str, normalization_rate: float, new_label_rate: float):
        """
        存檔審計紀錄。
        normalization_rate: 正規化率（0-1）
        new_label_rate: 新詞率（0-1）
        """
        audit_data = {
            "year_month": year_month,
            "normalization_rate": round(normalization_rate, 3),
            "new_label_rate": round(new_label_rate, 3),
            "unknown_problems": dict(self.unknown_problems),
            "unknown_artifacts": dict(self.unknown_artifacts),
        }
        
        # 讀取既有檔以累積歷史
        history = []
        if self.audit_file.exists():
            try:
                with open(self.audit_file, 'r', encoding='utf-8') as f:
                    full_data = json.load(f)
                    history = full_data.get("history", [])
            except:
                pass
        
        history.append(audit_data)
        
        # 寫出
        full_output = {
            "metadata": {
                "last_updated": year_month,
                "total_records_audited": sum(e["count"] for e in self.unknown_problems.values()) + 
                                        sum(e["count"] for e in self.unknown_artifacts.values()),
            },
            "unknown_problems": dict(self.unknown_problems),
            "unknown_artifacts": dict(self.unknown_artifacts),
            "history": history,
        }
        
        self.audit_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.audit_file, 'w', encoding='utf-8') as f:
            json.dump(full_output, f, ensure_ascii=False, indent=2)


# 全域單例
_taxonomy_loader = None
_taxonomy_auditor = None


def get_taxonomy_loader() -> TaxonomyLoader:
    """取得全域 taxonomy loader 單例"""
    global _taxonomy_loader
    if _taxonomy_loader is None:
        _taxonomy_loader = TaxonomyLoader()
    return _taxonomy_loader


def get_taxonomy_auditor(audit_file: Optional[Path] = None) -> TaxonomyAuditor:
    """取得全域 auditor 單例"""
    global _taxonomy_auditor
    if _taxonomy_auditor is None:
        _taxonomy_auditor = TaxonomyAuditor(audit_file)
    return _taxonomy_auditor
