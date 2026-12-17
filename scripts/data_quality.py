"""Bước 2: Kiểm tra chất lượng dữ liệu đầu vào và xuất Ma trận độ phủ 12 chỉ tiêu cốt lõi."""

from pathlib import Path
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
STD_PATH = PROCESSED_DIR / "standardized_statements.parquet"

CORE_ITEMS = [
    "BS_TOTAL_ASSETS",
    "BS_LOANS_TO_CUSTOMERS",
    "BS_CUSTOMER_DEPOSITS",
    "BS_TOTAL_LIABILITIES",
    "BS_EQUITY",
    "BS_MINORITY_INTEREST",
    "IS_NET_INTEREST_INCOME",
    "IS_TOTAL_OPERATING_INCOME",
    "IS_OPERATING_EXPENSES",
    "IS_PROVISION_FOR_CREDIT_LOSSES",
    "IS_NET_PROFIT_AFTER_TAX",
    "IS_PROFIT_AFTER_TAX_FOR_SHAREHOLDERS_OF_PARENT_COMPANY",
]


def run_data_quality_checks() -> pd.DataFrame:
    """Kiểm định tính duy nhất, số kỳ, dấu chi phí, đẳng thức kế toán và xuất ma trận độ phủ."""
    if not STD_PATH.exists():
        raise FileNotFoundError(f"Chưa thấy file {STD_PATH}. Hãy chạy scripts/fetch_data.py trước.")

    df = pd.read_parquet(STD_PATH)
    print("=== BÁO CÁO KIỂM TRA CHẤT LƯỢNG DỮ LIỆU (DATA QUALITY) ===\n")

    dup_mask = df.duplicated(subset=["ticker", "period", "statement_type", "item_code"], keep=False)
    n_dups = int(dup_mask.sum())
    print(f"1. [Định danh] Số dòng trùng khóa chính: {n_dups} {'(ĐẠT)' if n_dups == 0 else '(LỖI!)'}")

    q_counts = df.groupby("ticker")["period"].nunique()
    print("2. [Kỳ báo cáo] Số quý theo ngân hàng:")
    for ticker, cnt in q_counts.items():
        status = "ĐẠT (>=15)" if cnt >= 15 else "THIẾU (<15)"
        print(f"   - {ticker}: {cnt} quý -> {status}")

    units = df["unit"].unique().tolist()
    opex = df[df["item_code"] == "IS_OPERATING_EXPENSES"]["raw_value"].dropna()
    pos_opex = int((opex > 0).sum())
    print(f"3. [Đơn vị/Dấu] Đơn vị chuẩn: {units} | Số kỳ Chi phí HĐ dương bất thường: {pos_opex}")

    bs_pivot = df[df["statement_type"] == "balance_sheet"].pivot_table(
        index=["ticker", "period"], columns="item_code", values="value", aggfunc="first"
    )
    if {"BS_TOTAL_ASSETS", "BS_TOTAL_LIABILITIES", "BS_EQUITY"}.issubset(bs_pivot.columns):
        diff = (bs_pivot["BS_TOTAL_ASSETS"] - (bs_pivot["BS_TOTAL_LIABILITIES"] + bs_pivot["BS_EQUITY"])).abs()
        bad_eq = diff[diff > 0.1]
        print(f"4. [Logic kế toán] Số kỳ lệch đẳng thức Tài sản = Nợ + VCSH (>0.1 tỷ): {len(bad_eq)}")
        if not bad_eq.empty:
            print(f"   Chi tiết kỳ lệch:\n{bad_eq}")

    toi = df[df["item_code"] == "IS_TOTAL_OPERATING_INCOME"]["value"]
    zero_toi = int((toi == 0).sum())
    print(f"5. [Đầu vào metric] Số kỳ TOI = 0: {zero_toi}")

    core_df = df[df["item_code"].isin(CORE_ITEMS)].copy()
    coverage_matrix = core_df.pivot_table(
        index=["ticker", "period"],
        columns="item_code",
        values="data_status",
        aggfunc="first",
        fill_value="MISSING",
    ).reset_index()

    cov_path = PROCESSED_DIR / "data_coverage_matrix.parquet"
    coverage_matrix.to_parquet(cov_path, index=False)

    print("\n6. [Tính đầy đủ] Tỷ lệ AVAILABLE trên 12 trường cốt lõi:")
    for ticker, grp in core_df.groupby("ticker"):
        total = len(grp)
        avail = int((grp["data_status"] == "AVAILABLE").sum())
        pct = (avail / total * 100) if total else 0.0
        print(f"   - {ticker}: {avail}/{total} ô ({pct:.1f}%)")

    print(f"\nĐã lưu Ma trận độ phủ: {cov_path}")
    return coverage_matrix


if __name__ == "__main__":
    run_data_quality_checks()
