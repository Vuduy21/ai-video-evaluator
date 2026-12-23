"""Trích khung hình: khung cho model chấm, khung cho OCR, chuỗi khung xám cho đo chuyển động.

Ảnh lưu tên f_<mili_giây>.jpg (5 chữ số trở lên) để mốc thời gian nằm trong tên tệp.
"""
from __future__ import annotations

import re
from pathlib import Path

import cv2
import numpy as np

FRAME_RE = re.compile(r"^f_(\d+)\.jpg$")


def frame_name(t_seconds: float) -> str:
    return f"f_{int(round(max(t_seconds, 0) * 1000)):05d}.jpg"


def frame_time(name: str) -> float | None:
    m = FRAME_RE.match(Path(name).name)
    return int(m.group(1)) / 1000.0 if m else None


def fmt_ts(t: float | None) -> str | None:
    if t is None:
        return None
    m, s = divmod(max(t, 0.0), 60)
    return f"{int(m):02d}:{s:04.1f}"


def detect_scene_boundaries(path: str | Path) -> list[float]:
    """Mốc bắt đầu của mỗi cảnh sau cảnh đầu (PySceneDetect, ContentDetector)."""
    from scenedetect import ContentDetector, detect

    scenes = detect(str(path), ContentDetector())
    def secs(tc):
        v = getattr(type(tc), "seconds", None)
        return tc.seconds if isinstance(v, property) else tc.get_seconds()

    return [round(secs(s[0]), 3) for s in scenes[1:]]


class _Reader:
    def __init__(self, path: str | Path):
        self.cap = cv2.VideoCapture(str(path))
        if not self.cap.isOpened():
            raise RuntimeError("OpenCV không mở được video")
        self.fps = float(self.cap.get(cv2.CAP_PROP_FPS) or 0) or 25.0
        self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

    def read_at(self, t: float):
        """Đọc khung gần mốc t nhất; trả (thời_gian_thực, ảnh) hoặc None."""
        idx = int(round(t * self.fps))
        if self.n:
            idx = min(max(idx, 0), self.n - 1)
        for back in range(0, 12):
            i = idx - back
            if i < 0:
                break
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            ok, frame = self.cap.read()
            if ok and frame is not None:
                return i / self.fps, frame
        return None

    def close(self):
        self.cap.release()


def _select_judge_times(duration: float, last_t: float, boundaries: list[float], max_frames: int, fps: float) -> list[float]:
    min_gap = max(1.0 / fps, 0.12)
    step = max(2.0 / fps, 0.1)
    priority = [0.0, last_t]
    for b in boundaries:
        priority += [max(b - step, 0.0), min(b + step / 2, last_t)]
    chosen: list[float] = []
    for t in priority:
        if len(chosen) >= max_frames:
            break
        if all(abs(t - c) >= min_gap for c in chosen):
            chosen.append(t)
    # Phần còn lại rải đều: chọn tham lam điểm xa các khung đã có nhất.
    candidates = list(np.linspace(0.0, last_t, 64))
    while len(chosen) < max_frames and candidates:
        best = max(candidates, key=lambda c: min(abs(c - x) for x in chosen))
        if min(abs(best - x) for x in chosen) < min_gap:
            break
        chosen.append(float(best))
        candidates.remove(best)
    return sorted(chosen)


def _select_ocr_times(last_t: float, interval: float, max_frames: int) -> tuple[list[float], float]:
    """Khung OCR trải đều từ 0 đến khung cuối. Nếu số khung theo `interval` vượt `max_frames`,
    giãn khoảng cách thay vì cắt đuôi, để phần cuối video vẫn được đọc."""
    if last_t <= 0 or max_frames <= 1:
        return [0.0], round(max(last_t, interval), 3)
    if last_t / interval + 1 > max_frames:
        interval = last_t / (max_frames - 1)
    n = int(last_t / interval + 1e-6) + 1
    times = [round(i * interval, 4) for i in range(n)]
    if last_t - times[-1] > 1e-3:
        times.append(round(last_t, 4))
    return times, round(interval, 3)


def extract(path: str | Path, frames_dir: Path, duration: float, th: dict, want_ocr: bool) -> dict:
    frames_dir.mkdir(parents=True, exist_ok=True)
    try:
        boundaries = detect_scene_boundaries(path)
        scene_error = None
    except Exception as e:  # noqa: BLE001 - lỗi tầng phụ không được làm sập đánh giá
        boundaries, scene_error = [], f"scenedetect lỗi: {e}"

    reader = _Reader(path)
    try:
        last_t = max((reader.n - 1) / reader.fps if reader.n else duration - 1.0 / reader.fps, 0.0)
        last_t = min(last_t, max(duration - 0.5 / reader.fps, 0.0))
        judge_times = _select_judge_times(duration, last_t, boundaries, int(th["judge_frames_max"]), reader.fps)

        def save(t):
            got = reader.read_at(t)
            if got is None:
                return None
            real_t, img = got
            name = frame_name(real_t)
            p = frames_dir / name
            if not p.exists():
                cv2.imwrite(str(p), img, [cv2.IMWRITE_JPEG_QUALITY, 88])
            return name

        judge_frames = []
        for t in judge_times:
            n = save(t)
            if n and n not in judge_frames:
                judge_frames.append(n)

        ocr_frames, ocr_interval = [], None
        if want_ocr:
            ocr_times, ocr_interval = _select_ocr_times(last_t, float(th["ocr_interval_seconds"]), int(th["ocr_frames_max"]))
            for t in ocr_times:
                n = save(t)
                if n and n not in ocr_frames:
                    ocr_frames.append(n)
        return {
            "judge_frames": judge_frames,
            "ocr_frames": ocr_frames,
            "ocr_interval": ocr_interval,
            "scene_boundaries": boundaries,
            "fps": reader.fps,
            "scene_error": scene_error,
        }
    finally:
        reader.close()


def save_frame_at(path: str | Path, frames_dir: Path, t: float) -> str | None:
    """Lưu một khung bằng chứng tại mốc t (dùng cho sự kiện chuyển động)."""
    reader = _Reader(path)
    try:
        got = reader.read_at(t)
        if got is None:
            return None
        real_t, img = got
        name = frame_name(real_t)
        p = frames_dir / name
        if not p.exists():
            cv2.imwrite(str(p), img, [cv2.IMWRITE_JPEG_QUALITY, 88])
        return name
    finally:
        reader.close()


def motion_frames(path: str | Path, sample_fps: float, width: int = 160) -> tuple[list[float], list[np.ndarray]]:
    """Giải mã tuần tự ~sample_fps khung/giây, ảnh xám thu nhỏ, chỉ trong bộ nhớ."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError("OpenCV không mở được video")
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0) or 25.0
    step = max(fps / sample_fps, 1.0)
    times, frames = [], []
    i, next_pick = 0, 0.0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if i + 1e-9 >= next_pick:
                g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                h = max(int(g.shape[0] * width / g.shape[1]), 1)
                g = cv2.resize(g, (width, h), interpolation=cv2.INTER_AREA).astype(np.float32)
                times.append(i / fps)
                frames.append(g)
                next_pick += step
            i += 1
    finally:
        cap.release()
    return times, frames
