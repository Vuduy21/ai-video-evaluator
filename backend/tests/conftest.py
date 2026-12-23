import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from video_factory import make_corrupt, make_video  # noqa: E402


@pytest.fixture(scope="session")
def videos(tmp_path_factory):
    d = tmp_path_factory.mktemp("videos")
    small = dict(w=360, h=640, seconds=3.0, fps=24.0)
    return {
        "good": make_video(d / "good.mp4", **small),
        "good_audio": make_video(d / "good_audio.mp4", audio=True, **small),
        "wide": make_video(d / "wide.mp4", **{**small, "w": 640, "h": 360}),
        "flicker": make_video(d / "flicker.mp4", defect="flicker", **small),
        "frozen": make_video(d / "frozen.mp4", defect="frozen", **{**small, "seconds": 4.0}),
        "jump": make_video(d / "jump.mp4", defect="jump", **small),
        "corrupt": make_corrupt(d / "corrupt.mp4"),
    }


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("JUDGE_MOCK", "false")
    from fastapi.testclient import TestClient

    from app.main import app

    return TestClient(app)


BRIEF = {"aspect_ratio": "9:16", "duration_seconds": 3, "duration_tolerance_seconds": 0.5}


def upload(client, path, brief=None, name=None):
    with open(path, "rb") as f:
        r = client.post("/api/videos", files={"video": (name or Path(path).name, f, "video/mp4")},
                        data={"brief": json.dumps(brief or BRIEF)})
    return r
