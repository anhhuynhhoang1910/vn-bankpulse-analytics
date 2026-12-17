"""Bước 4: Đối chiếu nhóm tương đồng (Peer Benchmark) và sàng lọc tín hiệu rủi ro (RF-01..05, POS-01)."""

import json
from pathlib import Path

import pandas as pd

from scripts.calculate_metrics import compute_flow_ttm, compute_yoy_growth

ROOT_DIR = Path(__file__).resolve().parent.parent
TIERS_PATH = ROOT_DIR / "config" / "bank_tiers.json"
THRESHOLDS_PATH = ROOT_DIR / "config" / "thresholds.json"
STD_PATH = ROOT_DIR / "data" / "processed" / "standardized_statements.parquet"
METRICS_PATH = ROOT_DIR / "data" / "processed" / "bank_metrics.parquet"
BENCHMARK_OUT = ROOT_DIR / "data" / "processed" / "peer_benchmark.parquet"
SIGNALS_OUT = ROOT_DIR / "data" / "processed" / "risk_signals.parquet"

BENCHMARK_COLS = [
    "NIM", "NON_NII_TOI", "ROA", "ROE", "CIR",
    "CREDIT_COST", "CREDIT_GROWTH", "DEPOSIT_GROWTH", "LDR_ANALYTICAL",
]


def format_signal_message(
    rule_id: str,
    rule_name: str,
    status: str,
    evidence: str,
    limit_note: str,
) -> str:
    """Sinh thông điệp diễn giải tín hiệu sàng lọc kèm lưu ý giới hạn kết luận."""
    if status == "INSUFFICIENT_DATA":
        return (
            f"[{rule_id} - {rule_name}] Không đủ dữ liệu để đánh giá. "
            f"Chi tiết: {evidence}. (Lưu ý: không đồng nghĩa không có rủi ro)."
        )
    if status == "TRIGGERED":
        return (
            f"[{rule_id} - {rule_name}] Đã kích hoạt theo dữ liệu hiện có: {evidence}. "
            f"Đây là tín hiệu cần xem xét thêm; {limit_note}"
        )
    return f"[{rule_id} - {rule_name}] Chưa kích hoạt ({evidence})."


def run_peer_benchmark() -> pd.DataFrame:
    """Tính trung vị nhóm, trung vị phân khúc, chênh lệch (pp) và thứ hạng theo từng kỳ."""
    if not METRICS_PATH.exists():
        raise FileNotFoundError(f"Chưa thấy {METRICS_PATH}. Hãy chạy calculate_metrics.py trước.")

    metrics_df = pd.read_parquet(METRICS_PATH)
    with open(TIERS_PATH, "r", encoding="utf-8") as f:
        tiers_df = pd.DataFrame(json.load(f)["tiers"])[["ticker", "size_tier", "ownership", "business_model"]]

    df = metrics_df.merge(tiers_df, on="ticker", how="left")

    records = []
    for period, p_grp in df.groupby("period"):
        for metric in BENCHMARK_COLS:
            valid_all = p_grp[p_grp[metric].notna()]
            all_n = len(valid_all)
            all_median = valid_all[metric].median() if all_n > 0 else float("nan")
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
    out_df.to_parquet(BENCHMARK_OUT, index=False)
    print(f"\nĐã lưu Peer Benchmark ({len(out_df)} dòng) ra: {BENCHMARK_OUT}")
    return out_df


