"""Переиспользуемые компоненты PyQt5 для формы параметров и консоли."""

from __future__ import annotations

import logging
import json

from PyQt5.QtCore import QObject, Qt, pyqtSignal
from PyQt5.QtGui import QTextCursor
from PyQt5.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem, QToolButton,
    QVBoxLayout, QWidget,
)


def make_line_edit(value: object = "", *, wide: bool = False, tooltip: str = "") -> QLineEdit:
    edit = QLineEdit(str(value))
    edit.setFixedWidth(190 if wide else 80)
    edit.setToolTip(tooltip)
    return edit


def add_input_row(form: QFormLayout, label_html: str, widget: QWidget, tooltip: str) -> None:
    """Добавить выровненную строку ввода с обязательной подсказкой."""
    label = QLabel(label_html)
    label.setTextFormat(Qt.RichText)
    label.setToolTip(tooltip)
    widget.setToolTip(tooltip)
    holder = QWidget()
    row = QHBoxLayout(holder)
    row.setContentsMargins(0, 0, 0, 0)
    row.addStretch(1)
    row.addWidget(widget)
    form.addRow(label, holder)


def protect_form_right_margin(form: QFormLayout) -> None:
    """Оставить 30 px перед вертикальным скроллбаром."""
    margins = form.contentsMargins()
    form.setContentsMargins(margins.left(), margins.top(), margins.right() + 30, margins.bottom())


class DistributionTableDialog(QDialog):
    """Табличный ввод кусочно-линейного распределения ``[[η, значение], ...]``."""

    def __init__(self, value: str, *, title: str, value_caption: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(430, 290)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Задайте точки распределения. η меняется от 0 у корня до 1 на законцовке."))
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["η", value_caption])
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)
        actions = QHBoxLayout()
        add = QPushButton("Добавить строку")
        remove = QPushButton("Удалить строку")
        add.clicked.connect(lambda: self._add_row())
        remove.clicked.connect(self._remove_current_row)
        actions.addWidget(add)
        actions.addWidget(remove)
        actions.addStretch(1)
        layout.addLayout(actions)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._load(value)

    def _add_row(self, eta: str = "", value: str = "") -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(eta))
        self.table.setItem(row, 1, QTableWidgetItem(value))

    def _remove_current_row(self) -> None:
        row = self.table.currentRow()
        if row >= 0:
            self.table.removeRow(row)

    def _load(self, value: str) -> None:
        try:
            points = json.loads(value.replace("'", '"')) if value.strip() else []
        except (json.JSONDecodeError, AttributeError):
            points = []
        if not isinstance(points, list):
            points = []
        for point in points:
            if isinstance(point, (list, tuple)) and len(point) >= 2:
                self._add_row(str(point[0]), str(point[1]))
        if not points:
            self._add_row("0", "")
            self._add_row("1", "")

    def serialized_value(self) -> str:
        points: list[list[float]] = []
        for row in range(self.table.rowCount()):
            eta_item, value_item = self.table.item(row, 0), self.table.item(row, 1)
            if not eta_item or not value_item:
                continue
            try:
                points.append([float(eta_item.text().replace(",", ".")), float(value_item.text().replace(",", "."))])
            except ValueError:
                continue
        points.sort(key=lambda point: point[0])
        return json.dumps(points, ensure_ascii=False, separators=(",", ","))


class DistributionTableEditor(QWidget):
    """Поле JSON с кнопкой для табличного ввода распределения."""

    def __init__(self, value: str = "", *, title: str = "Распределение", value_caption: str = "Значение", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._title = title
        self._value_caption = value_caption
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        self.line_edit = QLineEdit(value)
        self.line_edit.setFixedWidth(156)
        self.open_button = QToolButton()
        self.open_button.setText("…")
        self.open_button.setToolTip("Открыть таблицу точек распределения")
        self.open_button.clicked.connect(self._open_table)
        layout.addWidget(self.line_edit)
        layout.addWidget(self.open_button)
        self.setFixedWidth(190)

    def text(self) -> str:
        return self.line_edit.text()

    def setText(self, value: object) -> None:
        self.line_edit.setText(str(value))

    def setToolTip(self, text: str) -> None:
        super().setToolTip(text)
        self.line_edit.setToolTip(text)

    def _open_table(self) -> None:
        dialog = DistributionTableDialog(self.text(), title=self._title, value_caption=self._value_caption, parent=self)
        if dialog.exec_() == QDialog.Accepted:
            self.line_edit.setText(dialog.serialized_value())


class QPlainTextEditLogger(QObject, logging.Handler):
    """Потокобезопасный logging.Handler для нижней инженерной консоли."""

    message_ready = pyqtSignal(str)

    def __init__(self, widget: QPlainTextEdit) -> None:
        QObject.__init__(self)
        logging.Handler.__init__(self)
        self.widget = widget
        self.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s", "%H:%M:%S"))
        self.message_ready.connect(self._append)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.message_ready.emit(self.format(record))
        except RuntimeError:
            # Окно уже уничтожено: не оставляем «висячий» handler в logger.
            logging.getLogger(record.name).removeHandler(self)

    def _append(self, message: str) -> None:
        self.widget.appendPlainText(message)
        self.widget.moveCursor(QTextCursor.End)
