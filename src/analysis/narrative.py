def format_signal_message(
    rule_id: str,
    rule_name: str,
    status: str,
    evidence: str,
    limit_note: str,
) -> str:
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