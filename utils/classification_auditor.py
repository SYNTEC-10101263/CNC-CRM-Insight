"""
classification_auditor.py
分類審計模組：驗證和追蹤 AI 回應中的分類狀態、新詞頻次、品質指標。
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from collections import defaultdict
from datetime import datetime

from utils.taxonomy_classifier import ControlledListClassifier


class ClassificationAuditor:
    """審計 AI 回應的分類結果"""
    
    def __init__(self, month_year: str):
        self.month_year = month_year
        self.classifier = ControlledListClassifier(month_year=month_year)
        self.audit_results = {
            "month_year": month_year,
            "audit_timestamp": datetime.now().isoformat(),
            "batches": {},
            "summary": {
                "total_records": 0,
                "records_with_classification_status": 0,
                "classification_status_distribution": defaultdict(int),
                "new_terms_identified": {
                    "problems": defaultdict(int),
                    "artifacts": defaultdict(int)
                },
                "deferred_for_review": {
                    "problems": [],
                    "artifacts": []
                },
                "quality_metrics": {
                    "missing_classification_status_count": 0,
                    "auto_corrected_count": 0,
                    "synonym_mappings_used": 0
                }
            }
        }
    
    def audit_batch_response(
        self,
        batch_index: int,
        prompt_records: List[Dict],
        response_records: List[Dict]
    ) -> Dict:
        """
        審計單個批次的 AI 回應
        
        Args:
            batch_index: 批次編號 (1, 2, 3...)
            prompt_records: 原始 prompt 中的記錄
            response_records: AI 回應中的記錄
        
        Returns:
            批次審計報告
        """
        batch_key = f"batch_{batch_index:03d}"
        batch_audit = {
            "batch_index": batch_index,
            "record_count": len(response_records),
            "records_validated": 0,
            "issues": [],
            "classification_distribution": defaultdict(int),
            "new_terms": {"problems": {}, "artifacts": {}},
            "deferred_terms": {"problems": [], "artifacts": []}
        }
        
        # 驗證記錄數匹配
        if len(prompt_records) != len(response_records):
            batch_audit["issues"].append(
                f"記錄數不符：prompt {len(prompt_records)} vs response {len(response_records)}"
            )
        
        # 逐筆驗證
        for idx, (prompt_rec, response_rec) in enumerate(zip(prompt_records, response_records)):
            record_audit = self._audit_single_record(idx, prompt_rec, response_rec)
            batch_audit["records_validated"] += 1
            
            # 收集分類狀態
            if "classification_status" in response_rec:
                status = response_rec["classification_status"].get("加工問題_status", "unknown")
                batch_audit["classification_distribution"][status] += 1
            else:
                batch_audit["issues"].append(f"記錄 {idx+1}: 缺少 _classification_status")
            
            # 收集新詞
            if "新詞" in record_audit:
                for term, info in record_audit["新詞"].get("problems", {}).items():
                    batch_audit["new_terms"]["problems"][term] = info
                    if info["status"] == "deferred":
                        batch_audit["deferred_terms"]["problems"].append(term)
                for term, info in record_audit["新詞"].get("artifacts", {}).items():
                    batch_audit["new_terms"]["artifacts"][term] = info
                    if info["status"] == "deferred":
                        batch_audit["deferred_terms"]["artifacts"].append(term)
        
        self.audit_results["batches"][batch_key] = batch_audit
        return batch_audit
    
    def _audit_single_record(
        self,
        idx: int,
        prompt_rec: Dict,
        response_rec: Dict
    ) -> Dict:
        """
        審計單筆記錄
        """
        issues = []
        new_terms = {"problems": {}, "artifacts": {}}
        
        # 檢查必要欄位
        required_fields = [
            "議題索引鍵", "問題工件", "加工問題",
            "處理方式", "處理結果", "後續追蹤", "未解決原因"
        ]
        
        for field in required_fields:
            if field not in response_rec:
                issues.append(f"缺少欄位: {field}")
        
        # 檢查 _classification_status
        if "_classification_status" not in response_rec:
            issues.append("缺少 _classification_status 欄位")
        else:
            cls_status = response_rec["_classification_status"]
            if not isinstance(cls_status, dict):
                issues.append("_classification_status 應為 dict")
        
        # 檢查加工問題
        problems = response_rec.get("加工問題") or []
        if isinstance(problems, str):
            problems = [problems]
        
        for problem in problems:
            if problem:
                canonical, status = self.classifier.classify_problem(problem)
                if status in ["new_term_observed", "low_frequency", "deferred"]:
                    new_terms["problems"][problem] = {
                        "canonical": canonical,
                        "status": status
                    }
        
        # 檢查問題工件
        artifacts = response_rec.get("問題工件") or []
        if isinstance(artifacts, str):
            artifacts = [artifacts]
        
        for artifact in artifacts:
            if artifact:
                canonical, status = self.classifier.classify_artifact(artifact)
                if status in ["new_term_observed", "low_frequency", "deferred"]:
                    new_terms["artifacts"][artifact] = {
                        "canonical": canonical,
                        "status": status
                    }
        
        return {
            "issues": issues,
            "新詞": new_terms if new_terms["problems"] or new_terms["artifacts"] else None
        }
    
    def generate_audit_report(self) -> Dict:
        """
        生成完整的審計報告
        """
        report = self.audit_results.copy()
        
        # 計算摘要統計
        for batch_key, batch_data in report.get("batches", {}).items():
            report["summary"]["total_records"] += batch_data.get("record_count", 0)
            
            for status, count in batch_data.get("classification_distribution", {}).items():
                report["summary"]["classification_status_distribution"][status] += count
        
        # 匯總新詞
        for batch_key, batch_data in report.get("batches", {}).items():
            for term, info in batch_data.get("new_terms", {}).get("problems", {}).items():
                count = report["summary"]["new_terms_identified"]["problems"].get(term, 0)
                report["summary"]["new_terms_identified"]["problems"][term] = count + 1
                
                if info["status"] == "deferred" and term not in report["summary"]["deferred_for_review"]["problems"]:
                    report["summary"]["deferred_for_review"]["problems"].append(term)
            
            for term, info in batch_data.get("new_terms", {}).get("artifacts", {}).items():
                count = report["summary"]["new_terms_identified"]["artifacts"].get(term, 0)
                report["summary"]["new_terms_identified"]["artifacts"][term] = count + 1
                
                if info["status"] == "deferred" and term not in report["summary"]["deferred_for_review"]["artifacts"]:
                    report["summary"]["deferred_for_review"]["artifacts"].append(term)
        
        return report
    
    def save_audit_report(self, output_dir: Optional[Path] = None) -> Path:
        """
        將審計報告保存為 JSON
        """
        if output_dir is None:
            output_dir = Path(__file__).parent.parent / "data" / "taxonomy"
        
        output_dir.mkdir(parents=True, exist_ok=True)
        
        report = self.generate_audit_report()
        report_path = output_dir / f"classification_audit_{self.month_year}.json"
        
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        
        return report_path
    
    def generate_markdown_report(self) -> str:
        """
        生成人類可讀的審計報告（Markdown 格式）
        """
        report = self.generate_audit_report()
        
        markdown = f"""# 分類審計報告 - {self.month_year}

