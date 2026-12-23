"""Đổi danh sách lỗi thành phản hồi có cấu trúc theo đặc tả v1.1 mục 7.3.

Demo chưa đọc nhật ký agent, nên `root_cause_hypothesis` là "chưa chẩn đoán" và `trace_ref` là null.
Hai trường đó được giữ sẵn để bước chẩn đoán (mục 7.2) điền sau.
"""
from __future__ import annotations

FEEDBACK_SCHEMA_VERSION = "v1.1-7.3"
NOT_DIAGNOSED = "chưa chẩn đoán"
DEFAULT_VERIFICATION = "Chạy lại các tác vụ bị lỗi chỉ với thay đổi này rồi đánh giá lại"

SUGGESTED_ACTIONS = {
    "brand_identity": "Chèn logo bằng lớp phủ hậu kỳ thay vì để model sinh; đối chiếu mã màu với guideline.",
    "product_accuracy": "Dùng ảnh thành video từ ảnh master thay vì chữ thành video; giữ hình dạng, tỉ lệ, màu theo ảnh master.",
    "visual_quality": "Tạo lại ở độ phân giải cao hơn; kiểm tra tạo tác AI (tay, chữ, vân lạ), ánh sáng và bố cục.",
    "content_message": "Đối chiếu lời nhắc gửi model sinh video với brief; chỉ dùng nội dung chữ đã được duyệt.",
    "motion": "Tạo lại đoạn có lỗi; rút ngắn đoạn hoặc giảm độ phức tạp chuyển động; thêm bước kiểm chuyển động sau khi sinh.",
    "communication_effectiveness": "Tư vấn: cân nhắc mở đầu thu hút hơn và lời kêu gọi hành động rõ hơn.",
    "on_screen_text": "Thay chữ do model sinh bằng lớp chữ hậu kỳ, sao chép đúng từng ký tự nội dung được duyệt.",
    "policy": "Bỏ lời hứa hoặc cụm từ ngoài danh mục được phép khỏi video và khỏi lời nhắc.",
    "technical": "Thêm bước đo tệp sau khi sinh (tỉ lệ, độ dài, độ phân giải, âm thanh) và xuất lại đúng brief.",
}


def decision_code(decision: str) -> str:
    return decision.replace(" ", "_")


def eval_version(meta: dict) -> str:
    return f"rubric-{meta.get('rubric_version')}_{meta.get('prompt_version')}_thresholds-{meta.get('thresholds_version')}"


def build(result: dict, agent_version: str | None = None) -> dict:
    meta = result.get("meta", {})
    sev_rank = {"critical": 0, "major": 1, "minor": 2}
    issues = sorted(result.get("issues", []),
                    key=lambda i: (sev_rank.get(i.get("severity"), 3), i.get("timestamp") or ""))
    out_issues = []
    for i in issues:
        cat = i.get("category", "other")
        out_issues.append({
            "category": cat,
            "severity": i.get("severity"),
            "timestamp": i.get("timestamp"),
            "evidence": i.get("evidence"),
            "description": i.get("description"),
            "root_cause_hypothesis": NOT_DIAGNOSED,
            "trace_ref": None,
            "suggested_action": SUGGESTED_ACTIONS.get(cat, "Xem lại đoạn video tại mốc thời gian được nêu."),
            "verification": DEFAULT_VERIFICATION,
            # Trường bổ sung ngoài mẫu 7.3, giúp truy vết:
            "criterion": i.get("criterion"),
            "gate": i.get("gate"),
            "source": i.get("source"),
        })
    return {
        "decision": decision_code(result["decision"]),
        "eval_version": eval_version(meta),
        "agent_version": agent_version,
        "issues": out_issues,
        # Ngoài mẫu 7.3:
        "video_id": result["video_id"],
        "decision_reason": result["decision_reason"],
        "schema_version": FEEDBACK_SCHEMA_VERSION,
        "summary": {
            "total_issues": len(out_issues),
            "critical": sum(1 for i in out_issues if i["severity"] == "critical"),
            "failed_gates": [g["id"] for g in result.get("gates", []) if g["status"] == "fail"],
            "uses_mock_data": any(v == "mock" for v in result.get("layers", {}).values()),
        },
    }
