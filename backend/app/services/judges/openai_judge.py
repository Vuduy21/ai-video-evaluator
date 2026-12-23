"""Gọi model OpenAI (Chat Completions, đầu vào ảnh) chấm khung hình."""
from __future__ import annotations

import base64

import openai

from . import JudgeError


def call(system: str, parts: list[tuple[str, object]], model: str) -> tuple[str, str]:
    if not model:
        raise JudgeError("OpenAI: chưa đặt OPENAI_MODEL trong .env")
    client = openai.OpenAI(timeout=180.0, max_retries=2)  # đọc OPENAI_API_KEY từ môi trường
    content = []
    for kind, val in parts:
        if kind == "text":
            content.append({"type": "text", "text": val})
        else:
            b64 = base64.standard_b64encode(val).decode("ascii")
            content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": content}],
            response_format={"type": "json_object"},
        )
    except openai.AuthenticationError as e:
        raise JudgeError("OpenAI: khóa API không hợp lệ") from e
    except openai.RateLimitError as e:
        raise JudgeError("OpenAI: hết hạn mức (rate limit)") from e
    except openai.APIStatusError as e:
        raise JudgeError(f"OpenAI: lỗi API {e.status_code}") from e
    except openai.APIConnectionError as e:
        raise JudgeError("OpenAI: lỗi kết nối hoặc quá thời gian") from e
    choice = resp.choices[0]
    if choice.finish_reason == "length":
        raise JudgeError("OpenAI: đầu ra bị cắt")
    return choice.message.content or "", resp.model
