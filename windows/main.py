"""Entry point for the MobiDesk Windows 10/11 desktop client."""

from __future__ import annotations

import platform
import sys
from pathlib import Path

# Ensure sibling modules resolve cleanly both from source and PyInstaller --onefile.
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from config import APP_NAME, APP_VERSION, load_config
from http_utils import get_ca_bundle_path
from logger import get_log_path, install_exception_hooks, setup_logging
from ui import MobiDeskWindow, center_window


def _resolve_icon_path() -> Path | None:
    candidates = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "assets" / "mobidesk.ico")
        candidates.append(Path(meipass) / "assets" / "mobidesk.png")
    candidates.append(_HERE / "assets" / "mobidesk.ico")
    candidates.append(_HERE / "assets" / "mobidesk.png")
    for p in candidates:
        if p.exists():
            return p
    return None


def main() -> int:
    log = setup_logging()
    install_exception_hooks()

    config = load_config()
    ca_bundle = get_ca_bundle_path()
    log.info(
        "Starting %s v%s (frozen=%s, os=%s, python=%s, log=%s)",
        APP_NAME,
        APP_VERSION,
        bool(getattr(sys, "frozen", False)),
        platform.platform(),
        platform.python_version(),
        get_log_path(),
    )
    log.info(
        "Config loaded (source=%s, configured=%s, url_len=%d, key_len=%d, ca_bundle=%s)",
        config.config_source,
        config.is_configured,
        len(config.supabase_url),
        len(config.supabase_anon_key),
        bool(ca_bundle),
    )

    # Crisp HiDPI scaling on Windows 10 & 11 (Qt 6 uses Per-Monitor V2 by default).
    if hasattr(Qt.HighDpiScaleFactorRoundingPolicy, "PassThrough"):
        QApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )

    # Set Windows AppUserModelID so taskbar grouping uses our MobiDesk icon.
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                f"com.mobidesk.windows.{APP_VERSION}"
            )
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("MobiDesk")

    icon_path = _resolve_icon_path()
    if icon_path is not None:
        app.setWindowIcon(QIcon(str(icon_path)))

    window = MobiDeskWindow(config)
    if icon_path is not None:
        window.setWindowIcon(QIcon(str(icon_path)))
    window.show()
    center_window(window)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
