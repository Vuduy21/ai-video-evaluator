"""Chạy đánh giá một video theo đường thẳng:
video_processor -> frame_extractor -> gate_evaluator -> motion_evaluator -> quality_evaluator
-> decision_engine -> feedback_engine -> ghi storage/.

Lỗi ở một tầng không làm sập: tầng đó ghi "không đo được" và quyết định rơi về REVIEW.
"""
from __future__ import annotations

import shutil
import time
import traceback

from ..config import settings
from ..schemas.models import CRITERIA, Brief
from . import (decision_engine, feedback_engine, frame_extractor, gate_evaluator, motion_evaluator,
               quality_evaluator, storage, video_processor)


def run(video_id: str, judges: list[str] | None = None, force_mock: bool = False, judge_fns: dict | None = None) -> dict:
    t0 = time.perf_counter()
    th = settings.thresholds()
    vdir = storage.video_dir(video_id)
    brief = Brief.model_validate(storage.read_json(vdir / "brief.json"))
    video = storage.find_file(video_id, "video")
    reference = storage.find_file(video_id, "reference")
    frames_dir = vdir / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)  # chạy lại thì trích lại từ đầu
    frames_dir.mkdir(parents=True)

    layers = {"gates": "real", "ocr": "skipped", "motion": "skipped", "judges": "skipped"}
    errors: list[str] = []
    issues: list[dict] = []
    gates: list[dict] = []
    terms = settings.banned_terms()

    # --- G1, G2 ---
    meta, probe_err, decode = None, None, None
    try:
        meta = video_processor.probe(video)
        decode = video_processor.decode_check(video)
    except Exception as e:  # noqa: BLE001
        probe_err = str(e)
    g1 = gate_evaluator.g1(meta, decode, brief, probe_err)
    gates.append(g1)
    if g1["status"] == "fail":
        issues.append({"category": "technical", "criterion": None, "gate": "G1", "severity": "critical",
                       "timestamp": None, "evidence": None, "description": g1.get("note", "G1 fail"), "source": "ffprobe"})
    playable = g1["status"] == "pass" or (meta and meta.get("has_video") and decode and decode.get("first"))
    if meta and meta.get("has_video"):
        g2 = gate_evaluator.g2(meta, brief, th)
        if g2["status"] == "fail":
            issues.append({"category": "technical", "criterion": None, "gate": "G2", "severity": "critical",
                           "timestamp": None, "evidence": None, "description": g2.get("note", "G2 fail"), "source": "ffprobe"})
    else:
        g2 = gate_evaluator.gate("G2", "not_measured", note="không đọc được luồng video")
    gates.append(g2)

    # --- Khung hình ---
    extracted = {"judge_frames": [], "ocr_frames": [], "scene_boundaries": []}
    tess = gate_evaluator.tesseract_status()
    want_ocr = tess["available"] and tess["vie"] and bool(brief.approved_text or terms)
    if playable:
        try:
            extracted = frame_extractor.extract(video, frames_dir, meta["duration"], th, want_ocr)
            if extracted.get("scene_error"):
                errors.append(extracted["scene_error"])
        except Exception as e:  # noqa: BLE001
            errors.append(f"trích khung lỗi: {e}")

    # --- Chuyển động ---
    motion = None
    if playable:
        try:
            times, mframes = frame_extractor.motion_frames(video, float(th["motion_sample_fps"]))
            motion = motion_evaluator.analyze(times, mframes, extracted["scene_boundaries"], th, brief.allow_static)
            layers["motion"] = "real" if motion["score"] is not None else "skipped"
            for ev in motion["events"]:
                name = frame_extractor.save_frame_at(video, frames_dir, ev["t_peak"])
                ev["evidence"] = f"frames/{name}" if name else None
                issues.append({"category": "motion", "criterion": "C05", "severity": ev["severity"],
                               "timestamp": frame_extractor.fmt_ts(ev["t_peak"]), "evidence": ev["evidence"],
                               "description": ev["description"], "source": "motion"})
        except Exception as e:  # noqa: BLE001
            errors.append(f"đo chuyển động lỗi: {e}")

    # --- G3, G4 (OCR) ---
    lines, ocr_note = None, tess.get("note")
    if want_ocr and extracted["ocr_frames"]:
        try:
            lines = gate_evaluator.ocr_frames(frames_dir, extracted["ocr_frames"])
            layers["ocr"] = "real"
        except Exception as e:  # noqa: BLE001
            ocr_note = f"OCR lỗi: {e}"
            errors.append(ocr_note)
    elif tess["available"] and tess["vie"] and not playable:
        ocr_note = "video không phát được"
    g3, i3 = gate_evaluator.g3(lines, brief, th, ocr_note)
    g4, i4 = gate_evaluator.g4(lines, terms, ocr_note)
    ocr_interval = extracted.get("ocr_interval")
    if lines is not None and ocr_interval:
        for g in (g3, g4):
            g.setdefault("measured", {})["ocr_interval_s"] = ocr_interval
            # Video dài: khung OCR thưa hơn mức cho phép thì không dám nói "pass" (chữ hiện ngắn có thể lọt).
            if g["status"] == "pass" and ocr_interval > float(th["ocr_max_interval_seconds"]) + 1e-6:
                g["status"] = "uncertain"
                g["note"] = f"OCR lấy mẫu mỗi {ocr_interval:g} giây (> {th['ocr_max_interval_seconds']} giây): chữ hiện ngắn có thể bị sót"
    gates += [g3, g4]
    issues += i3 + i4

    # --- Model chấm ---
    judges = judges or ["claude", "openai"]
    judge_meta: dict = {"requested": judges, "models": {}, "errors": {}}
    raw_store: dict = {}
    fns = judge_fns if judge_fns is not None else quality_evaluator.default_judges()
    fns = {k: v for k, v in fns.items() if k in judges}
    mock_mode = force_mock or settings.judge_mock_forced() or not fns
    merged = {"scores": {c: None for c in CRITERIA}, "gates": {}, "disagreements": [], "judge_agreement": 0.0, "issues": [], "n_real": 0}
    mock_scores = None
    if not playable or not extracted["judge_frames"]:
        layers["judges"] = "skipped"
        merged["gates"] = {g: {"id": g, "status": "not_measured", "note": "không có khung hình"} for g in ("G5", "G6", "G7")}
    elif mock_mode:
        layers["judges"] = "mock"
        mock = quality_evaluator.load_mock()
        mock_scores = {c: mock["scores"][c] for c in CRITERIA}
        merged["gates"] = {g: {"id": g, "status": "not_measured", "note": "chế độ mẫu: không có model thật"} for g in ("G5", "G6", "G7")}
        judge_meta["mock_reason"] = "ép chạy mẫu" if (force_mock or settings.judge_mock_forced()) else "không có khóa API nào"
    else:
        try:
            system = settings.judge_prompt()
            parts = quality_evaluator.build_parts(frames_dir, extracted["judge_frames"], reference, brief)
            results = {name: quality_evaluator.run_one(name, fn, system, parts, extracted["judge_frames"]) for name, fn in fns.items()}
            for name, r in results.items():
                raw_store[name] = r
                if r["ok"]:
                    judge_meta["models"][name] = r["model"]
                    if r["dropped"]:
                        judge_meta.setdefault("dropped", {})[name] = r["dropped"]
                else:
                    judge_meta["errors"][name] = r["error"]
            merged = quality_evaluator.merge(results, th)
            layers["judges"] = "real" if merged["n_real"] else "skipped"
            if not merged["n_real"]:
                merged["gates"] = {g: {"id": g, "status": "not_measured", "note": "cả hai model lỗi"} for g in ("G5", "G6", "G7")}
        except Exception as e:  # noqa: BLE001
            errors.append(f"tầng model lỗi: {e}")
            judge_meta["errors"]["pipeline"] = traceback.format_exc(limit=2)
            merged["gates"] = {g: {"id": g, "status": "not_measured", "note": "tầng model lỗi"} for g in ("G5", "G6", "G7")}
    gates += [merged["gates"][g] for g in ("G5", "G6", "G7")]
    issues += merged["issues"]

    # --- Điểm cuối ---
    # rule_scores: chỉ điểm đo thật (nguyên tắc 4: không trộn dữ liệu mẫu vào kết quả thật).
    rule_scores = dict(merged["scores"])
    motion_score = motion["score"] if motion else None
    judge_c05 = rule_scores.get("C05")
    if motion_score is not None and judge_c05 is not None:
        rule_scores["C05"] = min(motion_score, judge_c05)
    elif motion_score is not None:
        rule_scores["C05"] = motion_score
    score_sources = {c: ("judges" if rule_scores.get(c) is not None else None) for c in CRITERIA}
    if motion_score is not None:
        score_sources["C05"] = "motion" if judge_c05 is None or motion_score <= judge_c05 else "judges"
    display_scores = dict(rule_scores)
    if mock_scores:
        for c in CRITERIA:
            if display_scores.get(c) is None:
                display_scores[c] = mock_scores[c]
                score_sources[c] = "mock"

    # Điểm <= 3 phải có bằng chứng (timestamp + evidence); không có thì hủy điểm.
    for c in CRITERIA:
        s = rule_scores.get(c)
        if s is not None and s <= 3 and not any(i.get("criterion") == c and i.get("timestamp") and i.get("evidence") for i in issues):
            rule_scores[c] = display_scores[c] = None
            score_sources[c] = None
            errors.append(f"{c}={s} bị hủy vì không có bằng chứng")

    required = decision_engine.required_gate_ids(
        th, has_approved_text=bool(brief.approved_text), has_banned_terms=bool(terms), judges_real=layers["judges"] == "real")
    for g in gates:
        g["required"] = g["id"] in required
    dec = decision_engine.decide(gates=gates, required=required, scores=rule_scores, layers=layers,
                                 n_real_judges=merged["n_real"], disagreements=merged["disagreements"],
                                 judge_agreement=merged["judge_agreement"], th=th)
    # Điểm xếp hạng hiển thị: tính trên điểm hiển thị (có thể gồm điểm mẫu) nhưng đánh dấu rõ.
    rank = dec["rank_score"] if dec["rank_score"] is not None else decision_engine.rank_score(display_scores, th)

    result = {
        "video_id": video_id,
        "decision": dec["decision"],
        "decision_reason": dec["decision_reason"],
        "gates": gates,
        "scores": display_scores,
        "score_sources": score_sources,
        "rank_score": rank,
        "rank_score_uses_mock": dec["rank_score"] is None and rank is not None,
        "ready_score": dec["ready_score"],
        "issues": issues,
        "judge_agreement": merged["judge_agreement"],
        "disagreements": merged["disagreements"],
        "layers": layers,
        "motion": motion,
        "frames": {"judge": extracted["judge_frames"], "scene_boundaries": extracted["scene_boundaries"]},
        "video_meta": meta,
        "meta": {
            "rubric_version": settings.RUBRIC_VERSION,
            "agent_version": brief.agent_version,
            "prompt_version": settings.PROMPT_VERSION,
            "judge_models": judge_meta["models"],
            "judge_errors": judge_meta["errors"],
            "judge_dropped": judge_meta.get("dropped", {}),
            "mock_reason": judge_meta.get("mock_reason"),
            "thresholds_version": th.get("version"),
            "required_gates": dec["required_gates"],
            "pipeline_errors": errors,
            "tesseract": tess,
            "elapsed_seconds": round(time.perf_counter() - t0, 2),
        },
    }
    storage.write_json(vdir / "result.json", result)
    if raw_store:
        storage.write_json(vdir / "judges_raw.json", raw_store)
    storage.write_json(vdir / "feedback.json", feedback_engine.build(result, brief.agent_version))
    return result
