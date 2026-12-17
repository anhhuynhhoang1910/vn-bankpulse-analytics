# VN-BankPulse Analytics

Dự án phân tích sức khỏe tài chính, đối chiếu nhóm tương đồng (Peer Benchmark) và sàng lọc tín hiệu rủi ro cho **5 ngân hàng Việt Nam** (`VCB`, `TCB`, `MBB`, `ABB`, `NAB`) từ Báo cáo tài chính hợp nhất theo quý chuẩn VAS (`2022-Q4` – `2026-Q3`).

---

## 1. Bối cảnh & Câu hỏi phân tích

Dự án giải quyết 3 bài toán cốt lõi của **Financial Data Analyst** khi phân tích BCTC ngân hàng:
1. **Chuẩn hóa kỳ kế toán:** Quy đổi chỉ tiêu lưu chuyển (KQKD) sang trượt 4 quý (`TTM`) và chỉ tiêu số dư (CĐKT) sang bình quân 2 đầu kỳ `(t-4 + t) / 2` để đảm bảo đúng bản chất tài chính.
2. **Minh bạch dữ liệu khuyết:** Các chỉ số phụ thuộc thuyết minh (`CASA`, `COF`, `NPL`, `LLR`) được giữ nguyên `N/A` kèm ma trận độ phủ thay vì nội suy hay điền `0`.
3. **Phát hiện sớm tín hiệu bất thường:** Sàng lọc định lượng sự lệch pha giữa tăng trưởng tín dụng và huy động (`RF-02`), hiệu quả vận hành (`RF-04`), và chất lượng tăng trưởng lợi nhuận (`RF-05`).

**Quy mô dữ liệu:** `4,160` dòng BCTC chuẩn hóa (`52` khoản mục, `16` quý gốc tạo `12` kỳ TTM), độ phủ `960/960` ô cốt lõi (`100.0%`).

---

## 2. Phát hiện nổi bật (`2026-Q3` & Thống kê 12 quý TTM)

### Bảng tổng hợp KPI kỳ `2026-Q3` (Đơn vị: `%`)

| Ngân hàng | Phân khúc | NIM | Non-NII / TOI | ROA | ROE | CIR | Credit Cost | Tăng trưởng TD (YoY) | Tăng trưởng HĐ (YoY) | LDR phân tích | Tín hiệu |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| **TCB** | Large Private | 3.70 | 28.71 | **2.45** | 16.31 | 31.01 | **0.41** | 13.30 | 11.14 | 129.52 | `RF-05` |
| **MBB** | Large Private | **4.21** | 18.20 | 2.10 | 22.88 | **27.68** | 1.38 | **38.38** | 26.14 | 127.76 | `RF-02` |
| **ABB** | Mid/Small Private | 2.58 | **47.65** | 1.91 | **23.25** | 29.96 | 1.83 | 25.56 | **28.81** | **86.93** | `RF-05` |
| **VCB** | Big3 State | 2.97 | 20.39 | 1.65 | 17.49 | 33.49 | 0.59 | 11.84 | 10.53 | 100.18 | Không có |
| **NAB** | Mid/Small Private | 2.16 | 30.56 | 1.17 | 19.55 | 36.36 | 0.73 | 10.83 | 7.25 | 104.36 | `RF-05` |
| **Trung vị (n=5)** | — | **2.97** | **28.71** | **1.91** | **19.55** | **31.01** | **0.73** | **13.30** | **11.14** | **104.36** | — |

### Insight chính & Tương quan thống kê (`n = 60` quan sát TTM)
- **Động lực sinh lời `ROA`:** `CIR` tương quan nghịch rất chặt với `ROA` (`r = -0.87`) và `NIM` tương quan thuận mạnh với `ROA` (`r = +0.86`).
- **TCB & MBB dẫn đầu hiệu quả cốt lõi:** `TCB` đạt `ROA` cao nhất (`2.45%`) và `Credit Cost` thấp nhất (`0.41%`). `MBB` giữ `NIM` cao nhất (`4.21%`) và `CIR` thấp nhất (`27.68%`), nhưng tăng trưởng tín dụng (`+38.38%`) vượt huy động (`+26.14%`) khiến `LDR phân tích` đạt `127.76%` (`RF-02`).
- **ABB bứt phá ROE nhưng phụ thuộc thu nhập ngoài lãi:** `ROE` đạt `23.25%` (tăng từ `14.55%` kỳ `2025-Q3`) với `Non-NII / TOI = 47.65%` và `LNST TTM +117.10% YoY` trong khi `Credit Cost` ở mức `1.83%` (`RF-05`).
- **VCB cân bằng nhất:** Là ngân hàng cải thiện `NIM` theo năm (`2.69%` lên `2.97%`), giữ `LDR phân tích` `100.18%` và không kích hoạt cảnh báo rủi ro nào.

Xem báo cáo đầy đủ tại [executive_summary_2026Q3.md](reports/executive_summary_2026Q3.md), file Excel 7 sheet [VN_BankPulse_Report_2026Q3.xlsx](reports/VN_BankPulse_Report_2026Q3.xlsx), và chuỗi 3 notebook trong [notebooks/](notebooks/).

---

## 3. Từ điển dữ liệu & Quy tắc sàng lọc

### 13 chỉ số tài chính (`config/metric_definitions.json`)

