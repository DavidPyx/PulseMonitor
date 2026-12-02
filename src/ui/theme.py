"""Dark and light application palettes."""

from dataclasses import dataclass

from src.services.settings import ThemeName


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
        accent="#554dff",
        button_background="#e9eef8",
        button_hover="#dce5f4",
    ),
}


def stylesheet_for(theme: ThemeName) -> str:
    """Return the application stylesheet for the selected theme."""
    colors = _THEMES[theme]
    return f"""
        QWidget#dashboardRoot, QDialog#settingsDialog {{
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
        QLabel#previewBadge {{
            background-color: {colors.badge_background};
            border: 1px solid {colors.border};
            border-radius: 10px;
            color: {colors.badge_foreground};
            font-size: 10px;
            font-weight: 700;
            padding: 8px 12px;
        }}
        QPushButton#settingsButton {{
            background-color: {colors.button_background};
            border: 1px solid {colors.border};
            border-radius: 10px;
            color: {colors.foreground};
            font-size: 11px;
            font-weight: 600;
            padding: 9px 13px;
        }}
        QPushButton#settingsButton:hover {{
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
            background-color: {colors.card};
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
            font-size: 20px;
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
        QComboBox {{
            background-color: {colors.card};
            border: 1px solid {colors.border};
            border-radius: 8px;
            color: {colors.foreground};
            padding: 8px 10px;
        }}
        QDialogButtonBox QPushButton {{
            background-color: {colors.button_background};
            border: 1px solid {colors.border};
            border-radius: 8px;
            color: {colors.foreground};
            min-width: 76px;
            padding: 8px 12px;
        }}
        QTabWidget::pane {{
            border: 1px solid {colors.border};
            border-radius: 12px;
            background-color: {colors.background};
        }}
        QTabBar::tab {{
            background-color: {colors.badge_background};
            border: 1px solid {colors.border};
            border-bottom: none;
            border-top-left-radius: 8px;
            border-top-right-radius: 8px;
            color: {colors.badge_foreground};
            margin-right: 5px;
            padding: 9px 16px;
        }}
        QTabBar::tab:selected {{
            background-color: {colors.card};
            color: {colors.heading};
            border-bottom: 2px solid {colors.accent};
        }}
        QFrame#liveGraphCard {{
            background-color: {colors.card};
            border: 1px solid {colors.border};
            border-radius: 12px;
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
