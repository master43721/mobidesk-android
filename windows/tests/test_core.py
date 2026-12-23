"""Offline unit tests for MobiDesk Windows core modules (no Qt required)."""

from __future__ import annotations

import asyncio
import json
import os
import socket
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

WINDOWS_DIR = Path(__file__).resolve().parents[1]
if str(WINDOWS_DIR) not in sys.path:
    sys.path.insert(0, str(WINDOWS_DIR))

from api_client import MobiDeskApiClient
from config import load_config
from endpoint_resolver import (
    build_ws_relay_url,
    is_tag_matching,
    normalize_http_url,
    resolve_broker_endpoint,
)
from models import (
    ApiError,
    RdpTransport,
    VmLifecycle,
    WorkspaceStateKind,
)
from rdp_launcher import build_rdp_content
from http_utils import describe_requests_error, make_http_session
from logger import _redact
import requests


class _MockServerHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002
        return

    def _send_json(self, code: int, payload, headers: dict | None = None) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):  # noqa: N802
        if self.path == "/health":
            self._send_json(200, {"status": "ok"})
        elif self.path.startswith("/rest/v1/students"):
            assert self.headers.get("Authorization") == "Bearer jwt-abc"
            assert self.headers.get("apikey") == "anon-123"
            self._send_json(200, [{"id": "u-1", "name": "Ada", "college": "CS Lab"}])
        elif self.path == "/v1/vm-status":
            assert self.headers.get("Authorization") == "Bearer jwt-abc"
            self._send_json(
                200,
                {
                    "assignmentTag": "asg_tag_vm-1",
                    "lifecycle": "RUNNING",
                    "rdpTransport": "RDP_NEGOTIATION_OK",
                    "staleAfterSeconds": 15,
                    "requestId": "req-1",
                },
            )
        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or "0")
        body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        if self.path == "/auth/v1/token?grant_type=password":
            if body.get("password") == "good":
                self._send_json(
                    200,
                    {
                        "access_token": "jwt-abc",
                        "refresh_token": "ref-xyz",
                        "user": {"id": "u-1", "email": body.get("email")},
                    },
                )
            else:
                self._send_json(400, {"error": "invalid_grant", "error_description": "Invalid login credentials"})
        elif self.path == "/rest/v1/rpc/claim_vm":
            if getattr(self.server, "pool_busy", False):
                self._send_json(200, [])
            else:
                self._send_json(
                    200,
                    [
                        {
                            "id": "vm-1",
                            "name": "win-01",
                            "hostname": "https://tunnel.example.com",
                            "lan_url": getattr(self.server, "lan_url", None),
                            "broker_port": 8080,
                            "status": "claimed",
                        }
                    ],
                )
        elif self.path == "/rest/v1/rpc/heartbeat_vm":
            assert body == {"p_vm_id": "vm-1"}
            self._send_json(200, True)
        elif self.path == "/rest/v1/rpc/release_vm":
            assert body == {"p_vm_id": "vm-1"}
            self._send_json(200, True)
        elif self.path == "/v1/session-grants":
            assert body == {}
            assert self.headers.get("Authorization") == "Bearer jwt-abc"
            self._send_json(
                200,
                {
                    "grant": "grant-once-123",
                    "expiresAt": "2026-12-23T02:25:00Z",
                    "relayPath": "/v1/rdp",
                    "rdpCertificate": {
                        "mode": "LEAF_X509_DER_SHA256",
                        "fingerprintSha256": "a" * 64,
                    },
                    "requestId": "req-grant-1",
                },
            )
        else:
            self._send_json(404, {"error": "not found"})


