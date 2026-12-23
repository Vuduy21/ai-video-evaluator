"""Bảng ca kiểm thử bộ quyết định (tài liệu mục 4.4, bước 7: ít nhất 10 ca)."""
import pytest

from app.config import settings
from app.services.decision_engine import decide, rank_score, ready_score, required_gate_ids

TH = settings.thresholds()
GOOD = {"C01": 5, "C02": 4, "C03": 4, "C04": 4, "C05": 5, "C06": 4}
REAL = {"gates": "real", "ocr": "real", "motion": "real", "judges": "real"}


def gates(**st):
    base = {g: "pass" for g in ("G1", "G2", "G3", "G4", "G5", "G6", "G7")}
    base.update(st)
    return [{"id": k, "status": v} for k, v in base.items()]


def run(*, g=None, scores=None, layers=None, n=2, dis=None, conf=1.0, req=("G1", "G2", "G5", "G6", "G7")):
    return decide(gates=g or gates(), required=set(req), scores=scores or GOOD, layers=layers or REAL,
                  n_real_judges=n, disagreements=dis or [], judge_agreement=conf, th=TH)["decision"]


CASES = [
    ("mọi thứ tốt, hai model đồng thuận", {}, "READY"),
    ("G1 fail", {"g": gates(G1="fail")}, "NOT READY"),
    ("G2 fail", {"g": gates(G2="fail")}, "NOT READY"),
    ("C01 = 2", {"scores": {**GOOD, "C01": 2}}, "NOT READY"),
    ("C05 = 2 (đo chuyển động)", {"scores": {**GOOD, "C05": 2}}, "NOT READY"),
    ("C03 = 1", {"scores": {**GOOD, "C03": 1}}, "NOT READY"),
    ("C03 = 2 không phải NOT READY", {"scores": {**GOOD, "C03": 2}}, "REVIEW"),
    ("G6 uncertain bắt buộc", {"g": gates(G6="uncertain")}, "REVIEW"),
    ("G3 not_measured khi bắt buộc", {"g": gates(G3="not_measured"), "req": ("G1", "G2", "G3")}, "REVIEW"),
    ("G3 not_measured nhưng không bắt buộc", {"g": gates(G3="not_measured"), "req": ("G1", "G2")}, "READY"),
    ("tầng mẫu không bao giờ READY", {"layers": {**REAL, "judges": "mock"}}, "REVIEW"),
    ("một model thật không READY", {"n": 1, "conf": 0.5}, "REVIEW"),
    ("hai model lệch > 1", {"dis": [{"criterion": "C02", "values": {"claude": 5, "openai": 2}}]}, "REVIEW"),
    ("C01 = 3 dưới sàn", {"scores": {**GOOD, "C01": 3}}, "REVIEW"),
    ("đồng thuận model thấp", {"conf": 0.6}, "REVIEW"),
    ("C06 = 1 không chặn READY (chỉ tư vấn)", {"scores": {"C01": 4, "C02": 4, "C03": 3, "C04": 3, "C05": 4, "C06": 1}}, "READY"),
    ("thiếu C06 không chặn READY", {"scores": {**GOOD, "C06": None}}, "READY"),
    ("thiếu điểm C04", {"scores": {**GOOD, "C04": None}}, "REVIEW"),
    ("NOT READY thắng REVIEW", {"g": gates(G2="fail", G6="uncertain"), "layers": {**REAL, "judges": "mock"}}, "NOT READY"),
]


@pytest.mark.parametrize("name,kw,expected", CASES, ids=[c[0] for c in CASES])
def test_decision_table(name, kw, expected):
    assert run(**kw) == expected


def test_rank_score_formula():
    assert rank_score({c: 5 for c in GOOD}, TH) == 100.0
    assert rank_score({"C01": 4, "C02": 3, "C03": 4, "C04": 4, "C05": 4, "C06": 3}, TH) == pytest.approx(74.0)
    assert rank_score({**GOOD, "C06": None}, TH) is None


def test_ready_score_excludes_c06():
    s = {"C01": 4, "C02": 4, "C03": 3, "C04": 3, "C05": 4}
    assert ready_score({**s, "C06": 1}, TH) == ready_score({**s, "C06": 5}, TH) == ready_score(s, TH) == pytest.approx(73.3)
    assert ready_score({c: 5 for c in GOOD}, TH) == 100.0


def test_ready_score_threshold_blocks_ready():
    th = {**TH, "ready_score_min": 90}
    out = decide(gates=gates(), required={"G1", "G2"}, scores=GOOD, layers=REAL, n_real_judges=2,
                 disagreements=[], judge_agreement=1.0, th=th)
    assert out["decision"] == "REVIEW" and "C01–C05" in out["decision_reason"]


def test_required_gates():
    assert required_gate_ids(TH, has_approved_text=False, has_banned_terms=False, judges_real=False) == {"G1", "G2"}
    assert required_gate_ids(TH, has_approved_text=True, has_banned_terms=True, judges_real=True) == {
        "G1", "G2", "G3", "G4", "G5", "G6", "G7"}
