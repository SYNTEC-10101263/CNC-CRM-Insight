"""
workflow_next.py
單一入口工作流：每次執行同一個命令，自動推進 CRM Agent 流程的下一步。

使用方式：
  python workflow_next.py
  python workflow_next.py --month 2026-03

行為：
  1. 若該月份尚未 prepare：自動產生 prompt 與 agent task
  2. 若 response 已齊全：自動 finalize 該月份並產出報表
  3. 若仍在等待 AI 回應：輸出一行可直接貼到 Copilot Chat 的指令
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from config.settings import RAW_DIR, HISTORICAL_FILE
from utils.file_tracker import is_prompt_generated, is_fully_processed, get_all_log_entries
from ai_pipeline.processor import (
    generate_prompts,
    generate_agent_task,
    check_responses_for_month,
)
from main_ai_pipeline import cmd_finalize_report


def _collect_monthly_csvs(target: str | None = None) -> list[Path]:
    all_csvs = sorted(RAW_DIR.glob("*_CRM.csv"))
    monthly = [
        path for path in all_csvs
        if path.name != HISTORICAL_FILE and len(path.stem.split("_")[0]) == 7
    ]
    if target:
        monthly = [path for path in monthly if path.name.startswith(target)]
    return monthly


def _select_target_month(target: str | None) -> Path | None:
    monthly = _collect_monthly_csvs(target)
    if target and not monthly:
        print(f"[ERROR] 找不到 data/raw/{target}_CRM.csv")
        return None

    pending = [path for path in monthly if not is_fully_processed(path.name)]
    if pending:
        prepared = [path for path in pending if is_prompt_generated(path.name)]
        if prepared:
            return prepared[0]
        return pending[0]

    return monthly[0] if monthly else None


def _batch_count_for(csv_path: Path) -> int:
    log_entry = get_all_log_entries().get(csv_path.name, {})
    return int(log_entry.get("batch_count", 0))


def _print_agent_instruction(year_month: str):
    print("\n下一步：把下面這一行貼到 Copilot Chat")
    print(f"請讀取 data/raw/agent_task_{year_month}.md，依照說明完成全部批次，並直接寫入對應的 response 檔案。")
    print("\n完成 response 後，回到終端再執行同一個命令即可。")


def _prepare_month(csv_path: Path) -> tuple[str, int]:
    year_month = csv_path.stem.split("_")[0]
    batch_count = generate_prompts(csv_path)
    if batch_count == 0:
        batch_count = _batch_count_for(csv_path)
    generate_agent_task(csv_path)
    print(f"[OK] {year_month} 已準備完成，共 {batch_count} 批")
    return year_month, batch_count


def main():
    parser = argparse.ArgumentParser(description="單一入口 CRM 工作流")
    parser.add_argument("--month", metavar="YYYY-MM", default=None, help="指定月份")
    args = parser.parse_args()

    csv_path = _select_target_month(args.month)
    if not csv_path:
        print("[INFO] 沒有可處理的單月 CSV。")
        print("[INFO] 若只要重跑報表，請執行：python main_analysis.py")
        return

    year_month = csv_path.stem.split("_")[0]
    print(f"[INFO] 目前處理月份：{year_month}")

    if is_fully_processed(csv_path.name):
        print(f"[INFO] {year_month} 已 finalize 完成。")
        print("[INFO] 若要重跑報表，請執行：python main_analysis.py")
        return

    if not is_prompt_generated(csv_path.name):
        year_month, _ = _prepare_month(csv_path)
        _print_agent_instruction(year_month)
        return

    errors = check_responses_for_month(csv_path)
    if errors:
        missing = sum(1 for item in errors if item.startswith("[缺檔]"))
        print(f"[WAIT] {year_month} 尚未可 finalize。")
        if missing:
            print(f"[INFO] 尚缺 {missing} 個 response 檔。")
        else:
            print("[INFO] response 檔已存在，但內容仍需修正後才能 finalize。")
        _print_agent_instruction(year_month)
        return

    print(f"[OK] {year_month} 的 response 已齊全，開始 finalize。")
    cmd_finalize_report(year_month)


if __name__ == "__main__":
    main()
