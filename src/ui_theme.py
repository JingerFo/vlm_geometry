"""Общая тема и оформление инженерных графиков."""

from __future__ import annotations

import logging

from matplotlib.ticker import ScalarFormatter

WINDOW_BG = "#F5F7FA"
CARD_BG = "#FFFFFF"
TEXT = "#2E3A59"
HEADING = "#1A3C6D"
ACCENT = "#1A73E8"
BORDER = "#D3DCE6"
RESET = "#E57373"
EXPORT = "#059669"
CONSOLE_BG = "#1E1E1E"
CONSOLE_TEXT = "#D4D4D4"

GLOBAL_QSS = f"""
QWidget {{ background: {WINDOW_BG}; color: {TEXT}; font-family: 'Segoe UI', 'Roboto', sans-serif; font-size: 13px; }}
QMainWindow {{ background: {WINDOW_BG}; }}
QGroupBox {{ background: {CARD_BG}; border: 1px solid {BORDER}; border-radius: 7px; margin-top: 12px; padding: 10px; font-weight: 600; color: {HEADING}; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 4px; }}
QLineEdit, QComboBox {{ background: #FFFFFF; border: 1px solid {BORDER}; border-radius: 4px; padding: 5px 7px; min-height: 22px; }}
QLineEdit:focus {{ background: #F8FBFF; border: 2px solid {ACCENT}; }}
QPushButton {{ border: 1px solid {BORDER}; border-radius: 5px; background: #FFFFFF; padding: 7px 10px; min-height: 24px; font-weight: 600; }}
QPushButton:hover {{ background: #EDF4FE; }}
QPushButton[role='primary'] {{ background: {ACCENT}; color: white; border: none; }}
QPushButton[role='primary']:hover {{ background: #185ABC; }}
QPushButton[role='export'] {{ background: {EXPORT}; color: white; border: none; }}
QPushButton[role='export']:hover {{ background: #047857; }}
QPushButton[role='reset'] {{ background: {RESET}; color: white; border: none; }}
QPushButton[role='reset']:hover {{ background: #D32F2F; }}
QTabWidget::pane {{ border: 1px solid {BORDER}; background: {CARD_BG}; }}
QTabBar {{ background: transparent; }}
QTabBar::tab {{ min-height: 34px; background: #EAF0F7; color: {TEXT}; padding: 5px 12px 6px 12px; margin: 0 2px 0 0; border: 1px solid {BORDER}; border-bottom: none; border-top-left-radius: 4px; border-top-right-radius: 4px; }}
QTabBar::tab:selected {{ background: {CARD_BG}; color: {ACCENT}; font-weight: 600; border-bottom-color: {CARD_BG}; }}
QScrollArea {{ border: none; }}
QToolTip {{ background: #28364D; color: white; border: 1px solid {BORDER}; padding: 5px; }}
"""


def apply_plot_style(ax, *, xlabel: str = "", ylabel: str = "", title: str = "") -> None:
    """Применить единый стиль к осям Matplotlib."""
    ax.set_facecolor("#FFFFFF")
    if title:
        ax.set_title(title, color=HEADING, fontweight="bold", pad=10)
    if xlabel:
        ax.set_xlabel(xlabel)
    if ylabel:
        ax.set_ylabel(ylabel)
    ax.minorticks_on()
    ax.grid(True, which="major", linestyle="--", alpha=0.6, color="#AAB7C4")
    ax.grid(True, which="minor", linestyle=":", alpha=0.3, color="#AAB7C4")
    ax.tick_params(colors=TEXT, labelsize=9)
    for spine in ax.spines.values():
        spine.set_color(BORDER)
    formatter = ScalarFormatter(useOffset=False, useMathText=False)
    formatter.set_powerlimits((-4, 4))
    ax.xaxis.set_major_formatter(formatter)
    ax.yaxis.set_major_formatter(formatter)


def configure_logging() -> logging.Logger:
    """Вернуть логгер приложения, не дублирующий сообщения при повторном запуске."""
    logger = logging.getLogger("vlm_geom_app")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not logger.handlers:
        stream = logging.StreamHandler()
        stream.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s", "%H:%M:%S"))
        logger.addHandler(stream)
    return logger
