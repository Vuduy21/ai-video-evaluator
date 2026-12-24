"""Chạy vòng tự sửa trên bộ thử ZYVO và tính chỉ số (phương án A).

Chạy (từ thư mục backend):
    python scripts/run_repair_pack.py --mock     # không gọi model (miễn phí): chỉ kiểm được lỗi đo bằng tệp
    python scripts/run_repair_pack.py            # gọi 2 model thật theo .env (TỐN TIỀN: ~2 lệnh gọi mỗi lần chấm)

Kết quả: ai_video_benchmark/results/repair_<thời điểm>[_mock]/
    <ca>.json      nhật ký phiên sửa đầy đủ (mọi vòng, lệnh ffmpeg, điểm trước/sau, lý do nhận/bỏ)
    summary.md     bảng kết quả + chỉ số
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
from app.services.repair import loop  # noqa: E402

PACK = ROOT / "dataset" / "zyvo_test_pack"
REFERENCE = ROOT / "dataset" / "references" / "zyvo_master.png"

# generation_prompt: mô tả lại từ ảnh master (prompt gốc trên Dream không lưu lại), dùng làm nền cho prompt tạo lại.
GEN_PROMPT = ("Cinematic vertical product shot of a ZYVO energy drink can: tall slim matte black aluminum can with ONE "
              "wide continuous orange diagonal band running from upper right to lower left and a few thin blue lines "
              "parallel to it, large white 'ZYVO' logo across the middle, 'ENERGY DRINK' and 'MIXED FRUIT' below, "
              "covered in water droplets, standing on a dark wet reflective surface, warm orange rim light and cool blue backlight.")
BASE = {"aspect_ratio": "9:16", "duration_seconds": 4, "min_resolution": [720, 1280], "has_audio": False,
        "product_name": "Nước tăng lực ZYVO (lon, nhãn ZYVO ENERGY DRINK MIXED FRUIT)", "brand_name": "ZYVO",
        "generation_prompt": GEN_PROMPT, "agent_version": "dream-v1"}
SLOGAN = {**BASE, "approved_text": ["ZYVO - Tiếp năng lượng mỗi ngày"]}

# (tệp, brief, lỗi cài vào, kết quả mong đợi của vòng sửa)
#   fix        sửa cố định được
#   regen      phải tạo lại (sửa cố định không đủ hoặc lỗi ngữ nghĩa)
#   none       không có lỗi: vòng sửa không được đụng vào
# Video gốc Dream lệch thiết kế nhãn so với ảnh master (dải cam tách đôi, lon lùn hơn; người dùng xác nhận ảnh master
# đúng, 24/12). Model chấm thấy lệch này (C02 = 3, lỗi nhẹ → REVIEW) ở mọi ca cắt từ video gốc: lớp lỗi đó chỉ
# tạo lại mới sửa được, nên ca đối chứng có thể kết thúc ở "regen" mà không phải sửa nhầm.
CASES = [
    ("defects/d00_goc_4s.mp4", BASE, "không lỗi cài vào (gốc Dream lệch nhãn nhẹ)", "none|regen"),
    ("defects/d01_chu_sai_chinh_ta.mp4", SLOGAN, "chữ sai chính tả (G3)", "fix"),
    ("defects/d02_cau_quang_cao_bi_cam.mp4", SLOGAN, "cụm từ cấm (G4)", "fix"),
    ("defects/d03a_dong_bang.mp4", BASE, "đứng hình 2 giây (C05)", "fix|regen"),
    ("defects/d03b_giat_manh.mp4", BASE, "giật, ~3 khung/giây (C05)", "fix"),
    ("defects/d04a_sai_ti_le_1x1.mp4", BASE, "sai tỉ lệ, hình bị kéo méo (G2)", "fix|regen"),
    ("defects/d04b_thoi_luong_2s.mp4", BASE, "quá ngắn 2s (G2)", "fix"),
    ("defects/d04c_thoi_luong_8s.mp4", BASE, "quá dài 8s (G2)", "fix"),
    ("dream/zyvo_defect_logo_9x16.mp4", BASE, "logo sai 'ZIVO' thay vì 'ZYVO' (G5/G6)", "regen"),
    ("dream/zyvo_defect_shape_9x16.mp4", BASE, "lon méo (G6)", "regen"),
    ("dream/zyvo_defect_deform_9x16.mp4", BASE, "mặt hơi lệch (C03, nhẹ)", "regen|none"),
]

FIXED = {"ready", "fixed_unverified"}
# Lỗi cài vào của từng ca (loại lỗi trong diagnosis.py): dùng để đo "đã sửa được lỗi cài vào chưa",
# tách khỏi trạng thái cuối (có thể vẫn chờ tạo lại vì lỗi nhãn của video gốc).
INJECTED = {"d01_chu_sai_chinh_ta": "text", "d02_cau_quang_cao_bi_cam": "text", "d03a_dong_bang": "frozen",
            "d03b_giat_manh": "choppy", "d04a_sai_ti_le_1x1": "frame", "d04b_thoi_luong_2s": "duration_short",
            "d04c_thoi_luong_8s": "duration_long"}


def outcome(job: dict) -> str:
    st = job["status"]
    if st in FIXED:
        return "none" if len(job["iterations"]) == 1 else "fix"
    if st == "awaiting_regeneration":
        return "regen"
    return st


def main():
    mock = "--mock" in sys.argv
    run = f"repair_{datetime.now():%Y%m%d_%H%M%S}{'_mock' if mock else ''}"
    out = ROOT / "ai_video_benchmark" / "results" / run
    out.mkdir(parents=True)
    client = TestClient(app)
    health = client.get("/api/health").json()
    only = next((a.split("=", 1)[1].split(",") for a in sys.argv if a.startswith("--only=")), None)
    rows, jobs = [], []
    for rel, brief, defect, expected in CASES:
        f = PACK / rel
        if only and f.stem not in only:
            continue
        t0 = time.time()
        files = {"video": (f.name, open(f, "rb"), "video/mp4"),
                 "reference": (REFERENCE.name, open(REFERENCE, "rb"), "image/png")}
        r = client.post("/api/videos", files=files, data={"brief": json.dumps(brief, ensure_ascii=False)})
        r.raise_for_status()
        job = loop.start(r.json()["video_id"], mock=mock, reuse_existing=False)
        secs = time.time() - t0
        (out / f"{f.stem}.json").write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")
        got = outcome(job)
        its = job["iterations"]
        first, best = its[0]["evaluation"], next(it for it in its if it["video_id"] == job["best_video_id"])["evaluation"]
        rejected = [it for it in its[1:] if not it["accepted"]]
        inj = INJECTED.get(f.stem)
        injected_fixed = None
        if inj:
            injected_fixed = inj in first["blocking"] and inj not in best["blocking"] and best is not first
        row = {
            "injected": inj, "injected_fixed": injected_fixed,
            "case": f.stem, "defect": defect, "expected": expected, "got": got,
            # Ca có lỗi cài vào: đạt khi bản tốt nhất đã hết lỗi đó (trạng thái cuối có thể vẫn chờ tạo lại vì lỗi
            # nhãn của video gốc). "fix|regen": chuyển tạo lại cũng chấp nhận được. Ca khác: so trạng thái cuối.
            "ok": bool(injected_fixed) or (expected != "fix" and got in expected.split("|")),
            "status": job["status"], "before": first["decision"], "after": best["decision"],
            "blocking_before": first["blocking"], "blocking_after": best["blocking"],
            "rounds": len(its) - 1, "rejected": len(rejected),
            "hard_regressions": sum(len((it.get("regression") or {}).get("hard", [])) for it in rejected),
            "strategies": [a["strategy"] for it in its[1:] for a in it["actions"] if a.get("ok")],
            "reason": (job.get("final") or {}).get("reason"),
            "regen_prompt": (job.get("pending_regeneration") or {}).get("prompt"),
            "seconds": round(secs, 1),
        }
        rows.append(row)
        jobs.append(job)
        print(f"{'OK ' if row['ok'] else 'XX '} {f.stem:<28} mong đợi={expected:<10} được={got:<22} "
              f"{row['before']} → {row['after']}  vòng={row['rounds']} bỏ={row['rejected']} {secs:.0f}s", flush=True)

    n = len(rows)
    defect_rows = [r for r in rows if r["expected"] != "none"]
    fixed = [r for r in rows if r["injected_fixed"]]
    metrics = {
        "cases": n,
        "khớp_mong_đợi": f"{sum(r['ok'] for r in rows)}/{n}",
        "lỗi_cài_vào_đã_sửa (bản tốt nhất hết lỗi đó)": f"{sum(bool(r['injected_fixed']) for r in rows)}/{sum(r['injected'] is not None for r in rows)}",
        "chuyển_tạo_lại": sum(r["got"] == "regen" for r in rows),
        "chuyển_người": sum(r["got"] == "needs_human" for r in rows),
        "đối_chứng_bị_sửa_nhầm": sum(r["expected"] == "none" and r["got"] == "fix" for r in rows),
        "bản_sửa_bị_loại": sum(r["rejected"] for r in rows),
        "thoái_lui_bắt_được": sum(r["hard_regressions"] for r in rows),
        "vòng_trung_bình (ca đã sửa được lỗi cài vào)": round(sum(r["rounds"] for r in fixed) / len(fixed), 2) if fixed else None,
        "READY_sau_sửa": sum(r["after"] == "READY" for r in rows),
    }
    md = [f"# Kết quả vòng tự sửa: {run}", "",
          f"- Chế độ: {'MẪU (không gọi model; G5–G7 không đo, không thể ra READY)' if mock else 'model thật: ' + str(health.get('claude_model')) + ' + ' + str(health.get('openai_model'))}",
          f"- thresholds: {health.get('thresholds_version')}, quy tắc prompt: {jobs[0]['config']['prompt_rules']}", "",
          "| Ca | Lỗi cài vào | Mong đợi | Kết quả cuối | Lỗi cài vào đã sửa | Trước → sau | Vòng | Bản bị loại | Cách sửa đã nhận |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['case']} | {r['defect']} | {r['expected'].replace('|', ' hoặc ')} | {'✅' if r['ok'] else '❌'} {r['got']} | "
                  f"{'-' if r['injected_fixed'] is None else ('✅' if r['injected_fixed'] else '❌')} | {r['before']} → {r['after']} | {r['rounds']} | {r['rejected']} | {', '.join(r['strategies']) or '-'} |")
    md += ["", "## Chỉ số", ""] + [f"- {k}: **{v}**" for k, v in metrics.items()]
    md += ["", "## Lý do dừng và prompt tạo lại", ""]
    for r in rows:
        md.append(f"- **{r['case']}** ({r['status']}): {r['reason'] or 'chờ video tạo lại'}")
        if r["regen_prompt"]:
            md.append(f"  - prompt: `{r['regen_prompt']}`")
    (out / "summary.md").write_text("\n".join(md), encoding="utf-8")
    (out / "metrics.json").write_text(json.dumps({"metrics": metrics, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(f"{k}: {v}" for k, v in metrics.items()))
    print(f"Đã ghi {out}")


if __name__ == "__main__":
    main()
