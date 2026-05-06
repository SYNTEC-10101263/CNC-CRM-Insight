"""
main_ai_pipeline.py
AI Agent 對話式 CRM 處理流程入口。

使用方式：
  python main_ai_pipeline.py --generate            產生所有尚未處理的月份 prompt 檔
  python main_ai_pipeline.py --generate 2026-03    只產生指定月份的 prompt 檔
  python main_ai_pipeline.py --parse               解析所有已有 response 檔的月份
  python main_ai_pipeline.py --parse 2026-03       只解析指定月份
  python main_ai_pipeline.py --finalize-report     驗證 response 並產出 processed JSON + Excel
  python main_ai_pipeline.py --finalize-report 2026-03  只 finalize 指定月份

完整流程（Copilot Agent 模式，推薦）：
  1. 執行 python process_with_agent.py，取得 prompt 檔與 agent_task_YYYY-MM.md
  2. 把 task 說明貼給 Copilot Agent，由 Agent 讀 prompt 並寫 response 檔
  3. 執行 python main_ai_pipeline.py --finalize-report
"""
import sys
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from config.settings import RAW_DIR, HISTORICAL_FILE
from ai_pipeline.processor import (
    generate_prompts, parse_responses,
    check_responses_for_month, finalize_month,
)
from utils.file_tracker import is_prompt_generated, is_fully_processed


def _ensure_excel_dependency():
    """確認目前 Python 環境具備 Excel 輸出所需的 openpyxl。"""
    try:
        import openpyxl  # noqa: F401
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "缺少 openpyxl，無法產出 Excel 報表。\n"
            f"目前執行的 Python: {sys.executable}\n"
            "請在目前使用的 Python 環境安裝依賴後再重試：\n"
            "  python -m pip install -r requirements.txt\n"
            "如果你是使用專案虛擬環境，請改用：\n"
            "  .venv\\Scripts\\python.exe main_ai_pipeline.py --finalize-report"
        ) from exc


def _collect_monthly_csvs(target: str | None) -> list[Path]:
    """蒐集 data/raw/ 下的 YYYY-MM_CRM.csv 單月檔（排除歷史彙總檔）。"""
    all_csvs = sorted(RAW_DIR.glob("*_CRM.csv"))
    monthly = [
        p for p in all_csvs
        if p.name != HISTORICAL_FILE and len(p.stem.split("_")[0]) == 7  # YYYY-MM
    ]
    if target:
        monthly = [p for p in monthly if p.name.startswith(target)]
    return monthly


def cmd_generate(target: str | None):
    print("=" * 70)
    print("STEP 1：產生 Agent Prompt 檔")
    print("=" * 70)
    csvs = _collect_monthly_csvs(target)
    if not csvs:
        print("[WARN] 找不到符合條件的單月 CSV 檔（格式：YYYY-MM_CRM.csv）。")
        return

    total_batches = 0
    for csv_path in csvs:
        print(f"\n>> {csv_path.name}")
        total_batches += generate_prompts(csv_path)

    print("\n" + "=" * 70)
    print(f"共產生 {total_batches} 個 prompt 檔，存於 data/raw/")
    print()
    print("【 下一步 】")
    print("  1. 開啟每個 prompt_*.txt 檔案")
    print("  2. 複製全文內容")
    print("  3. 貼入 AI Agent（ChatGPT / Claude / Gemini 等）")
    print("  4. 將 Agent 的完整回覆複製")
    print("  5. 另存為同資料夾的 response_*.txt")
    print("     例如：prompt_2026-01_batch001.txt → response_2026-01_batch001.txt")
    print("  6. 所有 response_*.txt 準備好後，執行：")
    print("     python main_ai_pipeline.py --parse")
    print("=" * 70)


def cmd_parse(target: str | None):
    print("=" * 70)
    print("STEP 2：解析 Agent 回覆 & 合併輸出")
    print("=" * 70)
    csvs = _collect_monthly_csvs(target)
    if not csvs:
        print("[WARN] 找不到符合條件的單月 CSV 檔。")
        return

    total_records = 0
    for csv_path in csvs:
        print(f"\n>> {csv_path.name}")
        total_records += parse_responses(csv_path)

    print("\n" + "=" * 70)
    print(f"完成！共處理 {total_records} 筆記錄")
    print("結構化資料已存入 data/processed/")
    print()
    print("【 下一步 】")
    print("  執行本地分析：")
    print("    python main_analysis.py")
    print("=" * 70)


