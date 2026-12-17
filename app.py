import json
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from rapidfuzz import process

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts.export_report import build_excel_report_bytes

PROCESSED_DIR = ROOT_DIR / "data" / "processed"
CONFIG_DIR = ROOT_DIR / "config"

st.set_page_config(
    page_title="Phân tích BCTC Ngân hàng",
    layout="wide",
    initial_sidebar_state="expanded",
)

EDITORIAL_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500;600&family=Newsreader:opsz,wght@6..72,500;6..72,600&display=swap');

#MainMenu, footer {visibility: hidden;}

html, body, [class*="css"] {
    font-family: 'Be Vietnam Pro', sans-serif;
    color: #141413;
}

[data-testid="stAppViewContainer"] {
    background-color: #FAF8F5;
}

.block-container {
    padding-top: 3rem;
    padding-bottom: 2.5rem;
    max-width: 1320px;
}

/* Sidebar gọn, đường kẻ mảnh */
[data-testid="stSidebar"] {
    background-color: #F2EFE9;
    border-right: 1px solid #DDD8CE;
}
[data-testid="stSidebar"] h2 {
    font-family: 'Newsreader', serif;
    font-size: 1.35rem;
    font-weight: 600;
    color: #141413;
    margin-bottom: 0.25rem;
}

/* Multiselect tag trung tính, không dùng đỏ tươi */
span[data-baseweb="tag"] {
    background-color: #EAE5DC !important;
    border: 1px solid #C8C1B4 !important;
    color: #141413 !important;
    border-radius: 3px !important;
}
span[data-baseweb="tag"] svg {
    fill: #5C5B57 !important;
}

/* Focus state cho bàn phím */
button:focus-visible, input:focus-visible, select:focus-visible {
    outline: 2px solid #8C1D40 !important;
    outline-offset: 2px;
}

/* Dải định danh đầu trang */
.masthead {
    border-top: 2px solid #141413;
    border-bottom: 1px solid #DDD8CE;
    padding: 0.9rem 0 0.85rem 0;
    margin-bottom: 1.25rem;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 1rem;
}
.masthead-title {
    font-family: 'Newsreader', serif;
    font-size: 1.75rem;
    font-weight: 600;
    color: #141413;
    line-height: 1.2;
    margin: 0;
}
.masthead-meta {
    font-size: 0.85rem;
    color: #5C5B57;
    margin-top: 0.25rem;
}
.masthead-right {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.8rem;
    color: #5C5B57;
    font-variant-numeric: tabular-nums;
}

