"""POST /api/videos — tải video, ảnh master (tùy chọn) và brief lên."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import ValidationError

from ..config import settings
from ..schemas.models import Brief
from ..services import storage

router = APIRouter()

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
CHUNK = 1024 * 1024


async def _save(upload: UploadFile, dest: Path, limit: int) -> int:
    size = 0
    with open(dest, "wb") as f:
        while chunk := await upload.read(CHUNK):
            size += len(chunk)
            if size > limit:
                f.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(413, f"Tệp vượt quá {limit // (1024 * 1024)} MB")
            f.write(chunk)
    return size


@router.post("/videos", status_code=201)
async def upload_video(video: UploadFile = File(...), brief: str = Form(...), reference: UploadFile | None = File(None)):
    try:
        brief_obj = Brief.model_validate(json.loads(brief))
    except json.JSONDecodeError as e:
        raise HTTPException(422, f"brief không phải JSON hợp lệ: {e}") from e
    except ValidationError as e:
        raise HTTPException(422, {"message": "brief sai định dạng", "errors": json.loads(e.json())}) from e

    # Content-type do client tự khai nên không đủ tin; tệp đuôi đúng nhưng hỏng sẽ bị G1 bắt khi đánh giá.
    ext = Path(video.filename or "").suffix.lower()
    if ext not in VIDEO_EXT:
        raise HTTPException(400, "Tệp tải lên không phải video (mp4, mov, m4v, webm, mkv, avi)")

    ref_ext = None
    if reference is not None and reference.filename:
        ref_ext = Path(reference.filename).suffix.lower()
        if ref_ext not in IMAGE_EXT:
            raise HTTPException(400, "Ảnh master phải là jpg, png hoặc webp")

    video_id = storage.new_video_id()
    vdir = storage.video_dir(video_id)
    vdir.mkdir(parents=True)
    try:
        size = await _save(video, vdir / f"video{ext}", settings.max_upload_bytes())
        if size == 0:
            raise HTTPException(400, "Tệp video rỗng")
        if ref_ext:
            await _save(reference, vdir / f"reference{ref_ext}", settings.max_upload_bytes())
        storage.write_json(vdir / "brief.json", brief_obj.model_dump(exclude_none=True))
    except HTTPException:
        import shutil
        shutil.rmtree(vdir, ignore_errors=True)
        raise
    return {"video_id": video_id}
