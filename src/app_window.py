"""Главное окно PyQt5 приложения расчёта геометрии ЛА."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from PyQt5.QtCore import QUrl, Qt
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import (
    QCheckBox, QFileDialog, QFormLayout, QFrame, QGroupBox, QHBoxLayout, QLabel, QMainWindow,
    QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSplitter, QTabWidget, QTextBrowser,
    QVBoxLayout, QWidget,
)

from src.aircraft_geometry import compute_aircraft_geometry_summary
from src.atmosphere import compute_isa_atmosphere
from src.geometry_report import create_cdmin_figure, create_planform_figure, render_geometry_summary_html
from src.matplotlib_ru import RussianNavigationToolbar
from src.ui_components import (
    DistributionTableEditor, QPlainTextEditLogger, add_input_row, make_line_edit,
    protect_form_right_margin,
)
from src.ui_theme import CONSOLE_BG, CONSOLE_TEXT, configure_logging

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT_DIR / "data" / "configs" / "test_verification_config.json"


class AircraftGeometryWindow(QMainWindow):
    """Master-detail интерфейс редактирования и анализа конфигурации ЛА."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("VLM Geometry - инженерная геометрия ЛА")
        self.resize(1540, 920)
        self.inputs: dict[str, QWidget] = {}
        # Поля из совместимого JSON, которые не отображаются в компактной форме,
        # сохраняем при повторном расчёте (например, стреловидность ГО и ВО).
        self._hidden_inputs: dict[str, object] = {}
        self.data: dict | None = None
        self.plan_figure = None
        self.cdmin_figure = None
        self.logger = configure_logging()
        self._build_ui()
        self.logger.info("Приложение готово. Загрузите конфигурацию или заполните параметры.")

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(10, 10, 10, 10)
        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self._make_master_panel())
        splitter.addWidget(self._make_detail_panel())
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([565, 980])
        layout.addWidget(splitter)

    def _make_master_panel(self) -> QWidget:
        panel = QFrame()
        panel.setMinimumWidth(550)
        panel.setMaximumWidth(580)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(4, 4, 4, 4)
        content_layout.setSpacing(9)

        load_box = QGroupBox("Конфигурация")
        load_layout = QHBoxLayout(load_box)
        custom = QPushButton("Загрузить JSON…")
        custom.clicked.connect(self.load_json_dialog)
        reference = QPushButton("Загрузить эталонный конфиг")
        reference.clicked.connect(self.load_reference_config)
        save = QPushButton("Сохранить JSON…")
        save.clicked.connect(self.save_json_dialog)
        load_layout.addWidget(custom)
        load_layout.addWidget(reference)
        load_layout.addWidget(save)
        content_layout.addWidget(load_box)

        self._add_group(content_layout, "Режим полёта и атмосфера", [
            ("altitude", "Высота H (м)", "1000.0", False), ("velocity", "Скорость V (м/с)", "96.0", False),
        ])
        self.atmosphere_label = QLabel("Загрузите конфигурацию для расчёта атмосферы.")
        self.atmosphere_label.setWordWrap(True)
        self.atmosphere_label.setStyleSheet("padding: 4px 8px; color: #1A3C6D;")
        content_layout.addWidget(self.atmosphere_label)
        self._add_group(content_layout, "Базовая трапеция крыла", [
            ("trap_x0", "Положение X<sub>0</sub> (м)", "", False),
            ("trap_root_chord", "Корневая хорда b<sub>0</sub> (м)", "", False),
            ("trap_tip_chord", "Концевая хорда b<sub>к</sub> (м)", "", False),
            ("trap_semispan", "Полуразмах l/2 (м)", "", False),
            ("trap_sweep_le", "Стреловидность χ<sub>пк</sub> (град)", "", False),
        ])
        self._add_group(content_layout, "Крыло", [
            ("semispan_wing", "Полуразмах l/2 (м)", "", False),
            ("chord_wing", "Хорды по η", "", True, ("Хорды крыла", "Хорда c, м")),
            ("sweep_wing", "Стреловидность χ<sub>25</sub> (град)", "", True, ("Стреловидность крыла", "χ₍₂₅₎, град")),
            ("tc", "Относительная толщина c", "", False),
        ])
        self._add_group(content_layout, "Горизонтальное оперение", [
            ("semispan_go", "Полуразмах l/2<sub>ГО</sub> (м)", "", False),
            ("chord_go", "Хорды по η", "", True, ("Хорды горизонтального оперения", "Хорда c, м")),
            ("L_go", "Плечо L<sub>ГО</sub> (м)", "", False),
        ])
        self._add_group(content_layout, "Вертикальное оперение", [
            ("semispan_vo", "Высота l<sub>ВО</sub> (м)", "", False),
            ("chord_vo", "Хорды по η", "", True, ("Хорды вертикального оперения", "Хорда c, м")),
            ("L_vo", "Плечо L<sub>ВО</sub> (м)", "", False),
        ])
        self._add_group(content_layout, "Фюзеляж", [
            ("fuse_length", "Длина L<sub>ф</sub> (м)", "", False), ("fuse_width", "Ширина B<sub>ф</sub> (м)", "", False),
            ("fuse_height", "Высота H<sub>ф</sub> (м)", "", False), ("fuse_l_nos", "Длина носовой части L<sub>нос</sub> (м)", "", False),
            ("fuse_l_aft", "Длина хвостовой части L<sub>хв</sub> (м)", "", False), ("fuse_dx", "X начала (м)", "", False),
        ])
        self._add_group(content_layout, "Гондолы двигателей", [
            ("nacelle_count", "Количество N", "", False), ("nacelle_length", "Длина L (м)", "", False),
            ("nacelle_width", "Ширина (м)", "", False), ("nacelle_height", "Высота (м)", "", False),
            ("nacelle_x", "X установки (м)", "", False), ("nacelle_y", "Z установки (м)", "", False),
        ], checkbox=("nacelle_enable", "Учитывать гондолы"))
        self._add_group(content_layout, "Дополнительные агрегаты", [
            ("N_pyl", "Количество пилонов N", "", False), ("S_proj_pyl", "Площадь пилона (м²)", "", False),
            ("N_omz", "Количество ОМЗ N", "", False), ("L_omz", "Длина ОМЗ (м)", "", False), ("T_omz", "Толщина ОМЗ (м)", "", False),
        ])
        content_layout.addStretch(1)
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)
        actions = QHBoxLayout()
        calculate = QPushButton("Рассчитать и обновить")
        calculate.setProperty("role", "primary")
        calculate.clicked.connect(self.calculate)
        export = QPushButton("Сформировать HTML-отчёт")
        export.setProperty("role", "export")
        export.clicked.connect(self.export_html_report)
        clear = QPushButton("Очистить")
        clear.setProperty("role", "reset")
        clear.clicked.connect(self.clear_inputs)
        actions.addWidget(calculate)
        actions.addWidget(export)
        actions.addWidget(clear)
        layout.addLayout(actions)
        return panel

    def _add_group(self, parent: QVBoxLayout, title: str, rows: list[tuple], checkbox: tuple[str, str] | None = None) -> None:
        group = QGroupBox(title)
        form = QFormLayout(group)
        form.setSpacing(7)
        protect_form_right_margin(form)
        if checkbox:
            box = QCheckBox(checkbox[1])
            self.inputs[checkbox[0]] = box
            form.addRow(box)
        for row in rows:
            key, label, default, wide = row[:4]
            table_options = row[4] if len(row) > 4 else None
            tooltip = f"Введите {label.replace('<sub>', '').replace('</sub>', '')}. Пример: {default or '3.75'}"
            if table_options:
                field = DistributionTableEditor(default, title=table_options[0], value_caption=table_options[1])
                field.setToolTip(f"{tooltip} Или откройте таблицу и задайте точки η и хорду.")
            else:
                field = make_line_edit(default, wide=wide, tooltip=tooltip)
            self.inputs[key] = field
            add_input_row(form, label, field, tooltip)
        parent.addWidget(group)

    def _make_detail_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.plan_tab, self.plan_layout = self._make_plot_tab()
        self.cdmin_tab, self.cdmin_layout = self._make_plot_tab()
        self.html_browser = QTextBrowser()
        self.html_browser.setOpenExternalLinks(True)
        self.tabs.addTab(self.plan_tab, "Схема ЛА в плане (2D)")
        self.tabs.addTab(self.cdmin_tab, "Анализ CDmin и вклады")
        self.tabs.addTab(self.html_browser, "Инженерная сводка (HTML)")
        layout.addWidget(self.tabs, 1)
        self.console = QPlainTextEdit()
        self.console.setReadOnly(True)
        self.console.setMaximumHeight(130)
        self.console.setStyleSheet(f"background: {CONSOLE_BG}; color: {CONSOLE_TEXT}; font-family: Consolas, 'Courier New', monospace; font-size: 13px; border: none;")
        layout.addWidget(self.console)
        handler = QPlainTextEditLogger(self.console)
        self.logger.addHandler(handler)
        self._console_handler = handler
        return panel

    @staticmethod
    def _make_plot_tab() -> tuple[QWidget, QVBoxLayout]:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(4, 4, 4, 4)
        return tab, layout

    def _read_inputs(self) -> dict:
        result = dict(self._hidden_inputs)
        for key, widget in self.inputs.items():
            result[key] = widget.isChecked() if isinstance(widget, QCheckBox) else widget.text().strip()
        return result

    def _set_inputs(self, values: dict) -> None:
        self._hidden_inputs = {key: value for key, value in values.items() if key not in self.inputs}
        for key, value in values.items():
            widget = self.inputs.get(key)
            if widget is None:
                continue
            if isinstance(widget, QCheckBox):
                widget.setChecked(bool(value) if not isinstance(value, str) else value.strip().lower() in ("true", "1", "yes", "on"))
            else:
                widget.setText(str(value))

    def load_reference_config(self) -> None:
        self.load_config(DEFAULT_CONFIG)

    def load_json_dialog(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(self, "Выберите конфигурацию", str(ROOT_DIR), "JSON (*.json)")
        if filename:
            self.load_config(Path(filename))

    def load_config(self, path: Path) -> None:
        try:
            values = json.loads(path.read_text(encoding="utf-8"))
            self._set_inputs(values)
            self.data = None
            self.plan_figure = None
            self.cdmin_figure = None
            self._clear_plot(self.plan_layout)
            self._clear_plot(self.cdmin_layout)
            self._update_atmosphere(self._read_inputs())
            self.html_browser.clear()
            self.logger.info("Загружена конфигурация: %s", path)
            self.logger.info("Нажмите «Рассчитать и обновить» для выполнения расчёта.")
        except (OSError, json.JSONDecodeError) as error:
            self.logger.exception("Не удалось загрузить JSON: %s", error)
            QMessageBox.critical(self, "Ошибка JSON", str(error))

    def save_json_dialog(self) -> None:
        default_path = ROOT_DIR / "results" / "aircraft_config.json"
        default_path.parent.mkdir(exist_ok=True)
        filename, _ = QFileDialog.getSaveFileName(self, "Сохранить конфигурацию", str(default_path), "JSON (*.json)")
        if not filename:
            return
        path = Path(filename)
        if path.suffix.lower() != ".json":
            path = path.with_suffix(".json")
        try:
            self.save_config(path)
            self.logger.info("Конфигурация сохранена: %s", path)
        except OSError as error:
            self.logger.exception("Не удалось сохранить JSON: %s", error)
            QMessageBox.critical(self, "Ошибка сохранения", str(error))

    def save_config(self, path: Path) -> None:
        """Сохраняет текущее состояние формы в переносимый JSON-файл."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self._read_inputs(), ensure_ascii=False, indent=2), encoding="utf-8")

    def _update_atmosphere(self, inputs: dict) -> None:
        try:
            atmosphere = compute_isa_atmosphere(float(inputs.get("altitude") or 0), float(inputs.get("velocity") or 0))
            self.atmosphere_label.setText(
                "ρ = {rho:.4f} кг/м³ | a = {a:.1f} м/с | M = {mach:.3f} | q = {q:.0f} Па".format(**atmosphere)
            )
        except ValueError:
            self.atmosphere_label.setText("Введите числовые высоту H и скорость V.")

    @staticmethod
    def _replace_plot(layout: QVBoxLayout, figure) -> None:
        AircraftGeometryWindow._clear_plot(layout)
        canvas = FigureCanvas(figure)
        layout.addWidget(RussianNavigationToolbar(canvas, canvas))
        layout.addWidget(canvas, 1)

    @staticmethod
    def _clear_plot(layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def calculate(self) -> bool:
        try:
            inputs = self._read_inputs()
            self._update_atmosphere(inputs)
            self.data = compute_aircraft_geometry_summary(inputs)
            self.plan_figure = create_planform_figure(inputs, self.data)
            self.cdmin_figure = create_cdmin_figure(inputs, self.data)
            self._replace_plot(self.plan_layout, self.plan_figure)
            self._replace_plot(self.cdmin_layout, self.cdmin_figure)
            self.html_browser.setHtml(render_geometry_summary_html(self.data))
            self.logger.info("Расчёт завершён: CDmin = %.5f", self.data["cdmin"]["cd_min_total"])
            return True
        except Exception as error:
            self.logger.exception("Ошибка расчёта: %s", error)
            return False

    def export_html_report(self) -> None:
        if self.data is None and not self.calculate():
            return
        default_path = ROOT_DIR / "results" / "geometry_report.html"
        default_path.parent.mkdir(exist_ok=True)
        filename, _ = QFileDialog.getSaveFileName(self, "Сохранить HTML-отчёт", str(default_path), "HTML (*.html)")
        path = Path(filename) if filename else default_path
        if path.suffix.lower() != ".html":
            path = path.with_suffix(".html")
        try:
            document = render_geometry_summary_html(self.data)
            path.write_text(document, encoding="utf-8")
            self.html_browser.setHtml(document)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
            self.logger.info("HTML-отчёт сохранён: %s", path)
        except OSError as error:
            self.logger.exception("Ошибка записи HTML: %s", error)
            QMessageBox.critical(self, "Ошибка экспорта", str(error))

    def clear_inputs(self) -> None:
        for widget in self.inputs.values():
            if isinstance(widget, QCheckBox):
                widget.setChecked(False)
            else:
                if hasattr(widget, "clear"):
                    widget.clear()
                else:
                    widget.setText("")
        self._hidden_inputs.clear()
        self.data = None
        self.atmosphere_label.setText("Поля очищены. Загрузите конфигурацию или введите параметры.")
        self.html_browser.clear()
        self.logger.info("Поля ввода очищены.")

    def closeEvent(self, event) -> None:
        """Отсоединить Qt-логгер до уничтожения виджета консоли."""
        handler = getattr(self, "_console_handler", None)
        if handler is not None:
            self.logger.removeHandler(handler)
        super().closeEvent(event)
