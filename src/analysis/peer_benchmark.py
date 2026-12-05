import json
import sys
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

TIERS_PATH = ROOT_DIR / "config" / "bank_tiers.json"
METRICS_PATH = ROOT_DIR / "data" / "processed" / "bank_metrics.parquet"
OUT_PATH = ROOT_DIR / "data" / "processed" / "peer_benchmark.parquet"

BENCHMARK_COLS = [
    "NIM", "NON_NII_TOI", "ROA", "ROE", "CIR",
    "CREDIT_COST", "CREDIT_GROWTH", "DEPOSIT_GROWTH", "LDR_ANALYTICAL",
]


def load_bank_tiers() -> pd.DataFrame:
    with open(TIERS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return pd.DataFrame(data["tiers"])


def run_peer_benchmark() -> pd.DataFrame:
    if not METRICS_PATH.exists():
        raise FileNotFoundError(f"Chưa thấy {METRICS_PATH}. Hãy chạy bank_metrics.py trước.")

    metrics_df = pd.read_parquet(METRICS_PATH)
    tiers_df = load_bank_tiers()[["ticker", "size_tier", "ownership", "business_model"]]

    df = metrics_df.merge(tiers_df, on="ticker", how="left")

    records = []
    for period, p_grp in df.groupby("period"):
        for metric in BENCHMARK_COLS:
            # 1. Trung vị toàn nhóm MVP (n=5)
            valid_all = p_grp[p_grp[metric].notna()]
            all_n = len(valid_all)
            all_median = valid_all[metric].median() if all_n > 0 else float("nan")

            # Xếp hạng trong nhóm MVP (lưu ý CIR và CREDIT_COST càng thấp càng tốt, nhưng ở đây lưu rank giá trị)
            ranks = p_grp[metric].rank(ascending=False, method="min")

            for idx, row in p_grp.iterrows():
                val = row[metric]
                tier_name = row["size_tier"]
                tier_valid = p_grp[(p_grp["size_tier"] == tier_name) & (p_grp[metric].notna())]
                tier_n = len(tier_valid)
                tier_median = tier_valid[metric].median() if tier_n > 0 else float("nan")

                records.append({
                    "ticker": row["ticker"],
                    "period": period,
                    "size_tier": tier_name,
                    "metric": metric,
                    "value": val,
                    "tier_median": tier_median,
                    "tier_sample_size": tier_n,
                    "tier_sample_note": "Mẫu nhỏ (<3 ngân hàng)" if tier_n < 3 else "Đủ mẫu",
                    "mvp_pool_median": all_median,
                    "mvp_sample_size": all_n,
                    "diff_vs_mvp_median": (val - all_median) if pd.notna(val) and pd.notna(all_median) else float("nan"),
                    "rank_in_mvp": int(ranks.loc[idx]) if pd.notna(ranks.loc[idx]) else None,
                })

    out_df = pd.DataFrame(records)
    out_df.to_parquet(OUT_PATH, index=False)
    print(f"Đã lưu Peer Benchmark ({len(out_df)} dòng) ra: {OUT_PATH}\n")

    latest_p = out_df["period"].max()
    sample_view = out_df[(out_df["period"] == latest_p) & (out_df["metric"].isin(["NIM", "ROA", "ROE", "CIR"]))][
        ["ticker", "size_tier", "metric", "value", "mvp_pool_median", "diff_vs_mvp_median", "tier_sample_note"]
    ].round(2)
    print(f"=== MẪU SO SÁNH NHÓM KỲ {latest_p} ===")
    print(sample_view.head(12).to_string(index=False))
    return out_df


if __name__ == "__main__":
    run_peer_benchmark()