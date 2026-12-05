import pandas as pd


def compute_flow_ttm(series: pd.Series) -> pd.Series:
    """Cộng 4 quý liên tiếp cho chỉ tiêu dòng (KQKD). Thiếu 1 trong 4 quý -> NaN."""
    return series.rolling(window=4, min_periods=4).sum()


def compute_avg_balance(series: pd.Series) -> pd.Series:
    """
    Số dư bình quân cửa sổ TTM = (số dư đầu cửa sổ + số dư cuối cửa sổ) / 2.
    Với cửa sổ 4 quý kết thúc tại t, số dư đầu cửa sổ là số dư cuối kỳ (t - 4).
    """
    start_bal = series.shift(4)
    end_bal = series
    return (start_bal + end_bal) / 2.0


def compute_yoy_growth(series: pd.Series) -> pd.Series:
    """Tăng trưởng cùng kỳ năm trước (so với t - 4), trả về %."""
    prev = series.shift(4)
    result = pd.Series(index=series.index, dtype="float64")
    valid = prev.notna() & (prev > 0) & series.notna()
    result.loc[valid] = (series.loc[valid] / prev.loc[valid] - 1.0) * 100.0
    return result