"""
generate_classified_prompts.py
為 CRM 數據生成帶有受控清單分類的 AI Prompt。
支援頻次追蹤和審計報告生成。
"""

import json
import sys
from pathlib import Path
from typing import List, Dict, Tuple
from collections import defaultdict
from datetime import datetime

# 添加父目錄到 path
sys.path.insert(0, str(Path(__file__).parent))

from config.settings import RAW_DIR, BATCH_SIZE
from utils.csv_reader import load_csv
from utils.taxonomy_classifier import ControlledListClassifier
from ai_pipeline.prompts_with_taxonomy import build_classification_prompt


class ClassificationPromptGenerator:
    """生成帶分類的 Prompt 並追蹤新詞頻次"""
    
    def __init__(self, year_month: str, batch_size: int = BATCH_SIZE):
        """
        初始化生成器
        Args:
            year_month: "2026-03" 格式
            batch_size: 每批記錄數（默認 15）
        """
        self.year_month = year_month
        self.batch_size = batch_size
        self.classifier = ControlledListClassifier(month_year=year_month)
        self.raw_dir = RAW_DIR
        self.term_frequency = defaultdict(lambda: {"problems": {}, "artifacts": {}})
    
    def generate_for_month(self, year_month: str) -> Tuple[int, List[str]]:
        """
        為整個月份生成分類 Prompt
        
        Args:
            year_month: "2026-03" 格式的年月份
        
        Returns:
            (總批次數, prompt 檔案列表)
        """
        csv_filename = f"{year_month}_CRM.csv"
        csv_path = self.raw_dir / csv_filename
        
        if not csv_path.exists():
            print(f"❌ CSV 檔案不存在: {csv_path}")
            return 0, []
        
        print(f"\n📖 讀取 CSV: {csv_filename}")
        records = load_csv(csv_path)
        print(f"   共 {len(records)} 筆記錄")
        
        # 分批生成 Prompt
        prompt_files = []
        total_batches = (len(records) + self.batch_size - 1) // self.batch_size
        
        for batch_idx in range(total_batches):
            start_idx = batch_idx * self.batch_size
            end_idx = min(start_idx + self.batch_size, len(records))
            batch_records = records[start_idx:end_idx]
            
            # 生成 prompt
            prompt_text = build_classification_prompt(
                batch_records,
                batch_index=batch_idx + 1,
                year_month=year_month,
                classifier=self.classifier
            )
            
            # 保存 prompt 檔案
            prompt_filename = f"prompt_{year_month}_batch{batch_idx+1:03d}.txt"
            prompt_path = self.raw_dir / prompt_filename
            
            with open(prompt_path, 'w', encoding='utf-8') as f:
                f.write(prompt_text)
            
            prompt_files.append(prompt_filename)
            print(f"   ✓ {prompt_filename} ({len(batch_records)} 筆)")
            
            # 提前掃描記錄中的詞彙，進行頻次統計
            # （這樣可以預先知道哪些是新詞）
            self._scan_terms_for_frequency(batch_records)
        
        print(f"\n✅ 共生成 {total_batches} 個 prompt 檔案")
        return total_batches, prompt_files
    
    def _scan_terms_for_frequency(self, records: List[Dict]):
        """掃描記錄中的詞彙，統計頻次"""
        for record in records:
            problems = record.get("加工問題") or []
            artifacts = record.get("問題工件") or []
            
            if isinstance(problems, str):
                problems = [problems]
            if isinstance(artifacts, str):
                artifacts = [artifacts]
            
            for problem in problems:
                if problem:
                    _, status = self.classifier.classify_problem(problem)
                    self.term_frequency[self.year_month]["problems"][problem] = \
                        self.classifier.new_term_frequency[self.year_month]["problem"].get(problem, 0)
            
            for artifact in artifacts:
                if artifact:
                    _, status = self.classifier.classify_artifact(artifact)
                    self.term_frequency[self.year_month]["artifacts"][artifact] = \
                        self.classifier.new_term_frequency[self.year_month]["artifact"].get(artifact, 0)
    
    def generate_controlled_list_reference(self) -> str:
        """
        生成受控清單參考文件
        """
        controlled_list = self.classifier.get_controlled_list_summary()
        
        content = f"""# 受控清單參考 - {self.year_month}

## Tier 1 加工問題（高優先）
{self._format_list(controlled_list['tier1_problems'])}

## Tier 1 問題工件（高優先）
{self._format_list(controlled_list['tier1_artifacts'])}

## Tier 2 加工問題（補充）
{self._format_list(controlled_list['tier2_problems'])}

## Tier 2 問題工件（補充）
{self._format_list(controlled_list['tier2_artifacts'])}

## 同義詞映射 - 加工問題
{self._format_synonyms(controlled_list['problem_synonyms'])}

## 同義詞映射 - 問題工件
{self._format_synonyms(controlled_list['artifact_synonyms'])}

---
**生成於**: {datetime.now().isoformat()}
"""
        return content
    
    @staticmethod
    def _format_list(items: List[str]) -> str:
        """格式化列表"""
        return "\n".join(f"- {item}" for item in items)
    
    @staticmethod
    def _format_synonyms(synonyms: Dict[str, str]) -> str:
        """格式化同義詞映射"""
        if not synonyms:
            return "（無）"
        return "\n".join(f"- {k} → {v}" for k, v in synonyms.items())
    
    def save_classification_metadata(self):
        """
        保存分類元數據（包括受控清單和頻次統計）
        """
        metadata_path = self.raw_dir / f"classification_metadata_{self.year_month}.json"
        
        metadata = {
            "month_year": self.year_month,
            "generated_at": datetime.now().isoformat(),
            "controlled_lists": self.classifier.get_controlled_list_summary(),
            "term_frequency_preview": dict(self.term_frequency)
        }
        
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
        
        print(f"✓ 分類元數據已保存: {metadata_path.name}")
        return metadata_path


