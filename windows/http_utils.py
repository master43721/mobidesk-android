"""Hardened HTTP session factory for MobiDesk Windows client.

Avoids Windows system/WPAD proxy stalls (trust_env=False), disables silent
urllib3 retries (max_retries=0), and pins TLS verification to certifi's CA bundle
when available inside PyInstaller --onefile builds.
"""

from __future__ import annotations

import os
from typing import Optional

import requests
from requests.adapters import HTTPAdapter


def get_ca_bundle_path() -> Optional[str]:
    try:
        import certifi
        path = certifi.where()
        if path and os.path.isfile(path):
            return path
    except Exception:
        pass
    return None


def make_http_session() -> requests.Session:
    session = requests.Session()
    # Ignore slow/broken Windows registry/WPAD proxy settings and .netrc lookups.
    session.trust_env = False

    # Disable hidden retries so timeouts fail fast and surface clearly in the UI.
    adapter = HTTPAdapter(max_retries=0)
    session.mount("https://", adapter)
    session.mount("http://", adapter)

    ca_bundle = get_ca_bundle_path()
    if ca_bundle is not None:
        session.verify = ca_bundle
    return session


def describe_requests_error(exc: BaseException, label: str) -> str:
    """Return a concise, user-friendly error message with root-cause hint."""
    if isinstance(exc, requests.ConnectTimeout):
        return f"{label} timed out while connecting. Check your network and try again."
    if isinstance(exc, requests.ReadTimeout):
        return f"{label} timed out waiting for a response. Please try again."
    if isinstance(exc, requests.Timeout):
        return f"{label} timed out. Check your connection and try again."
    if isinstance(exc, requests.exceptions.SSLError):
        return f"Secure TLS connection failed during {label.lower()} (certificate error)."
    if isinstance(exc, requests.exceptions.ProxyError):
        return f"Network proxy error during {label.lower()}."
    if isinstance(exc, requests.ConnectionError):
        return f"Could not reach {label.lower()}. Check your internet connection."
    return f"{label} failed ({type(exc).__name__}). Please try again."
