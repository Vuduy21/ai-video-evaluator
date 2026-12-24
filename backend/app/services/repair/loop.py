"""Vòng tự sửa: đánh giá → chẩn đoán → sửa → chấm lại → kiểm thoái lui → lặp hoặc dừng.

Mỗi bản sửa là một video_id mới trong storage/ (bộ đánh giá chạy y nguyên trên nó), nối với nhau
bằng nhật ký trong storage/repairs/<repair_id>/job.json. Tệp gốc không bao giờ bị ghi đè.

Trạng thái kết thúc:
  ready                   bộ đánh giá trả READY (đủ hai model thật)
  fixed_unverified        hết lỗi đo được nhưng tầng model chưa chạy thật: chưa được gọi là READY
  awaiting_regeneration   cần tạo lại; prompt đã viết sẵn, chờ video mới (người tạo trên Dream hoặc API)
  needs_human             hết cách sửa / hết ngân sách / còn lỗi mơ hồ; kèm bản tốt nhất và lý do
  error                   lỗi hệ thống
"""
from __future__ import annotations

import secrets
import shutil
import tempfile
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Callable

from ...config import settings
from .. import pipeline, storage, video_processor
from . import diagnosis, fixes, prompts

DECISION_RANK = {"NOT READY": 0, "REVIEW": 1, "READY": 2}
REPAIR_ID_PREFIX = "r_"


# ---------------- Lưu trữ ----------------
def repairs_dir() -> Path:
    p = settings.storage_dir() / "repairs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def new_repair_id() -> str:
    return f"{REPAIR_ID_PREFIX}{datetime.now():%Y%m%d_%H%M%S}_{secrets.token_hex(3)}"


def valid_repair_id(rid: str) -> bool:
    import re
    return bool(re.match(r"^r_\d{8}_\d{6}_[0-9a-f]{6}$", rid or ""))


def job_path(rid: str) -> Path:
    if not valid_repair_id(rid):
        raise KeyError(rid)
    return repairs_dir() / rid / "job.json"


def load(rid: str) -> dict:
    return storage.read_json(job_path(rid))


def save(job: dict) -> None:
    if any(it.get("accepted") and it.get("evaluation") for it in job.get("iterations", [])):
        _update_best(job)
    p = job_path(job["repair_id"])
    p.parent.mkdir(parents=True, exist_ok=True)
    job["updated_at"] = datetime.now().isoformat(timespec="seconds")
    storage.write_json(p, job)


def _new_candidate(parent_id: str, video_file: Path, rid: str, iteration: int, how: str) -> str:
    """Tạo video_id mới mang cùng brief và ảnh master với video cha."""
    vid = storage.new_video_id()
    while storage.exists(vid):
        time.sleep(1)
        vid = storage.new_video_id()
    src, dst = storage.video_dir(parent_id), storage.video_dir(vid)
    dst.mkdir(parents=True)
    shutil.copy2(src / "brief.json", dst / "brief.json")
    ref = storage.find_file(parent_id, "reference")
    if ref:
        shutil.copy2(ref, dst / ref.name)
    shutil.copy2(video_file, dst / f"video{video_file.suffix.lower() or '.mp4'}")
    storage.write_json(dst / "lineage.json", {"repair_id": rid, "parent_video_id": parent_id, "iteration": iteration, "how": how})
    return vid


# ---------------- So sánh, thoái lui ----------------
def _summary(result: dict, defects: list[dict]) -> dict:
    return {
        "decision": result.get("decision"),
        "decision_reason": result.get("decision_reason"),
        "ready_score": result.get("ready_score"),
        "rank_score": result.get("rank_score"),
        "judges_layer": (result.get("layers") or {}).get("judges"),
        "gates": {g["id"]: g["status"] for g in result.get("gates", [])},
        "scores": {c: result.get("scores", {}).get(c) for c in ("C01", "C02", "C03", "C04", "C05")},
        "defects": [{"kind": d["kind"], "fix_class": d["fix_class"], "blocking": d["blocking"], "why": d["why"]} for d in defects],
        "blocking": sorted({d["kind"] for d in defects if d["blocking"]}),
    }


def quality_key(summary: dict) -> tuple:
    """Bản nào tốt hơn: quyết định cao hơn, ít lỗi chặn hơn, điểm C01–C05 cao hơn."""
    return (DECISION_RANK.get(summary["decision"], 0), -len(summary["blocking"]), summary.get("ready_score") or 0)