def evaluate_bank_rules(
    row: pd.Series,
    prev_yoy_row: pd.Series | None,
    peer_roa_median: float,
    peer_cir_median: float,
    cfg: dict,
) -> list[dict]:
    """Đánh giá 6 quy tắc sàng lọc cho một dòng ngân hàng-kỳ."""
    rules_cfg = cfg["rules"]
    version = cfg["version"]
    signals = []

    if rules_cfg["RF-01"]["enabled"]:
        if pd.isna(row.get("NPL")) or pd.isna(row.get("LLR")):
            status = "INSUFFICIENT_DATA"
            ev = "Thiếu dữ liệu thuyết minh NPL và LLR"
        else:
            status = "NOT_TRIGGERED"
            ev = f"NPL={row['NPL']:.2f}%, LLR={row['LLR']:.2f}%"
        signals.append({
            "rule_id": "RF-01",
            "rule_name": rules_cfg["RF-01"]["name"],
            "signal_type": "RED_FLAG",
            "status": status,
            "evidence": ev,
            "message": format_signal_message("RF-01", rules_cfg["RF-01"]["name"], status, ev, "vui lòng kiểm tra cơ cấu nợ và thuyết minh."),
            "threshold_version": version,
        })

    if rules_cfg["RF-02"]["enabled"]:
        cg = row.get("CREDIT_GROWTH")
        dg = row.get("DEPOSIT_GROWTH")
        ldr = row.get("LDR_ANALYTICAL")
        prev_ldr = prev_yoy_row.get("LDR_ANALYTICAL") if prev_yoy_row is not None else float("nan")
        if pd.isna(cg) or pd.isna(dg) or pd.isna(ldr) or pd.isna(prev_ldr):
            status = "INSUFFICIENT_DATA"
            ev = "Thiếu dữ liệu tăng trưởng tín dụng, huy động hoặc LDR kỳ so sánh"
        else:
            gap = cg - dg
            ldr_delta = ldr - prev_ldr
            th = rules_cfg["RF-02"]
            triggered = (gap >= th["credit_minus_deposit_pp"]) and (ldr_delta >= th["ldr_yoy_increase_pp"])
            status = "TRIGGERED" if triggered else "NOT_TRIGGERED"
            ev = f"Tăng trưởng tín dụng ({cg:.2f}%) - huy động ({dg:.2f}%) = {gap:+.2f} pp; LDR phân tích đổi {ldr_delta:+.2f} pp YoY (hiện tại {ldr:.2f}%)"
        signals.append({
            "rule_id": "RF-02",
            "rule_name": rules_cfg["RF-02"]["name"],
            "signal_type": "RED_FLAG",
            "status": status,
            "evidence": ev,
            "message": format_signal_message("RF-02", rules_cfg["RF-02"]["name"], status, ev, "đây là áp lực tương đối, không kết luận thiếu thanh khoản chỉ từ một tỷ lệ."),
            "threshold_version": version,
        })

    if rules_cfg["RF-03"]["enabled"]:
        status = "INSUFFICIENT_DATA"
        ev = "Thiếu dữ liệu thuyết minh CASA và COF"
        signals.append({
            "rule_id": "RF-03",
            "rule_name": rules_cfg["RF-03"]["name"],
            "signal_type": "RED_FLAG",
            "status": status,
            "evidence": ev,
            "message": format_signal_message("RF-03", rules_cfg["RF-03"]["name"], status, ev, "cần bổ sung dữ liệu thuyết minh tiền gửi không kỳ hạn."),
            "threshold_version": version,
        })

    if rules_cfg["RF-04"]["enabled"]:
        cir = row.get("CIR")
        prev_cir = prev_yoy_row.get("CIR") if prev_yoy_row is not None else float("nan")
        toi_yoy = row.get("TOI_TTM_YOY")
        if pd.isna(cir) or pd.isna(prev_cir) or pd.isna(toi_yoy):
            status = "INSUFFICIENT_DATA"
            ev = "Thiếu CIR kỳ so sánh hoặc tăng trưởng TOI TTM"
        else:
            cir_delta = cir - prev_cir
            th = rules_cfg["RF-04"]
            triggered = (cir_delta >= th["cir_yoy_increase_pp"]) and (toi_yoy <= th["toi_yoy_max_pct"])
            status = "TRIGGERED" if triggered else "NOT_TRIGGERED"
            ev = f"CIR đổi {cir_delta:+.2f} pp YoY (hiện tại {cir:.2f}%), TOI TTM tăng {toi_yoy:+.2f}% YoY"
        signals.append({
            "rule_id": "RF-04",
            "rule_name": rules_cfg["RF-04"]["name"],
            "signal_type": "RED_FLAG",
            "status": status,
            "evidence": ev,
            "message": format_signal_message("RF-04", rules_cfg["RF-04"]["name"], status, ev, "vui lòng kiểm tra cấu phần chi phí hoạt động và thu nhập ngoài lãi."),
            "threshold_version": version,
        })

    if rules_cfg["RF-05"]["enabled"]:
        lnst_yoy = row.get("LNST_TTM_YOY")
        nii_yoy = row.get("NII_TTM_YOY")
        cc = row.get("CREDIT_COST")
        if pd.isna(lnst_yoy) or pd.isna(nii_yoy) or pd.isna(cc):
            status = "INSUFFICIENT_DATA"
            ev = "Thiếu tăng trưởng LNST TTM, NII TTM hoặc Credit Cost"
        else:
            gap = lnst_yoy - nii_yoy
            th = rules_cfg["RF-05"]
            triggered = (gap >= th["lnst_minus_nii_yoy_pp"]) or (cc < 0)
            status = "TRIGGERED" if triggered else "NOT_TRIGGERED"
            ev = f"LNST TTM ({lnst_yoy:+.2f}% YoY) so với Thu nhập lãi thuần TTM ({nii_yoy:+.2f}% YoY), Credit Cost={cc:.2f}%"
        signals.append({
            "rule_id": "RF-05",
            "rule_name": rules_cfg["RF-05"]["name"],
            "signal_type": "RED_FLAG",
            "status": status,
            "evidence": ev,
            "message": format_signal_message("RF-05", rules_cfg["RF-05"]["name"], status, ev, "vui lòng phân rã thu nhập khác và mức hoàn nhập dự phòng trước khi kết luận."),
            "threshold_version": version,
        })

    if rules_cfg["POS-01"]["enabled"]:
        nim = row.get("NIM")
        prev_nim = prev_yoy_row.get("NIM") if prev_yoy_row is not None else float("nan")
        roa = row.get("ROA")
        cir = row.get("CIR")
        if pd.isna(nim) or pd.isna(prev_nim) or pd.isna(roa) or pd.isna(cir) or pd.isna(peer_roa_median):
            status = "INSUFFICIENT_DATA"
            ev = "Thiếu NIM kỳ so sánh hoặc trung vị ROA/CIR nhóm"
        else:
            nim_delta = nim - prev_nim
            th = rules_cfg["POS-01"]
            triggered = (nim_delta >= th["nim_yoy_increase_pp"]) and (roa >= peer_roa_median) and (cir <= peer_cir_median)
            status = "TRIGGERED" if triggered else "NOT_TRIGGERED"
            ev = f"NIM đổi {nim_delta:+.2f} pp YoY ({nim:.2f}%), ROA={roa:.2f}% (median {peer_roa_median:.2f}%), CIR={cir:.2f}% (median {peer_cir_median:.2f}%)"
        signals.append({
            "rule_id": "POS-01",
            "rule_name": rules_cfg["POS-01"]["name"],
            "signal_type": "POSITIVE",
            "status": status,
            "evidence": ev,
            "message": format_signal_message("POS-01", rules_cfg["POS-01"]["name"], status, ev, "đây là tín hiệu tích cực về sinh lời/hiệu quả, chưa bao gồm NPL/LLR và không phải chứng nhận an toàn."),
            "threshold_version": version,
        })

    return signals


