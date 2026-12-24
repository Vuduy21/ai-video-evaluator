"""Vòng tự sửa: chẩn đoán, kiểm thoái lui, prompt tạo lại, và chạy thật trên video tổng hợp (chế độ mẫu)."""
import hashlib
import json
import shutil

import pytest

from conftest import BRIEF, upload

from app.config import settings
from app.services import storage
from app.services.repair import diagnosis, fixes, loop, prompts

TH = settings.thresholds()
needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")


def _result(gates=None, scores=None, sources=None, issues=None, meta=None, motion=None, decision="NOT READY", dis=None):
    base = {g: "pass" for g in ("G1", "G2", "G3", "G4", "G5", "G6", "G7")}
    base.update(gates or {})
    gl = []
    for gid, st in base.items():
        g = {"id": gid, "status": st}
        if gid == "G2" and isinstance(st, dict):
            g = {"id": gid, **st}
        gl.append(g)
    return {"decision": decision, "decision_reason": "x", "gates": gl, "scores": scores or {}, "score_sources": sources or {},
            "issues": issues or [], "video_meta": meta or {"width": 720, "height": 1280, "duration": 4.0, "fps": 25},
            "motion": motion or {"events": []}, "disagreements": dis or [], "layers": {"judges": "real"}}


BRIEF_916 = {"aspect_ratio": "9:16", "duration_seconds": 4, "product_name": "Nước tăng lực ZYVO (lon)"}


# ---------------- Chẩn đoán ----------------
def test_g2_ratio_and_duration_are_deterministic():
    g2 = {"status": "fail", "measured": {"parts": {"ratio": "fail", "duration": "fail", "resolution": "pass"}}}
    r = _result(gates={"G2": g2}, meta={"width": 720, "height": 720, "duration": 8.0, "fps": 25})
    kinds = {d["kind"]: d for d in diagnosis.diagnose(r, BRIEF_916, TH)}
    assert kinds["frame"]["fix_class"] == diagnosis.DETERMINISTIC
    assert kinds["frame"]["params"]["relative_gap"] > 0.25  # 1:1 so với 9:16 lệch nhiều → thử nền mờ trước
    assert kinds["duration_long"]["fix_class"] == diagnosis.DETERMINISTIC


def test_too_short_video_needs_regeneration():
    g2 = {"status": "fail", "measured": {"parts": {"ratio": "pass", "duration": "fail"}}}
    r = _result(gates={"G2": g2}, meta={"width": 720, "height": 1280, "duration": 1.0, "fps": 25})
    d = diagnosis.diagnose(r, BRIEF_916, TH)
    assert d[0]["kind"] == "duration_short" and d[0]["fix_class"] == diagnosis.REGENERATE  # làm chậm 4 lần sẽ lộ


def test_banned_text_is_removed_not_respelled():
    issues = [
        {"gate": "G3", "severity": "critical", "bbox": [50, 1000, 600, 50], "t_first": 1.0, "t_last": 4.0,
         "expected_text": "ZYVO - Tiếp năng lượng mỗi ngày"},
        {"gate": "G4", "severity": "critical", "bbox": [60, 1005, 580, 45], "t_first": 1.0, "t_last": 3.5, "banned_term": "chữa khỏi"},
        {"gate": "G3", "severity": "major", "bbox": [100, 200, 50, 20], "t_first": 2.0, "t_last": 2.0},  # dải khác: không gộp
    ]
    r = _result(gates={"G3": "fail", "G4": "fail"}, issues=issues)
    t = next(d for d in diagnosis.diagnose(r, BRIEF_916, TH) if d["kind"] == "text")
    assert t["params"]["new_text"] is None and t["params"]["banned"] == ["chữa khỏi"]
    assert t["params"]["bbox"] == [50, 1000, 600, 50]


