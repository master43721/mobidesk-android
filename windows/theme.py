"""Dark slate + emerald design system matching MobiDeskTheme.kt."""

from __future__ import annotations

# Exact tokens from MobiDeskTheme.kt & MobiDeskApp.kt
SLATE_BG = "#0B0F19"
SURFACE_CARD = "#131A2A"
SURFACE_ELEVATED = "#1A2234"
SURFACE_MUTED = "#1E293B"
BORDER_SLATE = "#243047"
TEXT_WHITE = "#F8FAFC"
TEXT_MUTED = "#94A3B8"
TEXT_DISABLED = "#64748B"

EMERALD = "#10B981"
EMERALD_HOVER = "#059669"
EMERALD_PRESSED = "#047857"
EMERALD_CONTAINER = "#064E3B"
EMERALD_TEXT = "#34D399"

LAN_BG = "#0C2D48"
LAN_BORDER = "#0284C7"
LAN_TEXT = "#38BDF8"

TUNNEL_BG = "#1A2234"
TUNNEL_BORDER = "#334155"
TUNNEL_TEXT = "#CBD5E1"

AMBER_BG = "#451A03"
AMBER_BORDER = "#D97706"
AMBER_TEXT = "#FBBF24"

ERROR_RED = "#EF4444"
ERROR_BG = "#381116"
ERROR_BORDER = "#7F1D1D"
ERROR_TEXT = "#FCA5A5"

