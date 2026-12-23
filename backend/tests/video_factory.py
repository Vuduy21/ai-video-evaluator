"""Dựng video tổng hợp có lỗi kỹ thuật biết trước (dùng cho pytest và scripts/make_samples.py).

Video "tốt": nền gradient trôi chậm + một khối tròn chuyển động mượt + chữ tĩnh.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np


def _base_frame(i: int, fps: float, w: int, h: int, text: str | None, pos_override=None) -> np.ndarray:
    t = i / fps
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    shift = 0.05 * t
    img = np.zeros((h, w, 3), np.float32)
    img[..., 0] = 90 + 60 * np.sin(2 * np.pi * (y + shift))
    img[..., 1] = 110 + 40 * (x + 0 * y)
    img[..., 2] = 140 + 30 * np.cos(2 * np.pi * (x + y + shift))
    img = np.clip(img, 0, 255).astype(np.uint8)
    r = int(min(w, h) * 0.16)
    if pos_override is not None:
        cx, cy = pos_override
    else:
        cx = int(w * (0.3 + 0.4 * (0.5 + 0.5 * np.sin(2 * np.pi * t / 5))))
        cy = int(h * (0.45 + 0.1 * np.cos(2 * np.pi * t / 5)))
    cv2.circle(img, (cx, cy), r, (40, 170, 230), -1, lineType=cv2.LINE_AA)
    if text:
        scale = 1.1 * w / 360
        thick = max(int(3 * w / 360), 1)
        (tw, _), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, thick)
        if tw > 0.84 * w:  # thu nhỏ cho chữ nằm trọn trong khung
            scale *= 0.84 * w / tw
        cv2.putText(img, text, (int(w * 0.08), int(h * 0.85)), cv2.FONT_HERSHEY_SIMPLEX, scale,
                    (255, 255, 255), thick, cv2.LINE_AA)
    return img


def make_video(out: Path, *, w=720, h=1280, seconds=5.0, fps=24.0, text: str | None = "GOM NHO",
               defect: str | None = None, audio: bool = False) -> Path:
    """defect: None | 'flicker' | 'frozen' | 'jump'."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    n = int(round(seconds * fps))
    tmp_dir = Path(tempfile.mkdtemp())
    raw = tmp_dir / "raw.avi"
    vw = cv2.VideoWriter(str(raw), cv2.VideoWriter_fourcc(*"MJPG"), fps, (w, h))
    frozen_frame = None
    for i in range(n):
        t = i / fps
        pos = None
        if defect == "jump" and t >= seconds / 2:
            pos = (int(w * 0.8), int(h * 0.2))  # khối tròn "dịch chuyển tức thời"
        if defect == "frozen" and 0.4 * seconds <= t < 0.4 * seconds + 1.2:
            if frozen_frame is None:
                frozen_frame = _base_frame(i, fps, w, h, text, pos)
            frame = frozen_frame
        else:
            frame = _base_frame(i, fps, w, h, text, pos)
        if defect == "flicker" and abs(t - 0.4 * seconds) < 1.5 / fps:
            frame = np.clip(frame.astype(np.int16) + 70, 0, 255).astype(np.uint8)
        if defect == "jump" and t >= seconds / 2:
            frame = np.roll(frame, int(w * 0.08), axis=1)  # máy quay giật ngang đột ngột
        vw.write(frame)
    vw.release()

    if shutil.which("ffmpeg"):
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(raw)]
        if audio:
            cmd += ["-f", "lavfi", "-t", str(seconds), "-i", "sine=frequency=440:sample_rate=44100"]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(fps)]
        if audio:
            cmd += ["-c:a", "aac", "-shortest"]
        cmd += [str(out)]
        subprocess.run(cmd, check=True)
    else:
        shutil.copy(raw, out.with_suffix(".avi"))
        out = out.with_suffix(".avi")
    shutil.rmtree(tmp_dir, ignore_errors=True)
    return out


def make_corrupt(out: Path, size: int = 50_000) -> Path:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(0)
    out.write_bytes(rng.integers(0, 256, size, dtype=np.uint8).tobytes())
    return out
