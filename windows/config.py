"""Runtime and build-time configuration loader for MobiDesk Windows client.

No secrets are hardcoded here. Values are resolved in order:
1. Environment variables: MOBIDESK_SUPABASE_URL / SUPABASE_URL,
   MOBIDESK_SUPABASE_ANON_KEY / SUPABASE_PUBLISHABLE_KEY / SUPABASE_ANON_KEY.
2. Optional build-time generated module `_build_config.py` (created by CI).
"""

from __future__ import annotations

import os
from dataclasses import dataclass

APP_NAME = "MobiDesk"
APP_TAGLINE = "CLOUD WORKSPACE"
APP_VERSION = "0.8.0"
DEFAULT_RDP_USERNAME = r".\demo_student"
HEARTBEAT_INTERVAL_SECONDS = 60
PROBE_TIMEOUT_SECONDS = 2.0
HTTP_TIMEOUT_SECONDS = 8.0


@dataclass(frozen=True)
class AppConfig:
    supabase_url: str
    supabase_anon_key: str
    default_rdp_username: str = DEFAULT_RDP_USERNAME
    heartbeat_interval_seconds: int = HEARTBEAT_INTERVAL_SECONDS
    probe_timeout_seconds: float = PROBE_TIMEOUT_SECONDS

    @property
    def is_configured(self) -> bool:
        return bool(
            self.supabase_url.startswith(("http://", "https://"))
            and self.supabase_anon_key
        )


def _load_build_config() -> tuple[str, str]:
    try:
        from . import _build_config  # type: ignore[import-not-found]
    except Exception:
        try:
            import _build_config  # type: ignore[import-not-found]
        except Exception:
            return "", ""
    url = str(getattr(_build_config, "SUPABASE_URL", "") or "").strip()
    key = str(getattr(_build_config, "SUPABASE_ANON_KEY", "") or "").strip()
    return url, key


def load_config() -> AppConfig:
    build_url, build_key = _load_build_config()

    url = (
        os.environ.get("MOBIDESK_SUPABASE_URL")
        or os.environ.get("SUPABASE_URL")
        or build_url
        or ""
    ).strip().rstrip("/")

    anon_key = (
        os.environ.get("MOBIDESK_SUPABASE_ANON_KEY")
        or os.environ.get("SUPABASE_PUBLISHABLE_KEY")
        or os.environ.get("SUPABASE_ANON_KEY")
        or build_key
        or ""
    ).strip()

    return AppConfig(
        supabase_url=url,
        supabase_anon_key=anon_key,
    )
