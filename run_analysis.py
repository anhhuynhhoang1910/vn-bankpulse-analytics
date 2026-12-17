"""Chạy toàn bộ quy trình chuẩn hóa dữ liệu, tính chỉ số, sàng lọc rủi ro và xuất báo cáo Excel."""

import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts.calculate_metrics import calculate_all_metrics
from scripts.data_quality import run_data_quality_checks
from scripts.export_report import export_latest_report
from scripts.fetch_data import run_fetch_and_standardize
from scripts.peer_and_risk_analysis import run_peer_benchmark, run_rule_screening


def main() -> None:
    """Thực thi tuần tự 5 bước phân tích VN-BankPulse."""
    parser = argparse.ArgumentParser(
        description="Chạy quy trình phân tích BCTC 5 ngân hàng và xuất báo cáo Excel."
    )
    parser.add_argument(
        "--skip-etl",
        action="store_true",
        help="Bỏ qua bước gọi API tải dữ liệu mới; tính lại trực tiếp từ dữ liệu đã chuẩn hóa.",
    )
    args = parser.parse_args()

    if not args.skip_etl:
        run_fetch_and_standardize()
    else:
        print("Bỏ qua bước tải API; sử dụng dữ liệu standardized_statements.parquet hiện có.\n")

    run_data_quality_checks()
    calculate_all_metrics()
    run_peer_benchmark()
    run_rule_screening()
    export_latest_report()
    print("\nHoàn tất quy trình phân tích. Chạy `streamlit run app.py` để mở Dashboard.")


if __name__ == "__main__":
    main()
