"""Broker endpoint resolver mirroring BrokerEndpointResolver.kt & ConnectPolicy.kt.

Probes `${lan_url}/health` (1.5s connect / 1.5s read timeout). If HTTP 200, routes
over LAN Direct. Otherwise falls back to the Cloudflare Tunnel hostname URL.
"""

from __future__ import annotations

import time
from typing import Callable, Optional, Tuple, Union

from config import LAN_PROBE_TIMEOUT
from http_utils import make_http_session
from logger import get_logger
from models import ResolvedBrokerEndpoint

TimeoutType = Union[float, Tuple[float, float]]
DEFAULT_PROBE_TIMEOUT: TimeoutType = LAN_PROBE_TIMEOUT


def normalize_http_url(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    trimmed = raw.strip()
    if trimmed.startswith("http://") or trimmed.startswith("https://"):
        return trimmed.rstrip("/")
    return None


def probe_health(base_url: str, timeout: TimeoutType = DEFAULT_PROBE_TIMEOUT) -> bool:
    log = get_logger()
    normalized = normalize_http_url(base_url)
    if not normalized:
        return False
    health_url = f"{normalized}/health"
    t0 = time.monotonic()
    session = make_http_session()
    try:
        resp = session.get(
            health_url,
            timeout=timeout,
            allow_redirects=False,
            headers={"Accept": "application/json"},
        )
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        ok = resp.status_code == 200
        log.info("LAN health probe %s -> HTTP %s (%d ms)", health_url, resp.status_code, elapsed_ms)
        return ok
    except Exception as exc:
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        log.info("LAN health probe %s failed: %s (%d ms)", health_url, type(exc).__name__, elapsed_ms)
        return False
    finally:
        session.close()


def resolve_broker_endpoint(
    lan_url: Optional[str],
    tunnel_url: Optional[str],
    fallback_url: str,
    *,
    timeout_seconds: TimeoutType = DEFAULT_PROBE_TIMEOUT,
    health_probe: Optional[Callable[[str], bool]] = None,
) -> ResolvedBrokerEndpoint:
    log = get_logger()
    normalized_lan = normalize_http_url(lan_url)
    normalized_tunnel = normalize_http_url(tunnel_url)
    normalized_fallback = normalize_http_url(fallback_url) or fallback_url.strip().rstrip("/")

    probe = health_probe if health_probe is not None else (lambda u: probe_health(u, timeout_seconds))

    if normalized_lan:
        try:
            if probe(normalized_lan):
                log.info("Endpoint resolved: LAN Direct (%s)", normalized_lan)
                return ResolvedBrokerEndpoint(base_url=normalized_lan, is_lan_direct=True)
        except Exception as exc:
            log.info("LAN probe raised unexpected error: %s", type(exc).__name__)

    fallback = normalized_tunnel or normalized_fallback
    log.info("Endpoint resolved: Cloudflare Tunnel / fallback (%s)", fallback)
    return ResolvedBrokerEndpoint(base_url=fallback, is_lan_direct=False)


def build_ws_relay_url(base_url: str, relay_path: str = "/v1/rdp") -> str:
    clean_base = base_url.strip().rstrip("/")
    clean_path = relay_path.strip() or "/v1/rdp"
    if not clean_path.startswith("/"):
        clean_path = f"/{clean_path}"

    if clean_base.startswith("https://"):
        return "wss://" + clean_base[len("https://"):] + clean_path
    if clean_base.startswith("http://"):
        return "ws://" + clean_base[len("http://"):] + clean_path
    if clean_base.startswith(("wss://", "ws://")):
        return clean_base + clean_path
    return f"wss://{clean_base}{clean_path}"


def is_tag_matching(
    expected_tag: Optional[str],
    candidate_tag: Optional[str],
    display_label: Optional[str] = None,
) -> bool:
    if not expected_tag or not candidate_tag:
        return False
    if candidate_tag == expected_tag:
        return True
    if display_label and display_label.strip():
        label = display_label.strip()
        if candidate_tag in (f"asg_tag_{label}", label):
            return True
        if expected_tag in (f"asg_tag_{label}", label):
            return True
    return False
