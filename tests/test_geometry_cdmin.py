"""Регрессионные проверки физического ядра и оболочки отчёта."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from src.aircraft_geometry import compute_aircraft_geometry_summary
from src.atmosphere import compute_isa_atmosphere
from src.geometry_report import (
    create_cdmin_figure,
    create_planform_figure,
    render_geometry_summary_html,
)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "data" / "configs" / "test_verification_config.json"


def test_isa_at_sea_level() -> None:
    atmosphere = compute_isa_atmosphere(0, 0)
    assert atmosphere["rho"] == pytest.approx(1.225, rel=0.003)
    assert atmosphere["T_K"] == pytest.approx(288.15, abs=0.01)
    assert atmosphere["a"] == pytest.approx(340.3, rel=0.002)


def test_isa_at_11_km() -> None:
    atmosphere = compute_isa_atmosphere(11000, 200)
    assert atmosphere["T_K"] == pytest.approx(216.65, abs=0.2)
    assert atmosphere["rho"] == pytest.approx(0.364, rel=0.03)


def test_rectangular_wing_geometry() -> None:
    data = compute_aircraft_geometry_summary({
        "trap_root_chord": "2", "trap_tip_chord": "2", "trap_semispan": "5", "trap_sweep_le": "0",
        "semispan_wing": "5", "chord_wing": "[[0,2],[1,2]]", "sweep_wing": "0",
        "altitude": "0", "velocity": "100",
    })
    assert data["wing"]["S"] == pytest.approx(20.0, abs=1e-6)
    assert data["wing"]["span"] == pytest.approx(10.0)
    assert data["wing"]["mac_len"] == pytest.approx(2.0)
    assert data["wing"]["aspect_ratio"] == pytest.approx(5.0)


def test_reference_config_cdmin_is_consistent() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    data = compute_aircraft_geometry_summary(config)
    contributions = sum(row["CD_MIN"] for row in data["cdmin"]["breakdown"])
    assert data["cdmin"]["cd_min_total"] == pytest.approx(contributions, rel=1e-12)
    assert data["S_ref"] > 0
    assert data["cdmin"]["cd_min_total"] > 0


def test_html_report_is_complete_and_embeddable() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    data = compute_aircraft_geometry_summary(config)
    document = render_geometry_summary_html(data)
    assert "<img" not in document
    assert "Вклады агрегатов" in document
    assert "S<sub>ом</sub>" in document
    assert "X<sub>25</sub>" in document
    assert "Элероны" in document and "закрылки" in document
    assert "NaN" not in document
    assert "None" not in document


def test_figures_have_3d_planform_and_aggregate_legend() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    data = compute_aircraft_geometry_summary(config)
    plan_figure = create_planform_figure(config, data)
    cdmin_figure = create_cdmin_figure(config, data)
    assert plan_figure.axes[0].name == "3d"
    legend = cdmin_figure.axes[1].get_legend()
    assert legend is not None
    labels = [text.get_text() for text in legend.get_texts()]
    assert labels[0] == "0 — Крыло"
    assert len(labels) == 7
    assert legend._loc == 4  # lower right
    plan_figure.clear()
    cdmin_figure.clear()


def test_chord_distribution_table_serializes_ordered_points() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PyQt5")
    from PyQt5.QtWidgets import QApplication
    from src.ui_components import DistributionTableDialog

    app = QApplication.instance() or QApplication([])
    dialog = DistributionTableDialog(
        "[[1, 1.2], [0, 2.4]]", title="Хорды крыла", value_caption="Хорда c, м"
    )
    assert dialog.table.columnCount() == 2
    assert dialog.serialized_value() == "[[0.0,2.4],[1.0,1.2]]"
    dialog.close()


def test_gui_smoke() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PyQt5")
    from PyQt5.QtWidgets import QApplication
    from src.app_window import AircraftGeometryWindow

    app = QApplication.instance() or QApplication([])
    window = AircraftGeometryWindow()
    window.load_reference_config()
    assert window.data is None
    assert window.plan_layout.count() == 0
    assert window.calculate()
    assert window.data is not None
    assert window.data["cdmin"]["cd_min_total"] > 0
    assert {"trap_x0", "fuse_l_nos", "fuse_l_aft"} <= set(window.inputs)
    assert "sweep_go" not in window.inputs and "tc_HT" not in window.inputs
    assert "sweep_vo" not in window.inputs and "tc_VT" not in window.inputs
    # Удалённые из формы поля не должны теряться при перерасчёте JSON-конфига.
    current_inputs = window._read_inputs()
    assert current_inputs["sweep_go"] == "15.0"
    assert current_inputs["tc_VT"] == "0.08"
    save_path = ROOT / "results" / "test_saved_config.json"
    try:
        window.save_config(save_path)
        assert json.loads(save_path.read_text(encoding="utf-8"))["trap_x0"] == "0.0"
    finally:
        if save_path.exists():
            save_path.unlink()
    window.close()


def test_matplotlib_dialog_translation() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtWidgets import QApplication, QDialog, QGroupBox, QLabel
    from src.matplotlib_ru import translate_dialog

    app = QApplication.instance() or QApplication([])
    dialog = QDialog()
    dialog.setWindowTitle("Figure options")
    label = QLabel("Axes", dialog)
    group = QGroupBox("Borders", dialog)
    translate_dialog(dialog)
    assert dialog.windowTitle() == "Параметры рисунка"
    assert label.text() == "Оси"
    assert group.title() == "Границы"


def test_analysis_tabs_have_readable_height() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtWidgets import QApplication
    from src.app_window import AircraftGeometryWindow
    from src.ui_theme import GLOBAL_QSS

    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(GLOBAL_QSS)
    window = AircraftGeometryWindow()
    window.show()
    app.processEvents()
    assert window.tabs.tabBar().sizeHint().height() >= 46
    window.close()


