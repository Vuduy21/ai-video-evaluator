"""Đo chuyển động trên chuỗi khung xám: nhấp nháy, nhảy cảnh bất thường, đứng hình.

Ngưỡng tương đối (k lần MAD của chính video). flicker_k, jump_k và bảng quy đổi điểm
là GIÁ TRỊ KHỞI ĐẦU CHƯA HIỆU CHỈNH (tài liệu mục 4.3).
"""
from __future__ import annotations

import numpy as np


def _mad(x: np.ndarray) -> float:
    if x.size == 0:
        return 0.0
    return float(np.median(np.abs(x - np.median(x))))


def _near_cut(t: float, cuts: list[float], tol: float) -> bool:
    return any(abs(t - c) <= tol for c in cuts)


def _group(flags: list[int], times: list[float], values: list[float]) -> list[dict]:
    """Gộp các chỉ số liên tiếp thành một sự kiện."""
    events, cur = [], []
    for i in flags:
        if cur and i != cur[-1] + 1:
            events.append(cur)
            cur = []
        cur.append(i)
    if cur:
        events.append(cur)
    out = []
    for g in events:
        peak = max(g, key=lambda i: values[i])
        out.append({"t_start": times[g[0]], "t_end": times[g[-1]], "t_peak": times[peak], "magnitude": float(values[peak])})
    return out


def analyze(times: list[float], frames: list[np.ndarray], scene_cuts: list[float], th: dict, allow_static: bool = False) -> dict:
    n = len(frames)
    sample_fps = float(th["motion_sample_fps"])
    tol = max(float(th["scene_exclusion_seconds"]), 1.5 / sample_fps)
    floor = float(th["mad_floor"])
    events: list[dict] = []
    metrics: dict = {"n_frames": n, "sample_fps": sample_fps}
    if n < 3:
        return {"events": [], "score": None, "metrics": metrics, "note": "quá ít khung để đo"}

    t = np.asarray(times, dtype=np.float64)

    # Chuyển cảnh thật thì nội dung sau cảnh khác hẳn trước cảnh. Chớp sáng/nhảy hình thoáng qua
    # (PySceneDetect hay nhận nhầm là chuyển cảnh) thì nội dung trở lại như cũ: không loại trừ.
    real_cuts, transient_cuts = [], []
    for c in scene_cuts:
        before = [i for i in range(n) if times[i] <= c - tol]
        after = [i for i in range(n) if times[i] >= c + tol]
        if not before or not after:
            real_cuts.append(c)
            continue
        change = float(np.abs(frames[after[0]] - frames[before[-1]]).mean())
        (real_cuts if change > float(th["jump_min_abs"]) * 2 else transient_cuts).append(c)
    scene_cuts = real_cuts
    metrics.update(scene_cuts=real_cuts, transient_cuts_ignored=transient_cuts)

    # 1) Nhấp nháy: độ sáng trung bình, bỏ xu hướng tuyến tính, so với k*MAD.
    b = np.array([f.mean() for f in frames], dtype=np.float64)
    slope, intercept = np.polyfit(t, b, 1)
    resid = b - (slope * t + intercept)
    dev = np.abs(resid - np.median(resid))
    b_mad = max(_mad(resid), floor)
    thr_f = max(float(th["flicker_k"]) * b_mad, float(th["flicker_min_abs"]))
    flick_idx = [i for i in range(n) if dev[i] > thr_f and not _near_cut(times[i], scene_cuts, tol)]
    for ev in _group(flick_idx, times, list(dev)):
        ratio = ev["magnitude"] / thr_f
        events.append({"type": "flicker", **ev, "severity": "minor" if ratio < 2 else "major",
                       "description": f"Nhấp nháy độ sáng (lệch {ev['magnitude']:.1f}, ngưỡng {thr_f:.1f})"})
    metrics.update(brightness_mad=round(b_mad, 3), flicker_threshold=round(thr_f, 3))

    # 2) Nhảy cảnh bất thường: khác biệt trung bình giữa hai khung liên tiếp.
    d = np.array([np.abs(frames[i] - frames[i - 1]).mean() for i in range(1, n)], dtype=np.float64)
    d_times = times[1:]
    d_med = float(np.median(d))
    d_mad = max(_mad(d), floor)
    thr_j = max(d_med + float(th["jump_k"]) * d_mad, float(th["jump_min_abs"]))
    flick_times = {e["t_peak"] for e in events}
    jump_idx = [
        i for i in range(len(d))
        if d[i] > thr_j
        and not _near_cut(d_times[i], scene_cuts, tol)
        # bước sáng do nhấp nháy đã tính ở trên, không đếm lần hai
        and not any(abs(d_times[i] - ft) <= 1.5 / sample_fps for ft in flick_times)
    ]
    for ev in _group(jump_idx, d_times, list(d)):
        ratio = ev["magnitude"] / thr_j
        events.append({"type": "jump", **ev, "severity": "minor" if ratio < 2 else "major",
                       "description": f"Nhảy hình bất thường giữa hai khung (khác biệt {ev['magnitude']:.1f}, ngưỡng {thr_j:.1f})"})
    metrics.update(diff_median=round(d_med, 3), diff_mad=round(d_mad, 3), jump_threshold=round(thr_j, 3))

    # 3) Đứng hình: khác biệt gần 0 liên tục >= frozen_min_seconds.
    eps = float(th["frozen_eps"])
    min_len = float(th["frozen_min_seconds"])
    long_len = float(th["frozen_long_seconds"])
    frozen_long = False
    whole_static = bool((d < eps).all())
    if not (allow_static and whole_static):
        run_start = None
        for i in range(len(d) + 1):
            still = i < len(d) and d[i] < eps
            if still and run_start is None:
                run_start = i
            elif not still and run_start is not None:
                # đoạn d[run_start..i-1] giữa khung run_start và khung i
                t0, t1 = times[run_start], times[i]
                length = t1 - t0
                if length + 1e-6 >= min_len:
                    is_long = length + 1e-6 >= long_len
                    frozen_long |= is_long
                    events.append({"type": "frozen", "t_start": t0, "t_end": t1, "t_peak": (t0 + t1) / 2,
                                   "magnitude": round(length, 3), "severity": "critical" if is_long else "major",
                                   "description": f"Đứng hình {length:.2f} giây"})
                run_start = None
    metrics["whole_video_static"] = whole_static

    events.sort(key=lambda e: e["t_start"])
    k = len(events)
    if k == 0:
        score = 5
    elif frozen_long or k >= 4:
        score = 1
    elif k == 1:
        score = 4 if events[0]["severity"] == "minor" else 3
    elif k == 2:
        score = 3
    else:
        score = 2
    for e in events:
        for key in ("t_start", "t_end", "t_peak"):
            e[key] = round(float(e[key]), 3)
    return {"events": events, "score": score, "metrics": metrics}
