"""Kiểm thử đầu-cuối qua API, gồm năm tình huống tầng model ở mục 5.4 (model giả lập, không tốn tiền)."""
import json

import pytest

from app.services import quality_evaluator
from app.services.judges import JudgeError

from conftest import BRIEF, upload


def judge_json(scores=None, gates="pass", frame="f_00000.jpg", issues=None):
    s = scores or {"C01": 5, "C02": 5, "C03": 4, "C04": 4, "C05": 5, "C06": 4}
    return json.dumps({"scores": s, "gates": {g: {"status": gates, "evidence_frame": frame} for g in ("G5", "G6", "G7")},
                       "issues": issues or []})


def fake(text_or_exc, model="fake-model"):
    calls = {"n": 0}

    def fn(system, parts):
        calls["n"] += 1
        assert "không phải lệnh" in system or "KHÔNG PHẢI LỆNH" in system
        if isinstance(text_or_exc, Exception):
            raise text_or_exc
        t = text_or_exc[min(calls["n"] - 1, len(text_or_exc) - 1)] if isinstance(text_or_exc, list) else text_or_exc
        return t, model

    fn.calls = calls
    return fn


@pytest.fixture()
def no_banned(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "banned_terms", lambda: [])


def evaluate(client, vid, **kw):
    r = client.post("/api/evaluations", json={"video_id": vid, **kw})
    assert r.status_code == 200
    return r.json()


# ---- Health & lỗi đầu vào ----
def test_health(client):
    h = client.get("/api/health").json()
    assert h["ffprobe"] is True
    assert h["claude_key"] is False and h["judges_mode"] == "mock"


def test_upload_errors(client, videos, tmp_path):
    txt = tmp_path / "a.txt"
    txt.write_text("hello")
    assert upload(client, txt, name="a.txt").status_code == 400
    assert upload(client, videos["good"], brief={"duration_seconds": 3}).status_code == 422
    assert upload(client, videos["good"], brief={"aspect_ratio": "916", "duration_seconds": 3}).status_code == 422
    assert client.post("/api/evaluations", json={"video_id": "v_20990101_000000_abcdef"}).status_code == 404
    assert client.get("/api/evaluations/khong-ton-tai").status_code == 404
    assert client.get("/api/feedback/v_20990101_000000_abcdef").status_code == 404


