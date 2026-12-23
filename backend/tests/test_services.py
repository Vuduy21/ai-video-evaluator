"""Kiểm thử từng service trên video tổng hợp."""
import numpy as np
import pytest

from app.config import settings
from app.schemas.models import Brief
from app.services import frame_extractor as fe
from app.services import gate_evaluator as ge
from app.services import motion_evaluator as me
from app.services import video_processor as vp

TH = settings.thresholds()


def brief(**kw):
    return Brief.model_validate({"aspect_ratio": "9:16", "duration_seconds": 3, **kw})


# ---- video_processor + G1/G2 ----
def test_probe_good(videos):
    m = vp.probe(videos["good"])
    assert (m["width"], m["height"]) == (360, 640)
    assert abs(m["duration"] - 3.0) < 0.1
    assert m["has_video"] and not m["has_audio"]


def test_probe_corrupt_raises(videos):
    with pytest.raises(vp.ProbeError):
        vp.probe(videos["corrupt"])


def test_g1_missing_audio(videos):
    m = vp.probe(videos["good"])
    assert ge.g1(m, vp.decode_check(videos["good"]), brief(has_audio=True))["status"] == "fail"
    m2 = vp.probe(videos["good_audio"])
    assert ge.g1(m2, vp.decode_check(videos["good_audio"]), brief(has_audio=True))["status"] == "pass"


def test_g1_unreadable():
    assert ge.g1(None, None, brief(), "moov atom not found")["status"] == "fail"


def test_g2_ratio_duration_resolution(videos):
    m = vp.probe(videos["good"])
    g = ge.g2(m, brief(), TH)
    assert g["status"] == "pass" and g["measured"]["ratio"] == "9:16"
    assert g["measured"]["parts"]["resolution"] == "not_measured"
    assert ge.g2(m, brief(min_resolution=[720, 1280]), TH)["status"] == "fail"
    assert ge.g2(m, brief(duration_seconds=5), TH)["status"] == "fail"
    assert ge.g2(vp.probe(videos["wide"]), brief(), TH)["status"] == "fail"


def test_rotation_metadata_swaps_dimensions(videos, tmp_path):
    import subprocess
    out = tmp_path / "rot.mp4"
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-display_rotation", "90", "-i", str(videos["wide"]),
                        "-c", "copy", str(out)], capture_output=True)
    if r.returncode != 0:
        pytest.skip("ffmpeg này không hỗ trợ -display_rotation")
    m = vp.probe(out)
    assert m["rotation"] in (90, 270)
    assert (m["width"], m["height"]) == (360, 640)  # tệp 640x360 xoay 90° hiển thị dọc
    assert ge.g2(m, brief(), TH)["status"] == "pass"


# ---- frame_extractor ----
def test_extract_names_and_limits(videos, tmp_path):
    out = fe.extract(videos["good"], tmp_path, 3.0, TH, want_ocr=True)
    assert 1 < len(out["judge_frames"]) <= TH["judge_frames_max"]
    assert out["judge_frames"][0] == "f_00000.jpg"
    assert all(fe.FRAME_RE.match(n) for n in out["judge_frames"] + out["ocr_frames"])
    assert len(out["ocr_frames"]) <= TH["ocr_frames_max"]
    assert all((tmp_path / n).exists() for n in out["judge_frames"])


def test_ocr_times_cover_whole_video():
    # video ngắn: giữ khoảng 0,5 giây
    times, iv = fe._select_ocr_times(3.9, 0.5, 24)
    assert iv == 0.5 and times[0] == 0.0 and times[-1] == pytest.approx(3.9)
    # video dài 30 giây: không cắt đuôi, giãn khoảng để vẫn tới giây cuối
    times, iv = fe._select_ocr_times(29.9, 0.5, 24)
    assert len(times) <= 24 and times[-1] == pytest.approx(29.9) and iv > TH["ocr_max_interval_seconds"]


def test_frames_around_scene_cut(tmp_path):
    from video_factory import make_video
    import subprocess
    a = make_video(tmp_path / "a.mp4", w=360, h=640, seconds=1.5, text="A")
    b = make_video(tmp_path / "b.mp4", w=360, h=640, seconds=1.5, text=None, defect="jump")
    # Ghép hai video khác nội dung -> có một chuyển cảnh ở ~1.5s; đảo màu đoạn sau cho khác hẳn
    out = tmp_path / "cut.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(a), "-i", str(b), "-filter_complex",
                    "[1:v]negate[n];[0:v][n]concat=n=2:v=1[v]", "-map", "[v]", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", str(out)], check=True)
    res = fe.extract(out, tmp_path / "frames", 3.0, TH, want_ocr=False)
    assert res["scene_boundaries"], "phải phát hiện chuyển cảnh"
    cut = res["scene_boundaries"][0]
    ts = [fe.frame_time(n) for n in res["judge_frames"]]
    assert any(cut - 0.3 <= t < cut for t in ts) and any(cut <= t <= cut + 0.3 for t in ts)


