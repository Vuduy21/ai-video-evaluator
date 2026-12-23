"""Đọc biến môi trường và tệp cấu hình. Đọc lại mỗi lần gọi để test đổi được env."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = APP_DIR.parent
CONFIG_DIR = APP_DIR / "config"
PROMPTS_DIR = APP_DIR / "prompts"
FIXTURES_DIR = BACKEND_DIR / "tests" / "fixtures"

load_dotenv(BACKEND_DIR / ".env")

RUBRIC_VERSION = "v1.1"
PROMPT_VERSION = "judge_v1"


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def storage_dir() -> Path:
    p = Path(os.getenv("STORAGE_DIR") or (BACKEND_DIR / "storage"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def max_upload_bytes() -> int:
    return int(float(os.getenv("MAX_UPLOAD_MB", "200")) * 1024 * 1024)


def judge_mock_forced() -> bool:
    return _bool("JUDGE_MOCK", False)


def anthropic_key() -> str:
    return os.getenv("ANTHROPIC_API_KEY", "").strip()


def openai_key() -> str:
    return os.getenv("OPENAI_API_KEY", "").strip()


def anthropic_model() -> str:
    return os.getenv("ANTHROPIC_MODEL", "").strip() or "claude-opus-5-5"


def anthropic_effort() -> str:
    return os.getenv("ANTHROPIC_EFFORT", "medium").strip()


def openai_model() -> str:
    return os.getenv("OPENAI_MODEL", "").strip()


@lru_cache(maxsize=1)
def _thresholds_cached(mtime: float) -> dict:
    with open(CONFIG_DIR / "thresholds.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def thresholds() -> dict:
    path = CONFIG_DIR / "thresholds.yaml"
    return _thresholds_cached(path.stat().st_mtime)


def banned_terms() -> list[str]:
    path = CONFIG_DIR / "banned_terms.txt"
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(line)
    return out


def judge_prompt() -> str:
    return (PROMPTS_DIR / f"{PROMPT_VERSION}.md").read_text(encoding="utf-8")
