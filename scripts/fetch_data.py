"""Bước 1: Lấy dữ liệu BCTC hợp nhất theo quý từ vnstock (fhsc) và chuẩn hóa sang tỷ VNĐ."""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from vnstock import Fundamental

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT_DIR / "config" / "banks.json"
RAW_DIR = ROOT_DIR / "data" / "raw"
PROCESSED_DIR = ROOT_DIR / "data" / "processed"

RAW_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

# Lấy từ 2022-Q4 trở đi (đủ 16 quý gần nhất -> tạo >= 12 kỳ TTM liên tục)
MIN_PERIOD = "2022-Q4"


def load_active_banks() -> list[dict]:
    """Đọc danh sách ngân hàng đang kích hoạt từ config/banks.json."""
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [b for b in data["mvp_banks"] if b.get("active", True)]


def parse_period(period_str: str) -> tuple[int, int]:
    """Tách chuỗi kỳ báo cáo dạng 'YYYY-Qn' thành (năm, quý)."""
    year_str, q_str = period_str.split("-Q")
    return int(year_str), int(q_str)


def run_fetch_and_standardize(source: str = "fhsc") -> None:
    """Tải BCTC 3 bảng (CĐKT, KQKD, LCTT) và chuẩn hóa thành standardized_statements.parquet."""
    run_id = str(uuid.uuid4())[:8]
    retrieved_at = datetime.now(timezone.utc).isoformat()
    banks = load_active_banks()
    fun = Fundamental()

    all_standardized = []
    run_log = {
        "run_id": run_id,
        "retrieved_at": retrieved_at,
        "source": source,
        "min_period": MIN_PERIOD,
        "banks": {},
    }

    print(f"=== BẮT ĐẦU TẢI & CHUẨN HÓA DỮ LIỆU (run_id={run_id}, nguồn={source}) ===\n")

    for bank in banks:
        ticker = bank["ticker"]
        bank_name = bank["bank_name"]
        print(f"Đang xử lý {ticker}...")

        try:
            equity = fun.equity(ticker)
            statements = {
                "balance_sheet": equity.balance_sheet(period="quarter", source=source),
                "income_statement": equity.income_statement(period="quarter", source=source),
                "cash_flow": equity.cash_flow(period="quarter", source=source),
            }

            bank_periods = set()

            for stmt_type, df in statements.items():
                raw_path = RAW_DIR / f"{ticker}_{stmt_type}.parquet"
                df.to_parquet(raw_path, index=False)

                df_sub = df[df["period"] >= MIN_PERIOD].copy()
                if df_sub.empty:
                    continue

                bank_periods.update(df_sub["period"].unique().tolist())

                parsed = df_sub["period"].apply(parse_period)
                df_std = pd.DataFrame({
                    "ticker": ticker,
                    "bank_name": bank_name,
                    "period": df_sub["period"],
                    "fiscal_year": parsed.apply(lambda x: x[0]),
                    "fiscal_quarter": parsed.apply(lambda x: x[1]),
                    "statement_type": stmt_type,
                    "item_code": df_sub["id"],
                    "item_name": df_sub["name"],
                    "order": df_sub["order"],
                    "level": df_sub["level"],
                    "value": pd.to_numeric(df_sub["value"], errors="coerce") / 1e9,
                    "raw_value": pd.to_numeric(df_sub["value"], errors="coerce"),
                    "raw_unit": df_sub["unit"],
                    "unit": "tỷ VNĐ",
                    "currency": "VND",
                    "source_name": f"vnstock_{source}",
                    "source_url": f"vnstock://fundamental/equity/{ticker}/{stmt_type}?source={source}",
                    "retrieved_at": retrieved_at,
                    "report_date": pd.NA,
                    "consolidated_flag": True,
                    "audited_flag": pd.NA,
                    "data_status": df_sub["value"].apply(lambda v: "MISSING" if pd.isna(v) else "AVAILABLE"),
                    "extraction_method": "api_vnstock_v6",
                    "notes": f"template={df.attrs.get('template', 'TCTD')}; run_id={run_id}",
                })
                all_standardized.append(df_std)

            run_log["banks"][ticker] = {
                "status": "SUCCESS",
                "quarters_count": len(bank_periods),
                "periods": sorted(bank_periods),
            }
            print(f"  -> Xong {ticker}: {len(bank_periods)} kỳ ({min(bank_periods)} đến {max(bank_periods)})")

        except Exception as e:
            run_log["banks"][ticker] = {"status": "FAILED", "error": str(e)}
            print(f"  [LỖI] {ticker}: {e}")

    if all_standardized:
        final_df = pd.concat(all_standardized, ignore_index=True)
        std_path = PROCESSED_DIR / "standardized_statements.parquet"
        final_df.to_parquet(std_path, index=False)
        print(f"\nĐã lưu dữ liệu chuẩn hóa: {std_path} ({len(final_df)} dòng)")

    log_path = PROCESSED_DIR / "etl_run_log.json"
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(run_log, f, ensure_ascii=False, indent=2)
    print(f"Đã lưu nhật ký tải dữ liệu: {log_path}")


if __name__ == "__main__":
    run_fetch_and_standardize()
