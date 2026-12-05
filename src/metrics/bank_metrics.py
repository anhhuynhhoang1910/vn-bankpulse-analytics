import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Đảm bảo import được từ src dù chạy trực tiếp file này
ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.metrics.metric_registry import load_metric_registry
from src.metrics.ttm import compute_avg_balance, compute_flow_ttm, compute_yoy_growth

STD_PATH = ROOT_DIR / "data" / "processed" / "standardized_statements.parquet"
OUT_PATH = ROOT_DIR / "data" / "processed" / "bank_metrics.parquet"


def safe_ratio_pct(num: pd.Series, den: pd.Series) -> pd.Series:
    res = pd.Series(np.nan, index=num.index, dtype="float64")
    valid = num.notna() & den.notna() & (den > 0)
    res.loc[valid] = (num.loc[valid] / den.loc[valid]) * 100.0
    return res


def calculate_all_metrics() -> pd.DataFrame:
    if not STD_PATH.exists():
        raise FileNotFoundError(f"Chưa thấy {STD_PATH}. Hãy chạy etl_pipeline.py trước.")

    df = pd.read_parquet(STD_PATH)
    registry = load_metric_registry()
    metric_version = registry["metric_version"]

    # Pivot từ dạng dòng sang bảng theo (ticker, period)
    wide = df.pivot_table(
        index=["ticker", "bank_name", "period", "fiscal_year", "fiscal_quarter"],
        columns="item_code",
        values="value",
        aggfunc="first",
    ).reset_index()

    wide = wide.sort_values(["ticker", "fiscal_year", "fiscal_quarter"]).reset_index(drop=True)

    results = []
    for ticker, grp in wide.groupby("ticker", sort=False):
        g = grp.copy().reset_index(drop=True)

        # --- Chuẩn bị các cấu phần gốc ---
        total_assets = g.get("BS_TOTAL_ASSETS")
        loans = g.get("BS_LOANS_TO_CUSTOMERS")
        deposits = g.get("BS_CUSTOMER_DEPOSITS")
        equity = g.get("BS_EQUITY")
        mi_bs = g.get("BS_MINORITY_INTEREST", pd.Series(0.0, index=g.index)).fillna(0.0)
        parent_equity = equity - mi_bs

        # Tài sản sinh lời = Tiền gửi NHNN + Tiền gửi/cho vay TCTD + CK kinh doanh + Cho vay KH + CK đầu tư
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
        # Chi phí dự phòng gốc mang dấu âm khi trích lập -> đổi dấu thành chi phí dương; giữ âm nếu hoàn nhập
        prov_ttm = -compute_flow_ttm(g["IS_PROVISION_FOR_CREDIT_LOSSES"])
        lnst_ttm = compute_flow_ttm(g["IS_NET_PROFIT_AFTER_TAX"])
        parent_lnst_ttm = compute_flow_ttm(g["IS_PROFIT_AFTER_TAX_FOR_SHAREHOLDERS_OF_PARENT_COMPANY"])

        avg_assets = compute_avg_balance(total_assets)
        avg_earning_assets = compute_avg_balance(earning_assets)
        avg_loans = compute_avg_balance(loans)
        avg_parent_equity = compute_avg_balance(parent_equity)

        # --- Tính 13 chỉ số ---
        g["NIM"] = safe_ratio_pct(nii_ttm, avg_earning_assets)
        g["NON_NII_TOI"] = safe_ratio_pct(toi_ttm - nii_ttm, toi_ttm)
        g["ROA"] = safe_ratio_pct(lnst_ttm, avg_assets)
        g["ROE"] = safe_ratio_pct(parent_lnst_ttm, avg_parent_equity)
        g["CIR"] = safe_ratio_pct(opex_ttm, toi_ttm)
        g["CREDIT_COST"] = safe_ratio_pct(prov_ttm, avg_loans)
        g["CREDIT_GROWTH"] = compute_yoy_growth(loans)
        g["DEPOSIT_GROWTH"] = compute_yoy_growth(deposits)
        g["LDR_ANALYTICAL"] = safe_ratio_pct(loans, deposits)

        # 4 chỉ số chưa đủ dữ liệu thuyết minh/chi tiết -> giữ NaN (N/A)
        g["CASA"] = np.nan
        g["COF"] = np.nan
        g["NPL"] = np.nan
        g["LLR"] = np.nan

        g["metric_version"] = metric_version
        g["credit_cost_note"] = np.where(prov_ttm < 0, "Hoàn nhập dự phòng ròng", "")
        results.append(g)

    final_df = pd.concat(results, ignore_index=True)

    # Giữ lại các cột cần thiết cho phân tích & dashboard
    metric_cols = [
        "ticker", "bank_name", "period", "fiscal_year", "fiscal_quarter",
        "NIM", "NON_NII_TOI", "ROA", "ROE", "CIR", "CREDIT_COST",
        "CREDIT_GROWTH", "DEPOSIT_GROWTH", "LDR_ANALYTICAL",
        "CASA", "COF", "NPL", "LLR",
        "metric_version", "credit_cost_note",
    ]
    out_df = final_df[metric_cols].copy()
    out_df.to_parquet(OUT_PATH, index=False)
    print(f"Đã tính và lưu {len(out_df)} dòng chỉ số ra: {OUT_PATH}\n")

    # In bảng KPI kỳ mới nhất (2026-Q3) của 5 ngân hàng
    latest = out_df[out_df["period"] == out_df["period"].max()][
        ["ticker", "period", "NIM", "ROA", "ROE", "CIR", "CREDIT_COST", "CREDIT_GROWTH", "DEPOSIT_GROWTH", "LDR_ANALYTICAL"]
    ].round(2)
    print("=== BẢNG KPI KỲ MỚI NHẤT (ĐƠN VỊ: %) ===")
    print(latest.to_string(index=False))
    return out_df


if __name__ == "__main__":
    calculate_all_metrics()