def regression_check(before: dict, after: dict, floors: dict, targets: list[str], not_ready_max: dict | None = None) -> dict:
    """Thoái lui cứng: cổng đang pass thành fail; điểm đang đạt sàn tụt dưới sàn; điểm rơi vào vùng NOT READY
    mà trước đó chưa ở đó; quyết định tụt hạng (REVIEW → NOT READY).
    pass → uncertain chỉ ghi cảnh báo (OCR/model dao động), không loại bản sửa."""
    hard, soft = [], []
    if DECISION_RANK.get(after["decision"], 0) < DECISION_RANK.get(before["decision"], 0):
        hard.append(f"quyết định {before['decision']} → {after['decision']}")
    for c, lim in (not_ready_max or {}).items():
        b, a = before["scores"].get(c), after["scores"].get(c)
        if b is not None and a is not None and b > lim >= a and not (b >= floors.get(c, 99) > a):
            hard.append(f"{c}: {b:g} → {a:g} (vào vùng NOT READY ≤ {lim})")
    for gid, st in before["gates"].items():
        new = after["gates"].get(gid)
        if st == "pass" and new == "fail":
            hard.append(f"{gid}: pass → fail")
        elif st == "pass" and new in ("uncertain", "not_measured"):
            soft.append(f"{gid}: pass → {new}")
    for c, floor in floors.items():
        b, a = before["scores"].get(c), after["scores"].get(c)
        if b is not None and a is not None and b >= floor > a:
            hard.append(f"{c}: {b:g} → {a:g} (dưới sàn {floor})")
    resolved = [k for k in targets if k not in after["blocking"]]
    unresolved = [k for k in targets if k in after["blocking"]]
    improved = quality_key(after) > quality_key(before)
    accept = not hard and (bool(resolved) or improved)
    reason = None
    if hard:
        reason = "thoái lui: " + "; ".join(hard)
    elif not accept:
        reason = "không cải thiện: lỗi đích vẫn còn (" + ", ".join(unresolved) + ")"
    return {"accept": accept, "hard": hard, "soft": soft, "resolved": resolved, "unresolved": unresolved, "reason": reason}


# ---------------- Thực hiện một kế hoạch sửa cố định ----------------
def _strategies_for(defect: dict, th: dict) -> list[str]:
    s = list(diagnosis.STRATEGIES.get(defect["kind"], []))
    if defect["kind"] == "frame":
        crop_gap = float(th.get("repair", {}).get("crop_max_gap", 0.25))
        if defect["params"].get("relative_gap", 0) > crop_gap:
            s = ["pad_blur", "crop"]  # lệch nhiều: cắt sẽ mất quá nhiều nội dung, thử giữ trọn hình trước
    return s


def _apply(strategy: str, defect: dict, src: Path, dst: Path, meta: dict, brief: dict, th: dict) -> dict:
    p = defect["params"]
    has_audio = bool(meta.get("has_audio"))
    w, h, dur, fps = meta.get("width"), meta.get("height"), meta.get("duration") or 0, meta.get("fps") or 25
    if strategy == "replace_text":
        pad_t = 0.5  # OCR lấy mẫu mỗi 0,5 giây: chữ có thể đã hiện trước/sau khung đọc được
        return fixes.replace_text(src, dst, w=w, h=h, bbox=p["bbox"], t0=max(0.0, p["t_first"] - pad_t),
                                  t1=min(dur, p["t_last"] + pad_t) if dur else p["t_last"] + pad_t,
                                  new_text=p.get("new_text"), has_audio=has_audio)
    if strategy == "deflicker":
        return fixes.deflicker(src, dst, has_audio=has_audio)
    if strategy == "dedup_interpolate":
        return fixes.dedup_interpolate(src, dst, fps=fps, duration=dur, has_audio=has_audio)
    if strategy in ("crossfade_frozen", "cut_frozen"):
        # Mốc của bộ đo chuyển động lệch tới 1/8 giây: dò lại ranh giới theo từng khung trên tệp.
        f0, f1 = fixes.frozen_bounds(src, p["t0"], p["t1"])
        if strategy == "crossfade_frozen":
            return fixes.crossfade_gap(src, dst, t0=f0, t1=f1, duration=dur, has_audio=has_audio)
        # Giữ khung đứng đầu tiên, bỏ phần đứng còn lại.
        return fixes.cut_segment(src, dst, t0=f0 + 0.5 / fps, t1=f1 - 0.5 / fps, has_audio=has_audio)
    if strategy in ("crop", "pad_blur", "scale"):
        return fixes.fix_frame(src, dst, w=w, h=h, ratio=brief["aspect_ratio"], min_res=brief.get("min_resolution"),
                               mode=strategy, has_audio=has_audio)
    if strategy in ("trim_start", "trim_center"):
        return fixes.trim(src, dst, duration=dur, target=float(brief["duration_seconds"]),
                          mode=strategy.split("_")[1], has_audio=has_audio)
    if strategy == "slow_interpolate":
        return fixes.slow_down(src, dst, duration=dur, target=float(brief["duration_seconds"]), fps=fps,
                               has_audio=has_audio, max_factor=float(th.get("repair", {}).get("max_slowdown", 2.0)))
    raise fixes.FixError(f"chưa có cách sửa '{strategy}'")


