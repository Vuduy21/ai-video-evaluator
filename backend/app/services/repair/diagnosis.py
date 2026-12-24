"""Chẩn đoán: đổi kết quả đánh giá (result.json) thành danh sách lỗi CÓ CÁCH SỬA.

Mỗi lỗi thuộc một trong ba loại sửa:
  deterministic: sửa thẳng tệp bằng ffmpeg (rẻ, lặp lại được, kiểm lại được bằng số đo)
  regenerate:    phải tạo lại video với prompt đã sửa (tốn credit, kết quả không chắc)
  escalate:      không tự sửa; chuyển người duyệt (lỗi mơ hồ, hai model lệch nhau, đo không được)

Bảng ánh xạ ở đây là phần "chẩn đoán" mà bộ đánh giá cố ý để trống (root_cause_hypothesis).
Nó là luật viết tay, chưa học từ dữ liệu; nhật ký sửa (loop.py) ghi lại để đo luật nào đúng.
"""
from __future__ import annotations

from ..gate_evaluator import union_bbox

DETERMINISTIC, REGENERATE, ESCALATE = "deterministic", "regenerate", "escalate"

# Thứ tự áp dụng các cách sửa cố định trong MỘT vòng. Chữ trước (tọa độ, thời điểm đo trên hình gốc),
# rồi chuyển động, rồi khung hình, cuối cùng thời lượng (các bước trước có thể làm đổi độ dài).
APPLY_ORDER = ["text", "flicker", "choppy", "frozen", "frame", "duration_long", "duration_short"]

# Cách sửa theo thứ tự thử. Thử hết mà không qua thì chuyển sang tạo lại (hoặc người duyệt).
STRATEGIES = {
    "text": ["replace_text"],
    "flicker": ["deflicker"],
    "choppy": ["dedup_interpolate"],
    "frozen": ["crossfade_frozen", "cut_frozen"],
    "frame": ["crop", "pad_blur"],     # loop.py đổi thứ tự theo độ lệch tỉ lệ
    "resolution": ["scale"],
    "duration_long": ["trim_start", "trim_center"],
    "duration_short": ["slow_interpolate"],
}

# Lỗi do model chấm phát hiện: chỉ có thể tạo lại. Ràng buộc thêm vào prompt nằm ở prompts.py.
JUDGE_GATE_KIND = {"G5": "brand_logo", "G6": "product_shape", "G7": "brand_color"}
CATEGORY_KIND = {
    "brand_identity": "brand_logo",
    "product_accuracy": "product_shape",
    "visual_quality": "visual_artifact",
    "content_message": "content",
}
FLOOR_KIND = {"C01": "brand_logo", "C02": "product_shape", "C03": "visual_artifact", "C04": "content", "C05": "motion_regen"}

CHOPPY_MIN_JUMPS = 3  # >= số cú nhảy này trong một video: coi là giật do thiếu khung, không phải nhảy cảnh lẻ


def _gate(result: dict, gid: str) -> dict:
    return next((g for g in result.get("gates", []) if g["id"] == gid), {"id": gid, "status": "not_measured"})