class TestConfig(unittest.TestCase):
    def test_load_config_from_mobidesk_env(self):
        env = {
            "MOBIDESK_SUPABASE_URL": "https://example.supabase.co/",
            "MOBIDESK_SUPABASE_ANON_KEY": "pub-key-xyz",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = load_config()
        self.assertTrue(cfg.is_configured)
        self.assertEqual(cfg.supabase_url, "https://example.supabase.co")
        self.assertEqual(cfg.supabase_anon_key, "pub-key-xyz")

    def test_load_config_missing(self):
        with patch.dict(os.environ, {}, clear=True):
            with patch("config._load_build_config", return_value=("", "")):
                cfg = load_config()
        self.assertFalse(cfg.is_configured)


class TestEndpointResolver(unittest.TestCase):
    def test_normalize_http_url(self):
        self.assertEqual(normalize_http_url("http://192.168.1.10:8080/"), "http://192.168.1.10:8080")
        self.assertEqual(normalize_http_url("https://a.trycloudflare.com/"), "https://a.trycloudflare.com")
        self.assertIsNone(normalize_http_url("ftp://bad"))
        self.assertIsNone(normalize_http_url(""))
        self.assertIsNone(normalize_http_url(None))

    def test_prefers_lan_when_healthy(self):
        res = resolve_broker_endpoint(
            lan_url="http://192.168.1.50:8080/",
            tunnel_url="https://lab.trycloudflare.com",
            fallback_url="https://fallback.example.com",
            health_probe=lambda url: url == "http://192.168.1.50:8080",
        )
        self.assertTrue(res.is_lan_direct)
        self.assertEqual(res.base_url, "http://192.168.1.50:8080")
        self.assertEqual(res.transport_label, "LAN Direct")

    def test_falls_back_to_tunnel_when_lan_unhealthy(self):
        res = resolve_broker_endpoint(
            lan_url="http://192.168.1.50:8080",
            tunnel_url="https://lab.trycloudflare.com/",
            fallback_url="https://fallback.example.com",
            health_probe=lambda _url: False,
        )
        self.assertFalse(res.is_lan_direct)
        self.assertEqual(res.base_url, "https://lab.trycloudflare.com")
        self.assertEqual(res.transport_label, "Cloudflare Tunnel")

    def test_build_ws_relay_url(self):
        self.assertEqual(build_ws_relay_url("https://a.example.com/", "/v1/rdp"), "wss://a.example.com/v1/rdp")
        self.assertEqual(build_ws_relay_url("http://10.0.0.5:8080", "v1/rdp"), "ws://10.0.0.5:8080/v1/rdp")

    def test_tag_matching(self):
        self.assertTrue(is_tag_matching("asg_tag_vm-1", "asg_tag_vm-1"))
        self.assertTrue(is_tag_matching("asg_tag_vm-1", "asg_tag_win-01", "win-01"))
        self.assertFalse(is_tag_matching("asg_tag_vm-1", "asg_tag_vm-2", "win-01"))
        self.assertFalse(is_tag_matching(None, "asg_tag_vm-1"))


class TestRdpLauncher(unittest.TestCase):
    def test_build_rdp_content_fullscreen_and_windowed(self):
        fs = build_rdp_content(54321, fullscreen=True)
        self.assertIn("full address:s:127.0.0.1:54321", fs)
        self.assertIn(r"username:s:.\demo_student", fs)
        self.assertIn("screen mode id:i:2", fs)
        self.assertIn("redirectclipboard:i:1", fs)
        self.assertIn("audiomode:i:0", fs)
        self.assertIn("autoreconnection enabled:i:0", fs)

        win = build_rdp_content(54322, fullscreen=False, desktop_width=1280, desktop_height=720)
        self.assertIn("screen mode id:i:1", win)
        self.assertIn("desktopwidth:i:1280", win)
        self.assertIn("desktopheight:i:720", win)
        self.assertIn("smart sizing:i:1", win)


class TestApiClientWithMockServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), _MockServerHandler)
        cls.server.pool_busy = False
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"
        cls.server.lan_url = cls.base_url
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.server.pool_busy = False
        self.client = MobiDeskApiClient(self.base_url, "anon-123")

    def test_full_r2_control_plane_flow(self):
        session = self.client.sign_in("ada@lab.edu", "good")
        self.assertEqual(session.access_token, "jwt-abc")

        ws = self.client.load_workspace(session.access_token, session.user_id)
        self.assertEqual(ws.kind, WorkspaceStateKind.ASSIGNED)
        assert ws.assigned is not None
        self.assertEqual(ws.assigned.display_label, "win-01")
        self.assertEqual(ws.assigned.assignment_tag, "asg_tag_vm-1")

        endpoint = resolve_broker_endpoint(
            lan_url=ws.assigned.lan_url,
            tunnel_url=ws.assigned.hostname,
            fallback_url=self.base_url,
            timeout_seconds=2.0,
        )
        self.assertTrue(endpoint.is_lan_direct)

        status = self.client.get_vm_status(endpoint.base_url, session.access_token)
        self.assertEqual(status.lifecycle, VmLifecycle.RUNNING)
        self.assertEqual(status.rdp_transport, RdpTransport.RDP_NEGOTIATION_OK)

        grant = self.client.request_session_grant(endpoint.base_url, session.access_token)
        self.assertEqual(grant.grant, "grant-once-123")
        self.assertEqual(grant.relay_path, "/v1/rdp")

        self.assertTrue(self.client.heartbeat_vm(session.access_token, ws.assigned.vm_id))
        self.assertTrue(self.client.release_vm(session.access_token, ws.assigned.vm_id))

    def test_pool_busy(self):
        self.server.pool_busy = True
        ws = self.client.load_workspace("jwt-abc", "u-1")
        self.assertEqual(ws.kind, WorkspaceStateKind.POOL_BUSY)

    def test_invalid_credentials(self):
        with self.assertRaises(ApiError) as ctx:
            self.client.sign_in("ada@lab.edu", "wrong")
        self.assertEqual(ctx.exception.message, "Invalid login credentials.")

    def test_load_workspace_emits_progress(self):
        events = []
        ws = self.client.load_workspace("jwt-abc", "u-1", on_progress=lambda t, _s: events.append(t))
        self.assertEqual(ws.kind, WorkspaceStateKind.ASSIGNED)
        self.assertEqual(events, ["Loading student profile…", "Claiming lab VM…"])


