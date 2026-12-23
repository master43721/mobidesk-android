"""Loopback TCP <-> RFC 6455 Binary WebSocket RDP Relay Bridge.

Matches StandardRdpRelayClient.kt and LocalRdpBridge.kt security invariants:
- Binds exclusively to 127.0.0.1 on an OS-allocated dynamic port.
- Accepts exactly ONE local peer connection and immediately closes the listener.
- Authenticates with `Authorization: Bearer <grant_token>`.
- Strictly enforces binary frames only (text frames abort with code 1002).
- Enforces 64 KiB maximum frame payload cap (chunks outbound TCP reads to 32 KiB).
"""

from __future__ import annotations

import asyncio
import inspect
import socket
import ssl
import threading
from typing import Callable, Optional

import websockets

MAX_WS_FRAME_BYTES = 65536
TCP_READ_CHUNK_BYTES = 32768


def _make_ssl_context(relay_url: str) -> Optional[ssl.SSLContext]:
    if not relay_url.lower().startswith("wss://"):
        return None
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _build_ws_connect_kwargs(grant_token: str, relay_url: str) -> dict:
    headers = {}
    if grant_token:
        headers["Authorization"] = f"Bearer {grant_token}"

    kwargs: dict = {
        "max_size": MAX_WS_FRAME_BYTES,
        "ping_interval": 20,
        "ping_timeout": 20,
        "open_timeout": 10,
        "close_timeout": 3,
    }

    ssl_ctx = _make_ssl_context(relay_url)
    if ssl_ctx is not None:
        kwargs["ssl"] = ssl_ctx

    sig = inspect.signature(websockets.connect)
    if "additional_headers" in sig.parameters:
        kwargs["additional_headers"] = headers
    else:
        kwargs["extra_headers"] = headers
    return kwargs