def diagnose(result: dict, brief: dict, th: dict) -> list[dict]:
    """Trả danh sách lỗi: {kind, fix_class, blocking, source, params, why}."""
    out: list[dict] = []
    meta = result.get("video_meta") or {}
    issues = result.get("issues", [])

    def add(kind, fix_class, source, why, blocking=True, hard=True, **params):
        # hard: lỗi nặng (cổng trượt / điểm vùng NOT READY). Lỗi tạo lại mà nhẹ (chỉ dẫn tới REVIEW)
        # thì vòng lặp sửa cố định trước rồi mới tạo lại: lỗi nhẹ do model chấm hay dao động giữa các lần.
        out.append({"kind": kind, "fix_class": fix_class, "blocking": blocking, "hard": hard, "source": source,
                    "why": why, "params": params})

    # G1: tệp không phát được: không có gì để sửa trên tệp, phải xuất/tạo lại.
    g1 = _gate(result, "G1")
    if g1["status"] == "fail":
        add("unplayable", REGENERATE, "G1", g1.get("note", "tệp không phát được"))
        return out  # các số đo khác không đáng tin khi tệp hỏng

    # G2: tỉ lệ, độ phân giải, thời lượng (số đo ffprobe: chắc chắn).
    g2 = _gate(result, "G2")
    parts = (g2.get("measured") or {}).get("parts", {})
    w, h = meta.get("width"), meta.get("height")
    if parts.get("ratio") == "fail" and w and h:
        a, b = (int(x) for x in brief["aspect_ratio"].split(":"))
        rel = abs((w / h) - (a / b)) / (a / b)
        add("frame", DETERMINISTIC, "G2", f"tỉ lệ {w}x{h} khác brief {brief['aspect_ratio']}", w=w, h=h, relative_gap=round(rel, 3))
    elif parts.get("resolution") == "fail" and w and h:
        add("resolution", DETERMINISTIC, "G2", f"độ phân giải {w}x{h} thấp hơn brief", w=w, h=h)
    if parts.get("duration") == "fail":
        dur = meta.get("duration") or 0
        target = float(brief["duration_seconds"])
        if dur > target:
            add("duration_long", DETERMINISTIC, "G2", f"dài {dur:.2f}s, brief {target:g}s", duration=dur, target=target)
        else:
            factor = target / dur if dur else 99
            max_f = float(th.get("repair", {}).get("max_slowdown", 2.0))
            if factor <= max_f:
                add("duration_short", DETERMINISTIC, "G2", f"ngắn {dur:.2f}s, brief {target:g}s (làm chậm {factor:.2f} lần)",
                    duration=dur, target=target)
            else:
                add("duration_short", REGENERATE, "G2",
                    f"ngắn {dur:.2f}s, cần làm chậm {factor:.1f} lần (> {max_f:g}): làm chậm sẽ lộ, phải tạo lại",
                    duration=dur, target=target)

    # G3/G4: chữ sai hoặc cụm từ cấm. Gộp thành vùng chữ cần xử lý.
    text_issues = [i for i in issues if i.get("gate") in ("G3", "G4") and i.get("bbox")]
    anchors = [i for i in text_issues if i.get("severity") == "critical"]
    if anchors:
        band = union_bbox([i["bbox"] for i in anchors])
        y0, y1 = band[1], band[1] + band[3]
        # Đọc vụn của CÙNG dòng chữ (mức major) nằm cùng dải dọc: xử lý luôn, khỏi để lại mảnh sai.
        related = [i for i in text_issues if i["bbox"][1] < y1 and i["bbox"][1] + i["bbox"][3] > y0]
        bbox = union_bbox([i["bbox"] for i in related])
        t_first = min(i["t_first"] for i in related if i.get("t_first") is not None)
        t_last = max(i["t_last"] for i in related if i.get("t_last") is not None)
        banned = sorted({i["banned_term"] for i in related if i.get("banned_term")})
        expected = next((i["expected_text"] for i in anchors if i.get("expected_text")), None)
        if banned:
            expected = None  # câu có từ cấm: không "sửa chính tả" câu đó, chỉ gỡ bỏ
        why = (f"chữ chứa cụm từ cấm {banned}" if banned else
               f"chữ sai so với bản duyệt '{expected}'" if expected else "chữ không có trong nội dung được duyệt")
        add("text", DETERMINISTIC, "G4" if banned else "G3", why, bbox=bbox, t_first=t_first, t_last=t_last,
            new_text=expected, banned=banned)
    elif _gate(result, "G3")["status"] == "uncertain" or _gate(result, "G4")["status"] == "uncertain":
        add("text_uncertain", ESCALATE, "G3/G4", "OCR không đủ chắc để kết luận chữ sai: cần người xem")

    # Chuyển động (đo trên tệp).
    events = (result.get("motion") or {}).get("events", [])
    frozen = [e for e in events if e["type"] == "frozen"]
    jumps = [e for e in events if e["type"] == "jump"]
    flick = [e for e in events if e["type"] == "flicker"]
    for e in frozen:
        add("frozen", DETERMINISTIC, "C05", e["description"], blocking=e["severity"] != "minor",
            t0=e["t_start"], t1=e["t_end"])
    if len(jumps) >= CHOPPY_MIN_JUMPS:
        add("choppy", DETERMINISTIC, "C05", f"{len(jumps)} cú nhảy hình rải khắp video: thiếu khung", n=len(jumps))
    elif any(j["severity"] != "minor" for j in jumps) and not frozen:
        add("motion_regen", REGENERATE, "C05", "nhảy hình lớn giữa video: phải tạo lại đoạn đó", hard=False)
    if flick:
        add("flicker", DETERMINISTIC, "C05", f"{len(flick)} lần nhấp nháy độ sáng", blocking=any(f["severity"] != "minor" for f in flick))

    # Cổng model chấm G5–G7: lỗi ngữ nghĩa, chỉ có thể tạo lại.
    for gid, kind in JUDGE_GATE_KIND.items():
        g = _gate(result, gid)
        if g["status"] == "fail":
            add(kind, REGENERATE, gid, f"{gid} fail theo model chấm")
        elif g["status"] == "uncertain":
            add(f"{kind}_uncertain", ESCALATE, gid, f"{gid} không chắc: cần người xem")

    # Điểm dưới sàn do model chấm (không phải do tầng đo chuyển động, phần đó đã xử lý ở trên).
    kinds = {d["kind"] for d in out}
    scores, sources = result.get("scores", {}), result.get("score_sources", {})
    for c, floor in th["floors"].items():
        s = scores.get(c)
        if s is None or s >= floor or sources.get(c) != "judges":
            continue
        kind = FLOOR_KIND[c]
        if kind not in kinds:
            descs = [i["description"] for i in issues if i.get("criterion") == c and i.get("source") not in ("ocr", "motion")]
            hard = s <= float(th["not_ready_max"].get(c, 0))
            add(kind, REGENERATE, c, f"{c}={s:g} < sàn {floor}" + (f": {descs[0]}" if descs else ""), hard=hard)
            kinds.add(kind)

    # Hai model lệch nhau: không tự sửa theo một phía.
    for d in result.get("disagreements", []) or []:
        crit = d.get("criterion") if isinstance(d, dict) else str(d)
        vals = d.get("values") if isinstance(d, dict) else None
        add("judges_disagree", ESCALATE, crit, f"hai model chấm lệch nhau ở {crit}: {vals}", blocking=False)
    return out


def blocking(defects: list[dict]) -> list[dict]:
    return [d for d in defects if d["blocking"]]