def test_misspelled_text_gets_approved_replacement():
    issues = [{"gate": "G3", "severity": "critical", "bbox": [50, 1000, 600, 50], "t_first": 1.5, "t_last": 4.0,
               "expected_text": "ZYVO - Tiếp năng lượng mỗi ngày"}]
    t = diagnosis.diagnose(_result(gates={"G3": "fail"}, issues=issues), BRIEF_916, TH)[0]
    assert t["params"]["new_text"] == "ZYVO - Tiếp năng lượng mỗi ngày" and t["params"]["t_first"] == 1.5


def test_ocr_uncertain_only_goes_to_human():
    d = diagnosis.diagnose(_result(gates={"G3": "uncertain"}, decision="REVIEW"), BRIEF_916, TH)
    assert [x["fix_class"] for x in d] == [diagnosis.ESCALATE]


def test_judge_gate_failures_need_regeneration_and_disagreement_escalates():
    r = _result(gates={"G5": "fail", "G6": "uncertain"}, dis=[{"criterion": "C04", "values": {"claude": 2, "openai": 5}}])
    d = {x["kind"]: x for x in diagnosis.diagnose(r, BRIEF_916, TH)}
    assert d["brand_logo"]["fix_class"] == diagnosis.REGENERATE
    assert d["product_shape_uncertain"]["fix_class"] == diagnosis.ESCALATE
    assert d["judges_disagree"]["blocking"] is False


def test_unplayable_file_short_circuits():
    d = diagnosis.diagnose(_result(gates={"G1": "fail", "G2": "fail"}), BRIEF_916, TH)
    assert [x["kind"] for x in d] == ["unplayable"]


def test_motion_events_classified():
    ev = [{"type": "frozen", "t_start": 1.0, "t_end": 2.5, "severity": "critical", "description": "Đứng hình"}]
    ev += [{"type": "jump", "t_start": t, "t_end": t, "severity": "minor", "description": "nhảy"} for t in (0.5, 1.5, 2.5)]
    kinds = {d["kind"] for d in diagnosis.diagnose(_result(motion={"events": ev}), BRIEF_916, TH)}
    assert {"frozen", "choppy"} <= kinds


def test_judge_score_below_floor_without_gate_needs_regeneration():
    r = _result(scores={"C03": 2}, sources={"C03": "judges"},
                issues=[{"criterion": "C03", "source": "claude", "description": "tay 6 ngón"}])
    d = diagnosis.diagnose(r, BRIEF_916, TH)
    assert d[0]["kind"] == "visual_artifact" and "tay 6 ngón" in d[0]["why"]


# ---------------- Thoái lui ----------------
def _summ(gates, scores, blocking, decision="NOT READY", ready=None):
    return {"gates": gates, "scores": scores, "blocking": blocking, "decision": decision, "ready_score": ready}


def test_regression_gate_pass_to_fail_rejects():
    b = _summ({"G2": "fail", "G6": "pass"}, {}, ["frame"])
    a = _summ({"G2": "pass", "G6": "fail"}, {}, ["product_shape"])
    chk = loop.regression_check(b, a, TH["floors"], ["frame"])
    assert not chk["accept"] and "G6: pass → fail" in chk["hard"]


def test_regression_score_below_floor_rejects():
    b = _summ({}, {"C02": 4}, ["frame"])
    a = _summ({}, {"C02": 3}, [])
    assert not loop.regression_check(b, a, TH["floors"], ["frame"])["accept"]


def test_fixed_target_accepted_and_uncertain_is_only_a_warning():
    b = _summ({"G2": "fail", "G3": "pass"}, {}, ["frame"])
    a = _summ({"G2": "pass", "G3": "uncertain"}, {}, [], decision="REVIEW")
    chk = loop.regression_check(b, a, TH["floors"], ["frame"])
    assert chk["accept"] and chk["resolved"] == ["frame"] and chk["soft"] == ["G3: pass → uncertain"]


def test_unchanged_defect_rejected():
    b = _summ({}, {}, ["choppy"])
    chk = loop.regression_check(b, dict(b), TH["floors"], ["choppy"])
    assert not chk["accept"] and "choppy" in chk["reason"]


