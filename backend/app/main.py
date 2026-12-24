"""Ứng dụng FastAPI. Tài liệu API tự sinh tại /docs."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import evaluations, feedback, repairs, videos
from .config import settings
from .services import gate_evaluator, video_processor
from .services.repair import fixes

app = FastAPI(title="AI Video Evaluator (demo)", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(videos.router, prefix="/api", tags=["videos"])
app.include_router(evaluations.router, prefix="/api", tags=["evaluations"])
app.include_router(feedback.router, prefix="/api", tags=["feedback"])
app.include_router(repairs.router, prefix="/api", tags=["repairs"])


@app.get("/api/health", tags=["health"])
def health():
    """Báo tầng nào chạy thật. Không bao giờ trả giá trị khóa, chỉ có/không."""
    tess = gate_evaluator.tesseract_status()
    has_claude, has_openai = bool(settings.anthropic_key()), bool(settings.openai_key())
    forced_mock = settings.judge_mock_forced()
    n = int(has_claude) + int(has_openai)
    if forced_mock or n == 0:
        judges_mode = "mock"
    elif n == 1:
        judges_mode = "one_model (không thể ra READY)"
    else:
        judges_mode = "two_models"
    return {
        "status": "ok",
        "ffprobe": video_processor.ffprobe_available(),
        "tesseract": tess["available"],
        "tesseract_vie": tess["vie"],
        "tesseract_note": tess.get("note"),
        "claude_key": has_claude,
        "openai_key": has_openai,
        "claude_model": settings.anthropic_model() if has_claude else None,
        "openai_model": (settings.openai_model() or "CHƯA ĐẶT OPENAI_MODEL") if has_openai else None,
        "judge_mock_forced": forced_mock,
        "judges_mode": judges_mode,
        "banned_terms": len(settings.banned_terms()),
        "thresholds_version": settings.thresholds().get("version"),
        "rubric_version": settings.RUBRIC_VERSION,
        "prompt_version": settings.PROMPT_VERSION,
        "ffmpeg": fixes.ffmpeg_available(),
        "repair_font": bool(fixes.font_path()),
    }