class LocalRdpRelayBridge:
    """Runs a single-peer 127.0.0.1 TCP listener bridged to a binary WebSocket relay."""

    def __init__(
        self,
        relay_url: str,
        grant_token: str,
        *,
        on_closed: Optional[Callable[[Optional[Exception]], None]] = None,
    ) -> None:
        self.relay_url = relay_url
        self.grant_token = grant_token
        self.on_closed = on_closed

        self._port: int = 0
        self._thread: Optional[threading.Thread] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._stop_event: Optional[asyncio.Event] = None
        self._ready_event = threading.Event()
        self._startup_error: Optional[Exception] = None
        self._stopped = threading.Event()
        self._closed_notified = False

    @property
    def local_port(self) -> int:
        return self._port

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive() and not self._stopped.is_set()

    def start(self, timeout: float = 12.0) -> int:
        """Start the WebSocket connection and loopback listener; return the free port."""
        if self._thread is not None:
            raise RuntimeError("Relay bridge already started")

        self._thread = threading.Thread(
            target=self._run_thread,
            name="MobiDeskRdpRelay",
            daemon=True,
        )
        self._thread.start()

        if not self._ready_event.wait(timeout=timeout):
            self.stop()
            raise TimeoutError("Timed out starting the remote desktop relay.")

        if self._startup_error is not None:
            err = self._startup_error
            self.stop()
            raise err

        return self._port

    def stop(self) -> None:
        if self._stopped.is_set():
            return
        self._stopped.set()

        loop = self._loop
        stop_ev = self._stop_event
        if loop is not None and stop_ev is not None and not loop.is_closed():
            try:
                loop.call_soon_threadsafe(stop_ev.set)
            except RuntimeError:
                pass

        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=3.0)

    def _notify_closed(self, err: Optional[Exception]) -> None:
        if self._closed_notified:
            return
        self._closed_notified = True
        if self.on_closed is not None:
            try:
                self.on_closed(err)
            except Exception:
                pass

    def _run_thread(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self._loop = loop
        self._stop_event = asyncio.Event()
        final_error: Optional[Exception] = None
        try:
            loop.run_until_complete(self._serve())
        except Exception as exc:
            final_error = exc
            if not self._ready_event.is_set():
                self._startup_error = exc
        finally:
            self._ready_event.set()
            self._stopped.set()
            try:
                pending = asyncio.all_tasks(loop)
                for task in pending:
                    task.cancel()
                if pending:
                    loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                loop.close()
            except Exception:
                pass
            self._notify_closed(final_error)

    async def _serve(self) -> None:
        assert self._stop_event is not None
        server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_sock.bind(("127.0.0.1", 0))
        server_sock.listen(1)
        server_sock.setblocking(False)
        self._port = int(server_sock.getsockname()[1])

        connect_kwargs = _build_ws_connect_kwargs(self.grant_token, self.relay_url)
        try:
            ws_cm = websockets.connect(self.relay_url, **connect_kwargs)
            ws = await ws_cm.__aenter__()
        except Exception:
            server_sock.close()
            raise

        # Signal ready once BOTH loopback listener and upstream WebSocket are connected.
        self._ready_event.set()

        client_sock: Optional[socket.socket] = None
        try:
            # Wait for the single local mstsc.exe connection or stop signal.
            loop = asyncio.get_running_loop()
            accept_task = asyncio.create_task(loop.sock_accept(server_sock))
            stop_task = asyncio.create_task(self._stop_event.wait())

            done, pending = await asyncio.wait(
                {accept_task, stop_task},
                return_when=asyncio.FIRST_COMPLETED,
            )
            for t in pending:
                t.cancel()

            if stop_task in done:
                return

            client_sock, _ = accept_task.result()

            # Close listener immediately so no other local process can hijack the bridge.
            server_sock.close()
            server_sock = None  # type: ignore[assignment]

            client_sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            client_sock.setblocking(False)

            reader, writer = await asyncio.open_connection(sock=client_sock)
            client_sock = None  # owned by writer now

            async def tcp_to_ws() -> None:
                try:
                    while not self._stop_event.is_set():
                        chunk = await reader.read(TCP_READ_CHUNK_BYTES)
                        if not chunk:
                            break
                        await ws.send(chunk)
                except asyncio.CancelledError:
                    raise
                except Exception:
                    pass

            async def ws_to_tcp() -> None:
                try:
                    async for message in ws:
                        if self._stop_event.is_set():
                            break
                        if isinstance(message, str):
                            # Text frames are prohibited per API Contract v1.1 §6.
                            await ws.close(code=1002, reason="Text frames prohibited")
                            raise ProtocolError("Relay sent prohibited text frame.")
                        if len(message) > MAX_WS_FRAME_BYTES:
                            await ws.close(code=1009, reason="Frame exceeds 64 KiB cap")
                            raise ProtocolError("Relay frame exceeded 64 KiB cap.")
                        writer.write(message)
                        await writer.drain()
                except asyncio.CancelledError:
                    raise
                except ProtocolError:
                    raise
                except Exception:
                    pass

            t_up = asyncio.create_task(tcp_to_ws())
            t_down = asyncio.create_task(ws_to_tcp())
            t_stop = asyncio.create_task(self._stop_event.wait())

            done, pending = await asyncio.wait(
                {t_up, t_down, t_stop},
                return_when=asyncio.FIRST_COMPLETED,
            )
            for t in pending:
                t.cancel()
            await asyncio.gather(*pending, return_exceptions=True)

            for t in done:
                exc = t.exception() if not t.cancelled() else None
                if isinstance(exc, ProtocolError):
                    raise exc

            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass
        finally:
            if server_sock is not None:
                try:
                    server_sock.close()
                except Exception:
                    pass
            if client_sock is not None:
                try:
                    client_sock.close()
                except Exception:
                    pass
            try:
                await ws_cm.__aexit__(None, None, None)
            except Exception:
                pass


class ProtocolError(RuntimeError):
    """Raised when the WebSocket relay violates the binary RDP byte-stream contract."""
