"""Broker endpoint resolver mirroring BrokerEndpointResolver.kt & ConnectPolicy.kt.

Probes `${lan_url}/health` (2s timeout). If HTTP 200, routes over LAN Direct.
Otherwise falls back to the Cloudflare Tunnel hostname URL (or fallback URL).
"""

from __future__ import annotations

from typing import Callable, Optional

import requests

from models import ResolvedBrokerEndpoint

DEFAULT_PROBE_TIMEOUT_SECONDS = 2.0


def normalize_http_url(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    trimmed = raw.strip()
    if trimmed.startswith("http://") or trimmed.startswith("https://"):
        return trimmed.rstrip("/")
    return None


def probe_health(base_url: str, timeout_seconds: float = DEFAULT_PROBE_TIMEOUT_SECONDS) -> bool:
    normalized = normalize_http_url(base_url)
    if not normalized:
        return False
    health_url = f"{normalized}/health"
    try:
        resp = requests.get(
            health_url,
            timeout=timeout_seconds,
            allow_redirects=False,
            headers={"Accept": "application/json"},
        )
        return resp.status_code == 200
    except Exception:
        return False


def resolve_broker_endpoint(
    lan_url: Optional[str],
    tunnel_url: Optional[str],
    fallback_url: str,
    *,
    timeout_seconds: float = DEFAULT_PROBE_TIMEOUT_SECONDS,
    health_probe: Optional[Callable[[str], bool]] = None,
) -> ResolvedBrokerEndpoint:
    normalized_lan = normalize_http_url(lan_url)
    normalized_tunnel = normalize_http_url(tunnel_url)
    normalized_fallback = normalize_http_url(fallback_url) or fallback_url.strip().rstrip("/")

    probe = health_probe if health_probe is not None else (lambda u: probe_health(u, timeout_seconds))

    if normalized_lan:
        try:
            if probe(normalized_lan):
                return ResolvedBrokerEndpoint(base_url=normalized_lan, is_lan_direct=True)
        except Exception:
            pass

    fallback = normalized_tunnel or normalized_fallback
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
