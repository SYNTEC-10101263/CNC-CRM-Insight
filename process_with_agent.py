"""
process_with_agent.py
為單一月份準備 prompt 檔與 Copilot Agent 任務說明檔（prepare-only 模式）。

使用方式：
  python process_with_agent.py               # 自動選取第一個未完成月份
  python process_with_agent.py --month 2026-01  # 指定月份

流程：
  1. 掃描 data/raw/ 下尚未處理的 YYYY-MM_CRM.csv（一次只準備一個月份）
  2. 產生 prompt_YYYY-MM_batchNNN.txt 到 data/raw/
  3. 產生 agent_task_YYYY-MM.md 到 data/raw/
  4. 顯示清楚的下一步說明（可直接貼給 Copilot Agent）
  不再讀取 stdin，不等待使用者貼回 JSON。
"""
import sys
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from config.settings import RAW_DIR, HISTORICAL_FILE
from utils.file_tracker import is_fully_processed, is_prompt_generated
from ai_pipeline.processor import generate_prompts, generate_agent_task


def _collect_unfinished_csvs() -> list:
    """蒐集尚未完成 parse 的單月 CSV 檔（排除歷史彙總檔）。"""
    all_csvs = sorted(RAW_DIR.glob("*_CRM.csv"))
    return [
        p for p in all_csvs
        if p.name != HISTORICAL_FILE
        and len(p.stem.split("_")[0]) == 7
        and not is_fully_processed(p.name)
    ]


def prepare_month(csv_path: Path):
    """為指定月份產生 prompt 檔與 agent task 說明檔。"""
    csv_filename = csv_path.name
    year_month = csv_filename.replace("_CRM.csv", "")

    print(f"\n{'='*70}")
    print(f"【 準備月份：{year_month} 】")
    print(f"{'='*70}\n")

    # 產生 prompt 檔（若已產生則跳過）
    batch_count = generate_prompts(csv_path)
    if batch_count == 0:
        # 已存在但被 skip，重新計算 batch 數以便顯示資訊
        from utils.file_tracker import get_all_log_entries
        from config.settings import BATCH_SIZE
        from utils.csv_reader import load_csv
        log_entry = get_all_log_entries().get(csv_filename, {})
        batch_count = log_entry.get("batch_count") or (
            (len(load_csv(csv_path)) + BATCH_SIZE - 1) // BATCH_SIZE
        )
        print(f"  [INFO] Prompt 已存在（{batch_count} 批），直接更新 task 說明檔。")

    # 產生 / 覆寫 agent task 說明檔
    task_path = generate_agent_task(csv_path)

    # 列出 prompt 檔名
    prompt_names = [f"prompt_{year_month}_batch{i:03d}.txt" for i in range(1, batch_count + 1)]
    response_names = [f"response_{year_month}_batch{i:03d}.txt" for i in range(1, batch_count + 1)]

    print(f"\n{'='*70}")
    print("【 準備完成 - 下一步說明 】")
    print(f"{'='*70}")
    print(f"\n本次準備月份：{year_month}")
    print(f"批次數：{batch_count}")
    print(f"\nPrompt 檔案（已寫入 data/raw/）：")
    for name in prompt_names:
        print(f"  {name}")
    print(f"\nTask 說明檔：{task_path.name}")

    print(f"\n{'─'*70}")
    print("【 請貼給 Copilot Agent 的指令 】")
    print(f"{'─'*70}")
    print(f"請讀取 data/raw/{task_path.name} 的內容，並依照說明完成 {year_month} 月份的分析。")
    print(f"{'─'*70}")

    print(f"\n完成 Agent 分析後，請執行：")
    print(f"  python main_ai_pipeline.py --finalize-report")
    print(f"\n（程式將驗證以下 response 檔是否齊全後再合併）：")
    for name in response_names:
        print(f"  data/raw/{name}")
    print(f"\n{'='*70}\n")


def main():
    parser = argparse.ArgumentParser(
        description="為單一月份準備 Copilot Agent 分析所需的 prompt 與 task 說明檔",
    )
    parser.add_argument(
        "--month", metavar="YYYY-MM", default=None,
        help="指定要準備的月份（不指定則自動選第一個未完成的月份）",
    )
    args = parser.parse_args()

    print("\n" + "="*70)
    print("【 CRM Prepare-Only 流程（Copilot Agent 模式）】")
    print("="*70)

    unfinished = _collect_unfinished_csvs()

    if args.month:
        target_name = f"{args.month}_CRM.csv"
        matched = [p for p in sorted(RAW_DIR.glob("*_CRM.csv")) if p.name == target_name]
        if not matched:
            print(f"\n[ERROR] 找不到 data/raw/{target_name}")
            sys.exit(1)
        csv_path = matched[0]
    else:
        if not unfinished:
            print("\n[INFO] 所有月份都已完成，無待準備的 CSV。")
            print("若要重跑分析，請執行：  python main_analysis.py")
            return
        csv_path = unfinished[0]

    prepare_month(csv_path)


if __name__ == "__main__":
    main()