def cmd_finalize_report(target: str | None):
    """
    嚴格 finalize 模式：
    1. 找出已準備（prompt_generated=True）且尚未完成的月份（或指定月份）
    2. 驗證 response 檔完整性（缺檔 / 解析失敗 / 筆數不符 → 中止）
    3. 合併輸出 processed JSON
    4. 呼叫本地分析產出 Excel 報表
    """
    print("=" * 70)
    print("Finalize：驗證 Response → 產出 Processed JSON → Excel 報表")
    print("=" * 70)

    # 決定要 finalize 的月份
    all_csvs = sorted(RAW_DIR.glob("*_CRM.csv"))
    monthly = [
        p for p in all_csvs
        if p.name != HISTORICAL_FILE and len(p.stem.split("_")[0]) == 7
    ]
    if target:
        monthly = [p for p in monthly if p.name.startswith(target)]
        if not monthly:
            print(f"[ERROR] 找不到月份 {target} 的 CSV 檔")
            sys.exit(1)
    else:
        # 選取已產生 prompt 且尚未 parse_complete 的月份
        monthly = [
            p for p in monthly
            if is_prompt_generated(p.name) and not is_fully_processed(p.name)
        ]

    if not monthly:
        all_monthly = _collect_monthly_csvs(None)
        prepared_done = [p.name for p in all_monthly if is_prompt_generated(p.name) and is_fully_processed(p.name)]
        not_prepared = [p.name for p in all_monthly if not is_prompt_generated(p.name)]

        print("[WARN] 找不到可 finalize 的月份。")
        if prepared_done:
            print("[INFO] 以下月份已 finalize 完成：")
            for name in prepared_done:
                print(f"  {name}")
            print("[INFO] 若只想重跑報表，請執行： python main_analysis.py")
        if not_prepared:
            print("[INFO] 以下月份尚未 prepare：")
            for name in not_prepared:
                print(f"  {name}")
            print("[INFO] 先執行： python process_with_agent.py")
        return

    print(f"\n待 finalize 月份：{', '.join(p.stem.split('_')[0] for p in monthly)}")

    total_records = 0
    failed = []
    for csv_path in monthly:
        year_month = csv_path.stem.split("_")[0]
        print(f"\n{'─'*70}")
        print(f">> {year_month}")

        # 先驗證 response 完整性
        errors = check_responses_for_month(csv_path)
        if errors:
            print(f"  [ERROR] Response 驗證失敗，跳過此月份：")
            for e in errors:
                print(f"    {e}")
            failed.append(year_month)
            continue

        # 嚴格 finalize
        try:
            n = finalize_month(csv_path)
            total_records += n
            print(f"  [OK] {year_month} 已完成，共 {n} 筆")
        except RuntimeError as e:
            print(f"  [ERROR] {e}")
            failed.append(year_month)

    print(f"\n{'='*70}")
    if failed:
        print(f"[警告] 以下月份 finalize 失敗，未產出 processed JSON：")
        for m in failed:
            print(f"  {m}")
        print("請確認 response 檔是否正確後重新執行。")
        sys.exit(1)

    # 所有月份成功後，呼叫本地分析
    print(f"\n共 finalize {total_records} 筆記錄，開始產出 Excel 報表...\n")

    from local_analysis.loader import load_all
    from local_analysis import mom_yoy, problem_analysis

    records = load_all()
    if not records:
        print("[WARN] 沒有找到任何 processed 資料，無法產出報表")
        return

    try:
        _ensure_excel_dependency()
    except RuntimeError as e:
        print(f"[ERROR] {e}")
        sys.exit(1)

    print("[1/2] 計算 MOM / YOY ...")
    mom_yoy.run(records)
    print("[2/2] 問題集中性分析 ...")
    problem_analysis.run(records)

    print(f"\n{'='*70}")
    print("全部完成！報表存於 output/ 資料夾")
    print("=" * 70)


def main():
    parser = argparse.ArgumentParser(
        description="CRM Agent 對話式處理流程",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--generate", nargs="?", const="__auto__", default=None, metavar="YYYY-MM",
        help="產生 prompt 檔（不指定月份則處理全部未處理的月份）",
    )
    group.add_argument(
        "--parse", nargs="?", const="__auto__", default=None, metavar="YYYY-MM",
        help="解析 response 檔並輸出結構化 JSON",
    )
    group.add_argument(
        "--finalize-report", nargs="?", const="__auto__", default=None, metavar="YYYY-MM",
        help="嚴格驗證 response → 產出 processed JSON → Excel 報表",
    )
    args = parser.parse_args()

    def _resolve(val):
        """將 __auto__ 轉成 None（表示自動選擇），其他值保留為月份字串。"""
        return None if val == "__auto__" else val

    if args.generate is not None:
        cmd_generate(_resolve(args.generate))
    elif args.parse is not None:
        cmd_parse(_resolve(args.parse))
    elif args.finalize_report is not None:
        cmd_finalize_report(_resolve(args.finalize_report))


if __name__ == "__main__":
    main()

