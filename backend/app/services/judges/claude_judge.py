"""Gọi Claude (Anthropic SDK) chấm khung hình."""
from __future__ import annotations

import base64

import anthropic

from . import JudgeError

# Model hỗ trợ tham số fallbacks phía máy chủ khi bị từ chối vì chính sách an toàn.
_FALLBACK_MODELS = {"claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5"}


def call(system: str, parts: list[tuple[str, object]], model: str, effort: str | None) -> tuple[str, str]:
    client = anthropic.Anthropic(timeout=180.0, max_retries=2)  # đọc ANTHROPIC_API_KEY từ môi trường
    content = []
    for kind, val in parts:
        if kind == "text":
            content.append({"type": "text", "text": val})
        else:
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                        "data": base64.standard_b64encode(val).decode("ascii")}})
    kwargs = dict(model=model, max_tokens=16000, system=system, messages=[{"role": "user", "content": content}])
    if effort:
        kwargs["output_config"] = {"effort": effort}
    try:
        if model in _FALLBACK_MODELS:
            resp = client.beta.messages.create(**kwargs, betas=["server-side-fallback-2026-07-01"], fallbacks="default")
        else:
            resp = client.messages.create(**kwargs)
    except anthropic.AuthenticationError as e:
        raise JudgeError("Claude: khóa API không hợp lệ") from e
    except anthropic.RateLimitError as e:
        raise JudgeError("Claude: hết hạn mức (rate limit)") from e
    except anthropic.APIStatusError as e:
        raise JudgeError(f"Claude: lỗi API {e.status_code}: {getattr(e, 'message', '')[:200]}") from e
    except anthropic.APIConnectionError as e:
        raise JudgeError("Claude: lỗi kết nối hoặc quá thời gian") from e
    if resp.stop_reason == "refusal":
        raise JudgeError("Claude: từ chối trả lời (refusal)")
    if resp.stop_reason == "max_tokens":
        raise JudgeError("Claude: đầu ra bị cắt (max_tokens)")
    text = "".join(b.text for b in resp.content if b.type == "text")
    return text, resp.model
