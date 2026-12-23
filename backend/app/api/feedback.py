"""GET /api/feedback/{video_id} — phản hồi có cấu trúc của lần đánh giá gần nhất."""
from fastapi import APIRouter, HTTPException

from ..services import storage

router = APIRouter()


@router.get("/feedback/{video_id}")
def get_feedback(video_id: str):
    if not storage.exists(video_id):
        raise HTTPException(404, f"Không có video_id '{video_id}'")
    path = storage.video_dir(video_id) / "feedback.json"
    if not path.exists():
        raise HTTPException(404, "Video chưa được đánh giá")
    return storage.read_json(path)
