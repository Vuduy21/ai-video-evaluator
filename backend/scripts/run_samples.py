"""Chạy toàn bộ bộ video mẫu qua API (in-process) và in bảng kết quả so với kết quả mong đợi.

Chạy:  python scripts/run_samples.py [--mock]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

VIDEOS = Path(__file__).resolve().parents[2] / "dataset" / "videos"


def main():
    mock = "--mock" in sys.argv
    client = TestClient(app)
    print(json.dumps(client.get("/api/health").json(), ensure_ascii=False))
    manifest = json.loads((VIDEOS / "manifest.json").read_text(encoding="utf-8"))
    for case in manifest:
        brief = (VIDEOS / case["brief"]).read_text(encoding="utf-8")
        with open(VIDEOS / case["video"], "rb") as f:
            r = client.post("/api/videos", files={"video": (case["video"], f, "video/mp4")}, data={"brief": brief})
        if r.status_code != 201:
            print(f"{case['video']:<24} upload {r.status_code}: {r.text[:120]}")
            continue
        vid = r.json()["video_id"]
        res = client.post("/api/evaluations", json={"video_id": vid, "mock": mock}).json()
        gates = " ".join(f"{g['id']}:{g['status'][:4]}" for g in res["gates"])
        motion = [(e["type"], e["t_peak"]) for e in (res.get("motion") or {}).get("events", [])]
        print(f"{case['video']:<24} {res['decision']:<10} C05={res['scores'].get('C05')} {gates}")
        print(f"{'':<24} motion={motion}  layers={res['layers']}")
        print(f"{'':<24} lý do: {res['decision_reason'][:160]}")
        print(f"{'':<24} mong đợi: {case['expected']}")


if __name__ == "__main__":
    main()