STYLESHEET = f"""
QMainWindow, QWidget#root {{
    background-color: {SLATE_BG};
    color: {TEXT_WHITE};
    font-family: "Segoe UI", "Inter", system-ui, sans-serif;
    font-size: 13px;
}}

QLabel {{
    color: {TEXT_WHITE};
    background-color: transparent;
}}

QLabel#appTitle {{
    font-size: 22px;
    font-weight: 700;
    color: {TEXT_WHITE};
}}

QLabel#appTitleLarge {{
    font-size: 26px;
    font-weight: 700;
    color: {TEXT_WHITE};
}}

QLabel#tagline {{
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1.2px;
    color: {EMERALD};
}}

QLabel#headline {{
    font-size: 24px;
    font-weight: 600;
    color: {TEXT_WHITE};
}}

QLabel#cardTitle {{
    font-size: 19px;
    font-weight: 700;
    color: {TEXT_WHITE};
}}

QLabel#sectionTitle {{
    font-size: 16px;
    font-weight: 600;
    color: {TEXT_WHITE};
}}

QLabel#rowHeading {{
    font-size: 13px;
    font-weight: 600;
    color: {TEXT_WHITE};
}}

QLabel#muted {{
    font-size: 13px;
    color: {TEXT_MUTED};
}}

QLabel#mutedSmall {{
    font-size: 12px;
    color: {TEXT_MUTED};
}}

QLabel#errorBanner {{
    background-color: {ERROR_BG};
    border: 1px solid {ERROR_BORDER};
    border-radius: 12px;
    color: {ERROR_TEXT};
    font-size: 13px;
    font-weight: 600;
    padding: 12px 14px;
}}

QLabel#infoBanner {{
    background-color: {SURFACE_CARD};
    border: 1px solid {BORDER_SLATE};
    border-radius: 12px;
    color: {TEXT_MUTED};
    font-size: 13px;
    padding: 12px 14px;
}}

QFrame#card {{
    background-color: {SURFACE_CARD};
    border: 1px solid {BORDER_SLATE};
    border-radius: 18px;
}}

QFrame#subCard {{
    background-color: {SURFACE_ELEVATED};
    border: 1px solid {BORDER_SLATE};
    border-radius: 14px;
}}

QFrame#divider {{
    background-color: {BORDER_SLATE};
    max-height: 1px;
    min-height: 1px;
    border: none;
}}

QFrame#vmIconBox {{
    background-color: {EMERALD_CONTAINER};
    border-radius: 12px;
    border: none;
}}

QFrame#sessionBar {{
    background-color: {SURFACE_CARD};
    border: 1px solid {EMERALD_HOVER};
    border-radius: 18px;
}}

QLineEdit {{
    background-color: {SURFACE_ELEVATED};
    border: 1px solid {BORDER_SLATE};
    border-radius: 12px;
    padding: 11px 14px;
    color: {TEXT_WHITE};
    font-size: 14px;
    selection-background-color: {EMERALD};
}}

QLineEdit:focus {{
    border: 1px solid {EMERALD};
    background-color: {SURFACE_CARD};
}}

QLineEdit:disabled {{
    color: {TEXT_DISABLED};
    background-color: #101622;
}}

QPushButton#primaryBtn {{
    background-color: {EMERALD};
    color: #FFFFFF;
    border: none;
    border-radius: 12px;
    font-size: 14px;
    font-weight: 700;
    padding: 12px 20px;
    min-height: 22px;
}}

QPushButton#primaryBtn:hover {{
    background-color: {EMERALD_HOVER};
}}

QPushButton#primaryBtn:pressed {{
    background-color: {EMERALD_PRESSED};
}}

QPushButton#primaryBtn:disabled {{
    background-color: {SURFACE_MUTED};
    color: {TEXT_DISABLED};
}}

QPushButton#secondaryBtn {{
    background-color: {SURFACE_ELEVATED};
    color: {TEXT_WHITE};
    border: 1px solid {BORDER_SLATE};
    border-radius: 12px;
    font-size: 13px;
    font-weight: 600;
    padding: 10px 18px;
    min-height: 20px;
}}

QPushButton#secondaryBtn:hover {{
    background-color: {SURFACE_MUTED};
    border-color: #334155;
}}

QPushButton#secondaryBtn:disabled {{
    color: {TEXT_DISABLED};
}}

QPushButton#dangerBtn {{
    background-color: {ERROR_BG};
    color: {ERROR_TEXT};
    border: 1px solid {ERROR_BORDER};
    border-radius: 12px;
    font-size: 13px;
    font-weight: 700;
    padding: 10px 18px;
    min-height: 20px;
}}

QPushButton#dangerBtn:hover {{
    background-color: #4C161D;
    border-color: {ERROR_RED};
}}

QPushButton#ghostBtn {{
    background-color: transparent;
    color: {TEXT_MUTED};
    border: none;
    border-radius: 10px;
    font-size: 13px;
    font-weight: 600;
    padding: 8px 12px;
}}

QPushButton#ghostBtn:hover {{
    background-color: {SURFACE_ELEVATED};
    color: {TEXT_WHITE};
}}

QPushButton#ghostDangerBtn {{
    background-color: transparent;
    color: {ERROR_RED};
    border: none;
    border-radius: 10px;
    font-size: 13px;
    font-weight: 600;
    padding: 8px 12px;
}}

QPushButton#ghostDangerBtn:hover {{
    background-color: {ERROR_BG};
    color: {ERROR_TEXT};
}}

QPushButton#segBtn {{
    background-color: {SURFACE_ELEVATED};
    color: {TEXT_MUTED};
    border: 1px solid {BORDER_SLATE};
    border-radius: 10px;
    font-size: 12px;
    font-weight: 600;
    padding: 7px 14px;
}}

QPushButton#segBtn:checked {{
    background-color: {EMERALD_CONTAINER};
    color: {EMERALD_TEXT};
    border: 1px solid {EMERALD};
}}

QPushButton#segBtn:hover:!checked {{
    color: {TEXT_WHITE};
    border-color: #334155;
}}
"""


def badge_style(bg: str, border: str, fg: str) -> str:
    return (
        f"background-color: {bg}; "
        f"border: 1px solid {border}; "
        f"border-radius: 11px; "
        f"color: {fg}; "
        f"font-size: 11px; "
        f"font-weight: 700; "
        f"padding: 3px 10px;"
    )
