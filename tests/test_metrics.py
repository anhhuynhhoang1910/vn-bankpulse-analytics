import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.metrics.bank_metrics import OUT_PATH, safe_ratio_pct
from src.metrics.ttm import compute_avg_balance, compute_flow_ttm, compute_yoy_growth


def test_compute_flow_ttm():
    s = pd.Series([10.0, 20.0, 30.0, 40.0, 50.0])
    ttm = compute_flow_ttm(s)
    assert pd.isna(ttm.iloc[0])
    assert pd.isna(ttm.iloc[2])
    assert ttm.iloc[3] == 100.0
    assert ttm.iloc[4] == 140.0


def test_compute_avg_balance():
    s = pd.Series([100.0, 110.0, 120.0, 130.0, 140.0])
    avg = compute_avg_balance(s)
    assert pd.isna(avg.iloc[3])
    # (100 + 140) / 2 = 120
    assert avg.iloc[4] == 120.0


def test_compute_yoy_growth_and_zero_division():
    s = pd.Series([0.0, 100.0, 100.0, 100.0, 120.0, 125.0])
    yoy = compute_yoy_growth(s)
    # Mẫu số kỳ 0 bằng 0 -> kỳ 4 phải trả NaN, không báo lỗi chia cho 0
    assert pd.isna(yoy.iloc[4])
    # Kỳ 5 so với kỳ 1: (125 / 100 - 1) * 100 = 25%
    assert np.isclose(yoy.iloc[5], 25.0)


def test_safe_ratio_pct_preserves_negative_reversal():
    num = pd.Series([-50.0, 100.0])
    den = pd.Series([1000.0, 0.0])
    res = safe_ratio_pct(num, den)
    # Hoàn nhập dự phòng âm phải giữ nguyên dấu âm (-5.0%)
    assert np.isclose(res.iloc[0], -5.0)
    # Mẫu số = 0 phải trả NaN
    assert pd.isna(res.iloc[1])


def test_bank_metrics_output_coverage():
    assert OUT_PATH.exists(), "Chưa có file bank_metrics.parquet"
    df = pd.read_parquet(OUT_PATH)

    # Đủ 5 ngân hàng
    assert df["ticker"].nunique() == 5

    # Mỗi ngân hàng phải có tối thiểu 12 điểm TTM hợp lệ cho ROA, ROE, CIR, NIM
    for ticker, grp in df.groupby("ticker"):
        for col in ["NIM", "ROA", "ROE", "CIR"]:
            valid_points = grp[col].notna().sum()
            assert valid_points >= 12, f"{ticker} chỉ có {valid_points} điểm {col}"

    # Các chỉ tiêu thiếu thuyết minh phải giữ nguyên NaN, không biến thành 0
    for col in ["CASA", "NPL", "LLR", "COF"]:
        assert df[col].isna().all(), f"{col} không được gán giá trị khi chưa có thuyết minh"