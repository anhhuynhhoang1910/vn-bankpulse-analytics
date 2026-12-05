import sys
from pathlib import Path
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.analysis.rule_engine import evaluate_bank_rules, load_thresholds


def test_missing_data_never_triggers_false_alert():
    cfg = load_thresholds()
    row = pd.Series({"NPL": float("nan"), "LLR": float("nan"), "CREDIT_GROWTH": float("nan")})
    sigs = evaluate_bank_rules(row, None, 1.5, 32.0, cfg)
    by_id = {s["rule_id"]: s for s in sigs}
    assert by_id["RF-01"]["status"] == "INSUFFICIENT_DATA"
    assert by_id["RF-02"]["status"] == "INSUFFICIENT_DATA"
    assert by_id["RF-03"]["status"] == "INSUFFICIENT_DATA"


def test_rf02_triggers_when_credit_outpaces_deposit_and_ldr_rises():
    cfg = load_thresholds()
    prev_row = pd.Series({"LDR_ANALYTICAL": 100.0})
    row = pd.Series({
        "CREDIT_GROWTH": 20.0,
        "DEPOSIT_GROWTH": 10.0,  # chênh 10 pp >= 5 pp
        "LDR_ANALYTICAL": 106.0,  # tăng 6 pp >= 3 pp
    })
    sigs = evaluate_bank_rules(row, prev_row, 1.5, 32.0, cfg)
    by_id = {s["rule_id"]: s for s in sigs}
    assert by_id["RF-02"]["status"] == "TRIGGERED"


def test_rf04_not_triggered_when_toi_grows_strongly():
    cfg = load_thresholds()
    prev_row = pd.Series({"CIR": 30.0})
    row = pd.Series({"CIR": 33.0, "TOI_TTM_YOY": 15.0})  # TOI tăng mạnh -> không kích hoạt
    sigs = evaluate_bank_rules(row, prev_row, 1.5, 32.0, cfg)
    by_id = {s["rule_id"]: s for s in sigs}
    assert by_id["RF-04"]["status"] == "NOT_TRIGGERED"