/* Khu vực Hero 4 chỉ số trọng tâm (không bọc card, dùng hairline dọc) */
.hero-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    border-top: 1px solid #141413;
    border-bottom: 1px solid #DDD8CE;
    background-color: #FAF8F5;
    margin-bottom: 1.5rem;
}
.hero-cell {
    padding: 0.9rem 1.1rem;
    border-right: 1px solid #E5E0D6;
}
.hero-cell:last-child {
    border-right: none;
}
.hero-label {
    font-size: 0.8rem;
    font-weight: 500;
    color: #5C5B57;
    margin-bottom: 0.35rem;
}
.hero-number {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 2.15rem;
    font-weight: 600;
    color: #141413;
    font-variant-numeric: tabular-nums;
    line-height: 1.1;
}
.hero-delta {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.8rem;
    margin-top: 0.4rem;
    font-variant-numeric: tabular-nums;
}
.pos { color: #166534; }
.neg { color: #9A3412; }
.neu { color: #5C5B57; }

/* Tiêu đề mục dạng Sentence case */
.section-heading {
    font-family: 'Newsreader', serif;
    font-size: 1.2rem;
    font-weight: 600;
    color: #141413;
    border-bottom: 1px solid #DDD8CE;
    padding-bottom: 0.35rem;
    margin: 0.5rem 0 0.75rem 0;
}

/* Bảng tài chính mật độ cao HTML */
.fin-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.86rem;
    margin-bottom: 1rem;
}
.fin-table th {
    text-align: left;
    font-weight: 600;
    color: #5C5B57;
    border-bottom: 1.5px solid #141413;
    padding: 0.45rem 0.5rem;
    font-size: 0.78rem;
}
.fin-table th.num, .fin-table td.num {
    text-align: right;
    font-family: 'IBM Plex Mono', monospace;
    font-variant-numeric: tabular-nums;
}
.fin-table td {
    padding: 0.48rem 0.5rem;
    border-bottom: 1px solid #E8E4DC;
    vertical-align: top;
}
.fin-table tr:hover td {
    background-color: #F2EFE9;
    transition: background-color 120ms ease;
}
.fin-table tr.na-row td {
    color: #78756E;
}

/* Danh sách tín hiệu sàng lọc */
.signal-item {
    padding: 0.55rem 0;
    border-bottom: 1px solid #E8E4DC;
    font-size: 0.86rem;
    line-height: 1.45;
}
.signal-tag {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.74rem;
    font-weight: 600;
    padding: 0.1rem 0.4rem;
    border-radius: 2px;
    margin-right: 0.4rem;
}
.tag-risk {
    background-color: #FDECE8;
    color: #9A3412;
    border: 1px solid #E8C5BC;
}
.tag-pos {
    background-color: #E8F3EC;
    color: #166534;
    border: 1px solid #BBD9C6;
}
.source-footnote {
    font-size: 0.75rem;
    color: #5C5B57;
    border-top: 1px solid #E5E0D6;
    padding-top: 0.5rem;
    margin-top: 1rem;
}
.takeaway-box {
    background-color: #F2EFE9;
    border-left: 3px solid #8C1D40;
    padding: 0.7rem 0.85rem;
    margin-bottom: 1rem;
    font-size: 0.85rem;
    line-height: 1.5;
}
.takeaway-box ul {
    margin: 0.35rem 0 0 1.1rem;
    padding: 0;
}
.takeaway-box li {
    margin-bottom: 0.3rem;
}

/* Tabs tối giản kiểu báo tài chính */
.stTabs [data-baseweb="tab-list"] {
    gap: 1.5rem;
    border-bottom: 1px solid #DDD8CE;
}
.stTabs [data-baseweb="tab"] {
    background-color: transparent;
    padding: 0.45rem 0;
    color: #5C5B57;
    font-weight: 500;
    border-bottom: 2px solid transparent;
    transition: color 120ms ease;
}
.stTabs [aria-selected="true"] {
    color: #8C1D40 !important;
    border-bottom: 2px solid #8C1D40 !important;
    font-weight: 600;
}

@media (max-width: 900px) {
    .hero-grid { grid-template-columns: repeat(2, 1fr); }
}
</style>
"""
st.markdown(EDITORIAL_CSS, unsafe_allow_html=True)


@st.cache_data
def load_all_data():
    metrics = pd.read_parquet(PROCESSED_DIR / "bank_metrics.parquet")
    bench = pd.read_parquet(PROCESSED_DIR / "peer_benchmark.parquet")
    signals = pd.read_parquet(PROCESSED_DIR / "risk_signals.parquet")
    cov = pd.read_parquet(PROCESSED_DIR / "data_coverage_matrix.parquet")
    with open(CONFIG_DIR / "bank_tiers.json", "r", encoding="utf-8") as f:
        tiers = json.load(f)
    with open(CONFIG_DIR / "metric_definitions.json", "r", encoding="utf-8") as f:
        reg = json.load(f)
    return metrics, bench, signals, cov, tiers, reg


def fmt_delta(diff: float | None, higher_is_better: bool | None) -> tuple[str, str]:
    if diff is None or pd.isna(diff):
        return "—", "neu"
    arrow = "▲" if diff > 0 else ("▼" if diff < 0 else "•")
    if higher_is_better is None or diff == 0:
        cls = "neu"
    elif (higher_is_better and diff > 0) or (not higher_is_better and diff < 0):
        cls = "pos"
    else:
        cls = "neg"
    return f"{arrow} {diff:+.2f} pp vs trung vị", cls


try:
    metrics_df, bench_df, signals_df, cov_df, tiers_cfg, reg_cfg = load_all_data()
except FileNotFoundError as exc:
    st.error(f"Thiếu dữ liệu đầu vào: {exc}. Vui lòng chạy lại pipeline ETL trước khi mở giao diện.")
    st.stop()

tiers_map = {t["ticker"]: t for t in tiers_cfg["tiers"]}

# --- SIDEBAR GỌN, KHÔNG ĐÁNH SỐ ---
with st.sidebar:
    st.markdown("## Phân tích BCTC Ngân hàng")
    st.caption("Dữ liệu hợp nhất theo quý · Chuẩn VAS")
    st.divider()

    search_query = st.text_input("Tìm kiếm ngân hàng", placeholder="VCB, Vietcombank, TCB...")
    bank_choices = [f"{t['ticker']} — {t['bank_name']}" for t in tiers_cfg["tiers"]]
    default_idx = 0
    if search_query.strip():
        best_match = process.extractOne(search_query, bank_choices)
        if best_match:
            default_idx = bank_choices.index(best_match[0])

    selected_label = st.selectbox("Ngân hàng", bank_choices, index=default_idx)
    ticker = selected_label.split(" — ")[0]

    available_periods = sorted(metrics_df["period"].unique().tolist(), reverse=True)
    selected_period = st.selectbox("Kỳ báo cáo", available_periods, index=0)

    st.divider()
    excel_bytes = build_excel_report_bytes(ticker, selected_period)
    st.download_button(
        label="Tải báo cáo Excel (.xlsx)",
        data=excel_bytes,
        file_name=f"Bao_cao_Ngan_hang_{ticker}_{selected_period}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        width="stretch",
    )

# --- DỮ LIỆU NGÂN HÀNG HIỆN TẠI ---
tier_info = tiers_map[ticker]
bank_cov = cov_df[cov_df["ticker"] == ticker]
cov_cols = bank_cov.drop(columns=["ticker", "period"])
total_cells = cov_cols.size
avail_cells = int((cov_cols == "AVAILABLE").sum().sum()) if total_cells else 0
cov_pct = (avail_cells / total_cells * 100) if total_cells else 0.0

# --- MASTHEAD ĐỊNH DANH ---
st.markdown(
    f"""
    <div class="masthead">
      <div>
        <div class="masthead-title">{ticker} — {tier_info['bank_name']}</div>
        <div class="masthead-meta">{tier_info['business_model']} · Phân khúc: {tier_info['size_tier']} · Phạm vi: Hợp nhất (TCTD)</div>
      </div>
      <div class="masthead-right">
        Kỳ {selected_period} | Độ phủ cốt lõi: {cov_pct:.1f}%
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- 4 TABS CHỨC NĂNG ---
tab1, tab2, tab3, tab4 = st.tabs([
    "Tổng quan và cảnh báo",
    "Xu hướng nhiều quý",
    "So sánh cùng ngành",
    "Ma trận dữ liệu và công thức",
])

bank_hist = metrics_df[metrics_df["ticker"] == ticker].sort_values(["fiscal_year", "fiscal_quarter"])
cur_row = metrics_df[(metrics_df["ticker"] == ticker) & (metrics_df["period"] == selected_period)]
cur_bench = bench_df[(bench_df["ticker"] == ticker) & (bench_df["period"] == selected_period)].set_index("metric")
sig_cur = signals_df[(signals_df["ticker"] == ticker) & (signals_df["period"] == selected_period)]

# === TAB 1: TỔNG QUAN VÀ CẢNH BÁO ===
with tab1:
    if cur_row.empty:
        st.warning("Không có dữ liệu chỉ số cho kỳ báo cáo đã chọn.")
    else:
        r = cur_row.iloc[0]

        def get_bench_val(code: str, col: str):
            return cur_bench.loc[code, col] if code in cur_bench.index else None

        # 1. Khu vực Hero: 4 chỉ số quan trọng nhất
        hero_specs = [
            ("NIM", "Biên lãi ròng (NIM)", True),
            ("ROA", "Sinh lời tài sản (ROA)", True),
            ("ROE", "Sinh lời vốn chủ (ROE)", True),
            ("CIR", "Chi phí / Thu nhập (CIR)", False),
        ]
        hero_cells_html = []
        for code, title, hib in hero_specs:
            val = r[code]
            val_str = f"{val:.2f}%" if pd.notna(val) else "N/A"
            diff_text, cls = fmt_delta(get_bench_val(code, "diff_vs_mvp_median"), hib)
            hero_cells_html.append(
                f'<div class="hero-cell">'
                f'<div class="hero-label">{title}</div>'
                f'<div class="hero-number">{val_str}</div>'
                f'<div class="hero-delta {cls}">{diff_text}</div>'
                f'</div>'
            )
        st.markdown(f'<div class="hero-grid">{"".join(hero_cells_html)}</div>', unsafe_allow_html=True)

        # 2. Bố cục bất đối xứng 8:4 -> Bảng mật độ cao 13 chỉ số (trái) & Tín hiệu sàng lọc (phải)
        col_main, col_side = st.columns([8, 4], gap="large")

        with col_main:
            st.markdown('<div class="section-heading">Bảng chỉ tiêu tài chính</div>', unsafe_allow_html=True)
            table_specs = [
                ("NIM", "Biên lãi ròng (NIM)", True, "TTM / Tài sản sinh lời BQ"),
                ("NON_NII_TOI", "Thu nhập ngoài lãi / TOI", True, "TTM"),
                ("ROA", "Tỷ suất sinh lời tài sản (ROA)", True, "TTM / Tổng tài sản BQ"),
                ("ROE", "Tỷ suất sinh lời VCSH (ROE)", True, "Cổ đông công ty mẹ"),
                ("CIR", "Chi phí hoạt động / TOI (CIR)", False, "TTM"),
                ("CREDIT_COST", "Chi phí tín dụng (Credit Cost)", False, "Dự phòng TTM / Dư nợ BQ"),
                ("CREDIT_GROWTH", "Tăng trưởng tín dụng (YoY)", None, "So với cùng kỳ năm trước"),
                ("DEPOSIT_GROWTH", "Tăng trưởng huy động (YoY)", None, "So với cùng kỳ năm trước"),
                ("LDR_ANALYTICAL", "LDR phân tích", None, "Dư nợ / Tiền gửi KH (nội bộ)"),
                ("CASA", "Tỷ lệ tiền gửi không kỳ hạn (CASA)", True, "Thiếu thuyết minh BCTC"),
                ("COF", "Chi phí vốn (COF)", False, "Thiếu chi phí lãi tách riêng"),
                ("NPL", "Tỷ lệ nợ xấu (NPL)", False, "Thiếu thuyết minh nhóm nợ"),
                ("LLR", "Tỷ lệ bao phủ nợ xấu (LLR)", True, "Thiếu thuyết minh dự phòng"),
            ]

            rows_html = []
            for code, name, hib, note in table_specs:
                val = r[code]
                med = get_bench_val(code, "mvp_pool_median")
                diff = get_bench_val(code, "diff_vs_mvp_median")
                rank = get_bench_val(code, "rank_in_mvp")

                is_na = pd.isna(val)
                val_str = f"{val:.2f}%" if not is_na else "N/A"
                med_str = f"{med:.2f}%" if pd.notna(med) else "—"
                rank_str = f"{int(rank)}/5" if pd.notna(rank) else "—"

                if pd.isna(diff):
                    diff_cell = "—"
                else:
                    arrow = "▲" if diff > 0 else ("▼" if diff < 0 else "•")
                    _, cls = fmt_delta(diff, hib)
                    diff_cell = f'<span class="{cls}">{arrow} {diff:+.2f}</span>'

                row_cls = "na-row" if is_na else ""
                rows_html.append(
                    f'<tr class="{row_cls}">'
                    f'<td>{name}</td>'
                    f'<td class="num"><b>{val_str}</b></td>'
                    f'<td class="num">{med_str}</td>'
                    f'<td class="num">{diff_cell}</td>'
                    f'<td class="num">{rank_str}</td>'
                    f'<td>{note}</td>'
                    f'</tr>'
                )

            table_html = (
                '<table class="fin-table">'
                '<thead><tr>'
                '<th>Chỉ tiêu</th>'
                '<th class="num">Kỳ này</th>'
                '<th class="num">Trung vị</th>'
                '<th class="num">Chênh lệch (pp)</th>'
                '<th class="num">Hạng</th>'
                '<th>Ghi chú phương pháp</th>'
                '</tr></thead>'
                f'<tbody>{"".join(rows_html)}</tbody>'
                '</table>'
            )
            st.markdown(table_html, unsafe_allow_html=True)

        with col_side:
            st.markdown('<div class="section-heading">Nhận định nhanh (Analyst Takeaways)</div>', unsafe_allow_html=True)
            takeaways = []
            nim_diff = get_bench_val("NIM", "diff_vs_mvp_median")
            roa_diff = get_bench_val("ROA", "diff_vs_mvp_median")
            cir_diff = get_bench_val("CIR", "diff_vs_mvp_median")
            if pd.notna(r["NIM"]) and pd.notna(nim_diff) and pd.notna(r["ROA"]) and pd.notna(roa_diff):
                nim_pos = "cao hơn" if nim_diff >= 0 else "thấp hơn"
                roa_pos = "vượt" if roa_diff >= 0 else "thấp hơn"
                takeaways.append(
                    f"<b>Sinh lời lõi:</b> NIM đạt <b>{r['NIM']:.2f}%</b> ({nim_pos} trung vị {abs(nim_diff):.2f} pp) và ROA đạt <b>{r['ROA']:.2f}%</b> ({roa_pos} trung vị {abs(roa_diff):.2f} pp)."
                )
            if pd.notna(r["CIR"]) and pd.notna(cir_diff):
                cir_pos = "tối ưu hơn" if cir_diff <= 0 else "cao hơn"
                takeaways.append(
                    f"<b>Hiệu quả chi phí:</b> CIR ở mức <b>{r['CIR']:.2f}%</b> ({cir_pos} trung vị {abs(cir_diff):.2f} pp)."
                )
            if pd.notna(r["CREDIT_GROWTH"]) and pd.notna(r["DEPOSIT_GROWTH"]) and pd.notna(r["LDR_ANALYTICAL"]):
                cg_gap = r["CREDIT_GROWTH"] - r["DEPOSIT_GROWTH"]
                takeaways.append(
                    f"<b>Cân đối vốn:</b> Tín dụng tăng <b>{r['CREDIT_GROWTH']:.2f}%</b> vs huy động <b>{r['DEPOSIT_GROWTH']:.2f}%</b> (chênh {cg_gap:+.2f} pp), LDR phân tích ở mức <b>{r['LDR_ANALYTICAL']:.2f}%</b>."
                )
            if pd.notna(r["NON_NII_TOI"]) and pd.notna(r["CREDIT_COST"]):
                takeaways.append(
                    f"<b>Cấu trúc thu nhập &amp; dự phòng:</b> Ngoài lãi đóng góp <b>{r['NON_NII_TOI']:.2f}%</b> TOI; chi phí tín dụng TTM ở mức <b>{r['CREDIT_COST']:.2f}%</b>."
                )

            if takeaways:
                bullets = "".join(f"<li>{item}</li>" for item in takeaways)
                st.markdown(f'<div class="takeaway-box"><ul>{bullets}</ul></div>', unsafe_allow_html=True)
            else:
                st.markdown('<div class="takeaway-box">Chưa đủ dữ liệu TTM ở kỳ đầu để tổng hợp nhận định.</div>', unsafe_allow_html=True)

            st.markdown('<div class="section-heading">Tín hiệu sàng lọc</div>', unsafe_allow_html=True)
            triggered = sig_cur[sig_cur["status"] == "TRIGGERED"]
            insufficient = sig_cur[sig_cur["status"] == "INSUFFICIENT_DATA"]

            if triggered.empty:
                st.markdown('<div class="signal-item">Không có tín hiệu rủi ro kích hoạt trong kỳ.</div>', unsafe_allow_html=True)
            else:
                for _, s in triggered.iterrows():
                    tag_cls = "tag-risk" if s["signal_type"] == "RED_FLAG" else "tag-pos"
                    tag_lbl = "CẢNH BÁO" if s["signal_type"] == "RED_FLAG" else "TÍCH CỰC"
                    st.markdown(
                        f'<div class="signal-item">'
                        f'<span class="signal-tag {tag_cls}">{s["rule_id"]} · {tag_lbl}</span>'
                        f'<div>{s["evidence"]}</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

            if not insufficient.empty:
                missing_ids = ", ".join(insufficient["rule_id"].tolist())
                st.markdown(
                    f'<div class="signal-item" style="color:#5C5B57;">'
                    f'Chưa đủ dữ liệu đánh giá: <b>{missing_ids}</b> (thiếu thuyết minh NPL/LLR/CASA).'
                    f'</div>',
                    unsafe_allow_html=True,
                )

        st.markdown(
            f'<div class="source-footnote">Nguồn: BCTC hợp nhất chuẩn VAS qua Vnstock (fhsc) · '
            f'Công thức phiên bản {reg_cfg["metric_version"]} · '
            f'LDR phân tích không thay thế LDR pháp lý theo Thông tư 50/2026/TT-NHNN.</div>',
            unsafe_allow_html=True,
        )

# === TAB 2: XU HƯỚNG NHIỀU QUÝ ===
with tab2:
    st.markdown(f'<div class="section-heading">Diễn biến theo quý của {ticker}</div>', unsafe_allow_html=True)
    metric_labels = {
        "NIM": "NIM (%)",
        "ROA": "ROA (%)",
        "ROE": "ROE (%)",
        "CIR": "CIR (%)",
        "CREDIT_COST": "Chi phí tín dụng (%)",
        "CREDIT_GROWTH": "Tăng trưởng tín dụng (%)",
        "DEPOSIT_GROWTH": "Tăng trưởng huy động (%)",
        "LDR_ANALYTICAL": "LDR phân tích (%)",
    }
    trend_metrics = st.multiselect(
        "Chỉ số hiển thị",
        list(metric_labels.keys()),
        default=["NIM", "ROA", "CIR"],
        format_func=lambda k: metric_labels[k],
    )

    if trend_metrics:
        has_cir = "CIR" in trend_metrics
        has_others = any(m != "CIR" for m in trend_metrics)
        use_secondary = has_cir and has_others

        fig_trend = make_subplots(specs=[[{"secondary_y": use_secondary}]])
        # Bảng màu biên tập trầm, sắc nét trên nền sáng
        editorial_palette = ["#8C1D40", "#141413", "#166534", "#9A3412", "#334155", "#6B7280", "#854D0E", "#1E3A8A"]

        for idx, m in enumerate(trend_metrics):
            is_sec = use_secondary and (m == "CIR")
            fig_trend.add_trace(
                go.Scatter(
                    x=bank_hist["period"],
                    y=bank_hist[m],
                    mode="lines+markers",
                    name=metric_labels[m] + (" (trục phải)" if is_sec else ""),
                    line=dict(color=editorial_palette[idx % len(editorial_palette)], width=2.2, dash="dash" if is_sec else "solid"),
                    marker=dict(size=5),
                    connectgaps=False,
                    hovertemplate="%{y:.2f}%<extra>" + metric_labels[m] + "</extra>",
                ),
                secondary_y=is_sec,
            )

        fig_trend.update_layout(
            paper_bgcolor="#FAF8F5",
            plot_bgcolor="#FAF8F5",
            font=dict(family="Be Vietnam Pro, sans-serif", color="#141413", size=12),
            hovermode="x unified",
            hoverlabel=dict(bgcolor="#FFFFFF", bordercolor="#141413", font=dict(color="#141413", size=12)),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
            margin=dict(l=16, r=16, t=40, b=16),
            height=420,
        )
        fig_trend.update_xaxes(title_text="Kỳ báo cáo (Hợp nhất)", showgrid=False, linecolor="#141413")
        fig_trend.update_yaxes(title_text="Tỷ lệ (%)", gridcolor="#E5E0D6", zerolinecolor="#DDD8CE", secondary_y=False)
        if use_secondary:
            fig_trend.update_yaxes(title_text="CIR (%)", showgrid=False, secondary_y=True)

        st.plotly_chart(fig_trend, width="stretch")

# === TAB 3: SO SÁNH CÙNG NGÀNH ===
with tab3:
    st.markdown(f'<div class="section-heading">So sánh nhóm tương đồng — Kỳ {selected_period}</div>', unsafe_allow_html=True)
    peer_options = ["NIM", "ROA", "ROE", "CIR", "CREDIT_COST", "CREDIT_GROWTH", "DEPOSIT_GROWTH", "LDR_ANALYTICAL"]
    peer_metric = st.selectbox("Chỉ tiêu đối chiếu", peer_options)
    p_df = bench_df[(bench_df["period"] == selected_period) & (bench_df["metric"] == peer_metric)].copy()

    if not p_df.empty:
        p_df = p_df.sort_values("value", ascending=False).reset_index(drop=True)
        mvp_med = p_df["mvp_pool_median"].iloc[0]
        n_sample = int(p_df["mvp_sample_size"].iloc[0])

        bar_colors = ["#8C1D40" if t == ticker else "#C8C1B4" for t in p_df["ticker"]]
        fig_peer = go.Figure(
            go.Bar(
                x=p_df["ticker"],
                y=p_df["value"],
                marker_color=bar_colors,
                text=p_df["value"].map(lambda v: f"{v:.2f}%" if pd.notna(v) else "N/A"),
                textposition="outside",
                hovertemplate="<b>%{x}</b><br>Giá trị: %{y:.2f}%<extra></extra>",
            )
        )
        fig_peer.add_hline(
            y=mvp_med,
            line_dash="dash",
            line_color="#166534",
            annotation_text=f"Trung vị nhóm (n={n_sample}): {mvp_med:.2f}%",
            annotation_font_color="#166534",
        )
        fig_peer.update_layout(
            paper_bgcolor="#FAF8F5",
            plot_bgcolor="#FAF8F5",
            font=dict(family="Be Vietnam Pro, sans-serif", color="#141413", size=12),
            hoverlabel=dict(bgcolor="#FFFFFF", bordercolor="#141413", font=dict(color="#141413")),
            yaxis_title=f"{peer_metric} (%)",
            margin=dict(l=16, r=16, t=35, b=16),
            height=380,
        )
        fig_peer.update_xaxes(showgrid=False, linecolor="#141413")
        fig_peer.update_yaxes(gridcolor="#E5E0D6")
        st.plotly_chart(fig_peer, width="stretch")

        display_df = p_df[
            ["ticker", "size_tier", "value", "mvp_pool_median", "diff_vs_mvp_median", "rank_in_mvp", "tier_sample_note"]
        ].rename(
            columns={
                "ticker": "Mã ngân hàng",
                "size_tier": "Phân khúc",
                "value": "Giá trị (%)",
                "mvp_pool_median": "Trung vị nhóm (%)",
                "diff_vs_mvp_median": "Chênh lệch vs trung vị (pp)",
                "rank_in_mvp": "Thứ hạng",
                "tier_sample_note": "Ghi chú cỡ mẫu",
            }
        )
        st.dataframe(
            display_df,
            width="stretch",
            hide_index=True,
            column_config={
                "Giá trị (%)": st.column_config.NumberColumn(format="%.2f"),
                "Trung vị nhóm (%)": st.column_config.NumberColumn(format="%.2f"),
                "Chênh lệch vs trung vị (pp)": st.column_config.NumberColumn(format="%+.2f"),
                "Thứ hạng": st.column_config.NumberColumn(format="%d"),
            },
        )

# === TAB 4: MA TRẬN DỮ LIỆU VÀ CÔNG THỨC ===
with tab4:
    st.markdown(f'<div class="section-heading">Từ điển công thức (Phiên bản {reg_cfg["metric_version"]})</div>', unsafe_allow_html=True)
    st.dataframe(
        pd.DataFrame(reg_cfg["metrics"]).rename(
            columns={
                "code": "Mã chỉ số",
                "name": "Tên chỉ số",
                "formula": "Công thức chuẩn",
                "unit": "Đơn vị",
                "tier": "Nhóm phụ thuộc",
                "active_in_mvp": "Kích hoạt MVP",
            }
        ),
        width="stretch",
        hide_index=True,
    )
    st.markdown(f'<div class="section-heading">Ma trận độ phủ dữ liệu cốt lõi — {ticker}</div>', unsafe_allow_html=True)
    st.dataframe(bank_cov, width="stretch", hide_index=True)