def _duration_followup(cur: Path, meta: dict, brief: dict, th: dict) -> str | None:
    """Sau khi cắt đoạn đứng hình, thời lượng có thể hụt: trả cách sửa thời lượng cần làm tiếp (nếu có)."""
    tol = brief.get("duration_tolerance_seconds")
    tol = float(th["default_duration_tolerance_seconds"]) if tol is None else float(tol)
    target, dur = float(brief["duration_seconds"]), meta.get("duration") or 0
    if abs(dur - target) <= tol:
        return None
    return "trim_start" if dur > target else "slow_interpolate"


def execute_plan(plan: list[tuple[dict, str]], src_video: Path, brief: dict, th: dict, workdir: Path) -> tuple[Path | None, list[dict]]:
    """Áp lần lượt các bước; mỗi bước đọc tệp ra của bước trước. Bước lỗi thì bỏ qua bước đó (ghi lại)."""
    cur = src_video
    actions = []
    for i, (defect, strategy) in enumerate(plan):
        meta = video_processor.probe(cur)
        out = workdir / f"step{i}_{strategy}.mp4"
        try:
            r = _apply(strategy, defect, cur, out, meta, brief, th)
            actions.append({"kind": defect["kind"], "strategy": strategy, "ok": True, "note": r["note"], "command": r["command"]})
            cur = out
        except fixes.FixError as e:
            actions.append({"kind": defect["kind"], "strategy": strategy, "ok": False, "error": str(e)})
    if any(a["ok"] and a["strategy"] == "cut_frozen" for a in actions) and not any(a["kind"].startswith("duration") for a in actions):
        meta = video_processor.probe(cur)
        follow = _duration_followup(cur, meta, brief, th)
        if follow:
            out = workdir / f"follow_{follow}.mp4"
            dfake = {"kind": "duration_followup", "params": {}}
            try:
                r = _apply(follow, dfake, cur, out, meta, brief, th)
                actions.append({"kind": "duration_followup", "strategy": follow, "ok": True, "note": r["note"], "command": r["command"]})
                cur = out
            except fixes.FixError as e:
                actions.append({"kind": "duration_followup", "strategy": follow, "ok": False, "error": str(e)})
    if not any(a["ok"] for a in actions):
        return None, actions
    return cur, actions


# ---------------- Vòng lặp ----------------
EvaluateFn = Callable[[str, list[str] | None, bool], dict]


def _default_evaluate(video_id: str, judges: list[str] | None, mock: bool) -> dict:
    return pipeline.run(video_id, judges=judges, force_mock=mock)


def judge_failed(result: dict, mock: bool) -> bool:
    """Phiên chấm thật nhưng không model nào trả lời (lỗi mạng, quá thời gian…): kết quả này không dùng để so sánh được."""
    if mock:
        return False
    if (result.get("layers") or {}).get("judges") == "real":
        return False
    return bool((result.get("meta") or {}).get("judge_errors"))


def _judge_error_text(result: dict) -> str:
    errs = (result.get("meta") or {}).get("judge_errors") or {}
    return "; ".join(f"{k}: {str(v).splitlines()[0][:120]}" for k, v in errs.items()) or "không rõ"


