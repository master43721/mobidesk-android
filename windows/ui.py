"""PySide6 desktop UI for MobiDesk Windows Client.

Implements all 6 R2 screens matching the Android Jetpack Compose design:
1. Sign-in screen (Supabase email/password Auth)
2. Loading / claiming screen
3. Dashboard card (assigned VM, status pill, LAN Direct / Cloudflare Tunnel badge,
   Full Screen / Windowed connect toggle, Refresh, Sign Out)
4. Pool Busy screen
5. Active Session bar while mstsc.exe is running (Disconnect + 60s heartbeat)
6. Session Ended screen ("Session ended. Your lab VM is being reset.")
"""

from __future__ import annotations

import threading
import time
from typing import Any, Callable, Optional

from PySide6.QtCore import QObject, QRectF, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QCloseEvent, QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpacerItem,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from api_client import MobiDeskApiClient
from brand_mark import BrandMarkWidget
from config import APP_NAME, APP_TAGLINE, AppConfig
from endpoint_resolver import (
    build_ws_relay_url,
    is_tag_matching,
    resolve_broker_endpoint,
)
from logger import get_log_path, get_logger
from models import (
    ApiError,
    AssignedWorkspace,
    AuthSession,
    RdpTransport,
    ResolvedBrokerEndpoint,
    StudentProfile,
    VmLifecycle,
    VmStatusSample,
    WorkspaceResult,
    WorkspaceStateKind,
    get_lifecycle_copy,
    get_transport_copy,
)
from rdp_launcher import MstscSession
from rdp_relay import LocalRdpRelayBridge
from theme import (
    AMBER_BG,
    AMBER_BORDER,
    AMBER_TEXT,
    BORDER_SLATE,
    EMERALD,
    EMERALD_CONTAINER,
    EMERALD_HOVER,
    EMERALD_TEXT,
    ERROR_BG,
    ERROR_BORDER,
    ERROR_RED,
    ERROR_TEXT,
    LAN_BG,
    LAN_BORDER,
    LAN_TEXT,
    STYLESHEET,
    SURFACE_CARD,
    TEXT_MUTED,
    TEXT_WHITE,
    TUNNEL_BG,
    TUNNEL_BORDER,
    TUNNEL_TEXT,
    badge_style,
)


class _AsyncBridge(QObject):
    """Main-thread-owned signal bridge so worker QObjects can never be GC'd early."""

    progress = Signal(int, str, str)        # (job_id, title, subtitle)
    finished = Signal(int, object, object)  # (job_id, result, error)

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self._next_id = 0
        self._jobs: dict[int, tuple[Optional[Callable[[str, str], None]], Callable[[Any, Optional[BaseException]], None]]] = {}
        self.progress.connect(self._on_progress, Qt.ConnectionType.QueuedConnection)
        self.finished.connect(self._on_finished, Qt.ConnectionType.QueuedConnection)

    def submit(
        self,
        name: str,
        fn: Callable[[Callable[[str, str], None]], Any],
        on_done: Callable[[Any, Optional[BaseException]], None],
        on_progress: Optional[Callable[[str, str], None]] = None,
    ) -> int:
        self._next_id += 1
        job_id = self._next_id
        self._jobs[job_id] = (on_progress, on_done)

        log = get_logger()

        def emit_progress(title: str, subtitle: str = "") -> None:
            log.info("Progress [%s#%d]: %s", name, job_id, title)
            self.progress.emit(job_id, title, subtitle)

        def runner() -> None:
            log.info("Worker started: %s#%d", name, job_id)
            try:
                res = fn(emit_progress)
            except BaseException as exc:
                log.warning("Worker failed: %s#%d (%s: %s)", name, job_id, type(exc).__name__, exc)
                self.finished.emit(job_id, None, exc)
            else:
                log.info("Worker finished: %s#%d", name, job_id)
                self.finished.emit(job_id, res, None)

        threading.Thread(target=runner, name=f"MobiDesk-{name}-{job_id}", daemon=True).start()
        return job_id

    @Slot(int, str, str)
    def _on_progress(self, job_id: int, title: str, subtitle: str) -> None:
        entry = self._jobs.get(job_id)
        if entry and entry[0] is not None:
            entry[0](title, subtitle)

    @Slot(int, object, object)
    def _on_finished(self, job_id: int, result: Any, error: Optional[BaseException]) -> None:
        entry = self._jobs.pop(job_id, None)
        if entry is not None:
            try:
                entry[1](result, error)
            except Exception:
                get_logger().exception("Unhandled exception in UI callback for job %d", job_id)


class SpinnerWidget(QWidget):
    """Smooth emerald circular activity indicator."""

    def __init__(self, size: int = 38, color: str = EMERALD, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._size = size
        self._color = QColor(color)
        self._angle = 0
        self.setFixedSize(size, size)

        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._advance)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._timer.start()

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self._timer.stop()

    def _advance(self) -> None:
        self._angle = (self._angle + 8) % 360
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen_w = max(3.0, self._size * 0.09)
        pad = pen_w / 2.0 + 1.0
        rect = QRectF(pad, pad, self.width() - 2 * pad, self.height() - 2 * pad)

        track_pen = QPen(QColor(BORDER_SLATE), pen_w)
        track_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(track_pen)
        painter.drawArc(rect, 0, 360 * 16)

        arc_pen = QPen(self._color, pen_w)
        arc_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(arc_pen)
        painter.drawArc(rect, -self._angle * 16, 100 * 16)


class ComputerIconWidget(QWidget):
    """Simple crisp vector monitor icon inside the emerald dashboard badge."""

    def __init__(self, size: int = 24, color: str = EMERALD, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._color = QColor(color)
        self.setFixedSize(size, size)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = self.width()
        h = self.height()
        pen = QPen(self._color, max(1.8, w * 0.08))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(w * 0.12, h * 0.16, w * 0.76, h * 0.50), w * 0.08, w * 0.08)
        p.drawLine(int(w * 0.50), int(h * 0.66), int(w * 0.50), int(h * 0.84))
        p.drawLine(int(w * 0.30), int(h * 0.84), int(w * 0.70), int(h * 0.84))


def _make_divider() -> QFrame:
    div = QFrame()
    div.setObjectName("divider")
    div.setFrameShape(QFrame.Shape.HLine)
    return div


