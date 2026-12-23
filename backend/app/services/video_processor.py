"""Đọc metadata bằng ffprobe và kiểm tra tệp giải mã được (OpenCV)."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import cv2


class ProbeError(Exception):
    pass


def ffprobe_available() -> bool:
    return shutil.which("ffprobe") is not None


def _rotation(stream: dict) -> int:
    rot = stream.get("tags", {}).get("rotate")
    if rot is not None:
        try:
            return int(float(rot)) % 360
        except ValueError:
            pass
    for sd in stream.get("side_data_list", []) or []:
        if "rotation" in sd:
            try:
                return int(float(sd["rotation"])) % 360
            except (TypeError, ValueError):
                pass
    return 0


def probe(path: str | Path) -> dict:
    """Trả metadata đã chuẩn hóa. Kích thước hiển thị đã tính góc xoay."""
    if not ffprobe_available():
        raise ProbeError("ffprobe không có trong PATH")
    cmd = ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]
    try:
        out = subprocess.run(cmd, capture_output=True, timeout=60, check=False)
    except subprocess.TimeoutExpired as e:
        raise ProbeError("ffprobe quá thời gian") from e
    if out.returncode != 0:
        raise ProbeError(out.stderr.decode("utf-8", "replace").strip()[:300] or "ffprobe lỗi")
    data = json.loads(out.stdout or b"{}")
    streams = data.get("streams", [])
    vstreams = [s for s in streams if s.get("codec_type") == "video" and s.get("disposition", {}).get("attached_pic", 0) == 0]
    astreams = [s for s in streams if s.get("codec_type") == "audio"]
    fmt = data.get("format", {})

    meta = {
        "has_video": bool(vstreams),
        "has_audio": bool(astreams),
        "duration": None,
        "width": None,
        "height": None,
        "rotation": 0,
        "fps": None,
        "codec": None,
        "format": fmt.get("format_name"),
    }
    dur = fmt.get("duration")
    if vstreams:
        v = vstreams[0]
        dur = v.get("duration") or dur
        w, h = int(v.get("width") or 0), int(v.get("height") or 0)
        rot = _rotation(v)
        if rot in (90, 270):
            w, h = h, w
        meta.update(width=w, height=h, rotation=rot, codec=v.get("codec_name"))
        rate = v.get("avg_frame_rate") or v.get("r_frame_rate") or "0/1"
        try:
            num, den = rate.split("/")
            meta["fps"] = float(num) / float(den) if float(den) else None
        except (ValueError, ZeroDivisionError):
            meta["fps"] = None
    try:
        meta["duration"] = float(dur) if dur is not None else None
    except ValueError:
        meta["duration"] = None
    return meta


def decode_check(path: str | Path) -> dict:
    """Thử giải mã khung đầu và khung cuối bằng OpenCV."""
    cap = cv2.VideoCapture(str(path))
    try:
        if not cap.isOpened():
            return {"first": False, "last": False, "frame_count": 0}
        ok_first, _ = cap.read()
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        ok_last = False
        # Số khung do container khai có thể lệch: lùi dần vài khung cho đến khi đọc được.
        for back in range(1, 12):
            idx = n - back
            if idx < 0:
                break
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ok, _ = cap.read()
            if ok:
                ok_last = True
                break
        return {"first": bool(ok_first), "last": ok_last, "frame_count": n}
    finally:
        cap.release()
