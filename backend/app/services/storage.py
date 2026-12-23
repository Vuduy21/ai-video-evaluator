"""Lưu trữ dạng tệp theo video_id trong storage/ (demo không dùng database)."""
from __future__ import annotations

import json
import re
import secrets
from datetime import datetime
from pathlib import Path

from ..config import settings

ID_RE = re.compile(r"^v_\d{8}_\d{6}_[0-9a-f]{6}$")


def new_video_id() -> str:
    return f"v_{datetime.now():%Y%m%d_%H%M%S}_{secrets.token_hex(3)}"


def valid_id(video_id: str) -> bool:
    return bool(ID_RE.match(video_id))


def video_dir(video_id: str) -> Path:
    if not valid_id(video_id):
        raise KeyError(video_id)
    return settings.storage_dir() / video_id


def exists(video_id: str) -> bool:
    return valid_id(video_id) and (video_dir(video_id) / "brief.json").exists()


def find_file(video_id: str, stem: str) -> Path | None:
    d = video_dir(video_id)
    hits = sorted(d.glob(f"{stem}.*"))
    return hits[0] if hits else None


def write_json(path: Path, data) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))