def _wrap_centered(widget: QWidget, max_width: int = 560) -> QWidget:
    """Wrap a card/column inside a scrollable centered viewport for desktop resizing."""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

    container = QWidget()
    container.setObjectName("root")
    outer = QHBoxLayout(container)
    outer.setContentsMargins(32, 28, 32, 28)
    outer.addStretch(1)

    col = QWidget()
    col.setMaximumWidth(max_width)
    col.setMinimumWidth(420)
    col.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    col_layout = QVBoxLayout(col)
    col_layout.setContentsMargins(0, 0, 0, 0)
    col_layout.addStretch(1)
    col_layout.addWidget(widget)
    col_layout.addStretch(1)

    outer.addWidget(col, 2)
    outer.addStretch(1)
    scroll.setWidget(container)
    return scroll


class MobiDeskWindow(QMainWindow):
    def __init__(self, config: AppConfig) -> None:
        super().__init__()
        self.config = config
        self.api = MobiDeskApiClient(
            config.supabase_url,
            config.supabase_anon_key,
            supabase_timeout=config.supabase_timeout,
            vm_status_timeout=config.vm_status_timeout,
            session_grant_timeout=config.session_grant_timeout,
        )

        # Runtime state
        self._session: Optional[AuthSession] = None
        self._profile: Optional[StudentProfile] = None
        self._assigned: Optional[AssignedWorkspace] = None
        self._endpoint: Optional[ResolvedBrokerEndpoint] = None
        self._status_sample: Optional[VmStatusSample] = None
        self._is_busy = False
        self._fullscreen_mode = True
        self._cooldown_until_mono = 0.0
        self._session_generation = 0

        # Active RDP session state
        self._relay: Optional[LocalRdpRelayBridge] = None
        self._mstsc: Optional[MstscSession] = None
        self._active_vm_id: Optional[str] = None
        self._session_started_mono: float = 0.0
        self._last_heartbeat_ok: Optional[bool] = None
        self._tearing_down_session = False

        # Main-thread-owned async signal bridge (prevents GC-dropped worker signals).
        self._async_bridge = _AsyncBridge(self)

        self.setWindowTitle(f"{APP_NAME} — {APP_TAGLINE.title()}")
        self.resize(960, 640)
        self.setMinimumSize(720, 520)
        self.setStyleSheet(STYLESHEET)

        root = QWidget()
        root.setObjectName("root")
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        root_layout.addWidget(self.stack)
        self.setCentralWidget(root)

        # Build screens
        self._page_signin = self._build_signin_page()
        self._page_loading = self._build_loading_page()
        self._page_dashboard = self._build_dashboard_page()
        self._page_pool_busy = self._build_pool_busy_page()
        self._page_notice = self._build_notice_page()
        self._page_active = self._build_active_session_page()
        self._page_ended = self._build_session_ended_page()

        for page in (
            self._page_signin,
            self._page_loading,
            self._page_dashboard,
            self._page_pool_busy,
            self._page_notice,
            self._page_active,
            self._page_ended,
        ):
            self.stack.addWidget(page)

        # Timers
        self._age_timer = QTimer(self)
        self._age_timer.setInterval(1000)
        self._age_timer.timeout.connect(self._tick_ui_timers)
        self._age_timer.start()

        self._session_watch_timer = QTimer(self)
        self._session_watch_timer.setInterval(500)
        self._session_watch_timer.timeout.connect(self._poll_active_session)

        self._heartbeat_timer = QTimer(self)
        self._heartbeat_timer.setInterval(int(self.config.heartbeat_interval_seconds * 1000))
        self._heartbeat_timer.timeout.connect(self._send_heartbeat)

        self._show_signin()

    # ------------------------------------------------------------------
    # Async helper backed by main-thread-owned _AsyncBridge
    # ------------------------------------------------------------------
    def _dispatch(
        self,
        name: str,
        fn: Callable[[Callable[[str, str], None]], Any],
        callback: Callable[[Any, Optional[BaseException]], None],
        on_progress: Optional[Callable[[str, str], None]] = None,
    ) -> None:
        self._async_bridge.submit(name, fn, callback, on_progress=on_progress)

    def _update_loading_progress(self, title: str, subtitle: str) -> None:
        if self.stack.currentWidget() == self._page_loading:
            self._loading_label.setText(title)
            if subtitle:
                self._loading_sub.setText(subtitle)

    # ------------------------------------------------------------------
    # Screen 1: Sign-in
    # ------------------------------------------------------------------
    def _build_signin_page(self) -> QWidget:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(36, 36, 36, 32)
        layout.setSpacing(14)

        # Centered BrandMark + Title
        brand_col = QVBoxLayout()
        brand_col.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_col.setSpacing(8)
        mark_row = QHBoxLayout()
        mark_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark_row.addWidget(BrandMarkWidget(56))
        brand_col.addLayout(mark_row)

        title = QLabel(APP_NAME)
        title.setObjectName("appTitleLarge")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_col.addWidget(title)

        tagline = QLabel(APP_TAGLINE)
        tagline.setObjectName("tagline")
        tagline.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_col.addWidget(tagline)
        layout.addLayout(brand_col)

        layout.addSpacing(8)

        heading = QLabel("Sign in to your Cloud PC")
        heading.setObjectName("sectionTitle")
        layout.addWidget(heading)

        sub = QLabel("Use your institutional student email to access your Windows lab VM.")
        sub.setObjectName("muted")
        sub.setWordWrap(True)
        layout.addWidget(sub)

        layout.addSpacing(4)

        email_lbl = QLabel("School email")
        email_lbl.setObjectName("mutedSmall")
        layout.addWidget(email_lbl)

        self._email_input = QLineEdit()
        self._email_input.setPlaceholderText("student@institution.edu")
        self._email_input.returnPressed.connect(lambda: self._password_input.setFocus())
        layout.addWidget(self._email_input)

        pwd_lbl = QLabel("Password")
        pwd_lbl.setObjectName("mutedSmall")
        layout.addWidget(pwd_lbl)

        pwd_row = QHBoxLayout()
        pwd_row.setSpacing(8)
        self._password_input = QLineEdit()
        self._password_input.setPlaceholderText("Enter your password")
        self._password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._password_input.returnPressed.connect(self._on_sign_in_clicked)
        pwd_row.addWidget(self._password_input, 1)

        self._toggle_pwd_btn = QPushButton("Show")
        self._toggle_pwd_btn.setObjectName("secondaryBtn")
        self._toggle_pwd_btn.setFixedWidth(74)
        self._toggle_pwd_btn.clicked.connect(self._toggle_password_visibility)
        pwd_row.addWidget(self._toggle_pwd_btn)
        layout.addLayout(pwd_row)

        self._signin_error = QLabel()
        self._signin_error.setObjectName("errorBanner")
        self._signin_error.setWordWrap(True)
        self._signin_error.hide()
        layout.addWidget(self._signin_error)

        self._signin_info = QLabel()
        self._signin_info.setObjectName("infoBanner")
        self._signin_info.setWordWrap(True)
        if not self.config.is_configured:
            self._signin_info.setText(
                "This build is missing its Supabase client configuration "
                "(MOBIDESK_SUPABASE_URL / MOBIDESK_SUPABASE_ANON_KEY). Sign-in is disabled."
            )
            self._signin_info.show()
        else:
            self._signin_info.hide()
        layout.addWidget(self._signin_info)

        layout.addSpacing(4)

        self._signin_btn = QPushButton("Sign in")
        self._signin_btn.setObjectName("primaryBtn")
        self._signin_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._signin_btn.setEnabled(self.config.is_configured)
        self._signin_btn.clicked.connect(self._on_sign_in_clicked)
        layout.addWidget(self._signin_btn)

        layout.addSpacing(4)
        foot = QLabel("Accounts are provisioned by your institution; self-registration is not available.")
        foot.setObjectName("mutedSmall")
        foot.setWordWrap(True)
        foot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(foot)

        return _wrap_centered(card, max_width=460)

    # ------------------------------------------------------------------
    # Screen 2: Loading / Claiming
    # ------------------------------------------------------------------
    def _build_loading_page(self) -> QWidget:
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(18)

        spin_row = QHBoxLayout()
        spin_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        spin_row.addWidget(SpinnerWidget(42))
        layout.addLayout(spin_row)

        self._loading_label = QLabel("Claiming your lab VM…")
        self._loading_label.setObjectName("sectionTitle")
        self._loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._loading_label)

        self._loading_sub = QLabel("Please wait while MobiDesk checks availability.")
        self._loading_sub.setObjectName("muted")
        self._loading_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._loading_sub)

        return _wrap_centered(box, max_width=460)

    # ------------------------------------------------------------------
    # Screen 3: Dashboard
    # ------------------------------------------------------------------
    def _build_dashboard_page(self) -> QWidget:
        outer_scroll = QScrollArea()
        outer_scroll.setWidgetResizable(True)
        outer_scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        container = QWidget()
        container.setObjectName("root")
        hwrap = QHBoxLayout(container)
        hwrap.setContentsMargins(32, 24, 32, 28)
        hwrap.addStretch(1)

        col = QWidget()
        col.setMaximumWidth(680)
        col.setMinimumWidth(520)
        col.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout = QVBoxLayout(col)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)

        # Top Bar
        topbar = QHBoxLayout()
        topbar.setSpacing(12)
        topbar.addWidget(BrandMarkWidget(40))

        brand_info = QVBoxLayout()
        brand_info.setSpacing(1)
        t_lbl = QLabel(APP_NAME)
        t_lbl.setObjectName("appTitle")
        brand_info.addWidget(t_lbl)
        self._dash_email_lbl = QLabel()
        self._dash_email_lbl.setObjectName("mutedSmall")
        brand_info.addWidget(self._dash_email_lbl)
        topbar.addLayout(brand_info, 1)

        signout_top = QPushButton("Sign out")
        signout_top.setObjectName("ghostDangerBtn")
        signout_top.setCursor(Qt.CursorShape.PointingHandCursor)
        signout_top.clicked.connect(self._on_sign_out_clicked)
        topbar.addWidget(signout_top)
        layout.addLayout(topbar)

        # Banners
        self._dash_error = QLabel()
        self._dash_error.setObjectName("errorBanner")
        self._dash_error.setWordWrap(True)
        self._dash_error.hide()
        layout.addWidget(self._dash_error)

        self._dash_info = QLabel()
        self._dash_info.setObjectName("infoBanner")
        self._dash_info.setWordWrap(True)
        self._dash_info.hide()
        layout.addWidget(self._dash_info)

        # Welcome header
        welcome_box = QVBoxLayout()
        welcome_box.setSpacing(4)
        self._welcome_lbl = QLabel("Welcome")
        self._welcome_lbl.setObjectName("headline")
        welcome_box.addWidget(self._welcome_lbl)
        self._college_lbl = QLabel()
        self._college_lbl.setObjectName("muted")
        welcome_box.addWidget(self._college_lbl)
        layout.addLayout(welcome_box)

        # Main Cloud PC Card
        card = QFrame()
        card.setObjectName("card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(24, 22, 24, 22)
        cl.setSpacing(16)

        # Card Header Row
        hdr = QHBoxLayout()
        hdr.setSpacing(14)

        icon_box = QFrame()
        icon_box.setObjectName("vmIconBox")
        icon_box.setFixedSize(48, 48)
        ib_lay = QHBoxLayout(icon_box)
        ib_lay.setContentsMargins(0, 0, 0, 0)
        ib_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ib_lay.addWidget(ComputerIconWidget(26, EMERALD))
        hdr.addWidget(icon_box)

        vm_meta = QVBoxLayout()
        vm_meta.setSpacing(3)
        self._vm_name_lbl = QLabel("Lab VM")
        self._vm_name_lbl.setObjectName("cardTitle")
        vm_meta.addWidget(self._vm_name_lbl)

        sub_badges = QHBoxLayout()
        sub_badges.setSpacing(8)
        verified_lbl = QLabel("Assignment verified")
        verified_lbl.setObjectName("mutedSmall")
        sub_badges.addWidget(verified_lbl)
        self._transport_badge = QLabel("Cloudflare Tunnel")
        self._transport_badge.setStyleSheet(badge_style(TUNNEL_BG, TUNNEL_BORDER, TUNNEL_TEXT))
        sub_badges.addWidget(self._transport_badge)
        sub_badges.addStretch(1)
        vm_meta.addLayout(sub_badges)
        hdr.addLayout(vm_meta, 1)

        self._status_pill = QLabel("● Checking")
        self._status_pill.setStyleSheet(badge_style(AMBER_BG, AMBER_BORDER, AMBER_TEXT))
        hdr.addWidget(self._status_pill, 0, Qt.AlignmentFlag.AlignTop)
        cl.addLayout(hdr)

        cl.addWidget(_make_divider())

        # Power row
        power_col = QVBoxLayout()
        power_col.setSpacing(2)
        self._power_heading = QLabel("Power: Power status unavailable")
        self._power_heading.setObjectName("rowHeading")
        self._power_desc = QLabel()
        self._power_desc.setObjectName("mutedSmall")
        self._power_desc.setWordWrap(True)
        power_col.addWidget(self._power_heading)
        power_col.addWidget(self._power_desc)
        cl.addLayout(power_col)

        cl.addWidget(_make_divider())

        # Remote Desktop row
        rdp_col = QVBoxLayout()
        rdp_col.setSpacing(2)
        self._rdp_heading = QLabel("Remote Desktop: Not checked yet")
        self._rdp_heading.setObjectName("rowHeading")
        self._rdp_desc = QLabel()
        self._rdp_desc.setObjectName("mutedSmall")
        self._rdp_desc.setWordWrap(True)
        rdp_col.addWidget(self._rdp_heading)
        rdp_col.addWidget(self._rdp_desc)
        cl.addLayout(rdp_col)

        # Freshness text
        self._age_lbl = QLabel("Status not checked yet")
        self._age_lbl.setObjectName("mutedSmall")
        cl.addWidget(self._age_lbl)

        # Display mode selector
        mode_row = QHBoxLayout()
        mode_row.setSpacing(8)
        mode_lbl = QLabel("Display mode:")
        mode_lbl.setObjectName("mutedSmall")
        mode_row.addWidget(mode_lbl)

        self._mode_group = QButtonGroup(self)
        self._mode_group.setExclusive(True)

        self._btn_fullscreen = QPushButton("Full Screen")
        self._btn_fullscreen.setObjectName("segBtn")
        self._btn_fullscreen.setCheckable(True)
        self._btn_fullscreen.setChecked(True)
        self._btn_fullscreen.setCursor(Qt.CursorShape.PointingHandCursor)

        self._btn_windowed = QPushButton("Windowed (1280×720)")
        self._btn_windowed.setObjectName("segBtn")
        self._btn_windowed.setCheckable(True)
        self._btn_windowed.setCursor(Qt.CursorShape.PointingHandCursor)

        self._mode_group.addButton(self._btn_fullscreen)
        self._mode_group.addButton(self._btn_windowed)
        self._btn_fullscreen.toggled.connect(self._on_display_mode_changed)

        mode_row.addWidget(self._btn_fullscreen)
        mode_row.addWidget(self._btn_windowed)
        mode_row.addStretch(1)
        cl.addLayout(mode_row)

        # Action Buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)

        self._connect_btn = QPushButton("Connect")
        self._connect_btn.setObjectName("primaryBtn")
        self._connect_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._connect_btn.clicked.connect(self._on_connect_clicked)
        btn_row.addWidget(self._connect_btn, 2)

        self._refresh_btn = QPushButton("Refresh status")
        self._refresh_btn.setObjectName("secondaryBtn")
        self._refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._refresh_btn.clicked.connect(self._on_refresh_clicked)
        btn_row.addWidget(self._refresh_btn, 1)
        cl.addLayout(btn_row)

        layout.addWidget(card)

        # Secondary Desktop Info Card
        info_card = QFrame()
        info_card.setObjectName("subCard")
        il = QVBoxLayout(info_card)
        il.setContentsMargins(18, 14, 18, 14)
        il.setSpacing(4)
        it = QLabel("Windows Native Remote Desktop")
        it.setObjectName("rowHeading")
        idsc = QLabel(
            "Sessions open via built-in mstsc.exe over a local encrypted WebSocket relay. "
            "Clipboard and audio redirection are enabled automatically."
        )
        idsc.setObjectName("mutedSmall")
        idsc.setWordWrap(True)
        il.addWidget(it)
        il.addWidget(idsc)
        layout.addWidget(info_card)

        layout.addStretch(1)
        hwrap.addWidget(col, 2)
        hwrap.addStretch(1)
        outer_scroll.setWidget(container)
        return outer_scroll

    # ------------------------------------------------------------------
    # Screen 4: Pool Busy
    # ------------------------------------------------------------------
    def _build_pool_busy_page(self) -> QWidget:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(32, 32, 32, 28)
        layout.setSpacing(14)

        layout.addLayout(self._make_brand_lockup())
        layout.addSpacing(8)

        title = QLabel("All lab VMs are busy")
        title.setObjectName("headline")
        layout.addWidget(title)

        body = QLabel("All lab VMs are currently busy. Please try again in a moment.")
        body.setObjectName("muted")
        body.setWordWrap(True)
        layout.addWidget(body)

        layout.addSpacing(8)

        retry_btn = QPushButton("Retry")
        retry_btn.setObjectName("primaryBtn")
        retry_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        retry_btn.clicked.connect(self._load_workspace)
        layout.addWidget(retry_btn)

        signout_btn = QPushButton("Sign out")
        signout_btn.setObjectName("ghostBtn")
        signout_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        signout_btn.clicked.connect(self._on_sign_out_clicked)
        layout.addWidget(signout_btn)

        return _wrap_centered(card, max_width=480)

    # ------------------------------------------------------------------
    # Edge-case notice screen (NoAssignment / AccountNotProvisioned / Error)
    # ------------------------------------------------------------------
    def _build_notice_page(self) -> QWidget:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(32, 32, 32, 28)
        layout.setSpacing(14)

        layout.addLayout(self._make_brand_lockup())
        layout.addSpacing(8)

        self._notice_title = QLabel("Workspace unavailable")
        self._notice_title.setObjectName("headline")
        layout.addWidget(self._notice_title)

        self._notice_body = QLabel()
        self._notice_body.setObjectName("muted")
        self._notice_body.setWordWrap(True)
        layout.addWidget(self._notice_body)

        layout.addSpacing(8)

        self._notice_retry_btn = QPushButton("Try again")
        self._notice_retry_btn.setObjectName("primaryBtn")
        self._notice_retry_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._notice_retry_btn.clicked.connect(self._load_workspace)
        layout.addWidget(self._notice_retry_btn)

        signout_btn = QPushButton("Sign out")
        signout_btn.setObjectName("ghostBtn")
        signout_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        signout_btn.clicked.connect(self._on_sign_out_clicked)
        layout.addWidget(signout_btn)

        return _wrap_centered(card, max_width=480)

    # ------------------------------------------------------------------
    # Screen 5: Active Session Bar
    # ------------------------------------------------------------------
    def _build_active_session_page(self) -> QWidget:
        card = QFrame()
        card.setObjectName("sessionBar")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(28, 26, 28, 26)
        layout.setSpacing(16)

        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        hdr.addWidget(BrandMarkWidget(40))

        info = QVBoxLayout()
        info.setSpacing(3)
        self._active_title = QLabel("Active Remote Desktop Session")
        self._active_title.setObjectName("cardTitle")
        info.addWidget(self._active_title)

        meta = QHBoxLayout()
        meta.setSpacing(8)
        self._active_vm_lbl = QLabel("Lab VM")
        self._active_vm_lbl.setObjectName("muted")
        meta.addWidget(self._active_vm_lbl)
        self._active_transport_badge = QLabel("Cloudflare Tunnel")
        self._active_transport_badge.setStyleSheet(badge_style(TUNNEL_BG, TUNNEL_BORDER, TUNNEL_TEXT))
        meta.addWidget(self._active_transport_badge)
        meta.addStretch(1)
        info.addLayout(meta)
        hdr.addLayout(info, 1)

        live_pill = QLabel("● Live")
        live_pill.setStyleSheet(badge_style(EMERALD_CONTAINER, EMERALD_HOVER, EMERALD_TEXT))
        hdr.addWidget(live_pill, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(hdr)

        layout.addWidget(_make_divider())

        stats = QHBoxLayout()
        stats.setSpacing(20)
        self._active_elapsed_lbl = QLabel("Elapsed: 00:00")
        self._active_elapsed_lbl.setObjectName("rowHeading")
        stats.addWidget(self._active_elapsed_lbl)

        self._active_heartbeat_lbl = QLabel("Heartbeat: active (every 60s)")
        self._active_heartbeat_lbl.setObjectName("mutedSmall")
        stats.addWidget(self._active_heartbeat_lbl)
        stats.addStretch(1)
        layout.addLayout(stats)

        hint = QLabel(
            "Your Windows Remote Desktop window (mstsc.exe) is open. "
            "Close it or click Disconnect below to end the session and reset the lab VM."
        )
        hint.setObjectName("mutedSmall")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)
        disconnect_btn = QPushButton("Disconnect")
        disconnect_btn.setObjectName("dangerBtn")
        disconnect_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        disconnect_btn.clicked.connect(self._on_disconnect_clicked)
        btn_row.addWidget(disconnect_btn, 1)
        layout.addLayout(btn_row)

        return _wrap_centered(card, max_width=560)

    # ------------------------------------------------------------------
    # Screen 6: Session Ended
    # ------------------------------------------------------------------
    def _build_session_ended_page(self) -> QWidget:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(32, 32, 32, 28)
        layout.setSpacing(14)

        layout.addLayout(self._make_brand_lockup())
        layout.addSpacing(8)

        title = QLabel("Session ended")
        title.setObjectName("headline")
        layout.addWidget(title)

        self._ended_body = QLabel("Session ended. Your lab VM is being reset.")
        self._ended_body.setObjectName("muted")
        self._ended_body.setWordWrap(True)
        layout.addWidget(self._ended_body)

        layout.addSpacing(8)

        new_btn = QPushButton("Start new session")
        new_btn.setObjectName("primaryBtn")
        new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        new_btn.clicked.connect(self._load_workspace)
        layout.addWidget(new_btn)

        signout_btn = QPushButton("Sign out")
        signout_btn.setObjectName("ghostBtn")
        signout_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        signout_btn.clicked.connect(self._on_sign_out_clicked)
        layout.addWidget(signout_btn)

        return _wrap_centered(card, max_width=480)

    def _make_brand_lockup(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(BrandMarkWidget(44))
        col = QVBoxLayout()
        col.setSpacing(1)
        name = QLabel(APP_NAME)
        name.setObjectName("appTitle")
        tag = QLabel(APP_TAGLINE)
        tag.setObjectName("tagline")
        col.addWidget(name)
        col.addWidget(tag)
        row.addLayout(col)
        row.addStretch(1)
        return row

    # ------------------------------------------------------------------
    # Screen transitions & helpers
    # ------------------------------------------------------------------
    def _show_signin(self, error_msg: Optional[str] = None) -> None:
        self._password_input.clear()
        self._set_signin_busy(False)
        if error_msg:
            self._signin_error.setText(error_msg)
            self._signin_error.show()
        else:
            self._signin_error.hide()
        self.stack.setCurrentWidget(self._page_signin)

    def _show_loading(self, title: str, subtitle: str = "Please wait…") -> None:
        self._loading_label.setText(title)
        self._loading_sub.setText(subtitle)
        self.stack.setCurrentWidget(self._page_loading)

    def _show_notice(self, title: str, body: str, show_retry: bool = True) -> None:
        self._notice_title.setText(title)
        self._notice_body.setText(body)
        self._notice_retry_btn.setVisible(show_retry)
        self.stack.setCurrentWidget(self._page_notice)

    def _set_signin_busy(self, busy: bool) -> None:
        self._is_busy = busy
        enabled = self.config.is_configured and not busy
        self._email_input.setEnabled(not busy)
        self._password_input.setEnabled(not busy)
        self._signin_btn.setEnabled(enabled)
        self._signin_btn.setText("Signing in…" if busy else "Sign in")

    def _toggle_password_visibility(self) -> None:
        if self._password_input.echoMode() == QLineEdit.EchoMode.Password:
            self._password_input.setEchoMode(QLineEdit.EchoMode.Normal)
            self._toggle_pwd_btn.setText("Hide")
        else:
            self._password_input.setEchoMode(QLineEdit.EchoMode.Password)
            self._toggle_pwd_btn.setText("Show")

    def _on_display_mode_changed(self, checked: bool) -> None:
        self._fullscreen_mode = bool(checked)

    # ------------------------------------------------------------------
    # Auth flow
    # ------------------------------------------------------------------
    def _on_sign_in_clicked(self) -> None:
        if self._is_busy or not self.config.is_configured:
            return
        email = self._email_input.text().strip()
        password = self._password_input.text()
        if not email or not password:
            self._signin_error.setText("Enter your school email and password.")
            self._signin_error.show()
            return

        self._signin_error.hide()
        self._set_signin_busy(True)
        self._show_loading("Authenticating…", "Signing in with your institutional account.")

        def task(progress: Callable[[str, str], None]) -> AuthSession:
            progress("Authenticating…", "Connecting to Supabase Auth.")
            return self.api.sign_in(email, password)

        def done(session: Optional[AuthSession], err: Optional[BaseException]) -> None:
            self._set_signin_busy(False)
            if err is not None:
                msg = err.message if isinstance(err, ApiError) else f"Sign-in failed ({type(err).__name__})."
                self._signin_error.setText(msg)
                self._signin_error.show()
                self.stack.setCurrentWidget(self._page_signin)
                return
            assert session is not None
            self._session = session
            self._session_generation += 1
            self._password_input.clear()
            self._load_workspace()

        self._dispatch("signin", task, done, on_progress=self._update_loading_progress)

    def _on_sign_out_clicked(self) -> None:
        self._teardown_active_session(show_ended_screen=False)
        session = self._session
        self._session = None
        self._profile = None
        self._assigned = None
        self._endpoint = None
        self._status_sample = None
        self._session_generation += 1

        if session is not None:
            def task(_progress: Callable[[str, str], None]) -> None:
                try:
                    self.api.sign_out(session.access_token)
                except Exception:
                    pass

            self._dispatch("signout", task, lambda _r, _e: None)

        self._show_signin()

    # ------------------------------------------------------------------
    # Workspace claiming & status probing
    # ------------------------------------------------------------------
    def _load_workspace(self) -> None:
        session = self._session
        if session is None:
            self._show_signin()
            return

        gen = self._session_generation
        self._assigned = None
        self._endpoint = None
        self._status_sample = None
        self._show_loading(
            "Claiming your lab VM…",
            "Checking student profile and available virtual machines.",
        )

        def task(
            progress: Callable[[str, str], None],
        ) -> tuple[WorkspaceResult, Optional[ResolvedBrokerEndpoint], Optional[VmStatusSample], Optional[ApiError]]:
            ws_res = self.api.load_workspace(
                session.access_token,
                session.user_id,
                on_progress=progress,
            )
            if ws_res.kind != WorkspaceStateKind.ASSIGNED or ws_res.assigned is None:
                return ws_res, None, None, None

            if ws_res.assigned.lan_url:
                progress("Checking LAN Direct…", "Probing local lab network (1.5s timeout).")
            else:
                progress("Selecting tunnel endpoint…", "No LAN Direct URL configured; using Cloudflare Tunnel.")

            endpoint = resolve_broker_endpoint(
                lan_url=ws_res.assigned.lan_url,
                tunnel_url=ws_res.assigned.hostname,
                fallback_url=self.config.supabase_url,
                timeout_seconds=self.config.probe_timeout,
            )

            transport = "LAN Direct" if endpoint.is_lan_direct else "Cloudflare Tunnel"
            progress("Checking VM status…", f"Querying broker over {transport}.")
            status_err: Optional[ApiError] = None
            sample: Optional[VmStatusSample] = None
            try:
                sample = self.api.get_vm_status(endpoint.base_url, session.access_token)
            except ApiError as exc:
                status_err = exc
            return ws_res, endpoint, sample, status_err

        def done(payload: Any, err: Optional[BaseException]) -> None:
            if gen != self._session_generation:
                return
            if err is not None:
                if isinstance(err, ApiError) and err.is_auth_expired:
                    self._session = None
                    self._show_signin(err.message)
                    return
                msg = err.message if isinstance(err, ApiError) else "We couldn't load your workspace. Please try again."
                self._show_notice("Workspace unavailable", msg, show_retry=True)
                return

            ws_res, endpoint, sample, status_err = payload
            self._profile = ws_res.profile

            if ws_res.kind == WorkspaceStateKind.ACCOUNT_NOT_PROVISIONED:
                self._show_notice(
                    "Account setup needed",
                    "This signed-in account does not have an active student profile. "
                    "Ask your institution to verify its MobiDesk roster before trying again.",
                    show_retry=False,
                )
                return
            if ws_res.kind == WorkspaceStateKind.POOL_BUSY:
                self.stack.setCurrentWidget(self._page_pool_busy)
                return
            if ws_res.kind == WorkspaceStateKind.NO_ASSIGNMENT:
                self._show_notice(
                    "Your Cloud PC",
                    "No Cloud PC is assigned to your account. Contact the lab administrator.",
                    show_retry=True,
                )
                return
            if ws_res.kind == WorkspaceStateKind.ASSIGNMENT_INVALID:
                self._show_notice(
                    "Assignment review needed",
                    "Your Cloud PC assignment needs administrator review.",
                    show_retry=True,
                )
                return

            self._assigned = ws_res.assigned
            self._endpoint = endpoint
            self._status_sample = None

            self._dash_info.hide()
            if status_err is not None:
                if status_err.is_auth_expired:
                    self._session = None
                    self._show_signin(status_err.message)
                    return
                if status_err.is_rate_limited:
                    self._cooldown_until_mono = time.monotonic() + status_err.retry_after_seconds
                self._dash_error.setText(status_err.message)
                self._dash_error.show()
            elif sample is not None and self._assigned is not None:
                if is_tag_matching(self._assigned.assignment_tag, sample.assignment_tag, self._assigned.display_label):
                    self._status_sample = sample
                    self._dash_error.hide()
                else:
                    self._dash_error.setText("We could not verify your assigned Cloud PC. Try again.")
                    self._dash_error.show()

            self._render_dashboard()
            self.stack.setCurrentWidget(self._page_dashboard)

        self._dispatch("load_workspace", task, done, on_progress=self._update_loading_progress)

    def _render_dashboard(self) -> None:
        if self._session:
            self._dash_email_lbl.setText(self._session.email)
        if self._profile:
            self._welcome_lbl.setText(f"Welcome, {self._profile.name}")
            if self._profile.college.strip():
                self._college_lbl.setText(self._profile.college)
                self._college_lbl.show()
            else:
                self._college_lbl.hide()

        if self._assigned:
            self._vm_name_lbl.setText(self._assigned.display_label)

        if self._endpoint and self._endpoint.is_lan_direct:
            self._transport_badge.setText("LAN Direct")
            self._transport_badge.setStyleSheet(badge_style(LAN_BG, LAN_BORDER, LAN_TEXT))
        else:
            self._transport_badge.setText("Cloudflare Tunnel")
            self._transport_badge.setStyleSheet(badge_style(TUNNEL_BG, TUNNEL_BORDER, TUNNEL_TEXT))

        sample = self._status_sample
        if sample and sample.is_online:
            self._status_pill.setText("● Online")
            self._status_pill.setStyleSheet(badge_style(EMERALD_CONTAINER, EMERALD_HOVER, EMERALD_TEXT))
        elif sample and sample.is_pending:
            self._status_pill.setText("● Starting...")
            self._status_pill.setStyleSheet(badge_style(AMBER_BG, AMBER_BORDER, AMBER_TEXT))
        else:
            self._status_pill.setText("● Offline")
            self._status_pill.setStyleSheet(badge_style(ERROR_BG, ERROR_BORDER, ERROR_TEXT))

        p_label, p_desc = get_lifecycle_copy(sample.lifecycle if sample else None)
        self._power_heading.setText(f"Power: {p_label}")
        self._power_desc.setText(p_desc)

        t_label, t_desc = get_transport_copy(sample.rdp_transport if sample else None)
        self._rdp_heading.setText(f"Remote Desktop: {t_label}")
        self._rdp_desc.setText(t_desc)

        self._tick_ui_timers()

    def _tick_ui_timers(self) -> None:
        now = time.monotonic()
        if self.stack.currentWidget() == self._page_dashboard:
            if self._is_busy:
                self._age_lbl.setText("Checking status…")
            elif self._status_sample is not None:
                self._age_lbl.setText(self._status_sample.relative_age_text(now))
            else:
                self._age_lbl.setText("Status not checked yet")

            cooldown = now < self._cooldown_until_mono
            can_connect = (
                self._assigned is not None
                and not self._is_busy
                and not cooldown
                and (
                    self._status_sample is None
                    or not self._status_sample.is_fresh(now)
                    or not (
                        self._status_sample.lifecycle.is_known_negative
                        or self._status_sample.rdp_transport.is_known_negative
                    )
                )
            )
            self._connect_btn.setEnabled(can_connect)
            self._refresh_btn.setEnabled(not self._is_busy and not cooldown)

        elif self.stack.currentWidget() == self._page_active and self._session_started_mono > 0:
            elapsed = max(0, int(now - self._session_started_mono))
            mins, secs = divmod(elapsed, 60)
            hrs, mins = divmod(mins, 60)
            if hrs > 0:
                self._active_elapsed_lbl.setText(f"Elapsed: {hrs:02d}:{mins:02d}:{secs:02d}")
            else:
                self._active_elapsed_lbl.setText(f"Elapsed: {mins:02d}:{secs:02d}")

    def _set_dashboard_busy(self, busy: bool, connect_label: str = "Connect") -> None:
        self._is_busy = busy
        self._connect_btn.setText(connect_label)
        self._tick_ui_timers()

    def _on_refresh_clicked(self) -> None:
        if self._is_busy or self._session is None or self._assigned is None:
            return
        if time.monotonic() < self._cooldown_until_mono:
            return

        session = self._session
        assigned = self._assigned
        gen = self._session_generation
        self._dash_error.hide()
        self._set_dashboard_busy(True)

        def task(_progress: Callable[[str, str], None]) -> tuple[ResolvedBrokerEndpoint, VmStatusSample]:
            endpoint = resolve_broker_endpoint(
                lan_url=assigned.lan_url,
                tunnel_url=assigned.hostname,
                fallback_url=self.config.supabase_url,
                timeout_seconds=self.config.probe_timeout,
            )
            sample = self.api.get_vm_status(endpoint.base_url, session.access_token)
            return endpoint, sample

        def done(payload: Any, err: Optional[BaseException]) -> None:
            if gen != self._session_generation:
                return
            self._set_dashboard_busy(False)
            if err is not None:
                if isinstance(err, ApiError):
                    if err.is_auth_expired:
                        self._session = None
                        self._show_signin(err.message)
                        return
                    if err.is_rate_limited:
                        self._cooldown_until_mono = time.monotonic() + err.retry_after_seconds
                    self._dash_error.setText(err.message)
                else:
                    self._dash_error.setText("We could not verify your assigned Cloud PC. Try again.")
                self._dash_error.show()
                self._status_sample = None
                self._render_dashboard()
                return

            endpoint, sample = payload
            self._endpoint = endpoint
            if is_tag_matching(assigned.assignment_tag, sample.assignment_tag, assigned.display_label):
                self._status_sample = sample
                self._dash_error.hide()
            else:
                self._status_sample = None
                self._dash_error.setText("We could not verify your assigned Cloud PC. Try again.")
                self._dash_error.show()
            self._render_dashboard()

        self._dispatch("refresh_status", task, done)

    # ------------------------------------------------------------------
    # Session grant + local loopback WebSocket relay + mstsc.exe launch
    # ------------------------------------------------------------------
    def _on_connect_clicked(self) -> None:
        if self._is_busy or self._session is None or self._assigned is None:
            return
        if time.monotonic() < self._cooldown_until_mono:
            return

        session = self._session
        assigned = self._assigned
        fullscreen = self._fullscreen_mode
        gen = self._session_generation

        self._dash_error.hide()
        self._set_dashboard_busy(True, connect_label="Connecting…")

        def task(_progress: Callable[[str, str], None]) -> tuple[ResolvedBrokerEndpoint, VmStatusSample, LocalRdpRelayBridge, int]:
            endpoint = resolve_broker_endpoint(
                lan_url=assigned.lan_url,
                tunnel_url=assigned.hostname,
                fallback_url=self.config.supabase_url,
                timeout_seconds=self.config.probe_timeout,
            )
            sample = self.api.get_vm_status(endpoint.base_url, session.access_token)
            if not is_tag_matching(assigned.assignment_tag, sample.assignment_tag, assigned.display_label):
                raise ApiError("We could not verify your assigned Cloud PC. Try again.")
            if sample.lifecycle == VmLifecycle.STOPPED:
                raise ApiError("Your Cloud PC is powered off. Contact the lab administrator.")
            if sample.lifecycle == VmLifecycle.STARTING:
                raise ApiError("Your Cloud PC is starting or is not ready yet.")
            if sample.lifecycle != VmLifecycle.RUNNING or sample.rdp_transport != RdpTransport.RDP_NEGOTIATION_OK:
                raise ApiError("Your Cloud PC cannot be reached right now.")

            grant = self.api.request_session_grant(endpoint.base_url, session.access_token)
            ws_url = build_ws_relay_url(endpoint.base_url, grant.relay_path)

            relay = LocalRdpRelayBridge(ws_url, grant.grant)
            local_port = relay.start(timeout=12.0)
            return endpoint, sample, relay, local_port

        def done(payload: Any, err: Optional[BaseException]) -> None:
            if gen != self._session_generation:
                if err is None and payload is not None:
                    payload[2].stop()
                return

            if err is not None:
                self._set_dashboard_busy(False)
                if isinstance(err, ApiError):
                    if err.is_auth_expired:
                        self._session = None
                        self._show_signin(err.message)
                        return
                    if err.is_rate_limited:
                        self._cooldown_until_mono = time.monotonic() + err.retry_after_seconds
                    self._dash_error.setText(err.message)
                else:
                    self._dash_error.setText(f"Could not start remote desktop relay: {err}")
                self._dash_error.show()
                self._render_dashboard()
                return

            endpoint, sample, relay, local_port = payload
            self._endpoint = endpoint
            self._status_sample = sample

            try:
                mstsc = MstscSession.launch(
                    local_port,
                    username=self.config.default_rdp_username,
                    fullscreen=fullscreen,
                )
            except Exception as exc:
                relay.stop()
                self._set_dashboard_busy(False)
                self._dash_error.setText(f"Could not launch Remote Desktop (mstsc.exe): {exc}")
                self._dash_error.show()
                self._render_dashboard()
                return

            self._set_dashboard_busy(False)
            self._relay = relay
            self._mstsc = mstsc
            self._active_vm_id = assigned.vm_id
            self._session_started_mono = time.monotonic()
            self._last_heartbeat_ok = None
            self._tearing_down_session = False

            self._active_vm_lbl.setText(assigned.display_label)
            if endpoint.is_lan_direct:
                self._active_transport_badge.setText("LAN Direct")
                self._active_transport_badge.setStyleSheet(badge_style(LAN_BG, LAN_BORDER, LAN_TEXT))
            else:
                self._active_transport_badge.setText("Cloudflare Tunnel")
                self._active_transport_badge.setStyleSheet(badge_style(TUNNEL_BG, TUNNEL_BORDER, TUNNEL_TEXT))

            self._active_elapsed_lbl.setText("Elapsed: 00:00")
            self._active_heartbeat_lbl.setText(
                f"Heartbeat: active (every {self.config.heartbeat_interval_seconds}s)"
            )
            self.stack.setCurrentWidget(self._page_active)
            self._session_watch_timer.start()
            self._heartbeat_timer.start()

        self._dispatch("connect", task, done)

    def _send_heartbeat(self) -> None:
        session = self._session
        vm_id = self._active_vm_id
        if not session or not vm_id:
            return

        def task(_progress: Callable[[str, str], None]) -> bool:
            return self.api.heartbeat_vm(session.access_token, vm_id)

        def done(ok: Any, _err: Optional[BaseException]) -> None:
            if self._active_vm_id != vm_id:
                return
            self._last_heartbeat_ok = bool(ok)
            ts = time.strftime("%H:%M:%S")
            if ok:
                self._active_heartbeat_lbl.setText(f"Heartbeat: OK at {ts}")
            else:
                self._active_heartbeat_lbl.setText(f"Heartbeat: retrying ({ts})")

        self._dispatch("heartbeat", task, done)

    def _poll_active_session(self) -> None:
        if self._tearing_down_session:
            return
        if self._mstsc is None:
            return
        if not self._mstsc.is_running():
            self._teardown_active_session(show_ended_screen=True)
            return
        if self._relay is not None and not self._relay.is_running:
            self._teardown_active_session(show_ended_screen=True)

    def _on_disconnect_clicked(self) -> None:
        self._teardown_active_session(show_ended_screen=True)

    def _teardown_active_session(self, *, show_ended_screen: bool, sync_release: bool = False) -> None:
        if self._tearing_down_session:
            return
        self._tearing_down_session = True

        self._session_watch_timer.stop()
        self._heartbeat_timer.stop()

        mstsc = self._mstsc
        relay = self._relay
        vm_id = self._active_vm_id
        session = self._session

        self._mstsc = None
        self._relay = None
        self._active_vm_id = None
        self._session_started_mono = 0.0

        if mstsc is not None:
            mstsc.terminate()
        if relay is not None:
            relay.stop()

        if session is not None and vm_id:
            if sync_release:
                try:
                    self.api.release_vm(session.access_token, vm_id)
                except Exception:
                    pass
            else:
                self._dispatch(
                    "release_vm",
                    lambda _p: self.api.release_vm(session.access_token, vm_id),
                    lambda _r, _e: None,
                )

        self._assigned = None
        self._endpoint = None
        self._status_sample = None
        self._tearing_down_session = False

        if show_ended_screen:
            self._ended_body.setText("Session ended. Your lab VM is being reset.")
            self.stack.setCurrentWidget(self._page_ended)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self._mstsc is not None or self._relay is not None or self._active_vm_id:
            self._teardown_active_session(show_ended_screen=False, sync_release=True)
        super().closeEvent(event)


def center_window(window: QMainWindow) -> None:
    screen = QApplication.primaryScreen()
    if screen is None:
        return
    geo = screen.availableGeometry()
    x = geo.x() + (geo.width() - window.width()) // 2
    y = geo.y() + (geo.height() - window.height()) // 2
    window.move(x, y)
