"""Generate temporary .rdp files and launch/monitor Windows mstsc.exe."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

from config import DEFAULT_RDP_USERNAME


def build_rdp_content(
    port: int,
    *,
    username: str = DEFAULT_RDP_USERNAME,
    fullscreen: bool = True,
    desktop_width: int = 1280,
    desktop_height: int = 720,
) -> str:
    """Build clean Windows Remote Desktop Connection (.rdp) settings."""
    screen_mode = 2 if fullscreen else 1
    lines = [
        f"full address:s:127.0.0.1:{int(port)}",
        f"username:s:{username}",
        f"screen mode id:i:{screen_mode}",
        f"desktopwidth:i:{int(desktop_width)}",
        f"desktopheight:i:{int(desktop_height)}",
        "session bpp:i:32",
        "dynamic resolution:i:1",
        f"smart sizing:i:{0 if fullscreen else 1}",
        "compression:i:1",
        "keyboardhook:i:2",
        "audiomode:i:0",
        "audiocapturemode:i:0",
        "redirectclipboard:i:1",
        "redirectprinters:i:0",
        "redirectcomports:i:0",
        "redirectsmartcards:i:0",
        "redirectposdevices:i:0",
        "drivestoredirect:s:",
        "displayconnectionbar:i:1",
        "enablecredsspsupport:i:1",
        "negotiate security layer:i:1",
        "authentication level:i:2",
        "prompt for credentials:i:1",
        "autoreconnection enabled:i:0",
        "bitmapcachepersistenable:i:1",
    ]
    return "\r\n".join(lines) + "\r\n"


class MstscSession:
    """Manages a temporary .rdp file and the associated mstsc.exe process."""

    def __init__(self, rdp_path: Path, process: subprocess.Popen) -> None:
        self.rdp_path = rdp_path
        self.process = process

    @classmethod
    def launch(
        cls,
        port: int,
        *,
        username: str = DEFAULT_RDP_USERNAME,
        fullscreen: bool = True,
        desktop_width: int = 1280,
        desktop_height: int = 720,
    ) -> "MstscSession":
        if sys.platform != "win32":
            raise RuntimeError("Launching mstsc.exe is only supported on Windows.")

        content = build_rdp_content(
            port,
            username=username,
            fullscreen=fullscreen,
            desktop_width=desktop_width,
            desktop_height=desktop_height,
        )

        fd, raw_path = tempfile.mkstemp(prefix="mobidesk-", suffix=".rdp")
        rdp_path = Path(raw_path)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
                fh.write(content)
            proc = subprocess.Popen(
                ["mstsc.exe", str(rdp_path)],
                close_fds=True,
            )
        except Exception:
            safe_delete(rdp_path)
            raise

        return cls(rdp_path=rdp_path, process=proc)

    def is_running(self) -> bool:
        return self.process.poll() is None

    def terminate(self) -> None:
        if self.process.poll() is None:
            try:
                self.process.terminate()
                self.process.wait(timeout=3.0)
            except Exception:
                try:
                    self.process.kill()
                except Exception:
                    pass
        self.cleanup_file()

    def cleanup_file(self) -> None:
        safe_delete(self.rdp_path)


def safe_delete(path: Optional[Path]) -> None:
    if path is None:
        return
    try:
        if path.exists():
            path.unlink()
    except Exception:
        pass
