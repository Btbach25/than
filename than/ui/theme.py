"""Colours, fonts and styles shared by every window."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QFont

from than import macos

INDIGO = "#34468F"
INK = "#1A2450"
WHITE = "#FFFFFF"
PAPER = "#F3F5FB"
MUTED_INK = "#55608A"
YELLOW = "#F6D77A"
CORAL = "#F2B8A8"
MINT = "#A9D8C6"

CHECK = (Path(__file__).resolve().parent.parent / "assets" / "ui" / "check.png").as_posix()

BORDER = 2  # border width in logical pixels
FONT_FAMILIES = ["Helvetica Neue"] if macos.ON_MAC else ["Segoe UI", "Noto Sans", "DejaVu Sans"]


def font(size: int = 13, bold: bool = False) -> QFont:
    """The system font, sized in logical pixels."""
    result = QFont()
    result.setFamilies(FONT_FAMILIES)
    result.setPixelSize(size)
    result.setBold(bold)
    return result


STYLESHEET = f"""
QWidget {{ color: {INK}; }}
QDialog, #panel {{ background: {WHITE}; }}
#panel {{ border: {BORDER}px solid {INK}; }}
#header {{ background: {INDIGO}; border-bottom: {BORDER}px solid {INK}; }}
#header QLabel {{ color: {WHITE}; }}

#incident {{ background: {PAPER}; border: {BORDER}px solid {INK}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: {WHITE}; }}

QGroupBox {{
    background: {PAPER}; border: {BORDER}px solid {INK};
    margin-top: 26px; padding: 6px; font-weight: bold;
}}
QGroupBox::title {{ subcontrol-origin: margin; subcontrol-position: top left; padding: 4px 0; }}

QPushButton {{
    background: {WHITE}; border: {BORDER}px solid {INK}; border-radius: 0; padding: 5px 14px;
}}
QPushButton[joined="true"] {{ border-left: 0; }}  /* a button that follows another in a row */
QPushButton:hover {{ background: {MINT}; }}
QPushButton:focus {{ border-color: {INDIGO}; background: {PAPER}; }}
QPushButton:pressed, QPushButton:checked {{ background: {INDIGO}; color: {WHITE}; }}
QPushButton:checked:focus {{ border-color: {YELLOW}; }}
QPushButton:disabled {{ background: #DDE1EC; color: #6B7490; }}
QPushButton#step {{ padding: 0; font-weight: bold; }}
QPushButton#primary {{ background: {YELLOW}; font-weight: bold; }}
QPushButton#primary:hover, QPushButton#primary:focus {{ background: {MINT}; }}

QSpinBox, QTimeEdit, QLineEdit {{
    background: {WHITE}; border: {BORDER}px solid {INK}; border-radius: 0; padding: 3px 6px;
    selection-background-color: {INDIGO}; selection-color: {WHITE};
}}
QSpinBox:focus, QTimeEdit:focus {{ border-color: {INDIGO}; background: {YELLOW}; }}

QToolButton#tile {{ background: {PAPER}; border: {BORDER}px solid {INK}; padding: 2px; }}
QToolButton#tile:hover, QToolButton#tile:focus {{ background: {MINT}; }}
QToolButton#tile:disabled {{ border-color: #B9C0D6; color: {MUTED_INK}; }}

/* Drawn here, because the system's own boxes are white on white when the computer is in dark mode. */
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 14px; height: 14px; border: {BORDER}px solid {INK}; background: {WHITE}; }}
QCheckBox::indicator:hover {{ background: {MINT}; }}
QCheckBox::indicator:focus {{ background: {YELLOW}; }}
QCheckBox::indicator:checked {{ background: {INDIGO}; image: url("{CHECK}"); }}
QCheckBox::indicator:checked:focus {{ border-color: {YELLOW}; }}
QToolTip {{ background: {WHITE}; color: {INK}; border: 1px solid {INK}; padding: 3px; }}

QMenu {{ background: {WHITE}; border: {BORDER}px solid {INK}; padding: 4px; }}
QMenu::item {{ padding: 6px 24px; }}
QMenu::item:selected {{ background: {INDIGO}; color: {WHITE}; }}
QMenu::item:disabled {{ color: #9AA2BD; }}
QMenu::indicator {{ width: 8px; height: 8px; left: 7px; border: {BORDER}px solid {INK}; }}
QMenu::indicator:checked {{ background: {CORAL}; }}
QMenu::separator {{ height: {BORDER}px; background: {INK}; margin: 4px; }}
"""
