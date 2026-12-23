"""Mô hình dữ liệu (Pydantic): brief, yêu cầu đánh giá, đầu ra model chấm."""
from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

GateStatus = Literal["pass", "fail", "uncertain", "not_measured"]
Severity = Literal["critical", "major", "minor"]  # critical: tự nó đủ chặn phát hành
CRITERIA = ("C01", "C02", "C03", "C04", "C05", "C06")
JUDGE_GATES = ("G5", "G6", "G7")

# Sáu nhóm tiêu chí theo đặc tả v1.1 mục 3.1.
CRITERION_CATEGORY = {
    "C01": "brand_identity",               # Nhận diện thương hiệu — sàn 4
    "C02": "product_accuracy",             # Độ chính xác sản phẩm — sàn 4
    "C03": "visual_quality",               # Chất lượng hình ảnh — sàn 3
    "C04": "content_message",              # Nội dung và thông điệp — sàn 3
    "C05": "motion",                       # Nhất quán theo thời gian và chuyển động — sàn 4
    "C06": "communication_effectiveness",  # Hiệu quả truyền thông — chỉ tư vấn, không vào quyết định
}
ADVISORY_CRITERIA = ("C06",)


class Brief(BaseModel):
    model_config = ConfigDict(extra="allow")

    aspect_ratio: str
    duration_seconds: float = Field(gt=0)
    duration_tolerance_seconds: Optional[float] = Field(default=None, ge=0)
    min_resolution: Optional[list[int]] = None  # [rộng, cao]
    approved_text: Optional[list[str]] = None
    has_audio: Optional[bool] = None
    product_name: Optional[str] = None
    message: Optional[str] = None
    allow_static: bool = False
    agent_version: Optional[str] = None  # phiên bản playbook/agent đã tạo video (ghi vào phản hồi mục 7.3)

    @field_validator("aspect_ratio")
    @classmethod
    def _ratio(cls, v: str) -> str:
        if not re.fullmatch(r"\s*\d+\s*:\s*\d+\s*", v) or any(int(x) == 0 for x in v.split(":")):
            raise ValueError("aspect_ratio phải có dạng 'W:H', ví dụ '9:16'")
        return v.replace(" ", "")

    @field_validator("min_resolution")
    @classmethod
    def _res(cls, v):
        if v is not None and (len(v) != 2 or any(x <= 0 for x in v)):
            raise ValueError("min_resolution phải là [rộng, cao] dương")
        return v


class EvaluateRequest(BaseModel):
    video_id: str
    judges: list[Literal["claude", "openai"]] = ["claude", "openai"]
    mock: bool = False  # ép chạy điểm mẫu cho lần này


# ---- Hợp đồng đầu ra model chấm (tài liệu mục 5.2) ----
class JudgeGate(BaseModel):
    status: GateStatus
    evidence_frame: Optional[str] = None


class JudgeIssue(BaseModel):
    criterion: Optional[str] = None
    category: str
    severity: Severity
    evidence_frame: str
    description: str

    @field_validator("severity", mode="before")
    @classmethod
    def _legacy_severity(cls, v):
        # Model đôi khi trả thang cũ; quy đổi thay vì bỏ cả kết quả.
        return {"high": "critical", "medium": "major", "low": "minor"}.get(str(v).lower(), v)


class JudgeOutput(BaseModel):
    scores: dict[str, int]
    gates: dict[str, JudgeGate]
    issues: list[JudgeIssue] = []

    @field_validator("scores")
    @classmethod
    def _scores(cls, v: dict[str, int]):
        missing = [c for c in CRITERIA if c not in v]
        if missing:
            raise ValueError(f"thiếu điểm: {missing}")
        for c in CRITERIA:
            if not 1 <= int(v[c]) <= 5:
                raise ValueError(f"{c} ngoài thang 1-5")
        return {c: int(v[c]) for c in CRITERIA}

    @field_validator("gates")
    @classmethod
    def _gates(cls, v):
        missing = [g for g in JUDGE_GATES if g not in v]
        if missing:
            raise ValueError(f"thiếu cổng: {missing}")
        return {g: v[g] for g in JUDGE_GATES}
