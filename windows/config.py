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

# Explicit (connect_timeout, read_timeout) tuples in seconds.
SUPABASE_TIMEOUT = (5.0, 10.0)
LAN_PROBE_TIMEOUT = (1.5, 1.5)
VM_STATUS_TIMEOUT = (4.0, 8.0)
SESSION_GRANT_TIMEOUT = (4.0, 8.0)
RELEASE_TIMEOUT = (3.0, 5.0)

# Legacy scalar aliases kept for backwards compatibility.
PROBE_TIMEOUT_SECONDS = LAN_PROBE_TIMEOUT[0]
HTTP_TIMEOUT_SECONDS = SUPABASE_TIMEOUT[1]


@dataclass(frozen=True)
class AppConfig:
    supabase_url: str
    supabase_anon_key: str
    config_source: str = "missing"
    default_rdp_username: str = DEFAULT_RDP_USERNAME
    heartbeat_interval_seconds: int = HEARTBEAT_INTERVAL_SECONDS
    probe_timeout: tuple[float, float] = LAN_PROBE_TIMEOUT
    supabase_timeout: tuple[float, float] = SUPABASE_TIMEOUT
    vm_status_timeout: tuple[float, float] = VM_STATUS_TIMEOUT
    session_grant_timeout: tuple[float, float] = SESSION_GRANT_TIMEOUT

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

    env_url = (
        os.environ.get("MOBIDESK_SUPABASE_URL")
        or os.environ.get("SUPABASE_URL")
        or ""
    ).strip()
    env_key = (
        os.environ.get("MOBIDESK_SUPABASE_ANON_KEY")
        or os.environ.get("SUPABASE_PUBLISHABLE_KEY")
        or os.environ.get("SUPABASE_ANON_KEY")
        or ""
    ).strip()

    url = (env_url or build_url).rstrip("/")
    anon_key = env_key or build_key

    if env_url and env_key:
        source = "env"
    elif build_url and build_key:
        source = "_build_config"
    elif url and anon_key:
        source = "mixed(env+_build_config)"
    else:
        source = "missing"

    return AppConfig(
        supabase_url=url,
        supabase_anon_key=anon_key,
        config_source=source,
    )
