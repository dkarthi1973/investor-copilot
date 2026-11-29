"""Central configuration. Everything comes from env vars (.env) with safe defaults."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> dict[str, str]:
    """Load .env into the environment (existing variables win) and return what the file holds."""
    values: dict[str, str] = {}
    env = ROOT / ".env"
    if not env.exists():
        return values
    # utf-8-sig: PowerShell 5.1 `Set-Content -Encoding utf8` writes a BOM
    for line in env.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip()
        if v[:1] in ('"', "'"):
            v = v[1:].split(v[0], 1)[0]          # quoted value: keep '#' inside quotes
        else:
            v = v.split(" #", 1)[0].strip()      # unquoted: drop inline comment
        values[k.strip()] = v
        os.environ.setdefault(k.strip(), v)
    return values


_DOTENV = _load_dotenv()

# Accepted names for the Claude API key, in order of preference
_API_KEY_NAMES = ("ANTHROPIC_API_KEY", "ANTHROPIC_KEY")


def _anthropic_key() -> str | None:
    """The key in .env wins over a Windows variable, so a stale system value cannot override it."""
    for source in (_DOTENV, os.environ):
        for name in _API_KEY_NAMES:
            if source.get(name):
                return source[name]
    return None


class Settings:
    db_path: Path = Path(os.getenv("INVESTOR_DB", ROOT / "data" / "investor.db"))
    output_dir: Path = Path(os.getenv("INVESTOR_OUTPUT", ROOT / "data" / "output"))
    screener_user: str | None = os.getenv("SCREENER_USERNAME")
    screener_password: str | None = os.getenv("SCREENER_PASSWORD")
    screener_delay_s: float = float(os.getenv("SCREENER_DELAY_S", "2.5"))
    cache_ttl_hours: int = int(os.getenv("CACHE_TTL_HOURS", "24"))
    anthropic_api_key: str | None = _anthropic_key()
    claude_model: str =os.getenv("CLAUDE_MODEL", "claude-opus-5-5")
    llm_timeout_s: float = float(os.getenv("LLM_TIMEOUT_S", "120"))
    webhook_token: str = os.getenv("WEBHOOK_TOKEN", "change-me")
    http_timeout_s: float = float(os.getenv("HTTP_TIMEOUT_S", "20"))


settings = Settings()
settings.output_dir.mkdir(parents=True, exist_ok=True)
settings.db_path.parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def rules() -> dict:
    return yaml.safe_load((ROOT / "config" / "rules.yaml").read_text(encoding="utf-8"))


@lru_cache
def symbol_map() -> dict:
    p = ROOT / "config" / "symbol_map.yaml"
    if not p.exists():
        return {}
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}