# ---------------- Prompt tạo lại ----------------
def test_regeneration_prompt_has_constraints_and_reference():
    req = prompts.build({**BRIEF_916, "generation_prompt": "A ZYVO can on a wet table."},
                        [{"kind": "brand_logo"}, {"kind": "product_shape"}])
    assert req["prompt"].startswith("A ZYVO can on a wet table.")
    assert '"ZYVO"' in req["prompt"] and "9:16" in req["prompt"] and "exactly 4 seconds" in req["prompt"]
    assert req["attach_reference"] is True and req["addresses"] == ["brand_logo", "product_shape"]


def test_regeneration_prompt_asks_for_no_captions_when_text_is_post():
    req = prompts.build({**BRIEF_916, "approved_text": ["ZYVO"]}, [{"kind": "motion_regen"}])
    assert "on-screen captions" in req["prompt"] and req["attach_reference"] is False


# ---------------- Hình học ----------------
def test_target_size_crop_and_pad():
    assert fixes.target_size(720, 720, "9:16", [720, 1280], "crop") == (720, 1280)  # cắt về 406x720 rồi nâng lên
    assert fixes.target_size(720, 720, "9:16", None, "pad") == (720, 1280)
    assert fixes.target_size(1920, 1080, "9:16", None, "crop") == (608, 1080)


# ---------------- Chạy thật (chế độ mẫu, không gọi model) ----------------
def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


@needs_ffmpeg
def test_repair_wrong_ratio_end_to_end(client, videos):
    vid = upload(client, videos["wide"], {**BRIEF, "min_resolution": [360, 640]}).json()["video_id"]
    original = storage.find_file(vid, "video")
    before = _sha(original)
    job = client.post("/api/repairs", json={"video_id": vid, "mock": True}).json()
    assert job["status"] == "fixed_unverified", job.get("final")  # chế độ mẫu: không được gọi là READY
    last = job["iterations"][-1]
    assert last["accepted"] and last["evaluation"]["gates"]["G2"] == "pass"
    assert last["actions"][0]["strategy"] == "pad_blur" and last["actions"][0]["command"][0] == "ffmpeg"
    assert _sha(original) == before  # tệp gốc không bị ghi đè
    assert storage.read_json(storage.video_dir(last["video_id"]) / "lineage.json")["parent_video_id"] == vid
    assert client.get(f"/api/repairs/{job['repair_id']}").json()["status"] == "fixed_unverified"
    assert client.get(f"/api/repairs/{job['repair_id']}/videos/{last['video_id']}").status_code == 200
    assert client.get(f"/api/repairs/{job['repair_id']}/videos/v_20000101_000000_abcdef").status_code == 404


@needs_ffmpeg
def test_repair_too_long_is_trimmed(client, videos):
    vid = upload(client, videos["good"], {**BRIEF, "duration_seconds": 2, "duration_tolerance_seconds": 0.2}).json()["video_id"]
    job = client.post("/api/repairs", json={"video_id": vid, "mock": True}).json()
    assert job["status"] == "fixed_unverified", job.get("final")
    assert job["iterations"][-1]["actions"][0]["strategy"] == "trim_start"


def _fake_eval(decisions):
    """Bộ đánh giá giả: lần lượt trả các kết quả cho trước và ghi result.json như pipeline thật."""
    seq = iter(decisions)

    def fn(video_id, judges, mock):
        r = next(seq)
        r = {**r, "video_id": video_id}
        storage.write_json(storage.video_dir(video_id) / "result.json", r)
        return r
    return fn