def main():
    """
    主程式：為指定月份生成分類 Prompt
    
    使用方式:
        python generate_classified_prompts.py 2026-03
        python generate_classified_prompts.py 2026-05
    """
    if len(sys.argv) < 2:
        print("用法: python generate_classified_prompts.py <YYYY-MM>")
        print("例如: python generate_classified_prompts.py 2026-03")
        sys.exit(1)
    
    year_month = sys.argv[1]
    
    # 驗證格式
    if not _validate_year_month(year_month):
        print(f"❌ 無效的月份格式: {year_month}（應為 YYYY-MM）")
        sys.exit(1)
    
    print(f"\n{'='*60}")
    print(f"  受控清單分類 Prompt 生成器")
    print(f"  目標月份: {year_month}")
    print(f"{'='*60}")
    
    generator = ClassificationPromptGenerator(year_month)
    
    # 生成 Prompt
    batch_count, prompt_files = generator.generate_for_month(year_month)
    
    if batch_count == 0:
        print("\n❌ 未能生成 Prompt，請檢查 CSV 檔案")
        sys.exit(1)
    
    # 保存受控清單參考
    ref_path = Path(RAW_DIR) / f"CONTROLLED_LIST_{year_month}.md"
    with open(ref_path, 'w', encoding='utf-8') as f:
        f.write(generator.generate_controlled_list_reference())
    print(f"✓ 受控清單參考: {ref_path.name}")
    
    # 保存元數據
    generator.save_classification_metadata()
    
    # 總結
    print(f"\n📊 生成摘要")
    print(f"  批次數: {batch_count}")
    print(f"  每批大小: {generator.batch_size}")
    print(f"  Prompt 檔案: {len(prompt_files)}")
    
    print(f"\n✨ 完成！下一步:")
    print(f"   1. 打開 data/raw/prompt_{year_month}_batch001.txt")
    print(f"   2. 複製內容到 Copilot Chat")
    print(f"   3. 取得回應並保存到 data/raw/response_{year_month}_batch001.txt")
    print(f"   4. 重複到 batch{batch_count:03d}")


def _validate_year_month(year_month: str) -> bool:
    """驗證 YYYY-MM 格式"""
    if not isinstance(year_month, str) or len(year_month) != 7 or year_month[4] != '-':
        return False
    try:
        year = int(year_month[:4])
        month = int(year_month[5:7])
        return 1 <= month <= 12
    except ValueError:
        return False


if __name__ == "__main__":
    main()