def test_frame_time_roundtrip():
    assert fe.frame_name(2.4) == "f_02400.jpg"
    assert fe.frame_time("f_02400.jpg") == 2.4
    assert fe.fmt_ts(2.4) == "00:02.4"


# ---- motion_evaluator ----
def _motion(path):
    t, f = fe.motion_frames(path, TH["motion_sample_fps"])
    return me.analyze(t, f, fe.detect_scene_boundaries(path), TH)


def test_motion_good_clean(videos):
    r = _motion(videos["good"])
    assert r["events"] == [] and r["score"] == 5


@pytest.mark.parametrize("name,kind", [("flicker", "flicker"), ("frozen", "frozen"), ("jump", "jump")])
def test_motion_detects(videos, name, kind):
    r = _motion(videos[name])
    assert any(e["type"] == kind for e in r["events"]), r
    assert r["score"] <= 4


def test_motion_allow_static():
    frames = [np.full((32, 32), 100, np.float32) for _ in range(20)]
    times = [i / 8 for i in range(20)]
    assert any(e["type"] == "frozen" for e in me.analyze(times, frames, [], TH)["events"])
    assert me.analyze(times, frames, [], TH, allow_static=True)["events"] == []


# ---- G3/G4 trên dòng OCR giả lập (không cần Tesseract) ----
def test_g3_g4_logic():
    b = brief(approved_text=["GOM NHO", "Giao hàng toàn quốc"])
    ok = [{"text": "GOM NHO", "conf": 90, "frame": "f_00000.jpg"}, {"text": "Giao hàng", "conf": 85, "frame": "f_00500.jpg"}]
    assert ge.g3(ok, b, TH, None)[0]["status"] == "pass"
    bad = [{"text": "GOM NHHO XYZ", "conf": 90, "frame": "f_01000.jpg"}, {"text": "GOM NHHO XYZ", "conf": 85, "frame": "f_01500.jpg"}]
    g, issues = ge.g3(bad, b, TH, None)
    assert g["status"] == "fail" and issues[0]["timestamp"] == "00:01.0" and issues[0]["evidence"] == "frames/f_01000.jpg"
    low = [{"text": "GOM NHHO XYZ", "conf": 30, "frame": "f_01000.jpg"}, {"text": "GOM NHHO XYZ", "conf": 30, "frame": "f_01500.jpg"}]
    assert ge.g3(low, b, TH, None)[0]["status"] == "uncertain"
    assert ge.g3(None, b, TH, "tesseract not installed")[0]["status"] == "not_measured"
    assert ge.g3(ok, brief(), TH, None)[0]["status"] == "not_measured"

    terms = ["chữa khỏi 100%"]
    hit = [{"text": "CHUA KHOI 100% luon", "conf": 90, "frame": "f_02000.jpg"}]
    assert ge.g4(hit, terms, None)[0]["status"] == "fail"
    assert ge.g4(ok, terms, None)[0]["status"] == "pass"
    assert ge.g4(None, terms, "x")[0]["status"] == "not_measured"
    assert ge.g4(ok, [], None)[0]["status"] == "not_measured"


@pytest.mark.parametrize("text,expected", [
    ("GOM NHO", "pass"),
    ("Giao hàng toàn quốc", "pass"),
    ("Giao  hàng   toàn quốc", "pass"),           # khoảng trắng thừa không tính là lệch
    ("GOMNHO", "pass"),                            # OCR nuốt dấu cách
    ("Giao hàng toàn quốc...", "pass"),            # dấu chấm thừa do OCR ở cuối dòng
    ("GOMN HO", "pass"),                           # dấu cách đặt sai chỗ: không phải lỗi chính tả
    ("toàn quốc", "pass"),                         # đoạn trọn từ do OCR tách dòng
    ("GOM NHHO", "fail"),                          # thừa một ký tự
    ("Giao hàng toàn quóc", "fail"),               # sai dấu
    ("Giao hang toan quoc", "fail"),               # mất dấu
    ("gom nho", "fail"),                           # sai chữ hoa
    ("GOM NHO GIẢM 50%", "fail"),                  # thêm chữ ngoài nội dung duyệt
    ("Mua ngay hôm nay", "fail"),                  # chữ không có trong danh mục
    ("àn qu", "fail"),                             # mảnh không trọn từ
    ("ànquốc", "fail"),                            # bỏ dấu cách vẫn phải là dãy từ trọn
])
def test_g3_exact_character_match(text, expected):
    b = brief(approved_text=["GOM NHO", "Giao hàng toàn quốc"])
    lines = [{"text": text, "conf": 95, "frame": "f_01200.jpg"}, {"text": text, "conf": 90, "frame": "f_01700.jpg"}]
    g, issues = ge.g3(lines, b, TH, None)
    assert g["status"] == expected, (text, issues)
    if expected == "fail":
        assert issues[0]["severity"] == "critical" and issues[0]["timestamp"] == "00:01.2"