def test_regeneration_flow_waits_then_accepts(client, videos, tmp_path):
    vid = upload(client, videos["good"]).json()["video_id"]
    bad = _result(gates={"G5": "fail"})
    good = _result(decision="READY")
    fn = _fake_eval([bad, good])
    job = loop.start(vid, evaluate_fn=fn, reuse_existing=False)
    assert job["status"] == "awaiting_regeneration"
    assert "brand_logo" in job["pending_regeneration"]["addresses"]
    assert client.post(f"/api/repairs/{job['repair_id']}/regenerated").status_code == 422  # thiếu tệp
    regen = tmp_path / "regen.mp4"
    shutil.copy(videos["good"], regen)
    job = loop.submit_regenerated(job, regen, evaluate_fn=fn)
    assert job["status"] == "ready" and job["regenerations"] == 1
    assert job["iterations"][-1]["how"] == "regenerated" and job["iterations"][-1]["accepted"]


def test_regeneration_budget_exhausted_goes_to_human(client, videos):
    vid = upload(client, videos["good"]).json()["video_id"]
    job = loop.start(vid, evaluate_fn=_fake_eval([_result(gates={"G6": "fail"})]), reuse_existing=False, max_regenerations=0)
    assert job["status"] == "needs_human" and "hết 0 lần tạo lại" in job["final"]["reason"]


def test_api_rejects_upload_when_not_waiting(client, videos):
    vid = upload(client, videos["good"]).json()["video_id"]
    job = loop.start(vid, evaluate_fn=_fake_eval([_result(decision="READY")]), reuse_existing=False)
    assert job["status"] == "ready"
    with open(videos["good"], "rb") as f:
        r = client.post(f"/api/repairs/{job['repair_id']}/regenerated", files={"video": ("x.mp4", f, "video/mp4")})
    assert r.status_code == 409
    assert client.get("/api/repairs/r_bad").status_code == 404
    assert json.dumps(client.get("/api/repairs").json())  # danh sách đọc được


def test_soft_judge_issue_does_not_block_deterministic_fix(client, videos):
    """C02 = 3 (nhẹ, chỉ dẫn tới REVIEW) không được chặn việc sửa tỉ lệ; C02 = 2 (nặng) thì tạo lại trước."""
    vid = upload(client, videos["good"]).json()["video_id"]
    g2 = {"status": "fail", "measured": {"parts": {"ratio": "fail", "duration": "pass"}}}
    soft = _result(gates={"G2": g2}, scores={"C02": 3}, sources={"C02": "judges"}, meta={"width": 360, "height": 360, "duration": 3.0, "fps": 24})
    d = {x["kind"]: x for x in diagnosis.diagnose(soft, BRIEF_916, TH)}
    assert d["product_shape"]["hard"] is False
    hard = _result(gates={"G2": g2}, scores={"C02": 2}, sources={"C02": "judges"}, meta={"width": 360, "height": 360, "duration": 3.0, "fps": 24})
    job = loop.start(vid, evaluate_fn=_fake_eval([hard]), reuse_existing=False)
    assert job["status"] == "awaiting_regeneration" and len(job["iterations"]) == 1


def test_regression_into_not_ready_zone_or_decision_drop_rejects():
    nrm = TH["not_ready_max"]
    b = _summ({}, {"C02": 3}, ["text"], decision="NOT READY")
    a = _summ({}, {"C02": 2}, [], decision="NOT READY")  # C02 vốn dưới sàn, nay rơi vào vùng NOT READY
    chk = loop.regression_check(b, a, TH["floors"], ["text"], nrm)
    assert not chk["accept"] and any("vùng NOT READY" in h for h in chk["hard"])
    b = _summ({}, {}, ["frame"], decision="REVIEW")
    a = _summ({}, {}, [], decision="NOT READY")
    assert not loop.regression_check(b, a, TH["floors"], ["frame"], nrm)["accept"]


def test_exhausted_fix_gets_prompt_constraint():
    req = prompts.build(BRIEF_916, [{"kind": "frozen"}, {"kind": "frame"}])
    assert "never freezes" in req["prompt"] and "9:16 frame" in req["prompt"]


