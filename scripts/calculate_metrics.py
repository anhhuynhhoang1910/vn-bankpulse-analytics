"""Bước 3: Tính 13 chỉ số tài chính ngân hàng (TTM, bình quân 2 đầu kỳ, YoY) và kiểm định công thức."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
REGISTRY_PATH = ROOT_DIR / "config" / "metric_definitions.json"
STD_PATH = ROOT_DIR / "data" / "processed" / "standardized_statements.parquet"
OUT_PATH = ROOT_DIR / "data" / "processed" / "bank_metrics.parquet"


def compute_flow_ttm(series: pd.Series) -> pd.Series:
    """Cộng dồn 4 quý liên tiếp cho chỉ tiêu dòng (KQKD). Thiếu 1 trong 4 quý trả về NaN."""
    return series.rolling(window=4, min_periods=4).sum()


def compute_avg_balance(series: pd.Series) -> pd.Series:
    """Số dư bình quân cửa sổ TTM = (số dư kỳ t-4 + số dư kỳ t) / 2."""
    return (series.shift(4) + series) / 2.0


def compute_yoy_growth(series: pd.Series) -> pd.Series:
    """Tăng trưởng cùng kỳ năm trước (%) so với kỳ t-4; mẫu số <= 0 trả về NaN."""
    prev = series.shift(4)
    result = pd.Series(index=series.index, dtype="float64")
    valid = prev.notna() & (prev > 0) & series.notna()
    result.loc[valid] = (series.loc[valid] / prev.loc[valid] - 1.0) * 100.0
    return result


def safe_ratio_pct(num: pd.Series, den: pd.Series) -> pd.Series:
    """Tính tỷ lệ (%) an toàn: mẫu số <= 0 hoặc thiếu dữ liệu trả về NaN, giữ nguyên dấu âm ở tử số."""
    res = pd.Series(np.nan, index=num.index, dtype="float64")
    valid = num.notna() & den.notna() & (den > 0)
    res.loc[valid] = (num.loc[valid] / den.loc[valid]) * 100.0
    return res


def validate_metric_formulas(out_df: pd.DataFrame) -> None:
    """Kiểm định nhanh logic công thức tài chính và tính toàn vẹn đầu ra."""
    # Kiểm định mẫu TTM & chia cho 0
    s_ttm = compute_flow_ttm(pd.Series([10.0, 20.0, 30.0, 40.0, 50.0]))
    if not (pd.isna(s_ttm.iloc[2]) and s_ttm.iloc[3] == 100.0 and s_ttm.iloc[4] == 140.0):
        raise ValueError("Lỗi kiểm định công thức TTM.")

    ratio_check = safe_ratio_pct(pd.Series([-50.0, 100.0]), pd.Series([1000.0, 0.0]))
    if not (np.isclose(ratio_check.iloc[0], -5.0) and pd.isna(ratio_check.iloc[1])):
        raise ValueError("Lỗi kiểm định giữ dấu hoàn nhập dự phòng âm hoặc chia cho 0.")

    # Kiểm định bảng kết quả đầu ra
    if out_df["ticker"].nunique() < 5:
        raise ValueError("Thiếu số lượng ngân hàng đầu ra.")

    for col in ["CASA", "NPL", "LLR", "COF"]:
        if not out_df[col].isna().all():
            raise ValueError(f"Chỉ tiêu thiếu thuyết minh {col} phải giữ nguyên NaN.")


def calculate_all_metrics() -> pd.DataFrame:
    """Tính 13 chỉ số cho toàn bộ ngân hàng và xuất ra data/processed/bank_metrics.parquet."""
    if not STD_PATH.exists():
        raise FileNotFoundError(f"Chưa thấy {STD_PATH}. Hãy chạy scripts/fetch_data.py trước.")

    df = pd.read_parquet(STD_PATH)
    with open(REGISTRY_PATH, "r", encoding="utf-8") as f:
        metric_version = json.load(f)["metric_version"]

    wide = df.pivot_table(
        index=["ticker", "bank_name", "period", "fiscal_year", "fiscal_quarter"],
        columns="item_code",
        values="value",
        aggfunc="first",
    ).reset_index()
    wide = wide.sort_values(["ticker", "fiscal_year", "fiscal_quarter"]).reset_index(drop=True)

    results = []
    for _, grp in wide.groupby("ticker", sort=False):
        g = grp.copy().reset_index(drop=True)

        total_assets = g.get("BS_TOTAL_ASSETS")
        loans = g.get("BS_LOANS_TO_CUSTOMERS")
        deposits = g.get("BS_CUSTOMER_DEPOSITS")
        equity = g.get("BS_EQUITY")
        mi_bs = g.get("BS_MINORITY_INTEREST", pd.Series(0.0, index=g.index)).fillna(0.0)
        parent_equity = equity - mi_bs

        earning_assets = (
            g.get("BS_BALANCES_WITH_SBV", 0.0).fillna(0.0)
            + g.get("BS_PLACEMENTS_AND_LOANS_TO_CREDIT_INSTITUTIONS", 0.0).fillna(0.0)
            + g.get("BS_TRADING_SECURITIES", 0.0).fillna(0.0)
            + loans
            + g.get("BS_INVESTMENT_SECURITIES", 0.0).fillna(0.0)
        )

        nii_ttm = compute_flow_ttm(g["IS_NET_INTEREST_INCOME"])
        toi_ttm = compute_flow_ttm(g["IS_TOTAL_OPERATING_INCOME"])
        opex_ttm = compute_flow_ttm(g["IS_OPERATING_EXPENSES"]).abs()
        prov_ttm = -compute_flow_ttm(g["IS_PROVISION_FOR_CREDIT_LOSSES"])
        lnst_ttm = compute_flow_ttm(g["IS_NET_PROFIT_AFTER_TAX"])
        parent_lnst_ttm = compute_flow_ttm(g["IS_PROFIT_AFTER_TAX_FOR_SHAREHOLDERS_OF_PARENT_COMPANY"])

        avg_assets = compute_avg_balance(total_assets)
        avg_earning_assets = compute_avg_balance(earning_assets)
        avg_loans = compute_avg_balance(loans)
        avg_parent_equity = compute_avg_balance(parent_equity)

        g["NIM"] = safe_ratio_pct(nii_ttm, avg_earning_assets)
        g["NON_NII_TOI"] = safe_ratio_pct(toi_ttm - nii_ttm, toi_ttm)
        g["ROA"] = safe_ratio_pct(lnst_ttm, avg_assets)
        g["ROE"] = safe_ratio_pct(parent_lnst_ttm, avg_parent_equity)
        g["CIR"] = safe_ratio_pct(opex_ttm, toi_ttm)
        g["CREDIT_COST"] = safe_ratio_pct(prov_ttm, avg_loans)
        g["CREDIT_GROWTH"] = compute_yoy_growth(loans)
        g["DEPOSIT_GROWTH"] = compute_yoy_growth(deposits)
        g["LDR_ANALYTICAL"] = safe_ratio_pct(loans, deposits)

        # 4 chỉ số phụ thuộc thuyết minh BCTC -> giữ NaN (N/A)
        g["CASA"] = np.nan
        g["COF"] = np.nan
        g["NPL"] = np.nan
        g["LLR"] = np.nan

        g["metric_version"] = metric_version
        g["credit_cost_note"] = np.where(prov_ttm < 0, "Hoàn nhập dự phòng ròng", "")
        results.append(g)

    final_df = pd.concat(results, ignore_index=True)
    metric_cols = [
        "ticker", "bank_name", "period", "fiscal_year", "fiscal_quarter",
        "NIM", "NON_NII_TOI", "ROA", "ROE", "CIR", "CREDIT_COST",
        "CREDIT_GROWTH", "DEPOSIT_GROWTH", "LDR_ANALYTICAL",
        "CASA", "COF", "NPL", "LLR",
        "metric_version", "credit_cost_note",
    ]
    out_df = final_df[metric_cols].copy()
    validate_metric_formulas(out_df)

    out_df.to_parquet(OUT_PATH, index=False)
    print(f"Đã tính, kiểm định công thức và lưu {len(out_df)} dòng chỉ số ra: {OUT_PATH}\n")

    latest = out_df[out_df["period"] == out_df["period"].max()][
        ["ticker", "period", "NIM", "ROA", "ROE", "CIR", "CREDIT_COST", "CREDIT_GROWTH", "DEPOSIT_GROWTH", "LDR_ANALYTICAL"]
    ].round(2)
    print("=== BẢNG KPI KỲ MỚI NHẤT (ĐƠN VỊ: %) ===")
    print(latest.to_string(index=False))
    return out_df


if __name__ == "__main__":
    calculate_all_metrics()