class TestHardeningHelpers(unittest.TestCase):
    def test_http_session_disables_trust_env_and_retries(self):
        session = make_http_session()
        try:
            self.assertFalse(session.trust_env)
            adapter = session.get_adapter("https://example.com")
            self.assertEqual(adapter.max_retries.total, 0)
        finally:
            session.close()

    def test_describe_requests_error_categories(self):
        self.assertIn("timed out while connecting", describe_requests_error(requests.ConnectTimeout(), "Sign-in"))
        self.assertIn("timed out waiting", describe_requests_error(requests.ReadTimeout(), "Sign-in"))
        self.assertIn("TLS", describe_requests_error(requests.exceptions.SSLError("bad cert"), "Sign-in"))

    def test_log_redaction_strips_tokens(self):
        sample = (
            "Authorization: Bearer abc.def.ghi "
            "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c "
            "sb_publishable_secretvalue12345 grant_abcdef123456"
        )
        redacted = _redact(sample)
        self.assertNotIn("abc.def.ghi", redacted)
        self.assertNotIn("SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c", redacted)
        self.assertNotIn("secretvalue12345", redacted)
        self.assertNotIn("grant_abcdef123456", redacted)


class TestLocalRdpRelayBridge(unittest.TestCase):
    def test_loopback_binary_websocket_echo(self):
        try:
            import websockets
            from rdp_relay import LocalRdpRelayBridge
        except ImportError:
            self.skipTest("websockets package not installed in this environment")

        seen_headers = {}
        ready = threading.Event()
        stop_ev_holder = {}
        port_holder = {}

        def run_ws_server():
            async def handler(ws, *args):
                req_headers = getattr(ws, "request_headers", None)
                if req_headers is None and hasattr(ws, "request"):
                    req_headers = ws.request.headers
                seen_headers["Authorization"] = req_headers.get("Authorization") if req_headers else None
                async for msg in ws:
                    await ws.send(msg)

            async def main():
                async with websockets.serve(handler, "127.0.0.1", 0) as server:
                    port_holder["port"] = server.sockets[0].getsockname()[1]
                    stop_ev = asyncio.Event()
                    stop_ev_holder["loop"] = asyncio.get_running_loop()
                    stop_ev_holder["ev"] = stop_ev
                    ready.set()
                    await stop_ev.wait()

            asyncio.run(main())

        server_thread = threading.Thread(target=run_ws_server, daemon=True)
        server_thread.start()
        self.assertTrue(ready.wait(timeout=5.0))

        ws_url = f"ws://127.0.0.1:{port_holder['port']}/v1/rdp"
        bridge = LocalRdpRelayBridge(ws_url, "grant-secret-xyz")
        local_port = bridge.start(timeout=5.0)
        try:
            with socket.create_connection(("127.0.0.1", local_port), timeout=5.0) as sock:
                payload = b"\x03\x00\x00\x13hello-rdp-binary"
                sock.sendall(payload)
                echoed = sock.recv(1024)
            self.assertEqual(echoed, payload)
            self.assertEqual(seen_headers.get("Authorization"), "Bearer grant-secret-xyz")
        finally:
            bridge.stop()
            loop = stop_ev_holder.get("loop")
            ev = stop_ev_holder.get("ev")
            if loop and ev:
                loop.call_soon_threadsafe(ev.set)
            server_thread.join(timeout=3.0)


if __name__ == "__main__":
    unittest.main()