@needs_ffmpeg
def test_best_version_tracked_while_awaiting_regeneration(client, videos):
    """Sửa cố định được giữ, sau đó còn lỗi nhẹ phải tạo lại: bản tốt nhất phải là bản đã sửa, không phải bản gốc."""
    vid = upload(client, videos["good"], {**BRIEF, "duration_seconds": 2, "duration_tolerance_seconds": 0.2}).json()["video_id"]
    real = loop._default_evaluate

    def soft(video_id, judges, mock):
        r = real(video_id, judges, True)
        r["layers"]["judges"] = "real"
        r["scores"]["C02"], r["score_sources"]["C02"] = 3, "judges"
        storage.write_json(storage.video_dir(video_id) / "result.json", r)
        return r
    job = loop.start(vid, evaluate_fn=soft, reuse_existing=False)
    assert job["status"] == "awaiting_regeneration"
    assert job["iterations"][1]["accepted"] and job["best_video_id"] == job["iterations"][1]["video_id"]
    assert job["pending_regeneration"]["parent_video_id"] == job["best_video_id"]


def _judges_down():
    r = _result(decision="REVIEW")
    r["layers"] = {"judges": "skipped"}
    r["meta"] = {"judge_errors": {"claude": "Claude: lỗi kết nối hoặc quá thời gian", "openai": "OpenAI: lỗi kết nối"}}
    return r


def test_judge_failure_detection():
    assert loop.judge_failed(_judges_down(), mock=False)
    assert not loop.judge_failed(_judges_down(), mock=True)
    assert not loop.judge_failed(_result(), mock=False)


def test_judge_failure_on_regenerated_upload_keeps_waiting_then_retry_works(client, videos, tmp_path):
    """Model chấm lỗi mạng: chấm lại 1 lần; vẫn lỗi thì ghi 'lỗi chấm', không tính lượt tạo lại, vẫn chờ video."""
    vid = upload(client, videos["good"]).json()["video_id"]
    fn = _fake_eval([_result(gates={"G5": "fail"}), _judges_down(), _judges_down(), _judges_down(), _result(decision="READY")])
    job = loop.start(vid, evaluate_fn=fn, reuse_existing=False)
    assert job["status"] == "awaiting_regeneration"
    regen = tmp_path / "regen.mp4"
    shutil.copy(videos["good"], regen)
    job = loop.submit_regenerated(job, regen, evaluate_fn=fn)
    last = job["iterations"][-1]
    assert job["status"] == "awaiting_regeneration" and job["regenerations"] == 0
    assert last["evaluation_error"] and not last["accepted"] and "lỗi chấm" in last["rejection_reason"]
    # Lần tải lại: lần chấm đầu vẫn lỗi, lần chấm lại thành công
    job = loop.submit_regenerated(job, regen, evaluate_fn=fn)
    assert job["status"] == "ready" and job["regenerations"] == 1


@needs_ffmpeg
def test_judge_failure_after_deterministic_fix_is_labeled_not_no_improvement(client, videos):
    vid = upload(client, videos["good"], {**BRIEF, "duration_seconds": 2, "duration_tolerance_seconds": 0.2}).json()["video_id"]
    real = loop._default_evaluate
    calls = {"n": 0}

    def ev(video_id, judges, mock):
        calls["n"] += 1
        r = real(video_id, judges, True)
        if calls["n"] == 1:
            r["layers"]["judges"] = "real"
        else:
            r["layers"]["judges"] = "skipped"
            r.setdefault("meta", {})["judge_errors"] = {"claude": "Claude: lỗi kết nối hoặc quá thời gian"}
        storage.write_json(storage.video_dir(video_id) / "result.json", r)
        return r
    job = loop.start(vid, evaluate_fn=ev, reuse_existing=False)
    last = job["iterations"][-1]
    assert calls["n"] == 3  # bản gốc + chấm bản sửa + chấm lại 1 lần
    assert last["evaluation_error"] and not last["accepted"]
    assert job["status"] == "needs_human" and "lỗi chấm" in job["final"]["reason"]
    assert job["best_video_id"] == vid
