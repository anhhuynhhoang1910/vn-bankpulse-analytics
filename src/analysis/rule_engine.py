import json
import sys
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.analysis.narrative import format_signal_message
from src.metrics.ttm import compute_flow_ttm, compute_yoy_growth

THRESHOLDS_PATH = ROOT_DIR / "config" / "thresholds.json"
METRICS_PATH = ROOT_DIR / "data" / "processed" / "bank_metrics.parquet"
BENCHMARK_PATH = ROOT_DIR / "data" / "processed" / "peer_benchmark.parquet"
STD_PATH = ROOT_DIR / "data" / "processed" / "standardized_statements.parquet"
OUT_PATH = ROOT_DIR / "data" / "processed" / "risk_signals.parquet"


def load_thresholds() -> dict:
    with open(THRESHOLDS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def evaluate_bank_rules(
    row: pd.Series,
    prev_yoy_row: pd.Series | None,
    peer_roa_median: float,
    peer_cir_median: float,
    cfg: dict,
) -> list[dict]:
    rules_cfg = cfg["rules"]
    version = cfg["version"]
    signals = []

    # 1. RF-01: Chất lượng tài sản (thiếu NPL/LLR -> INSUFFICIENT_DATA)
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

    # 2. RF-02: Áp lực huy động tương đối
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

    # 3. RF-03: Suy giảm CASA (thiếu CASA/COF -> INSUFFICIENT_DATA)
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

    # 4. RF-04: Hiệu quả vận hành (CIR tăng trong khi TOI đi ngang hoặc giảm)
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

    # 5. RF-05: Chất lượng tăng trưởng lợi nhuận (LNST tăng nhanh hơn NII hoặc hoàn nhập dự phòng)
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

    # 6. POS-01: Tín hiệu tích cực (NIM cải thiện, ROA > median, CIR <= median)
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


def run_rule_engine() -> pd.DataFrame:
    cfg = load_thresholds()
    metrics_df = pd.read_parquet(METRICS_PATH)
    bench_df = pd.read_parquet(BENCHMARK_PATH)
    std_df = pd.read_parquet(STD_PATH)

    # Tính thêm tăng trưởng YoY của TOI TTM, NII TTM, LNST TTM từ standardized_statements
    flow_wide = std_df[std_df["item_code"].isin([
        "IS_TOTAL_OPERATING_INCOME", "IS_NET_INTEREST_INCOME", "IS_NET_PROFIT_AFTER_TAX"
    ])].pivot_table(index=["ticker", "period", "fiscal_year", "fiscal_quarter"], columns="item_code", values="value", aggfunc="first").reset_index()
    flow_wide = flow_wide.sort_values(["ticker", "fiscal_year", "fiscal_quarter"])

    flow_yoy_list = []
    for _, grp in flow_wide.groupby("ticker", sort=False):
        g = grp.copy()
        g["TOI_TTM_YOY"] = compute_yoy_growth(compute_flow_ttm(g["IS_TOTAL_OPERATING_INCOME"]))
        g["NII_TTM_YOY"] = compute_yoy_growth(compute_flow_ttm(g["IS_NET_INTEREST_INCOME"]))
        g["LNST_TTM_YOY"] = compute_yoy_growth(compute_flow_ttm(g["IS_NET_PROFIT_AFTER_TAX"]))
        flow_yoy_list.append(g[["ticker", "period", "TOI_TTM_YOY", "NII_TTM_YOY", "LNST_TTM_YOY"]])

    flow_yoy_df = pd.concat(flow_yoy_list, ignore_index=True)
    df = metrics_df.merge(flow_yoy_df, on=["ticker", "period"], how="left")
    df = df.sort_values(["ticker", "fiscal_year", "fiscal_quarter"]).reset_index(drop=True)

    # Tra cứu trung vị ROA, CIR theo kỳ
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

            sigs = evaluate_bank_rules(row, prev_row, roa_med, cir_med, cfg)
            for s in sigs:
                s["ticker"] = ticker
                s["period"] = p
                all_signals.append(s)

    out_df = pd.DataFrame(all_signals)
    out_df.to_parquet(OUT_PATH, index=False)
    print(f"Đã lưu Risk Signals ({len(out_df)} dòng) ra: {OUT_PATH}\n")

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
    run_rule_engine()