"""Các cách sửa cố định bằng ffmpeg. Mỗi hàm đọc một tệp, ghi một tệp mới, không đụng tệp gốc.

Mỗi hàm trả {"ok": bool, "command": [...], "note": str}. `command` được lưu vào nhật ký sửa
để người xem lặp lại đúng thao tác.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ENC_VIDEO = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p"]
FONT_CANDIDATES = [
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]


class FixError(Exception):
    pass


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


def font_path() -> str | None:
    env = os.getenv("REPAIR_FONT", "").strip()
    for p in ([env] if env else []) + FONT_CANDIDATES:
        if p and Path(p).exists():
            return p
    return None


def _esc(p: str | Path) -> str:
    """Đường dẫn trong chuỗi filter của ffmpeg: '/' thay '\\', thoát ':' và dấu nháy."""
    s = str(p).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")
    return f"'{s}'"


def _even(x: float) -> int:
    return max(2, int(round(x / 2)) * 2)


def _run(cmd: list[str], timeout: int = 600) -> None:
    out = subprocess.run(cmd, capture_output=True, timeout=timeout, check=False)
    if out.returncode != 0:
        raise FixError(out.stderr.decode("utf-8", "replace").strip()[-600:] or "ffmpeg lỗi")


def _audio_args(has_audio: bool) -> list[str]:
    return ["-c:a", "aac", "-b:a", "160k"] if has_audio else ["-an"]


def _result(cmd: list[str], note: str) -> dict:
    return {"ok": True, "command": cmd, "note": note}


# ---------------- Khung hình: tỉ lệ, độ phân giải ----------------
def target_size(w: int, h: int, ratio: str, min_res: list[int] | None, mode: str) -> tuple[int, int]:
    """Kích thước ra đúng tỉ lệ brief.

    crop: cắt bớt phần thừa (giữ chiều ngắn hơn so với tỉ lệ đích).
    pad: giữ nguyên nội dung, nới khung cho đủ tỉ lệ.
    Sau đó nâng lên tối thiểu min_res nếu brief có.
    """
    a, b = (int(x) for x in ratio.split(":"))
    r = a / b
    if mode == "crop":
        ow, oh = (h * r, h) if w / h > r else (w, w / r)
    else:
        ow, oh = (w, w / r) if w / h > r else (h * r, h)
    if min_res:
        k = max(min_res[0] / ow, min_res[1] / oh, 1.0)
        ow, oh = ow * k, oh * k
    return _even(ow), _even(oh)


def fix_frame(src: Path, dst: Path, *, w: int, h: int, ratio: str, min_res: list[int] | None,
              mode: str, has_audio: bool) -> dict:
    """mode: crop (cắt giữa) | pad_blur (giữ trọn hình, nền mờ phóng to phía sau) | scale (chỉ nâng độ phân giải)."""
    if mode == "scale":
        ow, oh = target_size(w, h, f"{w}:{h}", min_res, "crop")
        vf = f"scale={ow}:{oh}:flags=lanczos,setsar=1"
        note = f"nâng độ phân giải {w}x{h} → {ow}x{oh}"
    elif mode == "crop":
        ow, oh = target_size(w, h, ratio, min_res, "crop")
        a, b = (int(x) for x in ratio.split(":"))
        r = a / b
        cw, ch = (h * r, h) if w / h > r else (w, w / r)
        vf = f"crop={_even(cw)}:{_even(ch)},scale={ow}:{oh}:flags=lanczos,setsar=1"
        note = f"cắt giữa về {ratio}, ra {ow}x{oh}"
    elif mode == "pad_blur":
        ow, oh = target_size(w, h, ratio, min_res, "pad")
        vf = (f"split[a][b];[a]scale={ow}:{oh}:force_original_aspect_ratio=increase,crop={ow}:{oh},gblur=sigma=30[bg];"
              f"[b]scale={ow}:{oh}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1")
        note = f"giữ trọn hình, thêm nền mờ cho đủ {ratio}, ra {ow}x{oh}"
    else:
        raise FixError(f"mode lạ: {mode}")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-filter_complex" if ";" in vf else "-vf", vf,
           *ENC_VIDEO, *_audio_args(has_audio), str(dst)]
    _run(cmd)
    return _result(cmd, note)


# ---------------- Thời lượng ----------------
def trim(src: Path, dst: Path, *, duration: float, target: float, mode: str, has_audio: bool) -> dict:
    """mode: start (giữ phần đầu) | center (giữ đoạn giữa)."""
    start = 0.0 if mode == "start" else max(0.0, (duration - target) / 2)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start:.3f}", "-i", str(src), "-t", f"{target:.3f}",
           *ENC_VIDEO, *_audio_args(has_audio), str(dst)]
    _run(cmd)
    return _result(cmd, f"cắt còn {target:g} giây (từ giây {start:.2f})")


def slow_down(src: Path, dst: Path, *, duration: float, target: float, fps: float, has_audio: bool,
              max_factor: float) -> dict:
    """Kéo dài bằng làm chậm + nội suy chuyển động (không lặp khung, tránh tạo đứng hình mới)."""
    factor = target / duration
    if factor > max_factor + 1e-6:
        raise FixError(f"cần làm chậm {factor:.2f} lần, vượt giới hạn {max_factor:g}: phải tạo lại")
    fps = fps or 25
    # Khung cuối chiếm 1/fps giây: kéo dư một chút rồi cắt đúng target để không hụt thời lượng.
    factor = (target + 2 / fps) / duration
    vf = f"settb=1/1000,setpts={factor:.5f}*PTS,minterpolate=fps={fps:g}:mi_mode=mci:mc_mode=aobmc:vsbmc=1"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf", vf]
    if has_audio:
        cmd += ["-af", f"atempo={1 / factor:.5f}"]
    cmd += ["-t", f"{target:.3f}", *ENC_VIDEO, *_audio_args(has_audio), str(dst)]
    _run(cmd, timeout=900)
    return _result(cmd, f"làm chậm {factor:.2f} lần có nội suy chuyển động: {duration:.2f} → {target:g} giây")


# ---------------- Chuyển động ----------------
def cut_segment(src: Path, dst: Path, *, t0: float, t1: float, has_audio: bool) -> dict:
    """Bỏ đoạn đứng hình [t0, t1) và nối hai đầu lại."""
    sel = f"not(between(t\\,{t0:.3f}\\,{t1:.3f}))"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src),
           "-vf", f"select='{sel}',setpts=N/FRAME_RATE/TB"]
    if has_audio:
        cmd += ["-af", f"aselect='{sel}',asetpts=N/SR/TB"]
    cmd += [*ENC_VIDEO, *_audio_args(has_audio), str(dst)]
    _run(cmd)
    return _result(cmd, f"bỏ đoạn đứng hình {t0:.2f}–{t1:.2f} giây")


def frozen_bounds(src: Path, t0: float, t1: float, eps: float = 0.25) -> tuple[float, float]:
    """Dò lại ranh giới đoạn đứng hình theo TỪNG khung (bộ đo chuyển động lấy mẫu 8 khung/giây nên mốc lệch tới 1/8 giây).
    Trả (thời điểm khung đứng đầu tiên, thời điểm khung chuyển động đầu tiên sau đoạn đứng)."""
    import cv2
    cap = cv2.VideoCapture(str(src))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    prev, times, diffs = None, [], []
    i = 0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(cv2.resize(fr, (160, int(160 * fr.shape[0] / fr.shape[1]))), cv2.COLOR_BGR2GRAY).astype("float32")
        if prev is not None:
            times.append(i / fps)
            diffs.append(float(abs(g - prev).mean()))
        prev = g
        i += 1
    cap.release()
    mid = (t0 + t1) / 2
    k = min(range(len(times)), key=lambda j: abs(times[j] - mid)) if times else None
    if k is None or diffs[k] >= eps:
        return t0, t1
    a = k
    while a > 0 and diffs[a - 1] < eps:
        a -= 1
    b = k
    while b < len(diffs) - 1 and diffs[b + 1] < eps:
        b += 1
    # diffs[j] so khung j+1 với khung j: đoạn đứng gồm khung a .. b+1; khung chuyển động kế tiếp là b+2.
    return (a / fps, (b + 2) / fps)


def crossfade_gap(src: Path, dst: Path, *, t0: float, t1: float, duration: float, has_audio: bool) -> dict:
    """Thay đoạn đứng hình [t0, t1] bằng chuyển cảnh hòa dần từ khung t0 sang khung t1, giữ nguyên thời lượng.

    (minterpolate không lấp được khoảng hở thời gian: nó lặp khung rồi nhảy, nên không dùng ở đây.)
    Nội dung chuyển động trong đoạn bị đứng đã mất hẳn; đây là cách che hợp lý nhất mà không tạo lại.
    """
    gap = t1 - t0
    fc = (f"[0:v]split=2[a][b];"
          f"[a]trim=end={t0:.3f},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={gap:.3f}[pre];"
          f"[b]trim=start={t1:.3f},setpts=PTS-STARTPTS,tpad=start_mode=clone:start_duration={gap:.3f}[post];"
          f"[pre][post]xfade=transition=fade:duration={gap:.3f}:offset={t0:.3f},format=yuv420p[v]")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-filter_complex", fc, "-map", "[v]"]
    if has_audio:
        cmd += ["-map", "0:a?"]
    cmd += ["-t", f"{duration:.3f}", *ENC_VIDEO, *_audio_args(has_audio), str(dst)]
    _run(cmd)
    return _result(cmd, f"thay đoạn đứng hình {t0:.2f}–{t1:.2f} giây bằng chuyển cảnh hòa dần (giữ nguyên thời lượng)")


def unique_frame_rate(src: Path, duration: float) -> float | None:
    """Số khung THỰC SỰ khác nhau mỗi giây (video giật lặp lại khung để đủ 25 fps)."""
    cmd = ["ffmpeg", "-hide_banner", "-i", str(src), "-vf", "mpdecimate=hi=768:lo=320:frac=0.5,showinfo", "-f", "null", "-"]
    out = subprocess.run(cmd, capture_output=True, timeout=300, check=False)
    n = out.stderr.decode("utf-8", "replace").count(" n:")
    return n / duration if n and duration else None


def dedup_interpolate(src: Path, dst: Path, *, fps: float, duration: float, has_audio: bool) -> dict:
    """Video giật (khung lặp lại): lấy mẫu đúng nhịp khung thật rồi nội suy chuyển động lên lại fps gốc.

    Dùng bộ lọc fps (giữ trục thời gian) thay vì bỏ khung trùng, nên thời lượng không đổi.
    """
    fps = fps or 25
    real = unique_frame_rate(src, duration)
    if not real or real >= 0.8 * fps:
        raise FixError(f"không thấy khung lặp đáng kể ({real or 0:.1f} khung thật/giây): không phải lỗi giật do thiếu khung")
    real = max(real, 1.0)
    # minterpolate dừng ở khung áp chót (~duration - 2/real): giãn nhẹ trục thời gian để phủ hết thời lượng.
    # settb trước setpts, nếu không PTS bị làm tròn theo đơn vị 1/real giây và trùng nhau.
    stretch = duration / max(duration - 2 / real, 0.1)
    vf = f"fps={real:.3f},settb=1/1000,setpts={stretch:.5f}*PTS,minterpolate=fps={fps:g}:mi_mode=mci:mc_mode=aobmc:vsbmc=1"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf", vf, "-t", f"{duration:.3f}",
           *ENC_VIDEO, *_audio_args(has_audio), str(dst)]
    _run(cmd, timeout=900)
    return _result(cmd, f"video chỉ có ~{real:.1f} khung thật/giây: nội suy chuyển động lên {fps:g} fps")


def deflicker(src: Path, dst: Path, *, has_audio: bool) -> dict:
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf", "deflicker=size=7:mode=pm",
           *ENC_VIDEO, *_audio_args(has_audio), str(dst)]
    _run(cmd)
    return _result(cmd, "khử nhấp nháy độ sáng (trung bình trượt 7 khung)")


# ---------------- Chữ trên hình ----------------
def replace_text(src: Path, dst: Path, *, w: int, h: int, bbox: list[int], t0: float, t1: float,
                 new_text: str | None, has_audio: bool, pad: int = 14) -> dict:
    """Xóa vùng chữ sai (delogo nội suy từ điểm ảnh xung quanh) rồi viết lại chữ đúng lên đúng chỗ.

    new_text=None: chỉ xóa (dùng cho cụm từ cấm không có bản thay).
    Chữ mới có nền mờ phía sau để đọc rõ trên mọi nền.
    """
    x, y, bw, bh = bbox
    x0, y0 = max(1, x - pad), max(1, y - pad)
    x1, y1 = min(w - 2, x + bw + pad), min(h - 2, y + bh + pad)
    if x1 - x0 < 4 or y1 - y0 < 4:
        raise FixError("vùng chữ quá nhỏ hoặc nằm ngoài khung")
    enable = f"between(t\\,{t0:.3f}\\,{t1:.3f})"
    # delogo xóa chữ cũ nhưng để lại vệt nhòe (OCR hay đọc thành ký tự rác): phủ thêm dải nền mờ lên đúng vùng đó.
    filters = [f"delogo=x={x0}:y={y0}:w={x1 - x0}:h={y1 - y0}:enable='{enable}'",
               f"drawbox=x={x0}:y={y0}:w={x1 - x0}:h={y1 - y0}:color=black@0.55:t=fill:enable='{enable}'"]
    tmpdir = None
    note = f"xóa chữ trong vùng {x0},{y0} {x1 - x0}x{y1 - y0} từ giây {t0:.2f} đến {t1:.2f}"
    if new_text:
        font = font_path()
        if not font:
            raise FixError("không tìm thấy phông có dấu tiếng Việt (đặt REPAIR_FONT)")
        tmpdir = Path(tempfile.mkdtemp())
        tf = tmpdir / "text.txt"
        tf.write_text(new_text, encoding="utf-8")
        # Cỡ chữ theo chiều cao vùng cũ, nhưng không để chữ tràn khung (ước lượng bề rộng ký tự ~0.6 cỡ chữ).
        size = int(min(bh * 1.15, 0.9 * w / (0.6 * max(len(new_text), 1))))
        size = max(size, 14)
        cx = x + bw / 2
        xexpr = "(w-text_w)/2" if abs(cx - w / 2) < 0.1 * w else f"{max(8, int(x))}"
        yexpr = f"{int(y + bh / 2)}-text_h/2"
        filters.append(
            f"drawtext=fontfile={_esc(font)}:textfile={_esc(tf)}:fontsize={size}:fontcolor=white:"
            f"x={xexpr}:y={yexpr}:enable='{enable}'")
        note += f"; viết lại '{new_text}'"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf", ",".join(filters),
           *ENC_VIDEO, *_audio_args(has_audio), str(dst)]
    try:
        _run(cmd)
    finally:
        if tmpdir:
            shutil.rmtree(tmpdir, ignore_errors=True)
    return _result(cmd, note)