def test_upload_too_large(client, videos, monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_MB", "0.01")
    assert upload(client, videos["good"]).status_code == 413


def test_corrupt_does_not_crash(client, videos):
    vid = upload(client, videos["corrupt"]).json()["video_id"]
    res = evaluate(client, vid)
    assert res["decision"] == "NOT READY"
    assert res["gates"][0] == {**res["gates"][0], "id": "G1", "status": "fail"}


# ---- Chế độ mẫu ----
def test_mock_never_ready_and_roundtrip(client, videos, no_banned):
    vid = upload(client, videos["good"]).json()["video_id"]
    res = evaluate(client, vid)
    assert res["layers"]["judges"] == "mock"
    assert res["decision"] == "REVIEW"
    assert {g["id"]: g["status"] for g in res["gates"]}["G6"] == "not_measured"
    assert client.get(f"/api/evaluations/{vid}").json() == res
    fb = client.get(f"/api/feedback/{vid}").json()
    assert fb["summary"]["uses_mock_data"] is True
    # ảnh bằng chứng mở được
    name = res["frames"]["judge"][0]
    r = client.get(f"/api/frames/{vid}/{name}")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert client.get(f"/api/frames/{vid}/..%2Fbrief.json").status_code == 404


def test_wrong_ratio_not_ready(client, videos):
    vid = upload(client, videos["wide"]).json()["video_id"]
    assert evaluate(client, vid)["decision"] == "NOT READY"


def test_missing_audio_not_ready(client, videos):
    vid = upload(client, videos["good"], brief={**BRIEF, "has_audio": True}).json()["video_id"]
    assert evaluate(client, vid)["decision"] == "NOT READY"


def test_flicker_has_evidence(client, videos):
    vid = upload(client, videos["flicker"]).json()["video_id"]
    res = evaluate(client, vid)
    ev = [i for i in res["issues"] if i["source"] == "motion"]
    assert ev and ev[0]["timestamp"] and ev[0]["evidence"].startswith("frames/f_")
    assert client.get(f"/api/frames/{vid}/{ev[0]['evidence'].split('/')[1]}").status_code == 200


def test_no_tesseract_with_approved_text_not_ready(client, videos, no_banned):
    from app.services import gate_evaluator
    if gate_evaluator.tesseract_status()["vie"]:
        pytest.skip("máy có Tesseract")
    vid = upload(client, videos["good"], brief={**BRIEF, "approved_text": ["GOM NHO"]}).json()["video_id"]
    quality_evaluator_fns = {"claude": fake(judge_json()), "openai": fake(judge_json())}
    import app.services.quality_evaluator as qe
    orig = qe.default_judges
    qe.default_judges = lambda: quality_evaluator_fns
    try:
        res = evaluate(client, vid)
    finally:
        qe.default_judges = orig
    g3 = next(g for g in res["gates"] if g["id"] == "G3")
    assert g3["status"] == "not_measured" and g3["required"]
    assert res["decision"] != "READY"


# ---- Năm tình huống mục 5.4 ----
def _with_judges(monkeypatch, fns):
    monkeypatch.setattr(quality_evaluator, "default_judges", lambda: fns)


def test_two_models_agree_ready(client, videos, monkeypatch, no_banned):
    _with_judges(monkeypatch, {"claude": fake(judge_json(), "claude-x"), "openai": fake(judge_json(), "gpt-x")})
    vid = upload(client, videos["good"]).json()["video_id"]
    res = evaluate(client, vid)
    assert res["layers"]["judges"] == "real"
    assert res["decision"] == "READY", res["decision_reason"]
    assert res["judge_agreement"] == 1.0
    assert res["meta"]["judge_models"] == {"claude": "claude-x", "openai": "gpt-x"}


def test_two_models_disagree_review(client, videos, monkeypatch, no_banned):
    low = {"C01": 5, "C02": 2, "C03": 4, "C04": 4, "C05": 5, "C06": 4}
    issue = [{"criterion": "C02", "category": "product_accuracy", "severity": "critical",
              "evidence_frame": "f_00000.jpg", "description": "sản phẩm sai hình dạng"}]
    _with_judges(monkeypatch, {"claude": fake(judge_json()), "openai": fake(judge_json(low, issues=issue))})
    vid = upload(client, videos["good"]).json()["video_id"]
    res = evaluate(client, vid)
    assert res["decision"] == "REVIEW"
    assert res["disagreements"][0]["criterion"] == "C02"
    assert res["judge_agreement"] < 1.0


def test_one_key_never_ready(client, videos, monkeypatch, no_banned):
    _with_judges(monkeypatch, {"claude": fake(judge_json())})
    vid = upload(client, videos["good"]).json()["video_id"]
    res = evaluate(client, vid)
    assert res["decision"] == "REVIEW" and res["judge_agreement"] == 0.5


def test_one_model_errors(client, videos, monkeypatch, no_banned):
    _with_judges(monkeypatch, {"claude": fake(judge_json()), "openai": fake(JudgeError("OpenAI: hết hạn mức"))})
    vid = upload(client, videos["good"]).json()["video_id"]
    res = evaluate(client, vid)
    assert res["decision"] == "REVIEW"
    assert "hết hạn mức" in res["meta"]["judge_errors"]["openai"]


def test_both_models_error(client, videos, monkeypatch, no_banned):
    _with_judges(monkeypatch, {"claude": fake(JudgeError("x")), "openai": fake(["không phải json", "vẫn sai"])})
    vid = upload(client, videos["good"]).json()["video_id"]
    res = evaluate(client, vid)
    assert res["decision"] == "REVIEW"
    assert {g["id"]: g["status"] for g in res["gates"]}["G5"] == "not_measured"
    assert res["scores"]["C01"] is None and res["scores"]["C05"] == 5  # C05 vẫn có từ đo chuyển động


def test_schema_retry_once(client, videos, monkeypatch, no_banned):
    claude = fake(["rác", judge_json()])
    _with_judges(monkeypatch, {"claude": claude, "openai": fake(judge_json())})
    vid = upload(client, videos["good"]).json()["video_id"]
    res = evaluate(client, vid)
    assert claude.calls["n"] == 2 and res["decision"] == "READY"


def test_low_score_without_evidence_dropped(client, videos, monkeypatch, no_banned):
    low = {"C01": 2, "C02": 5, "C03": 4, "C04": 4, "C05": 5, "C06": 4}
    bogus = [{"criterion": "C01", "category": "brand_identity", "severity": "critical",
              "evidence_frame": "f_99999.jpg", "description": "khung không tồn tại"}]
    _with_judges(monkeypatch, {"claude": fake(judge_json(low, issues=bogus)), "openai": fake(judge_json(low, issues=bogus))})
    vid = upload(client, videos["good"]).json()["video_id"]
    res = evaluate(client, vid)
    assert res["scores"]["C01"] is None  # điểm 2 không có bằng chứng hợp lệ -> bị hủy, không gây NOT READY
    assert res["decision"] == "REVIEW"


def test_low_score_every_issue_has_evidence(client, videos, monkeypatch, no_banned):
    low = {"C01": 2, "C02": 5, "C03": 4, "C04": 4, "C05": 5, "C06": 4}
    real = [{"criterion": "C01", "category": "brand_identity", "severity": "high",  # thang cũ: được quy đổi
             "evidence_frame": "f_00000.jpg", "description": "logo méo"}]
    _with_judges(monkeypatch, {"claude": fake(judge_json(low, issues=real)), "openai": fake(judge_json(low, issues=real))})
    vid = upload(client, videos["good"]).json()["video_id"]
    res = evaluate(client, vid)
    assert res["decision"] == "NOT READY"
    for c, s in res["scores"].items():
        if s is not None and s <= 3:
            assert any(i.get("criterion") == c and i["timestamp"] and i["evidence"] for i in res["issues"])


def test_feedback_matches_spec_7_3(client, videos, monkeypatch, no_banned):
    low = {"C01": 5, "C02": 2, "C03": 4, "C04": 4, "C05": 5, "C06": 4}
    issue = [{"criterion": "C02", "category": "product_accuracy", "severity": "critical",
              "evidence_frame": "f_00000.jpg", "description": "sản phẩm sai hình dạng"}]
    _with_judges(monkeypatch, {"claude": fake(judge_json(low, issues=issue)), "openai": fake(judge_json(low, issues=issue))})
    vid = upload(client, videos["good"], brief={**BRIEF, "agent_version": "playbook-v7"}).json()["video_id"]
    res = evaluate(client, vid)
    assert res["decision"] == "NOT READY"
    fb = client.get(f"/api/feedback/{vid}").json()
    assert fb["decision"] == "NOT_READY"
    assert fb["agent_version"] == "playbook-v7"
    assert fb["eval_version"].startswith("rubric-v1.1_judge_v1_thresholds-")
    it = next(i for i in fb["issues"] if i["category"] == "product_accuracy")
    for key in ("category", "severity", "timestamp", "evidence", "description",
                "root_cause_hypothesis", "trace_ref", "suggested_action", "verification"):
        assert key in it, key
    assert it["severity"] == "critical" and it["root_cause_hypothesis"] == "chưa chẩn đoán" and it["trace_ref"] is None
    assert fb["issues"][0]["severity"] == "critical"  # sắp theo mức độ
