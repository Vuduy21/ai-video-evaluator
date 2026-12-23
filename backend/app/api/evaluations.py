"""Chạy đánh giá, đọc kết quả đã lưu, phục vụ ảnh khung bằng chứng."""
from __future__ import annotations

import re

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from ..schemas.models import EvaluateRequest
from ..services import pipeline, storage

router = APIRouter()
FRAME_NAME = re.compile(r"^f_\d{1,9}\.jpg$")


def _require(video_id: str):
    if not storage.exists(video_id):
        raise HTTPException(404, f"Không có video_id '{video_id}'")


@router.post("/evaluations")
async def evaluate(req: EvaluateRequest):
    _require(req.video_id)
    try:
        # Đồng bộ (đủ cho video vài giây); chạy trong threadpool để không chặn server.
        return await run_in_threadpool(pipeline.run, req.video_id, req.judges, req.mock)
    except Exception as e:  # noqa: BLE001 - không trả 500 trần trụi
        return {
            "video_id": req.video_id, "decision": "REVIEW",
            "decision_reason": f"lỗi hệ thống trong lúc đánh giá: {type(e).__name__}: {e}",
            "gates": [], "scores": {}, "issues": [], "judge_agreement": 0.0,
            "layers": {"gates": "skipped", "ocr": "skipped", "motion": "skipped", "judges": "skipped"},
            "meta": {"pipeline_errors": [str(e)]},
        }


@router.get("/evaluations/{video_id}")
def get_evaluation(video_id: str):
    _require(video_id)
    path = storage.video_dir(video_id) / "result.json"
    if not path.exists():
        raise HTTPException(404, "Video chưa được đánh giá")
    return storage.read_json(path)


@router.get("/frames/{video_id}/{name}")
def get_frame(video_id: str, name: str):
    _require(video_id)
    if not FRAME_NAME.match(name):
        raise HTTPException(404, "Tên ảnh không hợp lệ")
    path = storage.video_dir(video_id) / "frames" / name
    if not path.exists():
        raise HTTPException(404, "Không có ảnh")
    return FileResponse(path, media_type="image/jpeg")