**生成時間**: {report['audit_timestamp']}

---

## 📊 總體統計

| 指標 | 數值 |
|------|------|
| 總記錄數 | {report['summary']['total_records']} |
| 有分類狀態的記錄 | {report['summary']['records_with_classification_status']} |
| 新詞（加工問題） | {len(report['summary']['new_terms_identified']['problems'])} |
| 新詞（問題工件） | {len(report['summary']['new_terms_identified']['artifacts'])} |
| 待審核詞彙 | {len(report['summary']['deferred_for_review']['problems']) + len(report['summary']['deferred_for_review']['artifacts'])} |

---

## 📈 分類狀態分布

"""
        
        for status, count in report['summary']['classification_status_distribution'].items():
            markdown += f"- **{status}**: {count} 筆\n"
        
        markdown += "\n---\n\n## 🆕 新詞彙識別\n\n"
        
        if report['summary']['new_terms_identified']['problems']:
            markdown += "### 加工問題\n\n"
            for term, count in sorted(report['summary']['new_terms_identified']['problems'].items()):
                markdown += f"- `{term}` (出現 {count} 次)\n"
            markdown += "\n"
        
        if report['summary']['new_terms_identified']['artifacts']:
            markdown += "### 問題工件\n\n"
            for term, count in sorted(report['summary']['new_terms_identified']['artifacts'].items()):
                markdown += f"- `{term}` (出現 {count} 次)\n"
            markdown += "\n"
        
        if report['summary']['deferred_for_review']['problems'] or report['summary']['deferred_for_review']['artifacts']:
            markdown += "\n---\n\n## ⏳ 待審核詞彙（出現≥3次）\n\n"
            
            if report['summary']['deferred_for_review']['problems']:
                markdown += "### 加工問題\n"
                for term in report['summary']['deferred_for_review']['problems']:
                    markdown += f"- [ ] `{term}`\n"
                markdown += "\n"
            
            if report['summary']['deferred_for_review']['artifacts']:
                markdown += "### 問題工件\n"
                for term in report['summary']['deferred_for_review']['artifacts']:
                    markdown += f"- [ ] `{term}`\n"
                markdown += "\n"
        
        markdown += """
---

## ✅ 品質檢查清單

- [ ] 所有記錄都有 `_classification_status`
- [ ] 加工問題和工件都使用清單詞彙
- [ ] 新詞都被正確追蹤
- [ ] 待審核詞彙已提交 PM 審核

---

**報告結束**
"""
        
        return markdown
    
    def save_markdown_report(self, output_dir: Optional[Path] = None) -> Path:
        """
        將 Markdown 審計報告保存
        """
        if output_dir is None:
            output_dir = Path(__file__).parent.parent / "data" / "taxonomy"
        
        output_dir.mkdir(parents=True, exist_ok=True)
        
        markdown = self.generate_markdown_report()
        report_path = output_dir / f"classification_audit_{self.month_year}.md"
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(markdown)
        
        return report_path
