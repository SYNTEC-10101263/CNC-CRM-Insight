"""
main_analysis.py
本地分析入口：讀取 processed JSON，產出 MOM/YOY 與問題集中性 Excel 報表。

使用方式：
  python main_analysis.py                          分析所有月份
  python main_analysis.py --year 2026              只分析 2026 年
  python main_analysis.py --year 2026 --month 3   只分析 2026-03
"""
import sys
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from local_analysis.loader import load_all
from local_analysis import mom_yoy, problem_analysis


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
            "  .venv\\Scripts\\python.exe main_analysis.py"
        ) from exc


def main():
    parser = argparse.ArgumentParser(description="CRM 本地分析報表")
    parser.add_argument("--year",  type=int, default=None, help="篩選年份")
    parser.add_argument("--month", type=int, default=None, help="篩選月份（需配合 --year）")
    args = parser.parse_args()

    print("=" * 60)
    print("載入 processed 資料...")
    records = load_all(year=args.year, month=args.month)
    if not records:
        print("[WARN] 沒有找到任何 processed 資料，請先執行 main_ai_pipeline.py --finalize-report")
        return
    print(f"共載入 {len(records)} 筆記錄")

    try:
        _ensure_excel_dependency()
    except RuntimeError as e:
        print(f"[ERROR] {e}")
        sys.exit(1)

    suffix = ""
    if args.year:
        suffix += f"_{args.year}"
    if args.month:
        suffix += f"-{args.month:02d}"

    print("\n[1/2] 計算 MOM / YOY ...")
    mom_yoy.run(records, output_filename=f"mom_yoy_report{suffix}.xlsx")

    print("\n[2/2] 問題集中性分析 ...")
    problem_analysis.run(records, output_filename=f"problem_analysis_report{suffix}.xlsx")

    print("\n" + "=" * 60)
    print("分析完成，報表存於 output/ 資料夾")
    print("=" * 60)


if __name__ == "__main__":
    main()
