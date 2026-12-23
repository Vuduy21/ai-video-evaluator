"""Bộ quyết định: mã xác định, không gọi model (tài liệu mục 4.4).

Thứ tự: NOT READY -> REVIEW -> READY -> còn lại REVIEW. Dừng ở quy tắc đầu tiên khớp.
"""
from __future__ import annotations

from ..schemas.models import CRITERIA


def rank_score(scores: dict, th: dict) -> float | None:
    """S = sum w_i * s_i/5 * 100. Thiếu điểm nào thì không tính (None)."""
    w = th["weights"]
    if any(scores.get(c) is None for c in CRITERIA):
        return None
    return round(sum(float(w[c]) * float(scores[c]) / 5 * 100 for c in CRITERIA), 1)


def required_gate_ids(th: dict, *, has_approved_text: bool, has_banned_terms: bool, judges_real: bool) -> set[str]:
    rg = th["required_gates"]
    req = set(rg.get("always", []))
    if has_approved_text and "G3" in rg.get("when_data", []):
        req.add("G3")
    if has_banned_terms and "G4" in rg.get("when_data", []):
        req.add("G4")
    if judges_real:
        req |= set(rg.get("when_judges_real", []))
    return req


def decide(*, gates: list[dict], required: set[str], scores: dict, layers: dict, n_real_judges: int,
           disagreements: list, confidence: float, th: dict) -> dict:
    """`scores`: điểm dùng cho quy tắc (điểm mẫu KHÔNG được đưa vào đây; chỉ điểm đo thật)."""
    by_id = {g["id"]: g for g in gates}
    req_gates = [by_id.get(gid, {"id": gid, "status": "not_measured"}) for gid in sorted(required)]
    rank = rank_score(scores, th)

    def result(decision: str, reasons: list[str]) -> dict:
        return {"decision": decision, "decision_reason": "; ".join(reasons), "rank_score": rank, "required_gates": sorted(required)}

    # 1. NOT READY
    reasons = [f"{g['id']} fail" + (f": {g['note']}" if g.get("note") else "") for g in req_gates if g["status"] == "fail"]
    for c, mx in th["not_ready_max"].items():
        s = scores.get(c)
        if s is not None and s <= mx:
            reasons.append(f"{c}={s:g} <= {mx}")
    if reasons:
        return result("NOT READY", reasons)

    # 2. REVIEW (không chắc thì REVIEW, không bao giờ mặc định READY)
    reasons = [f"{g['id']} {g['status']}" + (f": {g['note']}" if g.get("note") else "")
               for g in req_gates if g["status"] in ("uncertain", "not_measured")]
    mock_layers = [k for k, v in layers.items() if v == "mock"]
    if mock_layers:
        reasons.append("tầng chạy dữ liệu mẫu: " + ", ".join(mock_layers))
    if n_real_judges < 2:
        reasons.append(f"chỉ có {n_real_judges} model chấm thật (cần 2)")
    for d in disagreements:
        reasons.append(f"{d['criterion']}: hai model lệch nhau {d['values']}")
    if reasons:
        return result("REVIEW", reasons)

    # 3. READY
    floors = th["floors"]
    unmet = []
    if any(g["status"] != "pass" for g in req_gates):
        unmet.append("có cổng bắt buộc chưa pass")
    for c, fl in floors.items():
        s = scores.get(c)
        if s is None or s < fl:
            unmet.append(f"{c}={'trống' if s is None else f'{s:g}'} < sàn {fl}")
    if confidence < float(th["confidence_min_ready"]):
        unmet.append(f"độ tin cậy {confidence:.2f} < {th['confidence_min_ready']}")
    if rank is None or rank < float(th["rank_min_ready"]):
        unmet.append(f"điểm xếp hạng {rank if rank is not None else 'trống'} < {th['rank_min_ready']}")
    if not unmet:
        return result("READY", ["mọi cổng bắt buộc pass, điểm đạt sàn, hai model đồng thuận"])

    # 4. Còn lại
    return result("REVIEW", unmet)