def evaluate_checked(evaluate: "EvaluateFn", video_id: str, cfg: dict) -> tuple[dict, bool]:
    """Chấm; nếu model chấm lỗi thì chấm lại một lần. Trả (kết quả, còn_lỗi_chấm)."""
    result = evaluate(video_id, cfg["judges"], cfg["mock"])
    if judge_failed(result, cfg["mock"]):
        result = evaluate(video_id, cfg["judges"], cfg["mock"])
    return result, judge_failed(result, cfg["mock"])


def start(video_id: str, *, judges: list[str] | None = None, mock: bool = False,
          max_iterations: int | None = None, max_regenerations: int | None = None,
          reuse_existing: bool = True, evaluate_fn: EvaluateFn | None = None,
          generator: Callable[[dict], Path] | None = None) -> dict:
    """Mở một phiên tự sửa cho video_id và chạy đến khi dừng."""
    th = settings.thresholds()
    cfg = th.get("repair", {})
    rid = new_repair_id()
    job = {
        "repair_id": rid,
        "source_video_id": video_id,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "status": "running",
        "config": {
            "judges": judges or ["claude", "openai"], "mock": mock,
            "max_iterations": int(max_iterations or cfg.get("max_iterations", 3)),
            "max_regenerations": int(max_regenerations if max_regenerations is not None else cfg.get("max_regenerations", 2)),
            "thresholds_version": th.get("version"), "prompt_rules": prompts.PROMPT_RULES_VERSION,
        },
        "iterations": [],
        "tried": {},
        "regenerations": 0,
        "pending_regeneration": None,
        "best_video_id": video_id,
        "final": None,
    }
    evaluate = evaluate_fn or _default_evaluate
    res_path = storage.video_dir(video_id) / "result.json"
    t0 = time.perf_counter()
    if reuse_existing and res_path.exists() and not mock:
        result = storage.read_json(res_path)
    else:
        result = evaluate(video_id, job["config"]["judges"], mock)
    brief = storage.read_json(storage.video_dir(video_id) / "brief.json")
    defects = diagnosis.diagnose(result, brief, th)
    job["iterations"].append({"n": 0, "video_id": video_id, "parent_video_id": None, "how": "original", "actions": [],
                              "evaluation": _summary(result, defects), "accepted": True,
                              "elapsed_seconds": round(time.perf_counter() - t0, 2)})
    save(job)
    return run(job, evaluate_fn=evaluate, generator=generator)


def _current(job: dict) -> dict:
    return next(it for it in reversed(job["iterations"]) if it["accepted"])


def _update_best(job: dict) -> dict:
    """Bản tốt nhất trong các bản đã giữ. Gọi sau mỗi vòng, không chỉ lúc kết thúc
    (phiên dừng ở 'chờ tạo lại' vẫn phải trỏ đúng bản đã sửa)."""
    best = max((it for it in job["iterations"] if it["accepted"]), key=lambda it: quality_key(it["evaluation"]))
    job["best_video_id"] = best["video_id"]
    return best


def _finish(job: dict, status: str, reason: str) -> dict:
    best = _update_best(job)
    job["status"] = status
    job["final"] = {"status": status, "reason": reason, "best_video_id": best["video_id"],
                    "best_decision": best["evaluation"]["decision"],
                    "iterations_used": len(job["iterations"]) - 1, "regenerations_used": job["regenerations"]}
    save(job)
    return job


