"""Application color palettes."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from PySide6.QtGui import QColor
from src.services.settings import (
    CUSTOM_THEME_COLOR_DEFAULTS,
    ThemeName,
)


@dataclass(frozen=True)
class ThemeColors:
    background: str
    foreground: str
    heading: str
    body: str
    muted: str
    card: str
    border: str
    badge_background: str
    badge_foreground: str
    icon_background: str
    nav_active_background: str
    nav_active_border: str
    accent: str
    button_background: str
    button_hover: str


_THEMES = {
    "dark": ThemeColors(
        background="#0b1020",
        foreground="#eef2ff",
        heading="#f4f6ff",
        body="#98a5bf",
        muted="#8290aa",
        card="#111a2b",
        border="#202c41",
        badge_background="#161f31",
        badge_foreground="#aab6ce",
        icon_background="#1b2740",
        nav_active_background="#253553",
        nav_active_border="#435982",
        accent="#8d9cff",
        button_background="#161f31",
        button_hover="#202b42",
    ),
    "light": ThemeColors(
        background="#f4f6fb",
        foreground="#202945",
        heading="#162139",
        body="#596781",
        muted="#6f7f9a",
        card="#ffffff",
        border="#dce3ee",
        badge_background="#e9edf7",
        badge_foreground="#55627d",
        icon_background="#e6ebff",
        nav_active_background="#e0e7ff",
        nav_active_border="#b3c1ed",
        accent="#554dff",
        button_background="#e9eef8",
        button_hover="#dce5f4",
    ),
    "ocean": ThemeColors(
        background="#071923",
        foreground="#e6f4f5",
        heading="#f1ffff",
        body="#a2c3c6",
        muted="#779da1",
        card="#0d242e",
        border="#1d3b45",
        badge_background="#132d38",
        badge_foreground="#b6d2d5",
        icon_background="#163a46",
        nav_active_background="#17414a",
        nav_active_border="#2b777d",
        accent="#4dd0c8",
        button_background="#132d38",
        button_hover="#1e414c",
    ),
    "forest": ThemeColors(
        background="#101b17",
        foreground="#e9f4ed",
        heading="#f1fff5",
        body="#a5bba9",
        muted="#849b8a",
        card="#172820",
        border="#294234",
        badge_background="#1c3226",
        badge_foreground="#b8cebd",
        icon_background="#244332",
        nav_active_background="#204331",
        nav_active_border="#3f7752",
        accent="#79d99a",
        button_background="#1c3226",
        button_hover="#284734",
    ),
    "sunset": ThemeColors(
        background="#21141d",
        foreground="#f9edf2",
        heading="#fff4f3",
        body="#c8a9b5",
        muted="#a88896",
        card="#2b1b27",
        border="#493040",
        badge_background="#352333",
        badge_foreground="#d7bcc8",
        icon_background="#472a3b",
        nav_active_background="#4a2d40",
        nav_active_border="#8d526d",
        accent="#ff9f80",
        button_background="#352333",
        button_hover="#503244",
    ),
    "midnight": ThemeColors(
        background="#0b0b1c",
        foreground="#f1efff",
        heading="#fbfaff",
        body="#b0adca",
        muted="#918eae",
        card="#15152a",
        border="#302e4b",
        badge_background="#201f38",
        badge_foreground="#d0cdef",
        icon_background="#292746",
        nav_active_background="#302b55",
        nav_active_border="#665a9d",
        accent="#b7a5ff",
        button_background="#201f38",
        button_hover="#343251",
    ),
    "aurora": ThemeColors(
        background="#071a1c",
        foreground="#e9f8f2",
        heading="#f4fff9",
        body="#a6c5b8",
        muted="#83a698",
        card="#102725",
        border="#24423b",
        badge_background="#19342e",
        badge_foreground="#c2ded2",
        icon_background="#21443a",
        nav_active_background="#1d493a",
        nav_active_border="#4a8f70",
        accent="#87e0b0",
        button_background="#19342e",
        button_hover="#285143",
    ),
    "rose": ThemeColors(
        background="#1e111a",
        foreground="#f8edf3",
        heading="#fff6fa",
        body="#c5a5b6",
        muted="#a68597",
        card="#2a1925",
        border="#493043",
        badge_background="#352333",
        badge_foreground="#d9bfd0",
        icon_background="#48283d",
        nav_active_background="#51283f",
        nav_active_border="#94506f",
        accent="#ff9bc3",
        button_background="#352333",
        button_hover="#503044",
    ),
    "sand": ThemeColors(
        background="#f4efe6",
        foreground="#382d27",
        heading="#2f251f",
        body="#69564b",
        muted="#826d61",
        card="#fffaf2",
        border="#e1d4c6",
        badge_background="#f0e5d8",
        badge_foreground="#735849",
        icon_background="#f0dfd1",
        nav_active_background="#f1ded0",
        nav_active_border="#d4aa91",
        accent="#a65331",
        button_background="#f0e5d8",
        button_hover="#ead8c8",
    ),
    "liquid_glass": ThemeColors(
        background="#0a1124",
        foreground="#edf4ff",
        heading="#fbfdff",
        body="#bac8e0",
        muted="#91a2c0",
        card="rgba(255, 255, 255, 0.075)",
        border="rgba(205, 224, 255, 0.22)",
        badge_background="rgba(135, 160, 220, 0.16)",
        badge_foreground="#d0dcf2",
        icon_background="rgba(142, 184, 255, 0.18)",
        nav_active_background="rgba(135, 187, 255, 0.2)",
        nav_active_border="rgba(214, 235, 255, 0.52)",
        accent="#9bc5ff",
        button_background="rgba(255, 255, 255, 0.08)",
        button_hover="rgba(255, 255, 255, 0.15)",
    ),
}


def theme_colors(
    theme: ThemeName,
    custom_colors: Mapping[str, str] | None = None,
) -> ThemeColors:
    """Return the palette for a supported theme."""
    if theme == "custom":
        colors = {
            **CUSTOM_THEME_COLOR_DEFAULTS,
            **(custom_colors or {}),
        }
        text = colors["text"]
        accent = colors["accent"]
        surface = colors["surface"]
        return replace(
            _THEMES["dark"],
            background=colors["background"],
            foreground=text,
            heading=text,
            body=text,
            muted=text,
            card=surface,
            border=surface,
            badge_background=surface,
            badge_foreground=text,
            icon_background=accent,
            nav_active_background=accent,
            nav_active_border=accent,
            accent=accent,
            button_background=surface,
            button_hover=accent,
        )
    return _THEMES[theme]


def contrast_text_color(background: str) -> str:
    color = QColor(background)

    def linearize(channel: float) -> float:
        return (
            channel / 12.92
            if channel <= 0.04045
            else ((channel + 0.055) / 1.055) ** 2.4
        )

    luminance = (
        0.2126 * linearize(color.redF())
        + 0.7152 * linearize(color.greenF())
        + 0.0722 * linearize(color.blueF())
    )
    dark_contrast = (luminance + 0.05) / 0.05
    light_contrast = 1.05 / (luminance + 0.05)
    return "#101522" if dark_contrast >= light_contrast else "#F5F8FF"


def stylesheet_for(
    theme: ThemeName,
    custom_colors: Mapping[str, str] | None = None,
) -> str:
    """Return the application stylesheet for the selected theme."""
    colors = theme_colors(theme, custom_colors)
    arrow_icon = (
        "chevron-down-light.svg"
        if QColor(colors.foreground).lightness() > 127
        else "chevron-down-dark.svg"
    )
    tab_text_color = colors.body
    selected_tab_text_color = colors.accent
    if theme == "custom":
        tab_text_color = contrast_text_color(colors.card)
        selected_tab_text_color = contrast_text_color(colors.accent)
    arrow_path = (
        Path(__file__).resolve().parents[2] / "assets" / "icons" / arrow_icon
    ).as_posix()
    stylesheet = f"""
        QWidget#dashboardRoot, QWidget#fullscreenGraphPage,
        QDialog#settingsDialog {{
            background-color: {colors.background};
            color: {colors.foreground};
            font-family: "Inter", "Segoe UI", sans-serif;
        }}
        QLabel#brandMark {{
            background-color: #635bff;
            border-radius: 12px;
            color: white;
            font-size: 19px;
            font-weight: 700;
        }}
        QLabel#brandName {{
            color: {colors.heading};
            font-size: 16px;
            font-weight: 700;
        }}
        QLabel#brandCaption, QLabel#eyebrow {{
            color: {colors.muted};
            font-size: 10px;
            font-weight: 700;
            letter-spacing: 1px;
        }}
        QPushButton#settingsButton, QPushButton#exportStatisticsButton,
        QPushButton#fullscreenBackButton {{
            background-color: {colors.button_background};
            border: 1px solid {colors.border};
            border-radius: 10px;
            color: {colors.foreground};
            font-size: 11px;
            font-weight: 600;
            padding: 9px 13px;
        }}
        QPushButton#settingsButton:hover, QPushButton#exportStatisticsButton:hover,
        QPushButton#fullscreenBackButton:hover {{
            background-color: {colors.button_hover};
        }}
        QLabel#pageTitle {{
            color: {colors.heading};
            font-size: 30px;
            font-weight: 700;
        }}
        QLabel#pageSubtitle {{
            color: {colors.body};
            font-size: 14px;
        }}
        QFrame#metricCard, QFrame#statusCard {{
            background-color: transparent;
            border: 1px solid {colors.border};
            border-radius: 16px;
        }}
        QLabel#metricName {{
            color: {colors.badge_foreground};
            font-size: 13px;
            font-weight: 600;
        }}
        QLabel#metricValue, QLabel#networkMetricValue {{
            color: {colors.heading};
            font-size: 28px;
            font-weight: 700;
        }}
        QLabel#networkMetricValue {{
            font-size: 18px;
        }}
        QLabel#metricState, QLabel#metricDetail {{
            color: {colors.muted};
            font-size: 12px;
        }}
        QLabel#metricDetail {{
            font-size: 11px;
        }}
        QLabel#statusIcon {{
            background-color: {colors.icon_background};
            border-radius: 13px;
            color: {colors.accent};
            font-size: 18px;
            font-weight: 700;
        }}
        QLabel#statusTitle, QLabel#dialogTitle {{
            color: {colors.heading};
            font-weight: 700;
        }}
        QLabel#statusTitle {{
            font-size: 15px;
        }}
        QLabel#statusDescription, QLabel#dialogDescription, QLabel#fieldLabel {{
            color: {colors.body};
            font-size: 13px;
        }}
        QLabel#dialogTitle {{
            font-size: 20px;
        }}
        QLabel#aboutName {{
            color: {colors.heading};
            font-size: 24px;
            font-weight: 700;
        }}
        QLabel#aboutVersion {{
            color: {colors.muted};
            font-size: 13px;
        }}
        QLabel#aboutDescription {{
            color: {colors.body};
            font-size: 13px;
        }}
        QLabel#aboutProjectLink, QLabel#aboutProjectLink a {{
            color: {colors.accent};
            font-size: 13px;
            font-weight: 600;
            text-decoration: none;
        }}
        QLabel#settingsSectionHeading, QLabel#uptimeLabel {{
            color: {colors.muted};
            font-size: 10px;
            font-weight: 700;
            letter-spacing: 1px;
        }}
        QLabel#uptimeValue {{
            color: {colors.heading};
            font-size: 19px;
            font-weight: 700;
        }}
        QComboBox {{
            background-color: {colors.card};
            border: 1px solid {colors.border};
            border-radius: 8px;
            color: {colors.foreground};
            padding: 8px 34px 8px 10px;
        }}
        QComboBox::drop-down {{
            background-color: transparent;
            border-left: 1px solid {colors.border};
            border-top-right-radius: 7px;
            border-bottom-right-radius: 7px;
            subcontrol-origin: padding;
            subcontrol-position: top right;
            width: 26px;
        }}
        QComboBox::down-arrow {{
            image: url("{arrow_path}");
            width: 12px;
            height: 12px;
        }}
        QComboBox:hover, QSpinBox:hover {{
            border-color: {colors.accent};
        }}
        QComboBox:focus, QSpinBox:focus {{
            border: 1px solid {colors.accent};
        }}
        QComboBox QAbstractItemView {{
            background-color: {colors.card};
            border: 1px solid {colors.border};
            color: {colors.foreground};
            outline: 0;
            selection-background-color: {colors.icon_background};
            selection-color: {colors.accent};
        }}
        QSpinBox {{
            background-color: {colors.card};
            border: 1px solid {colors.border};
            border-radius: 8px;
            color: {colors.foreground};
            padding: 7px 9px;
        }}
        QScrollBar:vertical {{
            background-color: transparent;
            margin: 4px 2px;
            width: 10px;
        }}
        QScrollBar:horizontal {{
            background-color: transparent;
            height: 10px;
            margin: 2px 4px;
        }}
        QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
            background-color: {colors.muted};
            border-radius: 5px;
        }}
        QScrollBar::handle:vertical {{
            min-height: 28px;
        }}
        QScrollBar::handle:horizontal {{
            min-width: 28px;
        }}
        QScrollBar::handle:vertical:hover,
        QScrollBar::handle:horizontal:hover {{
            background-color: {colors.accent};
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0;
        }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
            width: 0;
        }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical,
        QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
            background-color: transparent;
        }}
        QDialogButtonBox QPushButton {{
            background-color: {colors.button_background};
            border: 1px solid {colors.border};
            border-radius: 8px;
            color: {colors.foreground};
            min-width: 76px;
            padding: 8px 12px;
        }}
        QDialogButtonBox QPushButton:hover {{
            background-color: {colors.button_hover};
            border-color: {colors.accent};
        }}
        QFrame#settingsPanel {{
            background-color: transparent;
            border: 1px solid {colors.border};
            border-radius: 12px;
        }}
        QTabWidget#settingsTabs,
        QTabWidget#settingsTabs::pane {{
            background-color: transparent;
            border: none;
        }}
        QScrollArea#appearanceScrollArea,
        QWidget#appearanceViewport,
        QWidget#appearanceContent {{
            background-color: transparent;
            border: none;
        }}
        QTabBar#settingsTabBar {{
            background-color: {colors.card};
            border-bottom: 1px solid {colors.border};
            border-top-left-radius: 11px;
            border-top-right-radius: 11px;
        }}
        QTabBar#settingsTabBar::tab {{
            background-color: transparent;
            border: none;
            border-right: 1px solid {colors.border};
            color: {tab_text_color};
            padding: 9px 14px;
        }}
        QTabBar#settingsTabBar::tab:first {{
            border-top-left-radius: 11px;
        }}
        QTabBar#settingsTabBar::tab:last {{
            border-right: none;
            border-top-right-radius: 11px;
        }}
        QTabBar#settingsTabBar::tab:selected {{
            background-color: {colors.icon_background};
            color: {selected_tab_text_color};
        }}
        QCheckBox {{
            color: {colors.body};
            spacing: 9px;
        }}
        QCheckBox::indicator {{
            background-color: {colors.card};
            border: 1px solid {colors.border};
            border-radius: 5px;
            height: 17px;
            width: 17px;
        }}
        QCheckBox::indicator:checked {{
            background-color: {colors.accent};
            border-color: {colors.accent};
        }}
        QToolTip {{
            background-color: {colors.card};
            border: 1px solid {colors.border};
            border-radius: 6px;
            color: {colors.foreground};
            padding: 5px 8px;
        }}
        QMenu {{
            background-color: {colors.card};
            border: 1px solid {colors.border};
            color: {colors.foreground};
            padding: 5px;
        }}
        QMenu::item {{
            border-radius: 5px;
            padding: 6px 24px 6px 10px;
        }}
        QMenu::item:selected {{
            background-color: {colors.icon_background};
            color: {colors.accent};
        }}
        QFrame#navigationSidebar {{
            background-color: transparent;
            border: none;
        }}
        QToolButton#menuButton, QToolButton#navigationButton {{
            background-color: transparent;
            border: 1px solid transparent;
            border-radius: 13px;
            color: {colors.foreground};
            padding: 8px;
            text-align: left;
        }}
        QToolButton#navigationButton {{
            padding: 8px 12px;
        }}
        QToolButton#menuButton:hover, QToolButton#navigationButton:hover {{
            background-color: {colors.button_hover};
        }}
        QToolButton#navigationButton:checked {{
            background-color: {colors.nav_active_background};
            border-color: {colors.nav_active_border};
            color: {colors.accent};
        }}
        QFrame#navigationDivider {{
            background-color: {colors.border};
            border: none;
        }}
        QStackedWidget#dashboardPages {{
            background-color: transparent;
        }}
        QFrame#liveGraphCard {{
            background-color: {colors.card};
            border: 1px solid {colors.border};
            border-radius: 12px;
        }}
        QTableWidget#temperatureTable, QTableView#processTable {{
            alternate-background-color: {colors.badge_background};
            background-color: {colors.card};
            border: 1px solid {colors.border};
            color: {colors.foreground};
            gridline-color: {colors.border};
            selection-background-color: {colors.accent};
        }}
        QTableWidget#temperatureTable QHeaderView::section,
        QTableView#processTable QHeaderView::section {{
            background-color: {colors.badge_background};
            border: none;
            color: {colors.badge_foreground};
            padding: 8px;
        }}
        QPushButton#endProcessButton {{
            background-color: transparent;
            border: 1px solid #d65b63;
            border-radius: 8px;
            color: #d65b63;
            padding: 8px 12px;
        }}
        QPushButton#endProcessButton:hover {{
            background-color: #d65b63;
            color: white;
        }}
        QPushButton#endProcessButton:disabled {{
            border-color: {colors.border};
            color: {colors.muted};
        }}
        QLabel#graphTitle {{
            color: {colors.heading};
            font-size: 13px;
            font-weight: 600;
        }}
        QLabel#graphLegend {{
            font-size: 11px;
            font-weight: 600;
        }}
        QWidget#graphCanvas {{
            background-color: transparent;
        }}
    """
    if theme == "liquid_glass":
        stylesheet += """
        QWidget#dashboardRoot, QWidget#fullscreenGraphPage {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 1, y2: 1,
                stop: 0 #111a36,
                stop: 0.24 #1c2547,
                stop: 0.52 #101a33,
                stop: 0.78 #162c40,
                stop: 1 #0a1429
            );
        }
        QDialog#settingsDialog {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 1, y2: 1,
                stop: 0 #1c2748,
                stop: 0.5 #121e38,
                stop: 1 #193047
            );
        }
        QFrame#metricCard {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 0.9, y2: 1,
                stop: 0 rgba(245, 250, 255, 0.2),
                stop: 0.12 rgba(190, 218, 255, 0.13),
                stop: 0.48 rgba(143, 171, 235, 0.085),
                stop: 1 rgba(104, 139, 206, 0.055)
            );
            border: 1px solid rgba(226, 239, 255, 0.31);
            border-radius: 20px;
        }
        QLabel#metricName {
            color: #c9d8f2;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.7px;
        }
        QLabel#metricValue[metricKey="cpu"] {
            color: #c8d0ff;
        }
        QLabel#metricValue[metricKey="memory"] {
            color: #80e5d4;
        }
        QLabel#metricValue[metricKey="storage"] {
            color: #ffd08d;
        }
        QLabel#networkMetricValue[metricKey="network"] {
            color: #8ce9a7;
        }
        QLabel#metricValue[metricKey="gpu"] {
            color: #ffb39e;
        }
        QLabel#metricValue[metricKey="temperature"] {
            color: #f5cb91;
        }
        QFrame#statusCard {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 1, y2: 0.9,
                stop: 0 rgba(244, 249, 255, 0.17),
                stop: 0.42 rgba(154, 183, 246, 0.095),
                stop: 1 rgba(104, 164, 196, 0.075)
            );
            border: 1px solid rgba(226, 239, 255, 0.31);
            border-radius: 20px;
        }
        QFrame#liveGraphCard {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 0.85, y2: 1,
                stop: 0 rgba(245, 250, 255, 0.18),
                stop: 0.18 rgba(181, 207, 255, 0.11),
                stop: 0.6 rgba(132, 161, 225, 0.075),
                stop: 1 rgba(97, 132, 197, 0.05)
            );
            border: 1px solid rgba(220, 237, 255, 0.29);
            border-radius: 18px;
        }
        QLabel#brandMark {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 1, y2: 1,
                stop: 0 #d9f4ff,
                stop: 0.28 #9bc5ff,
                stop: 1 #827cff
            );
            border: 1px solid rgba(243, 250, 255, 0.62);
            border-radius: 14px;
            color: #10152b;
        }
        QLabel#statusIcon {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 1, y2: 1,
                stop: 0 rgba(229, 244, 255, 0.28),
                stop: 1 rgba(133, 170, 255, 0.13)
            );
            border: 1px solid rgba(224, 240, 255, 0.42);
            border-radius: 15px;
            color: #e7f2ff;
        }
        QPushButton#settingsButton, QPushButton#exportStatisticsButton,
        QPushButton#fullscreenBackButton,
        QDialogButtonBox QPushButton {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 0, y2: 1,
                stop: 0 rgba(247, 251, 255, 0.21),
                stop: 0.45 rgba(188, 214, 255, 0.105),
                stop: 1 rgba(132, 160, 220, 0.07)
            );
            border: 1px solid rgba(226, 239, 255, 0.34);
            border-radius: 13px;
        }
        QPushButton#settingsButton:hover, QPushButton#exportStatisticsButton:hover,
        QPushButton#fullscreenBackButton:hover,
        QDialogButtonBox QPushButton:hover {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 0, y2: 1,
                stop: 0 rgba(242, 249, 255, 0.29),
                stop: 1 rgba(155, 197, 255, 0.17)
            );
            border-color: rgba(223, 240, 255, 0.64);
        }
        QComboBox, QSpinBox {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 0, y2: 1,
                stop: 0 rgba(245, 250, 255, 0.16),
                stop: 1 rgba(132, 163, 225, 0.08)
            );
            border: 1px solid rgba(219, 236, 255, 0.27);
            border-radius: 11px;
        }
        QComboBox::drop-down {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 0, y2: 1,
                stop: 0 rgba(245, 250, 255, 0.1),
                stop: 1 rgba(132, 163, 225, 0.035)
            );
            border-left: 1px solid rgba(219, 236, 255, 0.2);
            border-top-right-radius: 10px;
            border-bottom-right-radius: 10px;
        }
        QComboBox QAbstractItemView {
            background-color: #182440;
            border: 1px solid rgba(220, 237, 255, 0.38);
            selection-background-color: rgba(146, 190, 255, 0.28);
            selection-color: #f3f8ff;
        }
        QTableWidget#temperatureTable, QTableView#processTable {
            alternate-background-color: rgba(179, 205, 255, 0.075);
            background-color: rgba(228, 239, 255, 0.07);
            border: 1px solid rgba(220, 237, 255, 0.32);
            border-radius: 14px;
            gridline-color: rgba(220, 237, 255, 0.12);
            selection-background-color: rgba(137, 183, 255, 0.28);
        }
        QTableWidget#temperatureTable QHeaderView::section,
        QTableView#processTable QHeaderView::section {
            background-color: rgba(213, 230, 255, 0.12);
            border-bottom: 1px solid rgba(220, 237, 255, 0.22);
            color: #e6f0ff;
        }
        QToolTip {
            background-color: #1b2947;
            border: 1px solid rgba(220, 237, 255, 0.4);
            border-radius: 10px;
            padding: 7px 10px;
        }
        QToolButton#navigationButton:checked {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 0, y2: 1,
                stop: 0 rgba(239, 248, 255, 0.34),
                stop: 0.36 rgba(169, 207, 255, 0.24),
                stop: 1 rgba(118, 148, 220, 0.15)
            );
            border-color: rgba(235, 247, 255, 0.72);
            color: #f3f8ff;
        }
        QFrame#navigationSidebar {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 1, y2: 1,
                stop: 0 rgba(250, 253, 255, 0.19),
                stop: 0.18 rgba(183, 211, 255, 0.105),
                stop: 0.58 rgba(148, 177, 235, 0.06),
                stop: 1 rgba(255, 255, 255, 0.035)
            );
            border: 1px solid rgba(226, 240, 255, 0.31);
            border-radius: 22px;
        }
        QToolButton#menuButton, QToolButton#navigationButton {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 0, y2: 1,
                stop: 0 rgba(250, 253, 255, 0.15),
                stop: 0.42 rgba(188, 214, 255, 0.075),
                stop: 1 rgba(255, 255, 255, 0.025)
            );
            border: 1px solid rgba(228, 241, 255, 0.16);
            border-radius: 15px;
        }
        QFrame#settingsPanel {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 1, y2: 1,
                stop: 0 rgba(238, 248, 255, 0.075),
                stop: 1 rgba(133, 164, 225, 0.055)
            );
            border: 1px solid rgba(224, 240, 255, 0.29);
            border-radius: 16px;
        }
        QTabWidget#settingsTabs,
        QTabWidget#settingsTabs::pane {
            background: transparent;
            border: none;
        }
        QTabBar#settingsTabBar {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 0, y2: 1,
                stop: 0 rgba(240, 248, 255, 0.12),
                stop: 1 rgba(145, 174, 231, 0.055)
            );
            border-bottom: 1px solid rgba(224, 240, 255, 0.2);
            border-top-left-radius: 15px;
            border-top-right-radius: 15px;
        }
        QTabBar#settingsTabBar::tab {
            background: transparent;
            border: none;
            border-right: 1px solid rgba(220, 237, 255, 0.2);
            color: #b7c9e6;
            padding: 10px 14px;
        }
        QTabBar#settingsTabBar::tab:first {
            border-top-left-radius: 15px;
        }
        QTabBar#settingsTabBar::tab:last {
            border-right: none;
            border-top-right-radius: 15px;
        }
        QTabBar#settingsTabBar::tab:selected {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 0, y2: 1,
                stop: 0 rgba(242, 250, 255, 0.2),
                stop: 1 rgba(146, 190, 255, 0.09)
            );
            color: #f3f8ff;
        }
        QCheckBox::indicator {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 0, y2: 1,
                stop: 0 rgba(240, 248, 255, 0.2),
                stop: 1 rgba(133, 165, 230, 0.11)
            );
            border: 1px solid rgba(222, 239, 255, 0.38);
        }
        QCheckBox::indicator:checked {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 0, y2: 1,
                stop: 0 #c6e7ff,
                stop: 1 #819cff
            );
            border-color: #d7edff;
        }
        QToolButton#menuButton:hover, QToolButton#navigationButton:hover {
            background: qlineargradient(
                x1: 0, y1: 0, x2: 0, y2: 1,
                stop: 0 rgba(255, 255, 255, 0.17),
                stop: 1 rgba(155, 197, 255, 0.075)
            );
            border-color: rgba(220, 234, 255, 0.28);
        }
        QScrollBar:vertical {
            width: 8px;
        }
        QScrollBar:horizontal {
            height: 8px;
        }
        QScrollBar::handle:vertical, QScrollBar::handle:horizontal {
            background-color: rgba(205, 224, 255, 0.2);
        }
        QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {
            background-color: #9bc5ff;
        }
        """
    return stylesheet
