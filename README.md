# VN-BankPulse Analytics 

Hệ thống phân tích sức khỏe tài chính và sàng lọc chỉ báo rủi ro ngân hàng dựa trên dữ liệu BCTC công khai.

## Phạm vi MVP
- **5 ngân hàng thí điểm:** VCB, TCB, MBB, ABB, NAB (Báo cáo hợp nhất mẫu TCTD).
- **Lịch sử dữ liệu:** Tối thiểu 15 quý gốc (16 quý từ 2022-Q4 đến 2026-Q3) để tạo >= 12 điểm TTM liên tục.
- **Chỉ số kích hoạt:** 9 chỉ số Core/Conditional (`NIM`, `NON_NII_TOI`, `ROA`, `ROE`, `CIR`, `CREDIT_COST`, `CREDIT_GROWTH`, `DEPOSIT_GROWTH`, `LDR_ANALYTICAL`). Các chỉ tiêu phụ thuộc thuyết minh (`CASA`, `NPL`, `LLR`, `COF`) hiển thị `N/A` kèm lý do, không nội suy.
- **Giới hạn:** Không phải xếp hạng CAMELS chính thức, không khuyến nghị mua/bán cổ phiếu; `LDR_ANALYTICAL` không thay thế LDR pháp lý theo Thông tư 50/2026/TT-NHNN.

## Hướng dẫn cài đặt & chạy lại pipeline
```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Tạo file `.env` chứa `FHSC_API_KEY=...` (hoặc chạy `vnstock keys set fhsc`), sau đó chạy tuần tự:
```bash
python src/etl_pipeline.py
python src/data_quality.py
python src/metrics/bank_metrics.py
python src/analysis/peer_benchmark.py
python src/analysis/rule_engine.py
pytest -v
streamlit run app.py
```