"""Vòng tự sửa (phương án A).

POST /api/repairs                         mở phiên sửa cho một video đã tải lên, chạy đến khi dừng
GET  /api/repairs                         danh sách phiên (mới nhất trước)
GET  /api/repairs/{repair_id}             nhật ký phiên
POST /api/repairs/{repair_id}/regenerated tải video tạo lại (theo prompt hệ thống viết), chạy tiếp
GET  /api/repairs/{repair_id}/videos/{video_id}  tải một bản trong phiên (để xem trước/sau)
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ..config import settings
from ..services import storage
from ..services.repair import fixes, loop
from .videos import VIDEO_EXT, _save

router = APIRouter()


class RepairRequest(BaseModel):
    video_id: str
    judges: list[Literal["claude", "openai"]] = ["claude", "openai"]
    mock: bool = False
    max_iterations: int | None = Field(default=None, ge=1, le=6)
    max_regenerations: int | None = Field(default=None, ge=0, le=5)
    reuse_existing: bool = True  # dùng kết quả đánh giá đã có của bản gốc (đỡ một lần gọi model)


def _job(rid: str) -> dict:
    try:
        return loop.load(rid)
    except (KeyError, FileNotFoundError):
        raise HTTPException(404, f"Không có phiên sửa '{rid}'") from None


@router.post("/repairs")
async def start_repair(req: RepairRequest):
    if not storage.exists(req.video_id):
        raise HTTPException(404, f"Không có video_id '{req.video_id}'")
    if not fixes.ffmpeg_available():
        raise HTTPException(503, "Thiếu ffmpeg trong PATH: không sửa được")
    return await run_in_threadpool(
        loop.start, req.video_id, judges=req.judges, mock=req.mock, max_iterations=req.max_iterations,
        max_regenerations=req.max_regenerations, reuse_existing=req.reuse_existing)


@router.get("/repairs")
def list_repairs(limit: int = 20):
    out = []
    for p in sorted(loop.repairs_dir().glob("r_*/job.json"), reverse=True)[:limit]:
        j = storage.read_json(p)
        out.append({k: j.get(k) for k in ("repair_id", "source_video_id", "status", "created_at", "best_video_id")})
    return out


@router.get("/repairs/{repair_id}")
def get_repair(repair_id: str):
    return _job(repair_id)


@router.post("/repairs/{repair_id}/regenerated")
async def upload_regenerated(repair_id: str, video: UploadFile = File(...)):
    job = _job(repair_id)
    if job.get("status") != "awaiting_regeneration":
        raise HTTPException(409, f"Phiên đang ở trạng thái '{job.get('status')}', không chờ video tạo lại")
    ext = Path(video.filename or "").suffix.lower()
    if ext not in VIDEO_EXT:
        raise HTTPException(400, "Tệp tải lên không phải video")
    tmp = Path(tempfile.mkdtemp(prefix="regen_"))
    try:
        f = tmp / f"regenerated{ext}"
        if await _save(video, f, settings.max_upload_bytes()) == 0:
            raise HTTPException(400, "Tệp video rỗng")
        return await run_in_threadpool(loop.submit_regenerated, job, f)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@router.get("/repairs/{repair_id}/videos/{video_id}")
def get_repair_video(repair_id: str, video_id: str):
    job = _job(repair_id)
    if video_id not in {it.get("video_id") for it in job["iterations"]}:
        raise HTTPException(404, "Video không thuộc phiên sửa này")
    f = storage.find_file(video_id, "video")
    if not f:
        raise HTTPException(404, "Không có tệp video")
    return FileResponse(f, media_type="video/mp4")
