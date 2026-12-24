"""Cổng G1–G4. Số đo luôn lấy từ tệp, không lấy từ lời mô tả của ai.

Trạng thái: pass | fail | uncertain | not_measured.
"""
from __future__ import annotations

import difflib
import re
import shutil
import unicodedata
from fractions import Fraction
from pathlib import Path

from .frame_extractor import fmt_ts, frame_time

COMMON_RATIOS = {"9:16": 9 / 16, "16:9": 16 / 9, "1:1": 1.0, "4:5": 4 / 5, "4:3": 4 / 3, "3:4": 3 / 4, "21:9": 21 / 9}


def gate(id_: str, status: str, **kw) -> dict:
    return {"id": id_, "status": status, **{k: v for k, v in kw.items() if v is not None}}


# ---------------- G1, G2 ----------------
def g1(meta: dict | None, decode: dict | None, brief, probe_error: str | None = None) -> dict:
    if meta is None:
        return gate("G1", "fail", note=f"không đọc được tệp: {probe_error or 'không rõ'}")
    problems = []
    if not meta.get("has_video"):
        problems.append("không có luồng video")
    if not meta.get("duration") or meta["duration"] <= 0:
        problems.append("thời lượng không hợp lệ")
    if decode is not None:
        if not decode.get("first"):
            problems.append("không giải mã được khung đầu")
        if not decode.get("last"):
            problems.append("không giải mã được khung cuối")
    if brief.has_audio is True and not meta.get("has_audio"):
        problems.append("brief yêu cầu âm thanh nhưng tệp không có luồng âm thanh")
    measured = {"has_video": meta.get("has_video"), "has_audio": meta.get("has_audio"),
                "codec": meta.get("codec"), "duration": meta.get("duration")}
    if problems:
        return gate("G1", "fail", measured=measured, note="; ".join(problems))
    return gate("G1", "pass", measured=measured)


def _ratio_label(w: int, h: int) -> str:
    fr = Fraction(w, h)
    exact = f"{fr.numerator}:{fr.denominator}"
    r = w / h
    for label, val in COMMON_RATIOS.items():
        if abs(r - val) / val <= 0.01:
            return label if label == exact else f"{label} (~{exact})"
    return exact


def g2(meta: dict, brief, th: dict) -> dict:
    parts: dict[str, str] = {}
    notes = []
    w, h, dur = meta.get("width"), meta.get("height"), meta.get("duration")
    measured = {"ratio": _ratio_label(w, h) if w and h else None, "duration": round(dur, 3) if dur else None,
                "resolution": [w, h] if w and h else None, "rotation": meta.get("rotation", 0)}

    # Tỉ lệ
    if w and h:
        a, b = (int(x) for x in brief.aspect_ratio.split(":"))
        target = a / b
        err = abs(w / h - target) / target
        parts["ratio"] = "pass" if err <= float(th["ratio_tolerance"]) else "fail"
        if parts["ratio"] == "fail":
            notes.append(f"tỉ lệ {measured['ratio']} khác brief {brief.aspect_ratio} (lệch {err:.1%})")
    else:
        parts["ratio"] = "not_measured"

    # Độ dài
    tol = brief.duration_tolerance_seconds
    if tol is None:
        tol = float(th["default_duration_tolerance_seconds"])
        measured["duration_tolerance_default"] = tol
    if dur:
        parts["duration"] = "pass" if abs(dur - brief.duration_seconds) <= tol + 1e-6 else "fail"
        if parts["duration"] == "fail":
            notes.append(f"độ dài {dur:.2f}s ngoài {brief.duration_seconds}±{tol}s")
    else:
        parts["duration"] = "not_measured"

    # Độ phân giải: [rộng, cao] so với kích thước hiển thị (đã tính góc xoay)
    if brief.min_resolution is None:
        parts["resolution"] = "not_measured"
    elif w and h:
        mw, mh = brief.min_resolution
        ok = w >= mw and h >= mh
        parts["resolution"] = "pass" if ok else "fail"
        if not ok:
            notes.append(f"độ phân giải {w}x{h} thấp hơn {mw}x{mh}")
    else:
        parts["resolution"] = "not_measured"

    measured["parts"] = parts
    vals = set(parts.values())
    if "fail" in vals:
        status = "fail"
    elif vals == {"not_measured"}:
        status = "not_measured"
    else:
        status = "pass"
        nm = [k for k, v in parts.items() if v == "not_measured"]
        if nm:
            notes.append("không đo: " + ", ".join(nm) + " (brief không có trường tương ứng)")
    return gate("G2", status, measured=measured, note="; ".join(notes) or None)


