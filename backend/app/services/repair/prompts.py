"""Viết prompt tạo lại từ brief + các lỗi cần tạo lại.

Luật viết tay, có chủ đích đơn giản và kiểm được: mỗi loại lỗi thêm một ràng buộc cụ thể vào prompt.
Không gọi LLM ở bước này để kết quả lặp lại được và đo được ràng buộc nào giúp ích (nhật ký sửa ghi lại).
Prompt viết bằng tiếng Anh vì các model tạo video hiểu tiếng Anh tốt hơn; chữ trên hình giữ nguyên văn.
"""
from __future__ import annotations

PROMPT_RULES_VERSION = "regen_rules_v1"

CONSTRAINTS = {
    "brand_logo": ("The brand name on the product must read exactly \"{brand}\", spelled letter by letter as written, "
                   "large, sharp and facing the camera for the whole shot. Do not invent or alter any letters."),
    "brand_color": "Keep the product's brand colors exactly as in the reference image; no color shift or recoloring.",
    "product_shape": ("The product must match the attached reference image exactly: same shape, proportions, cap and label. "
                      "It stays rigid and undeformed; keep its own motion minimal (move the camera, not the product)."),
    "visual_artifact": ("Photorealistic and clean: natural faces and hands (five fingers), no warped or melting surfaces, "
                        "no garbled text or textures. Prefer a medium shot with little body movement."),
    "content": "Show only the product and message from the brief; no extra claims, logos or on-screen text.",
    "motion_regen": "One continuous shot with smooth, steady camera movement for the full duration; no cuts, no freeze, no sudden jumps.",
    "duration_short": "The shot must last the full {duration:g} seconds with continuous motion.",
    "unplayable": "Export a standard H.264 MP4 file.",
    # Lỗi vốn sửa cố định được, nhưng các cách sửa đã thử đều không qua (loop.py chuyển sang tạo lại):
    "frozen": "Continuous motion for the whole shot: the image never freezes or holds still.",
    "choppy": "Smooth, fluid motion at a normal frame rate; no stutter or repeated frames.",
    "flicker": "Stable, even lighting with no flicker or brightness pulsing.",
    "frame": "Compose natively for the {ratio} frame with the whole product inside the frame; do not stretch or squash it.",
    "duration_long": "Keep the shot to exactly {duration:g} seconds.",
    "text": "Do not render any text other than the product's own label.",
}


def build(brief: dict, defects: list[dict], previous_prompt: str | None = None) -> dict:
    """Trả {prompt, settings, attach_reference, addresses, rules_version}."""
    kinds = []
    for d in defects:
        if d["kind"] not in kinds:
            kinds.append(d["kind"])
    brand = brief.get("brand_name") or _brand_from_product(brief.get("product_name"))
    lines = []
    base = previous_prompt or brief.get("generation_prompt")
    if base:
        lines.append(base.strip())
    else:
        subject = brief.get("product_name") or "the product"
        msg = f" Message: {brief['message']}." if brief.get("message") else ""
        lines.append(f"Commercial product video of {subject}.{msg}")
    lines.append(f"Format: {brief['aspect_ratio']} aspect ratio, exactly {float(brief['duration_seconds']):g} seconds.")
    for k in kinds:
        tpl = CONSTRAINTS.get(k)
        if tpl:
            lines.append(tpl.format(brand=brand or "the brand name", duration=float(brief["duration_seconds"]),
                                     ratio=brief["aspect_ratio"]))
    if brief.get("approved_text"):
        # Model tạo video hay viết sai chữ; chữ được duyệt nên chèn bằng lớp chữ hậu kỳ (fixes.replace_text).
        # Chưa tự động: video tạo lại hiện không có câu chữ, chèn lại là bước tiếp theo (đặc tả mục 7).
        lines.append("Do not render any on-screen captions or slogans.")
    attach_ref = any(k in ("product_shape", "brand_logo", "brand_color") for k in kinds)
    settings = {"aspect_ratio": brief["aspect_ratio"], "duration_seconds": brief["duration_seconds"]}
    if brief.get("min_resolution"):
        settings["min_resolution"] = brief["min_resolution"]
    return {
        "prompt": " ".join(lines),
        "settings": settings,
        "attach_reference": attach_ref,
        "addresses": kinds,
        "rules_version": PROMPT_RULES_VERSION,
    }


def _brand_from_product(name: str | None) -> str | None:
    if not name:
        return None
    for tok in name.replace("(", " ").split():
        if tok.isupper() and len(tok) >= 2:
            return tok
    return None
