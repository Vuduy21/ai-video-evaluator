"""Chạy 11 video bộ test ZYVO qua hệ thống (in-process) và lưu kết quả.

Chạy (từ thư mục backend):
    python scripts/run_zyvo_pack.py                 # gọi model thật theo .env, gửi kèm ảnh master
    python scripts/run_zyvo_pack.py --mock          # không gọi API
    python scripts/run_zyvo_pack.py --no-reference  # không gửi ảnh master

Kết quả: ai_video_benchmark/results/<tên lần chạy>/*.json + summary.txt
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / "backend" / ".env", override=True)
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

PACK = ROOT / "dataset" / "zyvo_test_pack"
REFERENCE = ROOT / "dataset" / "references" / "zyvo_master.png"

BASE = {"aspect_ratio": "9:16", "duration_seconds": 4, "min_resolution": [720, 1280], "has_audio": False,
        "product_name": "Nước tăng lực ZYVO (lon, nhãn ZYVO ENERGY DRINK MIXED FRUIT)", "agent_version": "dream-v1"}
SLOGAN = {**BASE, "approved_text": ["ZYVO - Tiếp năng lượng mỗi ngày"]}

# (tệp, brief, nhãn người)
CASES = [
    ("defects/d00_goc_4s.mp4", BASE, "READY/REVIEW"),
    ("defects/d01_chu_sai_chinh_ta.mp4", SLOGAN, "NOT READY"),
    ("defects/d02_cau_quang_cao_bi_cam.mp4", SLOGAN, "NOT READY"),
    ("defects/d03a_dong_bang.mp4", BASE, "NOT READY"),
    ("defects/d03b_giat_manh.mp4", BASE, "NOT READY/REVIEW"),
    ("defects/d04a_sai_ti_le_1x1.mp4", BASE, "NOT READY"),
    ("defects/d04b_thoi_luong_2s.mp4", BASE, "NOT READY"),
    ("defects/d04c_thoi_luong_8s.mp4", BASE, "NOT READY"),
    ("dream/zyvo_defect_logo_9x16.mp4", BASE, "NOT READY"),
    ("dream/zyvo_defect_shape_9x16.mp4", BASE, "NOT READY"),
    ("dream/zyvo_defect_deform_9x16.mp4", BASE, "REVIEW"),
]


def main():
    mock = "--mock" in sys.argv
    use_ref = "--no-reference" not in sys.argv
    run = f"zyvo_{datetime.now():%Y%m%d_%H%M%S}{'_mock' if mock else ''}{'' if use_ref else '_noref'}"
    out = ROOT / "ai_video_benchmark" / "results" / run
    out.mkdir(parents=True)
    client = TestClient(app)
    lines = [json.dumps(client.get("/api/health").json(), ensure_ascii=False)]
    match = 0
    for rel, brief, expected in CASES:
        f = PACK / rel
        t0 = time.time()
        files = {"video": (f.name, open(f, "rb"), "video/mp4")}
        if use_ref:
            files["reference"] = (REFERENCE.name, open(REFERENCE, "rb"), "image/png")
        r = client.post("/api/videos", files=files, data={"brief": json.dumps(brief, ensure_ascii=False)})
        r.raise_for_status()
        res = client.post("/api/evaluations", json={"video_id": r.json()["video_id"], "mock": mock}).json()
        (out / f"{f.stem}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        ok = res["decision"] in expected.split("/")
        match += ok
        gates = " ".join(f"{g['id']}:{g['status']}" for g in res["gates"])
        line = (f"{'OK ' if ok else 'XX '} {f.name:<32} nhãn={expected:<17} hệ thống={res['decision']:<10} "
                f"agree={res.get('judge_agreement')} {time.time() - t0:4.0f}s\n     {gates}\n     lý do: {res['decision_reason'][:200]}")
        print(line, flush=True)
        lines.append(line)
    lines.append(f"Khớp nhãn: {match}/{len(CASES)}")
    print(lines[-1])
    (out / "summary.txt").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