# ---------------- OCR: G3, G4 ----------------
def _configure_tesseract_cmd() -> None:
    """Chỉ đường cho pytesseract: TESSERACT_CMD trong .env, rồi PATH, rồi chỗ cài mặc định trên Windows."""
    import os
    import pytesseract

    cmd = os.getenv("TESSERACT_CMD", "").strip()
    if not cmd and shutil.which("tesseract") is None:
        default = Path(os.getenv("ProgramFiles", r"C:\Program Files")) / "Tesseract-OCR" / "tesseract.exe"
        if default.exists():
            cmd = str(default)
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd


def tesseract_status() -> dict:
    _configure_tesseract_cmd()
    if shutil.which("tesseract") is None:
        try:
            import pytesseract
            pytesseract.get_tesseract_version()
        except Exception:  # noqa: BLE001
            return {"available": False, "vie": False, "note": "tesseract not installed"}
    try:
        import pytesseract
        langs = pytesseract.get_languages(config="")
        return {"available": True, "vie": "vie" in langs, "version": str(pytesseract.get_tesseract_version()),
                "note": None if "vie" in langs else "thiếu gói ngôn ngữ vie"}
    except Exception as e:  # noqa: BLE001
        return {"available": False, "vie": False, "note": f"tesseract lỗi: {e}"}


def normalize(s: str) -> str:
    s = unicodedata.normalize("NFC", s).casefold()
    return re.sub(r"\s+", " ", s).strip()


def strip_accents(s: str) -> str:
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D")


def ocr_frames(frames_dir: Path, names: list[str]) -> list[dict]:
    """Trả danh sách dòng chữ: {text, conf, frame}."""
    import cv2
    import pytesseract

    lines = []
    for name in names:
        img = cv2.imread(str(frames_dir / name))
        if img is None:
            continue
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        data = pytesseract.image_to_data(rgb, lang="vie", output_type=pytesseract.Output.DICT)
        groups: dict[tuple, list[tuple[str, float, tuple]]] = {}
        for i, word in enumerate(data["text"]):
            word = (word or "").strip()
            conf = float(data["conf"][i])
            if not word or conf < 0:
                continue
            key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
            box = (int(data["left"][i]), int(data["top"][i]), int(data["width"][i]), int(data["height"][i]))
            groups.setdefault(key, []).append((word, conf, box))
        for words in groups.values():
            text = " ".join(w for w, _, _ in words)
            lines.append({"text": text, "conf": sum(c for _, c, _ in words) / len(words), "frame": name,
                          "bbox": union_bbox([b for _, _, b in words])})
    return lines


def union_bbox(boxes) -> list[int] | None:
    """Hộp bao [x, y, rộng, cao] (pixel của khung) chứa mọi hộp con. Bước tự sửa dùng để biết che chữ ở đâu."""
    boxes = [b for b in boxes if b]
    if not boxes:
        return None
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    x1 = max(b[0] + b[2] for b in boxes)
    y1 = max(b[1] + b[3] for b in boxes)
    return [x0, y0, x1 - x0, y1 - y0]


def _read_times(reads: list[dict]) -> tuple[float | None, float | None]:
    ts = [frame_time(r["frame"]) for r in reads]
    ts = [t for t in ts if t is not None]
    return (min(ts), max(ts)) if ts else (None, None)


def normalize_exact(s: str, case_sensitive: bool) -> str:
    """Chuẩn hóa cho so khớp TỪNG KÝ TỰ: NFC + gộp khoảng trắng. Giữ nguyên dấu; giữ hoa/thường nếu cấu hình."""
    s = re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip()
    return s if case_sensitive else s.casefold()


# Ký tự OCR hay đọc thừa ở hai đầu dòng (không mang nội dung chính tả).
OCR_STRAY = " .,'\"`-_~|:;‘’“”„*…«»"