def test_g3_decomposed_unicode_still_matches():
    import unicodedata
    b = brief(approved_text=["Giao hàng toàn quốc"])
    nfd = unicodedata.normalize("NFD", "Giao hàng toàn quốc")
    assert ge.g3([{"text": nfd, "conf": 95, "frame": "f_00000.jpg"}], b, TH, None)[0]["status"] == "pass"


def test_g3_misspelling_description_names_the_diff():
    b = brief(approved_text=["Giao hàng toàn quốc"])
    _, issues = ge.g3([{"text": "Giao hàng toàn quóc", "conf": 95, "frame": "f_00000.jpg"}], b, TH, None)
    assert "Giao hàng toàn quốc" in issues[0]["description"] and "ó" in issues[0]["description"]


def test_criteria_follow_spec_v11():
    from app.schemas.models import ADVISORY_CRITERIA, CRITERION_CATEGORY
    assert CRITERION_CATEGORY["C01"] == "brand_identity"
    assert CRITERION_CATEGORY["C02"] == "product_accuracy"
    assert CRITERION_CATEGORY["C03"] == "visual_quality"
    assert CRITERION_CATEGORY["C06"] == "communication_effectiveness"
    assert "C06" in ADVISORY_CRITERIA and "C06" not in TH["floors"] and "C06" not in TH["not_ready_max"]


def test_g3_single_frame_misread_is_uncertain():
    """Nhiễu OCR ở một khung không được tự quyết NOT READY: chỉ uncertain (REVIEW)."""
    b = brief(approved_text=["GOM NHO"])
    lines = [{"text": "GOM NHO", "conf": 92, "frame": f"f_0{i}000.jpg"} for i in range(4)]
    lines.append({"text": "GOM NHOƠ", "conf": 66, "frame": "f_04000.jpg"})
    g, issues = ge.g3(lines, b, TH, None)
    assert g["status"] == "uncertain" and issues[0]["severity"] == "major"


def test_g3_repeated_misspelling_variants_grouped():
    """Cùng một chữ sai đọc hơi khác nhau (dấu cách, dấu chấm thừa) vẫn được gộp và xác nhận."""
    b = brief(approved_text=["GOM NHO"])
    lines = [{"text": "GOM NHHO", "conf": 91, "frame": "f_00500.jpg"},
             {"text": "GOMNHHO .", "conf": 75, "frame": "f_01000.jpg"},
             {"text": "GOM NHHO...", "conf": 66, "frame": "f_03500.jpg"}]
    g, issues = ge.g3(lines, b, TH, None)
    assert g["status"] == "fail" and len(issues) == 1 and "3 khung" in issues[0]["description"]


def test_g3_fragments_of_same_unapproved_line_grouped():
    b = brief(approved_text=["GOM NHO"])
    lines = [{"text": "chua khoi 10", "conf": 93, "frame": "f_00000.jpg"},
             {"text": "chua khoi 1", "conf": 78, "frame": "f_03000.jpg"},
             {"text": "chua khoi 100%", "conf": 92, "frame": "f_04000.jpg"}]
    g, issues = ge.g3(lines, b, TH, None)
    assert g["status"] == "fail" and len(issues) == 1 and "chua khoi 100%" in issues[0]["description"]


def test_g3_misread_outvoted_by_correct_reads_is_uncertain():
    b = brief(approved_text=["GOM NHO"])
    lines = [{"text": "GOM NHO", "conf": 90, "frame": f"f_0{i}000.jpg"} for i in range(5)]
    lines += [{"text": "GOM NHOƠ", "conf": 70, "frame": f"f_0{i}500.jpg"} for i in range(3)]
    g, issues = ge.g3(lines, b, TH, None)
    assert g["status"] == "uncertain" and "5 khung khác đọc đúng" in issues[0]["description"]