def run(job: dict, *, evaluate_fn: EvaluateFn | None = None, generator: Callable[[dict], Path] | None = None) -> dict:
    evaluate = evaluate_fn or _default_evaluate
    th = settings.thresholds()
    cfg = job["config"]
    try:
        while True:
            cur = _current(job)
            ev = cur["evaluation"]
            if ev["decision"] == "READY":
                return _finish(job, "ready", "bộ đánh giá trả READY")
            brief = storage.read_json(storage.video_dir(cur["video_id"]) / "brief.json")
            result = storage.read_json(storage.video_dir(cur["video_id"]) / "result.json")
            defects = diagnosis.diagnose(result, brief, th)
            n_done = len(job["iterations"]) - 1
            det = [d for d in defects if d["fix_class"] == diagnosis.DETERMINISTIC]
            regen = [d for d in defects if d["fix_class"] == diagnosis.REGENERATE and d["blocking"]]
            esc = [d for d in defects if d["fix_class"] == diagnosis.ESCALATE]

            # Lỗi cố định đã thử hết cách: chuyển sang tạo lại.
            plan, exhausted = [], []
            for d in sorted(det, key=lambda d: diagnosis.APPLY_ORDER.index(d["kind"]) if d["kind"] in diagnosis.APPLY_ORDER else 99):
                left = [s for s in _strategies_for(d, th) if s not in job["tried"].get(d["kind"], [])]
                if left:
                    plan.append((d, left[0]))
                elif d["blocking"]:
                    exhausted.append(d)
            regen += [{**d, "fix_class": diagnosis.REGENERATE, "why": d["why"] + " (sửa cố định không qua)"} for d in exhausted]

            if not defects or (not plan and not regen):
                if not blocking_left(defects) and ev["judges_layer"] != "real":
                    return _finish(job, "fixed_unverified",
                                   "không còn lỗi đo được, nhưng tầng model chưa chạy thật nên chưa thể gọi là READY")
                why = "; ".join(d["why"] for d in esc) or ev["decision_reason"]
                return _finish(job, "needs_human", f"không còn cách tự sửa: {why}")

            if n_done >= cfg["max_iterations"]:
                return _finish(job, "needs_human", f"hết {cfg['max_iterations']} vòng sửa; còn: {', '.join(ev['blocking']) or ev['decision_reason']}")

            # Lỗi phải tạo lại mà NẶNG: tạo lại trước, không đánh bóng một video chắc chắn bị bỏ.
            # Lỗi tạo lại chỉ NHẸ (REVIEW): sửa cố định trước (rẻ, chắc), tạo lại sau nếu vẫn còn.
            hard_regen = [d for d in regen if d.get("hard", True)]
            if regen and (hard_regen or not plan):
                if job["regenerations"] >= cfg["max_regenerations"]:
                    return _finish(job, "needs_human", f"cần tạo lại nhưng đã hết {cfg['max_regenerations']} lần tạo lại: "
                                   + "; ".join(d["why"] for d in regen))
                # Ràng buộc cộng dồn qua các lần tạo lại: lỗi đã sửa ở lần trước không được quay lại.
                earlier = [{"kind": k} for k in job.get("regen_kinds", [])]
                req = prompts.build(brief, earlier + regen + [d for d in det if d["kind"] == "duration_short"])
                job["regen_kinds"] = req["addresses"]
                req.update({"parent_video_id": cur["video_id"], "requested_at": datetime.now().isoformat(timespec="seconds"),
                            "defects": [{"kind": d["kind"], "why": d["why"]} for d in regen]})
                job["pending_regeneration"] = req
                (repairs_dir() / job["repair_id"] / f"regen_prompt_{job['regenerations'] + 1}.txt").write_text(
                    req["prompt"], encoding="utf-8")
                if generator is None:
                    job["status"] = "awaiting_regeneration"
                    save(job)
                    return job
                new_file = generator(req)
                job = submit_regenerated(job, Path(new_file), evaluate_fn=evaluate, _continue=False)
                continue

            # Sửa cố định.
            src = storage.find_file(cur["video_id"], "video")
            work = Path(tempfile.mkdtemp(prefix="repair_"))
            try:
                t0 = time.perf_counter()
                out, actions = execute_plan(plan, src, brief, th, work)
                for d, s in plan:
                    job["tried"].setdefault(d["kind"], []).append(s)
                n = len(job["iterations"])
                if out is None:
                    job["iterations"].append({"n": n, "video_id": None, "parent_video_id": cur["video_id"], "how": "deterministic",
                                              "actions": actions, "evaluation": None, "accepted": False,
                                              "rejection_reason": "mọi bước sửa đều lỗi"})
                    save(job)
                    continue
                vid = _new_candidate(cur["video_id"], out, job["repair_id"], n, "deterministic")
            finally:
                shutil.rmtree(work, ignore_errors=True)
            new_result, failed = evaluate_checked(evaluate, vid, cfg)
            new_defects = diagnosis.diagnose(new_result, brief, th)
            summ = _summary(new_result, new_defects)
            if failed:
                # Không có điểm model thì không biết bản sửa tốt hay xấu: không giữ, không gọi là "không cải thiện".
                why = f"lỗi chấm: model chấm không phản hồi sau 2 lần ({_judge_error_text(new_result)})"
                job["iterations"].append({"n": n, "video_id": vid, "parent_video_id": cur["video_id"], "how": "deterministic",
                                          "actions": actions, "evaluation": summ, "accepted": False,
                                          "evaluation_error": True, "rejection_reason": why,
                                          "elapsed_seconds": round(time.perf_counter() - t0, 2)})
                save(job)
                return _finish(job, "needs_human", f"{why}; bản tốt nhất giữ nguyên, chạy lại phiên khi mạng ổn")
            targets = sorted({d["kind"] for d, _ in plan if d["blocking"]})
            chk = regression_check(ev, summ, th["floors"], targets, th.get("not_ready_max"))
            job["iterations"].append({"n": n, "video_id": vid, "parent_video_id": cur["video_id"], "how": "deterministic",
                                      "actions": actions, "evaluation": summ, "accepted": chk["accept"],
                                      "regression": chk, "rejection_reason": chk["reason"],
                                      "elapsed_seconds": round(time.perf_counter() - t0, 2)})
            save(job)
    except Exception as e:  # noqa: BLE001
        job["status"] = "error"
        job["final"] = {"status": "error", "reason": f"{type(e).__name__}: {e}", "trace": traceback.format_exc(limit=3)}
        save(job)
        return job


