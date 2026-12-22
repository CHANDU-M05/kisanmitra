"""
telegram_bot/config.py — Bot configuration loaded from environment / .env

Reads from the same root-level .env used by the FastAPI backend, so you
only maintain one secrets file.
"""
from __future__ import annotations
import os
from pathlib import Path

from dotenv import load_dotenv

# Load the project-root .env (two levels up from this file)
_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(_ENV_FILE, override=False)


def _require(key: str) -> str:
    val = os.getenv(key, "").strip()
    if not val:
        raise EnvironmentError(
            f"Required env var {key!r} is not set. "
            f"Add it to your .env file:\n  {key}=<value>"
        )
    return val


# Telegram Bot token from @BotFather
TELEGRAM_BOT_TOKEN: str = _require("TELEGRAM_BOT_TOKEN")

# Redis URL for FSM state persistence (survives restarts)
# Default: local Redis, DB 1 (DB 0 is used by the main app if any)
REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/1")

# KisanMitra FastAPI backend URL — the bot ONLY calls this, never imports ML code.
# Default to 127.0.0.1:$PORT so Render webhook deployments hit the local Uvicorn
# socket directly instead of hardcoding :8000 or bouncing through external HTTPS.
_DEFAULT_PORT: str = os.getenv("PORT", "8000").strip() or "8000"
BACKEND_URL: str = os.getenv("BACKEND_URL", f"http://127.0.0.1:{_DEFAULT_PORT}")

# Timeout for backend HTTP calls (seconds)
BACKEND_TIMEOUT: float = float(os.getenv("BACKEND_TIMEOUT", "45.0"))

# Webhook mode vs long-polling. Set TELEGRAM_WEBHOOK_URL in production.
WEBHOOK_URL: str = os.getenv("TELEGRAM_WEBHOOK_URL", "")
WEBHOOK_SECRET: str = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")

# Shared internal secret for bot-to-backend API authentication
# No default: the previous fallback was a value committed to this repository,
# so any reader of the source could authenticate to the backend as the bot.
INTERNAL_SECRET: str = _require("SECRET_KEY")

try:
    # Same leak check the API applies; the bot is also deployable standalone.
    from backend.core.config import is_known_compromised_secret
except Exception:  # pragma: no cover - standalone bot install
    def is_known_compromised_secret(value: str) -> bool:  # noqa: F811
        return False

if is_known_compromised_secret(INTERNAL_SECRET):
    raise RuntimeError(
        "SECRET_KEY is byte-identical to a credential this repository published. "
        "Rotate it before starting the bot — see the credential rotation section "
        "of the hardening report."
    )