| Mã chỉ số | Tên chỉ số | Công thức chuẩn | Trạng thái |
| :--- | :--- | :--- | :--- |
| `NIM` | Biên lãi ròng | Thu nhập lãi thuần TTM / Tài sản sinh lời bình quân | Kích hoạt |
| `NON_NII_TOI` | Tỷ trọng thu nhập ngoài lãi | (TOI TTM - Thu nhập lãi thuần TTM) / TOI TTM | Kích hoạt |
| `ROA` | Sinh lời trên tổng tài sản | LNST TTM / Tổng tài sản bình quân | Kích hoạt |
| `ROE` | Sinh lời trên vốn chủ sở hữu | LNST cổ đông công ty mẹ TTM / VCSH cổ đông mẹ bình quân | Kích hoạt |
| `CIR` | Chi phí hoạt động / Thu nhập | \|Chi phí hoạt động TTM\| / TOI TTM | Kích hoạt |
| `CREDIT_COST` | Chi phí tín dụng | Chi phí dự phòng RRTD TTM / Dư nợ cho vay bình quân | Kích hoạt |
| `CREDIT_GROWTH` | Tăng trưởng tín dụng (YoY) | (Dư nợ kỳ `t` / Dư nợ kỳ `t-4`) - 1 | Kích hoạt |
| `DEPOSIT_GROWTH` | Tăng trưởng huy động (YoY) | (Tiền gửi KH kỳ `t` / Tiền gửi KH kỳ `t-4`) - 1 | Kích hoạt |
| `LDR_ANALYTICAL` | LDR phân tích | Dư nợ cho vay KH / Tiền gửi KH | Kích hoạt |
| `CASA`, `COF`, `NPL`, `LLR` | Nhóm phụ thuộc thuyết minh BCTC | Giữ nguyên `N/A` khi thiếu thuyết minh | `N/A` |

### 6 quy tắc sàng lọc (`config/thresholds.json`)
- `RF-02` *(Áp lực huy động)*: `25` lần kích hoạt trên `80` quan sát.
- `RF-05` *(Chất lượng tăng trưởng lợi nhuận)*: `14` lần kích hoạt.
- `RF-04` *(Hiệu quả vận hành suy giảm)*: `4` lần kích hoạt.
- `POS-01` *(Tín hiệu tích cực NIM/ROA/CIR)*: `3` lần kích hoạt.
- `RF-01` *(NPL/LLR)* & `RF-03` *(CASA/COF)*: `80/80` quan sát ở trạng thái `INSUFFICIENT_DATA` do thiếu thuyết minh.

---

## 4. Cấu trúc dự án

```text
vn-bankpulse-analytics/
├── app.py                        # Dashboard Streamlit 4 tab + Analyst Takeaways + tải Excel
├── run_analysis.py               # Chạy toàn bộ 5 bước phân tích bằng 1 lệnh
├── scripts/                      # 5 script phân tích tuần tự (phẳng, dễ đọc)
│   ├── fetch_data.py             # 1. Tải BCTC từ vnstock & chuẩn hóa tỷ VNĐ
│   ├── data_quality.py           # 2. Kiểm định chất lượng & ma trận độ phủ
│   ├── calculate_metrics.py      # 3. Tính 13 chỉ số tài chính & kiểm định công thức
│   ├── peer_and_risk_analysis.py # 4. So sánh trung vị ngành & sàng lọc tín hiệu
│   └── export_report.py          # 5. Xuất báo cáo Excel 7 sheet
├── notebooks/                    # Chuỗi phân tích từng bước theo chuẩn Data Analyst
│   ├── 01_data_audit_and_cleaning.ipynb
│   ├── 02_kpi_and_peer_benchmarking.ipynb
│   └── 03_statistical_and_risk_insights.ipynb
├── reports/                      # Thành phẩm báo cáo cho người đọc xem ngay
│   ├── executive_summary_2026Q3.md
│   └── VN_BankPulse_Report_2026Q3.xlsx
├── config/                       # Tham số nghiệp vụ (ngân hàng, phân khúc, công thức, ngưỡng)
├── data/                         # raw/ (gitignored) & processed/ (.parquet sạch)
├── .env.example                  # Mẫu cấu hình API key
└── requirements.txt              # Thư viện Python cho phân tích & trực quan hóa
```

---

## 5. Hướng dẫn sử dụng

```powershell
# 1. Cài đặt môi trường
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Tính lại toàn bộ chỉ số từ dữ liệu sạch có sẵn & mở Dashboard
python run_analysis.py --skip-etl
streamlit run app.py
```

*(Nếu muốn tải dữ liệu BCTC kỳ mới từ API, copy `.env.example` thành `.env`, điền `FHSC_API_KEY`, rồi chạy `python run_analysis.py`.)*

---

## 6. Giới hạn phân tích

- Kết quả mang tính sàng lọc định lượng, **không phải xếp hạng CAMELS** và **không phải khuyến nghị đầu tư**.
- `LDR_ANALYTICAL` không thay thế LDR pháp lý theo Thông tư 50/2026/TT-NHNN.
- `INSUFFICIENT_DATA` ở `RF-01`/`RF-03` phản ánh thiếu dữ liệu thuyết minh, không đồng nghĩa không có rủi ro.