def blocking_left(defects: list[dict]) -> bool:
    return any(d["blocking"] for d in defects)


def submit_regenerated(job: dict, video_file: Path, *, evaluate_fn: EvaluateFn | None = None, _continue: bool = True) -> dict:
    """Nhận video tạo lại (người tạo trên Dream rồi tải lên, hoặc từ API), chấm và quyết định giữ hay bỏ."""
    if not job.get("pending_regeneration"):
        raise ValueError("phiên sửa này không chờ video tạo lại")
    evaluate = evaluate_fn or _default_evaluate
    th = settings.thresholds()
    cur = _current(job)
    req = job["pending_regeneration"]
    n = len(job["iterations"])
    t0 = time.perf_counter()
    vid = _new_candidate(req["parent_video_id"], video_file, job["repair_id"], n, "regenerated")
    brief = storage.read_json(storage.video_dir(vid) / "brief.json")
    result, failed = evaluate_checked(evaluate, vid, job["config"])
    defects = diagnosis.diagnose(result, brief, th)
    summ = _summary(result, defects)
    if failed:
        # Không tính vào lượt tạo lại và vẫn chờ: người dùng tải lại đúng video đó khi mạng ổn.
        job["iterations"].append({"n": n, "video_id": vid, "parent_video_id": req["parent_video_id"], "how": "regenerated",
                                  "actions": [{"kind": ",".join(sorted({d["kind"] for d in req["defects"]})),
                                               "strategy": "regenerate", "ok": True, "note": "tạo lại theo prompt đã sửa",
                                               "prompt": req["prompt"]}],
                                  "evaluation": summ, "accepted": False, "evaluation_error": True,
                                  "rejection_reason": f"lỗi chấm: model chấm không phản hồi sau 2 lần ({_judge_error_text(result)}); tải lại video này để chấm lại",
                                  "elapsed_seconds": round(time.perf_counter() - t0, 2)})
        save(job)
        return job
    targets = sorted({d["kind"] for d in req["defects"]})
    resolved = [k for k in targets if k not in summ["blocking"]]
    better = quality_key(summ) > quality_key(cur["evaluation"])
    accept = better or (bool(resolved) and quality_key(summ) >= quality_key(cur["evaluation"]))
    job["regenerations"] += 1
    job["iterations"].append({"n": n, "video_id": vid, "parent_video_id": req["parent_video_id"], "how": "regenerated",
                              "actions": [{"kind": ",".join(targets), "strategy": "regenerate", "ok": True,
                                           "note": "tạo lại theo prompt đã sửa", "prompt": req["prompt"]}],
                              "evaluation": summ, "accepted": accept,
                              "regression": {"resolved": resolved, "unresolved": [k for k in targets if k not in resolved]},
                              "rejection_reason": None if accept else "bản tạo lại không tốt hơn bản hiện tại",
                              "elapsed_seconds": round(time.perf_counter() - t0, 2)})
    job["pending_regeneration"] = None
    job["status"] = "running"
    save(job)
    return run(job, evaluate_fn=evaluate) if _continue else job