def _matches_item(t: str, a: str, ignore_spaces: bool) -> bool:
    if t == a or (t and re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", a)):
        return True
    if ignore_spaces:
        # OCR hay nuốt/thêm dấu cách: so sau khi bỏ dấu cách, nhưng vẫn đòi trùng một dãy TỪ TRỌN của mục duyệt.
        tn = t.replace(" ", "")
        words = a.split(" ")
        for i in range(len(words)):
            acc = ""
            for j in range(i, len(words)):
                acc += words[j]
                if acc == tn:
                    return True
                if len(acc) >= len(tn):
                    break
    return False


def _exact_match(text: str, approved: list[str], case_sensitive: bool, ignore_spaces: bool = True) -> str | None:
    """Khớp khi dòng OCR trùng hẳn một mục duyệt, hoặc là một đoạn trọn từ của mục đó
    (OCR hay tách một câu thành nhiều dòng). Lệch một chữ cái, một dấu thanh hay chữ hoa là không khớp."""
    t = normalize_exact(text, case_sensitive)
    variants = {t, t.strip(OCR_STRAY)}
    for item in approved:
        a = normalize_exact(item, case_sensitive)
        if any(v and _matches_item(v, a, ignore_spaces) for v in variants):
            return item
    return None


def _reading_key(text: str) -> str:
    """Khóa gộp các lần đọc cùng một dòng chữ sai qua nhiều khung."""
    return normalize_exact(text, True).strip(OCR_STRAY).replace(" ", "")


def _closest(text: str, approved: list[str]) -> tuple[float, str | None]:
    """Chỉ để đoán chữ đó định viết mục nào (ghi vào mô tả lỗi), KHÔNG dùng để cho qua."""
    t = normalize(text)
    best, best_item = 0.0, None
    for item in approved:
        r = difflib.SequenceMatcher(None, t, normalize(item)).ratio()
        if r > best:
            best, best_item = r, item
    return best, best_item


def _diff_chars(text: str, item: str) -> str:
    """Mô tả ngắn các ký tự lệch giữa chữ OCR và bản duyệt."""
    sm = difflib.SequenceMatcher(None, text, item)
    parts = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op != "equal":
            parts.append(f"'{text[i1:i2]}'→'{item[j1:j2]}'")
    return ", ".join(parts[:5])


def g3(lines: list[dict] | None, brief, th: dict, ocr_note: str | None) -> tuple[dict, list[dict]]:
    if not brief.approved_text:
        return gate("G3", "not_measured", note="brief không có approved_text"), []
    if lines is None:
        return gate("G3", "not_measured", note=ocr_note or "OCR không chạy"), []
    issues = []
    min_len = int(th["ocr_min_text_len"])
    low_conf = float(th["ocr_low_confidence"])
    candidate_min = float(th["ocr_candidate_min"])
    case_sensitive = bool(th.get("ocr_case_sensitive", True))
    ignore_spaces = bool(th.get("ocr_ignore_spaces", True))
    confirm = int(th.get("ocr_confirm_frames", 2))
    noise_conf = float(th.get("ocr_noise_conf", 0))
    checked = 0
    correct_frames: dict[str, set] = {}  # mục duyệt -> các khung đọc ĐÚNG mục đó
    # Gộp các lần đọc sai của cùng một dòng chữ qua nhiều khung (OCR mỗi khung có thể đọc ra một mảnh khác):
    # lỗi chữ thật lặp lại, nhiễu OCR thì không.
    groups: list[dict] = []
    for ln in lines:
        txt = re.sub(r"\s+", " ", ln["text"]).strip()
        # Nhiễu OCR: quá ít chữ/số thật ('_' không phải chữ), hoặc độ chắc thấp tới mức coi như đọc bừa.
        if len(re.sub(r"[\W_]", "", txt)) < min_len or ln["conf"] < noise_conf:
            continue
        checked += 1
        hit = _exact_match(txt, brief.approved_text, case_sensitive, ignore_spaces)
        if hit:
            correct_frames.setdefault(hit, set()).add(ln["frame"])
            continue
        key = _reading_key(txt)
        for g in groups:
            if (difflib.SequenceMatcher(None, key, g["key"]).ratio() >= 0.8
                    or (len(key) >= min_len and (key in g["key"] or g["key"] in key))):
                g["reads"].append({**ln, "text": txt})
                if len(key) > len(g["key"]):
                    g["key"] = key
                break
        else:
            groups.append({"key": key, "reads": [{**ln, "text": txt}]})

    issues = []
    worst = "pass"
    for grp in groups:
        reads = grp["reads"]
        confident = [r for r in reads if r["conf"] >= low_conf]
        frames_confident = {r["frame"] for r in confident}
        n_frames = len({r["frame"] for r in reads})
        best = max(confident or reads, key=lambda r: max(r["conf"], 0) + len(r["text"]))
        score, item = _closest(best["text"], brief.approved_text)
        near_miss = item is not None and score >= candidate_min
        # Cùng dòng chữ được đọc ĐÚNG ở nhiều khung hơn số khung đọc sai: nhiều khả năng là OCR nhầm.
        n_correct = len(correct_frames.get(item, set())) if near_miss else 0
        # Chỉ kết luận fail khi đọc chắc, thấy ở đủ số khung, và không bị số khung đọc đúng áp đảo.
        st = "fail" if len(frames_confident) >= confirm and n_correct < n_frames else "uncertain"
        if st == "fail":
            worst = "fail"
        elif worst == "pass":
            worst = "uncertain"
        seen_note = f"thấy ở {n_frames} khung, OCR conf cao nhất {best['conf']:.0f}"
        if n_correct:
            seen_note += f"; {n_correct} khung khác đọc đúng"
        if st == "uncertain":
            seen_note += "; chưa đủ để kết luận, cần người xem"
        if near_miss:
            desc = (f"Chữ trên hình '{best['text']}' sai so với bản duyệt '{item}' "
                    f"(lệch: {_diff_chars(normalize_exact(best['text'], True), normalize_exact(item, True))}; {seen_note})")
        else:
            desc = f"Chữ trên hình '{best['text']}' không có trong nội dung được duyệt ({seen_note})"
        t_first, t_last = _read_times(reads)
        issues.append({
            "category": "on_screen_text", "criterion": "C04", "gate": "G3",
            "severity": "critical" if st == "fail" else "major",
            "timestamp": fmt_ts(frame_time(best["frame"])), "evidence": f"frames/{best['frame']}",
            "description": desc, "source": "ocr",
            # Cho bước tự sửa: chữ nằm ở đâu, thấy trong khoảng nào, đúng ra phải viết gì.
            "bbox": union_bbox([r.get("bbox") for r in (confident or reads)]),
            "t_first": t_first, "t_last": t_last,
            "ocr_text": best["text"], "expected_text": item if near_miss else None,
        })
    issues.sort(key=lambda i: (i["severity"] != "critical", i["timestamp"] or ""))
    return gate("G3", worst, measured={"lines_checked": checked, "mismatches": len(issues)}), issues


def g4(lines: list[dict] | None, terms: list[str], ocr_note: str | None) -> tuple[dict, list[dict]]:
    if not terms:
        return gate("G4", "not_measured", note="danh sách từ cấm trống"), []
    if lines is None:
        return gate("G4", "not_measured", note=ocr_note or "OCR không chạy"), []
    norm_terms = [(t, strip_accents(normalize(t))) for t in terms]
    hits: dict[str, list[dict]] = {}  # mỗi cụm từ chỉ báo một lần, nhưng nhớ mọi dòng chứa nó
    for ln in lines:
        txt = strip_accents(normalize(ln["text"]))
        for raw, nt in norm_terms:
            if nt and re.search(r"(?<!\w)" + re.escape(nt) + r"(?!\w)", txt):
                hits.setdefault(raw, []).append(ln)
    uniq = []
    for raw, lns in hits.items():
        first = min(lns, key=lambda ln: frame_time(ln["frame"]) or 0.0)
        t_first, t_last = _read_times(lns)
        uniq.append({
            "category": "policy", "criterion": "C04", "gate": "G4", "severity": "critical",
            "timestamp": fmt_ts(frame_time(first["frame"])), "evidence": f"frames/{first['frame']}",
            "description": f"Chữ trên hình chứa cụm từ cấm '{raw}'", "source": "ocr",
            "bbox": union_bbox([ln.get("bbox") for ln in lns]), "t_first": t_first, "t_last": t_last,
            "ocr_text": first["text"], "banned_term": raw,
        })
    return gate("G4", "fail" if uniq else "pass", measured={"terms": len(terms), "hits": len(uniq)}), uniq