def run_rule_screening() -> pd.DataFrame:
    """Chạy sàng lọc 6 quy tắc trên toàn bộ dữ liệu và xuất data/processed/risk_signals.parquet."""
    with open(THRESHOLDS_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    # Kiểm định nhanh: thiếu dữ liệu không kích hoạt cảnh báo giả
    missing_check = {s["rule_id"]: s["status"] for s in evaluate_bank_rules(
        pd.Series({"NPL": float("nan"), "LLR": float("nan"), "CREDIT_GROWTH": float("nan")}),
        None, 1.5, 32.0, cfg
    )}
    if missing_check["RF-01"] != "INSUFFICIENT_DATA" or missing_check["RF-02"] != "INSUFFICIENT_DATA":
        raise ValueError("Lỗi kiểm định nguyên tắc không kích hoạt cảnh báo khi thiếu dữ liệu.")

    metrics_df = pd.read_parquet(METRICS_PATH)
    bench_df = pd.read_parquet(BENCHMARK_OUT)
    std_df = pd.read_parquet(STD_PATH)

    flow_wide = std_df[std_df["item_code"].isin([
        "IS_TOTAL_OPERATING_INCOME", "IS_NET_INTEREST_INCOME", "IS_NET_PROFIT_AFTER_TAX"
    ])].pivot_table(
        index=["ticker", "period", "fiscal_year", "fiscal_quarter"],
        columns="item_code",
        values="value",
        aggfunc="first",
    ).reset_index().sort_values(["ticker", "fiscal_year", "fiscal_quarter"])

    flow_yoy_list = []
    for _, grp in flow_wide.groupby("ticker", sort=False):
        g = grp.copy()
        g["TOI_TTM_YOY"] = compute_yoy_growth(compute_flow_ttm(g["IS_TOTAL_OPERATING_INCOME"]))
        g["NII_TTM_YOY"] = compute_yoy_growth(compute_flow_ttm(g["IS_NET_INTEREST_INCOME"]))
        g["LNST_TTM_YOY"] = compute_yoy_growth(compute_flow_ttm(g["IS_NET_PROFIT_AFTER_TAX"]))
        flow_yoy_list.append(g[["ticker", "period", "TOI_TTM_YOY", "NII_TTM_YOY", "LNST_TTM_YOY"]])

    df = metrics_df.merge(pd.concat(flow_yoy_list, ignore_index=True), on=["ticker", "period"], how="left")
    df = df.sort_values(["ticker", "fiscal_year", "fiscal_quarter"]).reset_index(drop=True)

    medians = bench_df[bench_df["metric"].isin(["ROA", "CIR"])].pivot_table(
        index="period", columns="metric", values="mvp_pool_median", aggfunc="first"
    )

    all_signals = []
    for ticker, grp in df.groupby("ticker", sort=False):
        g = grp.reset_index(drop=True)
        for i in range(len(g)):
            row = g.iloc[i]
            prev_row = g.iloc[i - 4] if i >= 4 else None
            p = row["period"]
            roa_med = medians.loc[p, "ROA"] if p in medians.index and "ROA" in medians.columns else float("nan")
            cir_med = medians.loc[p, "CIR"] if p in medians.index and "CIR" in medians.columns else float("nan")

            for sig in evaluate_bank_rules(row, prev_row, roa_med, cir_med, cfg):
                sig["ticker"] = ticker
                sig["period"] = p
                all_signals.append(sig)

    out_df = pd.DataFrame(all_signals)
    out_df.to_parquet(SIGNALS_OUT, index=False)
    print(f"Đã lưu Risk Signals ({len(out_df)} dòng) ra: {SIGNALS_OUT}\n")

    latest_p = out_df["period"].max()
    triggered_latest = out_df[(out_df["period"] == latest_p) & (out_df["status"] == "TRIGGERED")]
    print(f"=== CÁC TÍN HIỆU KÍCH HOẠT KỲ {latest_p} ===")
    if triggered_latest.empty:
        print("Không có tín hiệu nào kích hoạt ở kỳ mới nhất.")
    else:
        for _, r in triggered_latest.iterrows():
            print(f"- {r['ticker']} | {r['message']}")
    return out_df


if __name__ == "__main__":
    run_peer_benchmark()
    run_rule_screening()
