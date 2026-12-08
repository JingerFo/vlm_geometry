"""Русификация встроенных диалогов панели Matplotlib Qt."""

from __future__ import annotations

from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT
from matplotlib.backends.qt_compat import QtCore, QtWidgets
from matplotlib.backends.qt_editor import figureoptions


_TEXT = {
    "Subplot configuration": "Настройка подграфиков",
    "Figure options": "Параметры рисунка",
    "Customize": "Настройка параметров",
    "Select Axes:": "Выберите оси:",
    "Axes": "Оси",
    "Curves": "Кривые",
    "Images, etc.": "Изображения и др.",
    "Title": "Заголовок",
    "X-Axis": "Ось X",
    "Y-Axis": "Ось Y",
    "Z-Axis": "Ось Z",
    "Min": "Мин.",
    "Max": "Макс.",
    "Label": "Подпись",
    "Scale": "Масштаб",
    "(Re-)Generate automatic legend": "Обновить легенду",
    "Line": "Линия",
    "Line style": "Стиль линии",
    "Draw style": "Стиль построения",
    "Width": "Толщина",
    "Color (RGBA)": "Цвет (RGBA)",
    "Marker": "Маркер",
    "Style": "Стиль",
    "Size": "Размер",
    "Face color (RGBA)": "Цвет заливки (RGBA)",
    "Edge color (RGBA)": "Цвет границы (RGBA)",
    "Colormap": "Цветовая карта",
    "Min. value": "Мин. значение",
    "Max. value": "Макс. значение",
    "Interpolation": "Интерполяция",
    "Interpolation stage": "Этап интерполяции",
    "Borders": "Границы",
    "Spacings": "Интервалы",
    "Export values": "Экспорт значений",
    "Tight layout": "Плотная компоновка",
    "Reset": "Сбросить",
    "Close": "Закрыть",
}


def _translate_text(text: str) -> str:
    return _TEXT.get(text, text)


def translate_dialog(dialog: QtWidgets.QWidget) -> None:
    """Заменить подписи в уже созданном встроенном диалоге Matplotlib."""
    dialog.setWindowTitle(_translate_text(dialog.windowTitle()))
    for widget in [dialog, *dialog.findChildren(QtWidgets.QWidget)]:
        if isinstance(widget, QtWidgets.QGroupBox):
            widget.setTitle(_translate_text(widget.title()))
        elif isinstance(widget, (QtWidgets.QLabel, QtWidgets.QPushButton, QtWidgets.QCheckBox)):
            widget.setText(_translate_text(widget.text()))
        elif isinstance(widget, QtWidgets.QTabWidget):
            for index in range(widget.count()):
                widget.setTabText(index, _translate_text(widget.tabText(index)))
        elif isinstance(widget, QtWidgets.QComboBox):
            for index in range(widget.count()):
                widget.setItemText(index, _translate_text(widget.itemText(index)))


class RussianNavigationToolbar(NavigationToolbar2QT):
    """NavigationToolbar с русским интерфейсом двух стандартных диалогов."""

    def configure_subplots(self):
        dialog = super().configure_subplots()
        translate_dialog(dialog)
        dialog.setWindowTitle("Настройка подграфиков")
        return dialog

    def edit_parameters(self):
        axes = self.canvas.figure.get_axes()
        if not axes:
            QtWidgets.QMessageBox.warning(self.canvas.parent(), "Ошибка", "Нет осей для настройки.")
            return
        if len(axes) == 1:
            axis = axes[0]
        else:
            titles = [
                ax.get_label() or ax.get_title() or ax.get_title("left") or ax.get_title("right")
                or " - ".join(filter(None, [ax.get_xlabel(), ax.get_ylabel()]))
                or f"<оси {type(ax).__name__}>"
                for ax in axes
            ]
            item, accepted = QtWidgets.QInputDialog.getItem(
                self.canvas.parent(), "Настройка параметров", "Выберите оси:", titles, 0, False
            )
            if not accepted:
                return
            axis = axes[titles.index(item)]

        # figure_edit создаёт немодальный диалог. Таймер выполняется после его
        # создания и переводит видимые поля, вкладки и кнопки.
        QtCore.QTimer.singleShot(0, self._translate_figure_option_dialogs)
        figureoptions.figure_edit(axis, self)

    def _translate_figure_option_dialogs(self) -> None:
        app = QtWidgets.QApplication.instance()
        if app is None:
            return
        for widget in app.topLevelWidgets():
            if isinstance(widget, QtWidgets.QDialog) and widget.parentWidget() is self:
                translate_dialog(widget)
