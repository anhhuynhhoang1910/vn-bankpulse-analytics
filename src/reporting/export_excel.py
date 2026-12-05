import io
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

PROCESSED_DIR = ROOT_DIR / "data" / "processed"
METRICS_REG_PATH = ROOT_DIR / "config" / "metric_definitions.json"


def build_excel_report_bytes(selected_ticker: str, selected_period: str) -> bytes:
    metrics_df = pd.read_parquet(PROCESSED_DIR / "bank_metrics.parquet")
    bench_df = pd.read_parquet(PROCESSED_DIR / "peer_benchmark.parquet")
    signals_df = pd.read_parquet(PROCESSED_DIR / "risk_signals.parquet")
    cov_df = pd.read_parquet(PROCESSED_DIR / "data_coverage_matrix.parquet")

    with open(METRICS_REG_PATH, "r", encoding="utf-8") as f:
        reg = json.load(f)
    meth_df = pd.DataFrame(reg["metrics"])

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    meta_rows = pd.DataFrame([
        {"Thông tin": "Thời điểm tạo báo cáo", "Giá trị": generated_at},
        {"Thông tin": "Ngân hàng trọng tâm", "Giá trị": selected_ticker},
        {"Thông tin": "Kỳ dữ liệu báo cáo", "Giá trị": selected_period},
        {"Thông tin": "Phiên bản công thức", "Giá trị": reg["metric_version"]},
        {"Thông tin": "Lưu ý dữ liệu thiếu", "Giá trị": "Ô trống / N/A là thiếu dữ liệu, không phải giá trị 0"},
    ])

    kpi_latest = metrics_df[metrics_df["period"] == selected_period].copy()
    bench_latest = bench_df[bench_df["period"] == selected_period].copy()
    signals_latest = signals_df[signals_df["period"] == selected_period].copy()

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        sheets = {
            "Executive Summary": meta_rows,
            "KPI Overview": kpi_latest,
            "Quarterly Data": metrics_df,
            "Peer Benchmark": bench_latest,
            "Risk Signals": signals_latest,
            "Data Quality": cov_df,
            "Methodology": meth_df,
        }
        for sheet_name, df_sheet in sheets.items():
            # Giữ nguyên NaN thành ô trống, tuyệt đối không điền 0
            df_sheet.to_excel(writer, sheet_name=sheet_name, index=False, startrow=2)
            ws = writer.sheets[sheet_name]
            ws["A1"] = f"VN-BankPulse Analytics | Thời điểm tạo: {generated_at} | Kỳ: {selected_period}"

    return output.getvalue()


if __name__ == "__main__":
    data = build_excel_report_bytes("VCB", "2026-Q3")
    out_file = ROOT_DIR / "VN_BankPulse_Report_2026Q3.xlsx"
    out_file.write_bytes(data)
    print(f"Đã xuất thử file Excel 7 sheet: {out_file}")