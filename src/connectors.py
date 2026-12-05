import json
from pathlib import Path
from dotenv import load_dotenv
from vnstock import Fundamental

load_dotenv()

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "banks.json"


def load_mvp_banks() -> list[dict]:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [b for b in data["mvp_banks"] if b.get("active", True)]


def check_bank_coverage(source: str = "fhsc") -> None:
    banks = load_mvp_banks()
    fun = Fundamental()

    print(f"=== KIỂM TRA ĐỘ PHỦ DỮ LIỆU (NGUỒN: {source}) ===\n")
    for i, bank in enumerate(banks):
        ticker = bank["ticker"]
        print(f"--- Ngân hàng: {ticker} ({bank['bank_name']}) ---")
        try:
            equity = fun.equity(ticker)
            bs = equity.balance_sheet(period="quarter", source=source)
            inc = equity.income_statement(period="quarter", source=source)
            cf = equity.cash_flow(period="quarter", source=source)

            template = bs.attrs.get("template", "N/A")
            n_periods_bs = bs.attrs.get("report_periods", "N/A")
            n_periods_inc = inc.attrs.get("report_periods", "N/A")

            # Tìm cột kỳ báo cáo để liệt kê các quý gần nhất
            period_col = next((c for c in ["period", "report_period", "fiscal_period"] if c in bs.columns), None)
            recent_periods = sorted(bs[period_col].dropna().unique().tolist(), reverse=True)[:16] if period_col else []

            print(f"  Mẫu biểu (template): {template}")
            print(f"  CĐKT: {len(bs)} dòng | Số kỳ: {n_periods_bs}")
            print(f"  KQKD: {len(inc)} dòng | Số kỳ: {n_periods_inc}")
            print(f"  LCTT: {len(cf)} dòng")
            print(f"  16 kỳ gần nhất: {recent_periods}")

            # Chỉ in tên cột và 3 dòng mẫu ở ngân hàng đầu tiên cho gọn
            if i == 0:
                print(f"  Tên các cột: {list(bs.columns)}")
                print(f"  3 dòng mẫu CĐKT:\n{bs.head(3).to_string(index=False)}")
            print()

        except Exception as e:
            print(f"  [LỖI] Không lấy được dữ liệu {ticker}: {e}\n")


if __name__ == "__main__":
    check_bank_coverage()