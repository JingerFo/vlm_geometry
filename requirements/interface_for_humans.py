# -*- coding: utf-8 -*-
"""
================================================================================
АРХИТЕКТУРА И РУКОВОДСТВО ПО ПОСТРОЕНИЮ ГРАФИЧЕСКОГО ИНТЕРФЕЙСА ВКЛАДКИ
                        «РАСЧЕТ ПОЛЯР» (POLAR TAB)
================================================================================

Проект: COMETA (Conceptual Overall Mass Estimation Tool for Aircraft)
Назначение модуля:
  Данный файл представляет собой эталонную, полностью документированную
  и исполняемую реализацию графического интерфейса вкладки «Расчет поляр».
  Он объединяет в себе:
    1. Архитектурную дизайн-систему (цвета, шрифты, отступы, геометрию компоновки).
    2. Полный QSS-стиль приложения (вкладки, поля ввода, кнопки, панели).
    3. Стандарты именования и отображения аэродинамических и физических величин
       (HTML-индексы, греческие символы, единицы измерения, всплывающие подсказки).
    4. Двухпанельную эргономику:
       - Левая панель параметров фиксированной ширины (QScrollArea + QGroupBox + QFormLayout).
       - Правая аналитическая панель (QTextBrowser для HTML-отчетов с графиками + консоль логов).
    5. Движок оформления графиков Matplotlib в инженерном стиле (apply_plot_style:
       минорные деления, точность 4 знака после запятой, поворот меток осей на 45°).
    6. Механизм бесшовного рендеринга отчетов: генерация графиков в память (io.BytesIO),
       кодирование в Base64 (data:image/png;base64) и интеграция в адаптивную HTML-верстку.
    7. Инженерную консоль с потокобезопасным перенаправлением системных логов
       (QPlainTextEditLogger).

Файл является автономным: при запуске `python exportpy/interface_for_humans.py`
открывается полноценное рабочее окно с предзаполненными параметрами лайнера,
где можно нажать кнопку «Рассчитать поляры» и в реальном времени изучить
поведение всего интерфейса, графиков и таблиц.

================================================================================
1. ДИЗАЙН-СИСТЕМА (DESIGN SYSTEM) И ВИЗУАЛЬНАЯ ИДЕНТИЧНОСТЬ
================================================================================

1.1. Цветовая палитра:
  • Фон главного окна (Canvas):       #F5F7FA (светлый нейтральный серо-голубой оттенок).
  • Фон карточек и отчетов:          #FFFFFF (чистый белый цвет).
  • Основной текст (Body):           #2E3A59 (глубокий сланцево-синий, мягче чистого черного).
  • Заголовки разделов (Headers):    #1A3C6D (темный военно-морской синий, акцентный).
  • Первичный акцент (Primary Blue): #1A73E8 (Google Blue / Engineering Blue).
  • Акцент при наведении (Hover):    #185ABC (насыщенный синий).
  • Акцент при нажатии (Pressed):    #124A8B (темно-синий).
  • Рамки и разделители (Borders):   #D3DCE6 (пастельный серо-стальной цвет).
  • Фокус полей ввода (Focus):       #F8FBFF с рамкой #1A73E8.
  • Опасные действия (Danger):       #E57373 (кораллово-красный), hover: #D32F2F.
  • Темная консоль (Dark Theme):     фон #1e1e1e, текст #d4d4d4 (VS Code Dark+ палитра).

1.2. Типографика:
  • Общий интерфейсный шрифт: 'Segoe UI', 'Roboto', sans-serif (размер 13pt).
  • Заголовки групп: жирное начертание (font-weight: bold), цвет #1A3C6D.
  • HTML-отчет: 'Roboto', 'Segoe UI', sans-serif (размер 16px).
  • Консоль разработчика: 'Consolas', 'Courier New', monospace (размер 14px).

1.3. Принципы эргономики:
  • Двухколоночный макет (Master-Detail):
    Слева расположена область ввода параметров. Ее ширина строго ограничена
    (min: 550px, max: 580px). Это гарантирует, что при любом разрешении экрана
    (от Full HD до 4K) поля ввода не "разъезжаются", а всё свободное пространство
    справа отдается под графики поляр и многоколоночные аналитические таблицы.
  • Выравнивание по правому краю (Right-aligned inputs):
    Все поля ввода инкапсулированы в строку QFormLayout с оберткой:
      _hbox = QHBoxLayout(); _hbox.addStretch(); _hbox.addWidget(field);
    Это гарантирует идеальное выравнивание всех полей ввода по вертикальной
    линии справа. Глаз инженера считывает числовые значения в одном столбце,
    а текстовые названия агрегатов и единицы измерения — слева.
  • Защитный отступ от скроллбара (Margin Protection):
    Для всех форм внутри скролл-панели правый отступ принудительно увеличивается:
      form.setContentsMargins(left, top, right + 30, bottom)
    Это предотвращает наложение вертикальной полосы прокрутки на поля ввода.

================================================================================
2. ПРАВИЛА ОФОРМЛЕНИЯ ПЕРЕМЕННЫХ И ПОДСКАЗОК (VARIABLES & TOOLTIPS)
================================================================================

2.1. Форматирование аэродинамических переменных:
  В научных и инженерных расчетах обозначения должны строго соответствовать
  авиационным стандартам (ГОСТ / NASA CR / ЦАГИ):
  • Подъемная сила:             C<sub>L</sub> (не CL, не Су)
  • Оптимальный C_L:            C<sub>L<sub>opt</sub></sub> или C<sub>L<sub>des</sub></sub>
  • Минимальное сопротивление:  CD<sub>min</sub> (не CDmin, не Cx0)
  • Индуктивное сопротивление:  CD<sub>i</sub>
  • Профильное сопротивление:   CD<sub>prof</sub>
  • Балансировочное сопр.:      CD<sub>trim</sub>
  • Полное сопротивление:       CD<sub>total</sub>
  • Число Маха крейсерское:     M<sub>des</sub>
  • Угол стреловидности по 25%: χ₂₅
  • Удлинение крыла:            λ (или AR)
  • Коэффициент Освальда:       e₀
  • Точка ламинарно-турб. перехода: X<sub>tr</sub>
  • Высота концевых шайб:       H<sub>z</sub>
  • Коэффициент трения:         Cf<sub>e</sub>

2.2. Стандарты всплывающих подсказок (Tooltips):
  Каждое поле ввода ОБЯЗАНО иметь метод .setToolTip() с конкретным указанием:
  1. Тип ожидаемого формата (десятичная дробь с разделителем-точкой или целое число).
  2. Рекомендуемый пример («например, 8.5» или «например, 35.0»).
  3. Для экспертных поправок — ссылка на первоисточник:
     «Рекомендация NASA CR-152303: 1.03».
"""

import sys
import os
import io
import base64
import logging
import numpy as np
import pandas as pd

import matplotlib
matplotlib.use('Agg')  # Безголовый бэкенд для фонового рендеринга графиков в Base64
from matplotlib.figure import Figure
import matplotlib.ticker as ticker

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import QObject, pyqtSignal


# ==============================================================================
# СЕКЦИЯ 1: ГЛОБАЛЬНЫЙ QSS-СТИЛЬ (STYLESHEET)
# ==============================================================================

GLOBAL_QSS = """
    /* --- Главное окно --- */
    QMainWindow {
        background-color: #F5F7FA;
    }
    QWidget {
        font-family: 'Segoe UI', 'Roboto', sans-serif;
        font-size: 13pt;
        color: #2E3A59;
    }
    
    /* --- Вкладки (Tabs) --- */
    QTabWidget::pane {
        border: 1px solid #D3DCE6;
        background-color: #FFFFFF;
        border-radius: 8px;
    }
    QTabWidget::tab-bar {
        alignment: left;
    }
    QTabBar {
        qproperty-expanding: false;
    }
    QTabBar::tab {
        background-color: #E4ECF4;
        color: #2E3A59;
        padding: 8px 20px;
        margin: 2px 1px;
        min-width: 80px;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        font-size: 13pt;
        font-weight: 500;
    }
    QTabBar::tab:selected {
        background-color: #FFFFFF;
        color: #1A73E8;
        border-bottom: 2px solid #1A73E8;
        font-weight: bold;
    }
    QTabBar::tab:hover:!selected {
        background-color: #D1E0FF;
    }

    /* --- Заголовки и текстовые метки --- */
    QLabel {
        color: #2E3A59;
    }
    QLabel#HeaderLabel {
        font-size: 15pt;
        font-weight: bold;
        color: #1A3C6D;
    }

    /* --- Поля ввода (Inputs) --- */
    QLineEdit, QTextEdit, QPlainTextEdit {
        background-color: #FFFFFF;
        border: 1px solid #D3DCE6;
        border-radius: 4px;
        padding: 5px 6px;
        selection-background-color: #1A73E8;
        color: #2E3A59;
    }
    QLineEdit:focus, QTextEdit:focus {
        border: 1px solid #1A73E8;
        background-color: #F8FBFF;
    }
    QLineEdit:hover {
        border: 1px solid #A3BFFA;
    }

    /* --- Выпадающие списки (ComboBox) --- */
    QComboBox {
        background-color: #FFFFFF;
        border: 1px solid #D3DCE6;
        border-radius: 4px;
        padding: 5px 6px;
        min-width: 15em;
    }
    QComboBox:hover {
        border: 1px solid #A3BFFA;
    }
    QComboBox::drop-down {
        border: none;
        width: 20px;
        background: transparent;
    }
    QComboBox::down-arrow {
        border-left: 5px solid transparent;
        border-right: 5px solid transparent; 
        border-top: 5px solid #2E3A59;
        width: 0; 
        height: 0;
        margin-right: 8px;
    }

    /* --- Кнопки (Buttons) --- */
    QPushButton {
        background-color: #1A73E8;
        color: #FFFFFF;
        border: none;
        border-radius: 4px;
        padding: 7px 16px;
        font-weight: bold;
    }
    QPushButton:hover {
        background-color: #185ABC;
    }
    QPushButton:pressed {
        background-color: #124A8B;
    }

    /* Опасные действия (Danger / Reset) */
    QPushButton#dangerButton {
        background-color: #E57373;
    }
    QPushButton#dangerButton:hover {
        background-color: #D32F2F;
    }
    
    /* --- Группы параметров (GroupBox) --- */
    QGroupBox {
        border: 1px solid #D3DCE6;
        border-radius: 6px;
        margin-top: 16px;
        font-weight: bold;
        color: #1A3C6D;
    }
    QGroupBox::title {
        subcontrol-origin: margin;
        subcontrol-position: top left;
        padding: 0 5px;
        left: 10px;
        background-color: transparent;
    }

    /* --- Панель прокрутки (ScrollArea) --- */
    QScrollArea {
        border: none;
        background: transparent;
    }

    /* --- Стилизация ползунка прокрутки --- */
    QScrollBar:vertical {
        border: none;
        background: #F0F4F8;
        width: 8px;
        margin: 0px;
        border-radius: 4px;
    }
    QScrollBar::handle:vertical {
        background: #BCC8D4;
        min-height: 20px;
        border-radius: 4px;
    }
    QScrollBar::handle:vertical:hover {
        background: #9AAEC4;
    }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
        height: 0px;
    }

    /* --- Разделители сплиттера --- */
    QSplitter::handle:horizontal {
        background-color: #D3DCE6;
        width: 3px;
        margin: 4px 1px;
        border-radius: 1px;
    }
    QSplitter::handle:horizontal:hover {
        background-color: #1A73E8;
    }
"""


# ==============================================================================
# СЕКЦИЯ 2: СТИЛЬ ОФОРМЛЕНИЯ ГРАФИКОВ MATPLOTLIB (apply_plot_style)
# ==============================================================================

def apply_plot_style(ax):
    """
    Применяет фирменный инженерный стиль COMETA к графику Matplotlib.
    
    Особенности:
      1. Включение минорных делений (minorticks_on).
      2. Фиксация 4 знаков после запятой (%.4f) для чисел Маха и аэродинамических
         коэффициентов по обеим осям.
      3. Поворот меток по оси X на 45 градусов для исключения наложения чисел.
      4. Двухуровневая сетка:
         - Основная (major): штриховая линия '--', прозрачность 0.6.
         - Вспомогательная (minor): точечная линия ':', прозрачность 0.3.
    """
    ax.minorticks_on()
    
    # Форматирование цифровых значений главных и минорных делений до 4 знаков
    ax.xaxis.set_major_formatter(ticker.FormatStrFormatter("%.4f"))
    ax.yaxis.set_major_formatter(ticker.FormatStrFormatter("%.4f"))
    ax.xaxis.set_minor_formatter(ticker.FormatStrFormatter("%.4f"))
    ax.yaxis.set_minor_formatter(ticker.FormatStrFormatter("%.4f"))
    
    # Настройка подписей минорных делений
    ax.tick_params(axis='both', which='minor', labelsize=7, labelcolor='gray')
    
    # Поворот меток оси X на 45 градусов
    ax.tick_params(axis='x', which='both', labelrotation=45)
    
    # Настройка координатной сетки
    ax.grid(True, which='major', linestyle='--', alpha=0.6)
    ax.grid(True, which='minor', linestyle=':', alpha=0.3)


# ==============================================================================
# СЕКЦИЯ 3: ПОТОКОБЕЗОПАСНЫЙ ЛОГГЕР ДЛЯ КОНСОЛИ (QPlainTextEditLogger)
# ==============================================================================

class QPlainTextEditLogger(logging.Handler, QObject):
    """
    Кастомный обработчик логов (logging.Handler), перенаправляющий записи
    из модуля logging в виджет QTextEdit/QPlainTextEdit через сигнал Qt.
    
    Обеспечивает потокобезопасность: логирование из фоновых потоков
    гарантированно исполняется в главном GUI-потоке Qt.
    """
    appendPlainText = pyqtSignal(str)

    def __init__(self, widget):
        super().__init__()
        QObject.__init__(self)
        self.widget = widget
        self.appendPlainText.connect(self.widget.append)

    def emit(self, record):
        msg = self.format(record)
        self.appendPlainText.emit(msg)


# ==============================================================================
# СЕКЦИЯ 4: КЛАСС ВИДЖЕТА ВКЛАДКИ «РАСЧЕТ ПОЛЯР» (PolarTabWidget)
# ==============================================================================

class PolarTabWidget(QtWidgets.QWidget):
    """
    Виджет вкладки «Расчет поляр» (Tab Polars).
    
    Реализует полный двухпанельный интерфейс:
      • Слева: скролл-панель с 8 блоками геометрических и режимных параметров
        (ширина 550..580 px) + кнопки запуска расчета и экспорта в CSV.
      • Справа: панель вывода аналитического HTML-отчета (QTextBrowser)
        + темная инженерная консоль логов (QTextEdit).
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("tab_polar")
        
        # Внутреннее хранилище последних рассчитанных DataFrame
        self._polar_df = None
        self._polar_breakdown = None
        self._polar_df_kmax = None
        self._polar_df_cdmin = None
        self._polar_M_list = []
        
        self._init_ui()
        self._init_logger()

    def _init_ui(self):
        """Построение всей структуры интерфейса вкладки."""
        # Корневой горизонтальный layout (QHBoxLayout без внешних отступов)
        tab_polar_outer_layout = QtWidgets.QHBoxLayout(self)
        tab_polar_outer_layout.setContentsMargins(0, 0, 0, 0)
        tab_polar_outer_layout.setSpacing(10)

        # ----------------------------------------------------------------------
        # ЛЕВАЯ ЧАСТЬ: Скролл-панель параметров + кнопки действий
        # ----------------------------------------------------------------------
        polar_left_vbox = QtWidgets.QVBoxLayout()
        polar_left_vbox.setContentsMargins(0, 0, 0, 0)
        polar_left_vbox.setSpacing(10)

        # QScrollArea фиксированной эргономичной ширины
        self.polar_scroll_area = QtWidgets.QScrollArea()
        self.polar_scroll_area.setWidgetResizable(True)
        self.polar_scroll_area.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.polar_scroll_area.setMinimumWidth(550)
        self.polar_scroll_area.setMaximumWidth(580)
        self.polar_scroll_area.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)

        # Контейнер содержимого скролла с локальным CSS-ограничением ширины инпутов
        polar_scroll_content = QtWidgets.QWidget()
        polar_scroll_content.setStyleSheet(
            "QLineEdit { max-width: 80px; min-width: 80px; } "
            "QLineEdit#M_list_field { max-width: 190px; min-width: 190px; } "
            "QComboBox { max-width: 190px; min-width: 190px; }"
        )
        polar_layout = QtWidgets.QVBoxLayout(polar_scroll_content)
        polar_layout.setContentsMargins(10, 10, 10, 10)
        polar_layout.setSpacing(10)
        self.polar_scroll_area.setWidget(polar_scroll_content)

        # Создаем 8 секций параметров
        self._create_wing_group(polar_layout)
        self._create_fuselage_group(polar_layout)
        self._create_ht_group(polar_layout)
        self._create_vt_group(polar_layout)
        self._create_nacelle_group(polar_layout)
        self._create_omz_group(polar_layout)
        self._create_winglets_group(polar_layout)
        self._create_flight_mode_group(polar_layout)

        # Защитный отступ справа для всех форм от скроллбара
        for form in [self.form_wing, self.form_fus, self.form_ht, self.form_vt,
                     self.form_nac, self.form_omz, self.form_extra, self.form_flight]:
            m = form.contentsMargins()
            form.setContentsMargins(m.left(), m.top(), m.right() + 30, m.bottom())

        polar_layout.addStretch()
        polar_left_vbox.addWidget(self.polar_scroll_area, 1)

        # Кнопки действий под скролл-панелью
        polar_buttons_layout = QtWidgets.QHBoxLayout()
        polar_buttons_layout.setContentsMargins(10, 0, 10, 5)
        polar_buttons_layout.setSpacing(10)
        
        self.btn_calc_polar = QtWidgets.QPushButton("Рассчитать поляры")
        self.btn_calc_polar.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_calc_polar.clicked.connect(self.calculate_polars_action)

        self.btn_export_csv_polar = QtWidgets.QPushButton("Экспорт в CSV")
        self.btn_export_csv_polar.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_export_csv_polar.clicked.connect(self.export_polar_csv_action)

        polar_buttons_layout.addWidget(self.btn_calc_polar)
        polar_buttons_layout.addWidget(self.btn_export_csv_polar)
        polar_left_vbox.addLayout(polar_buttons_layout)

        tab_polar_outer_layout.addLayout(polar_left_vbox, 0)

        # ----------------------------------------------------------------------
        # ПРАВАЯ ЧАСТЬ: Аналитический отчет (HTML) + Темная консоль логов
        # ----------------------------------------------------------------------
        polar_right_layout = QtWidgets.QVBoxLayout()
        polar_right_layout.setContentsMargins(5, 10, 10, 5)
        polar_right_layout.setSpacing(10)

        # QTextBrowser для рендеринга сложного HTML-отчета с CSS и Base64-графиками
        self.polar_output = QtWidgets.QTextBrowser()
        self.polar_output.setOpenExternalLinks(True)
        self.polar_output.setLineWrapMode(QtWidgets.QTextEdit.NoWrap)
        polar_right_layout.addWidget(self.polar_output, 3)

        # Темная инженерная консоль логов
        self.polar_console = QtWidgets.QTextEdit()
        self.polar_console.setMaximumHeight(130)
        self.polar_console.setStyleSheet(
            "background-color: #1e1e1e; "
            "color: #d4d4d4; "
            "font-family: Consolas, 'Courier New', monospace; "
            "font-size: 14px; "
            "padding: 6px; "
            "border-radius: 4px;"
        )
        self.polar_console.setReadOnly(True)
        polar_right_layout.addWidget(self.polar_console, 0)

        tab_polar_outer_layout.addLayout(polar_right_layout, 1)

    def _init_logger(self):
        """Подключение QPlainTextEditLogger к системе логирования."""
        self.polar_console_logger = QPlainTextEditLogger(self.polar_console)
        self.polar_console_logger.setFormatter(
            logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', datefmt='%H:%M:%S')
        )
        logging.getLogger().addHandler(self.polar_console_logger)
        logging.getLogger().setLevel(logging.INFO)
        logging.info("Модуль расчета поляр инициализирован. Ожидание запуска расчета.")

    # --------------------------------------------------------------------------
    # ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ ПОСТРОЕНИЯ СТРОК ФОРМЫ С ПРАВЫМ ВЫРАВНИВАНИЕМ
    # --------------------------------------------------------------------------
    def _add_input_row(self, form_layout, label_html, line_edit):
        """
        Добавляет строку в QFormLayout с автоматическим прижатием инпута вправо.
        Паттерн: QHBoxLayout -> addStretch() -> addWidget(line_edit).
        """
        hbox = QtWidgets.QHBoxLayout()
        hbox.addStretch()
        hbox.addWidget(line_edit)
        hbox.setContentsMargins(0, 0, 0, 0)
        form_layout.addRow(label_html, hbox)

    # --------------------------------------------------------------------------
    # СЕКЦИЯ 4.1: ГЕОМЕТРИЯ КРЫЛА (WING GROUP)
    # --------------------------------------------------------------------------
    def _create_wing_group(self, parent_layout):
        self.group_polar_wing = QtWidgets.QGroupBox("Геометрия крыла")
        self.form_wing = QtWidgets.QFormLayout(self.group_polar_wing)

        self.le_polar_AR = QtWidgets.QLineEdit()
        self.le_polar_AR.setToolTip("Введите значение в виде десятичной дроби. Разделитель — точка (например, 8.5)")

        self.le_polar_Xi = QtWidgets.QLineEdit()
        self.le_polar_Xi.setToolTip("Введите угол в градусах (например, 35.0)")

        self.le_polar_tc = QtWidgets.QLineEdit()
        self.le_polar_tc.setToolTip("Введите значение в процентах (например, 15.0)")

        self.le_polar_Fref = QtWidgets.QLineEdit()
        self.le_polar_Fref.setToolTip("Введите значение в процентах (например, 2.0)")

        self.le_polar_Sref = QtWidgets.QLineEdit()
        self.le_polar_Sref.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 120.5)")

        self.le_polar_Lw = QtWidgets.QLineEdit()
        self.le_polar_Lw.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 35.5)")

        self.le_polar_Lchord = QtWidgets.QLineEdit()
        self.le_polar_Lchord.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 4.2)")

        self.le_polar_Spl_wing = QtWidgets.QLineEdit()
        self.le_polar_Spl_wing.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 115.0)")

        self.le_polar_Kpl = QtWidgets.QLineEdit()
        self.le_polar_Kpl.setToolTip("Введите значение (например, 0.8). Если оставить пустым, рассчитается автоматически как Полная площадь / Площадь базовой трапеции")

        self.le_polar_Xtr_wing = QtWidgets.QLineEdit()
        self.le_polar_Xtr_wing.setToolTip("Координата перехода ламинарного пограничного слоя в турбулентный (%)")

        self.le_polar_Kcorr_wing = QtWidgets.QLineEdit("1.0")
        self.le_polar_Kcorr_wing.setToolTip("Экспертная поправка (множитель) на сопротивление. Рекомендация NASA CR-152303: 1.03")

        self._add_input_row(self.form_wing, "Удлинение (λ):", self.le_polar_AR)
        self._add_input_row(self.form_wing, "Стреловидность (χ₂₅):", self.le_polar_Xi)
        self._add_input_row(self.form_wing, "Средняя относительная<br>толщина крыла (%):", self.le_polar_tc)
        self._add_input_row(self.form_wing, "Средняя относительная<br>кривизна крыла (%):", self.le_polar_Fref)
        self._add_input_row(self.form_wing, "Площадь базовой<br>трапеции (м²):", self.le_polar_Sref)
        self._add_input_row(self.form_wing, "Размах габаритный (м):", self.le_polar_Lw)
        self._add_input_row(self.form_wing, "Длина САХ крыла (м):", self.le_polar_Lchord)
        self._add_input_row(self.form_wing, "Полная площадь<br>крыла в плане (м²):", self.le_polar_Spl_wing)
        self._add_input_row(self.form_wing, "Доля крыла в потоке<br>для расчета CD<sub>prof</sub>:", self.le_polar_Kpl)
        self._add_input_row(self.form_wing, "Точка перехода X<sub>tr</sub> (%):", self.le_polar_Xtr_wing)
        self._add_input_row(self.form_wing, "Экспертная поправка<br>на CD<sub>min</sub>:", self.le_polar_Kcorr_wing)

        parent_layout.addWidget(self.group_polar_wing)

    # --------------------------------------------------------------------------
    # СЕКЦИЯ 4.2: ФЮЗЕЛЯЖ (FUSELAGE GROUP)
    # --------------------------------------------------------------------------
    def _create_fuselage_group(self, parent_layout):
        self.group_polar_fus = QtWidgets.QGroupBox("Фюзеляж")
        self.form_fus = QtWidgets.QFormLayout(self.group_polar_fus)

        self.le_polar_LF = QtWidgets.QLineEdit()
        self.le_polar_LF.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 35.5)")

        self.le_polar_WF = QtWidgets.QLineEdit()
        self.le_polar_WF.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 3.8)")

        self.le_polar_HF = QtWidgets.QLineEdit()
        self.le_polar_HF.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 4.0)")

        self.le_polar_Lnos = QtWidgets.QLineEdit()
        self.le_polar_Lnos.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 5.5)")

        self.le_polar_Laft = QtWidgets.QLineEdit()
        self.le_polar_Laft.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 12.0)")

        self.le_polar_Sbas = QtWidgets.QLineEdit()
        self.le_polar_Sbas.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 1.2)")

        self.le_polar_Xtr_fus = QtWidgets.QLineEdit()
        self.le_polar_Xtr_fus.setToolTip("Координата перехода ламинарного пограничного слоя в турбулентный (%)")

        self.le_polar_Kcorr_fus = QtWidgets.QLineEdit("1.0")
        self.le_polar_Kcorr_fus.setToolTip("Экспертная поправка (множитель) на сопротивление. Рекомендация NASA CR-152303: 1.35")

        self._add_input_row(self.form_fus, "Длина фюзеляжа (м):", self.le_polar_LF)
        self._add_input_row(self.form_fus, "Ширина фюзеляжа (м):", self.le_polar_WF)
        self._add_input_row(self.form_fus, "Высота фюзеляжа (м):", self.le_polar_HF)
        self._add_input_row(self.form_fus, "Длина носовой части (м):", self.le_polar_Lnos)
        self._add_input_row(self.form_fus, "Длина хвостовой части (м):", self.le_polar_Laft)
        self._add_input_row(self.form_fus, "Площадь донного среза (м²):", self.le_polar_Sbas)
        self._add_input_row(self.form_fus, "Точка перехода X<sub>tr</sub> (%):", self.le_polar_Xtr_fus)
        self._add_input_row(self.form_fus, "Экспертная поправка<br>на CD<sub>min</sub>:", self.le_polar_Kcorr_fus)

        parent_layout.addWidget(self.group_polar_fus)

    # --------------------------------------------------------------------------
    # СЕКЦИЯ 4.3: ГОРИЗОНТАЛЬНОЕ ОПЕРЕНИЕ (HORIZONTAL TAIL GROUP)
    # --------------------------------------------------------------------------
    def _create_ht_group(self, parent_layout):
        self.group_polar_ht = QtWidgets.QGroupBox("Горизонтальное оперение (ГО)")
        self.form_ht = QtWidgets.QFormLayout(self.group_polar_ht)

        self.le_polar_Spl_HT = QtWidgets.QLineEdit()
        self.le_polar_Spl_HT.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 25.5)")

        self.le_polar_tc_HT = QtWidgets.QLineEdit()
        self.le_polar_tc_HT.setToolTip("Введите значение в процентах (например, 12.0)")

        self.le_polar_Lchord_HT = QtWidgets.QLineEdit()
        self.le_polar_Lchord_HT.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 2.5)")

        self.le_polar_lt_c = QtWidgets.QLineEdit()
        self.le_polar_lt_c.setToolTip("Введите значение в виде десятичной дроби (например, 2.5)")

        self.le_polar_Xtr_HT = QtWidgets.QLineEdit()
        self.le_polar_Xtr_HT.setToolTip("Координата перехода ламинарного пограничного слоя в турбулентный (%)")

        self.le_polar_Kcorr_HT = QtWidgets.QLineEdit("1.0")
        self.le_polar_Kcorr_HT.setToolTip("Экспертная поправка (множитель) на сопротивление. Рекомендация NASA CR-152303: 1.10")

        self._add_input_row(self.form_ht, "Площадь ГО в плане (м²):", self.le_polar_Spl_HT)
        self._add_input_row(self.form_ht, "Средняя относительная толщина (%):", self.le_polar_tc_HT)
        self._add_input_row(self.form_ht, "Длина САХ ГО (м):", self.le_polar_Lchord_HT)
        self._add_input_row(self.form_ht, "Относительное плечо оперения:", self.le_polar_lt_c)
        self._add_input_row(self.form_ht, "Точка перехода X<sub>tr</sub> (%):", self.le_polar_Xtr_HT)
        self._add_input_row(self.form_ht, "Экспертная поправка<br>на CD<sub>min</sub>:", self.le_polar_Kcorr_HT)

        parent_layout.addWidget(self.group_polar_ht)

    # --------------------------------------------------------------------------
    # СЕКЦИЯ 4.4: ВЕРТИКАЛЬНОЕ ОПЕРЕНИЕ (VERTICAL TAIL GROUP)
    # --------------------------------------------------------------------------
    def _create_vt_group(self, parent_layout):
        self.group_polar_vt = QtWidgets.QGroupBox("Вертикальное оперение (ВО)")
        self.form_vt = QtWidgets.QFormLayout(self.group_polar_vt)

        self.le_polar_Spl_VT = QtWidgets.QLineEdit()
        self.le_polar_Spl_VT.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 15.5)")

        self.le_polar_tc_VT = QtWidgets.QLineEdit()
        self.le_polar_tc_VT.setToolTip("Введите значение в процентах (например, 12.0)")

        self.le_polar_Lchord_VT = QtWidgets.QLineEdit()
        self.le_polar_Lchord_VT.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 3.0)")

        self.le_polar_Xtr_VT = QtWidgets.QLineEdit()
        self.le_polar_Xtr_VT.setToolTip("Координата перехода ламинарного пограничного слоя в турбулентный (%)")

        self.le_polar_Kcorr_VT = QtWidgets.QLineEdit("1.0")
        self.le_polar_Kcorr_VT.setToolTip("Экспертная поправка (множитель) на сопротивление. Рекомендация NASA CR-152303: 1.0")

        self._add_input_row(self.form_vt, "Площадь ВО в плане (м²):", self.le_polar_Spl_VT)
        self._add_input_row(self.form_vt, "Средняя относительная толщина (%):", self.le_polar_tc_VT)
        self._add_input_row(self.form_vt, "Длина САХ ВО (м):", self.le_polar_Lchord_VT)
        self._add_input_row(self.form_vt, "Точка перехода X<sub>tr</sub> (%):", self.le_polar_Xtr_VT)
        self._add_input_row(self.form_vt, "Экспертная поправка<br>на CD<sub>min</sub>:", self.le_polar_Kcorr_VT)

        parent_layout.addWidget(self.group_polar_vt)

    # --------------------------------------------------------------------------
    # СЕКЦИЯ 4.5: МОТОГОНДОЛЫ (NACELLES GROUP)
    # --------------------------------------------------------------------------
    def _create_nacelle_group(self, parent_layout):
        self.group_polar_nac = QtWidgets.QGroupBox("Мотогондолы")
        self.form_nac = QtWidgets.QFormLayout(self.group_polar_nac)

        self.le_polar_Nnac = QtWidgets.QLineEdit()
        self.le_polar_Nnac.setToolTip("Введите целое число (например, 2)")

        self.le_polar_Lnac = QtWidgets.QLineEdit()
        self.le_polar_Lnac.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 5.2)")

        self.le_polar_W_N = QtWidgets.QLineEdit()
        self.le_polar_W_N.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 1.8)")

        self.le_polar_H_N = QtWidgets.QLineEdit()
        self.le_polar_H_N.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 1.8)")

        self.le_polar_Dinl_Dnac = QtWidgets.QLineEdit()
        self.le_polar_Dinl_Dnac.setToolTip("Введите значение в виде десятичной дроби (например, 0.8)")

        self.le_polar_Dout_Dnac = QtWidgets.QLineEdit()
        self.le_polar_Dout_Dnac.setToolTip("Введите значение в виде десятичной дроби (например, 0.65)")

        self.le_polar_Lmid = QtWidgets.QLineEdit()
        self.le_polar_Lmid.setToolTip("Введите значение в виде десятичной дроби (например, 0.35)")

        self.le_polar_Xtr_nac = QtWidgets.QLineEdit()
        self.le_polar_Xtr_nac.setToolTip("Координата перехода ламинарного пограничного слоя в турбулентный (%)")

        self.le_polar_Kcorr_nac = QtWidgets.QLineEdit("1.0")
        self.le_polar_Kcorr_nac.setToolTip("Экспертная поправка (множитель) на сопротивление. Рекомендация NASA CR-152303: 1.50")

        self._add_input_row(self.form_nac, "Кол-во мотогондол:", self.le_polar_Nnac)
        self._add_input_row(self.form_nac, "Длина гондолы (м):", self.le_polar_Lnac)
        self._add_input_row(self.form_nac, "Ширина гондолы (м):", self.le_polar_W_N)
        self._add_input_row(self.form_nac, "Высота гондолы (м):", self.le_polar_H_N)
        self._add_input_row(self.form_nac, "Относительный диаметр входа:", self.le_polar_Dinl_Dnac)
        self._add_input_row(self.form_nac, "Относительный диаметр выхода:", self.le_polar_Dout_Dnac)
        self._add_input_row(self.form_nac, "Относительное положение миделя:", self.le_polar_Lmid)
        self._add_input_row(self.form_nac, "Точка перехода X<sub>tr</sub> (%):", self.le_polar_Xtr_nac)
        self._add_input_row(self.form_nac, "Экспертная поправка<br>на CD<sub>min</sub>:", self.le_polar_Kcorr_nac)

        parent_layout.addWidget(self.group_polar_nac)

    # --------------------------------------------------------------------------
    # СЕКЦИЯ 4.6: ПИЛОНЫ И ОМЗ (PYLONS & OMZ GROUP)
    # --------------------------------------------------------------------------
    def _create_omz_group(self, parent_layout):
        self.group_polar_omz = QtWidgets.QGroupBox("Пилоны и ОМЗ")
        self.form_omz = QtWidgets.QFormLayout(self.group_polar_omz)

        self.le_polar_Nomz = QtWidgets.QLineEdit()
        self.le_polar_Nomz.setToolTip("Введите целое число (например, 4)")

        self.le_polar_Lomz = QtWidgets.QLineEdit()
        self.le_polar_Lomz.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 3.5)")

        self.le_polar_Tomz = QtWidgets.QLineEdit()
        self.le_polar_Tomz.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 0.5)")

        self.le_polar_Npyl = QtWidgets.QLineEdit()
        self.le_polar_Npyl.setToolTip("Введите целое число (например, 2)")

        self.le_polar_Sproj_pyl = QtWidgets.QLineEdit()
        self.le_polar_Sproj_pyl.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 1.2)")

        self.le_polar_tcpyl = QtWidgets.QLineEdit()
        self.le_polar_tcpyl.setToolTip("Введите значение в процентах (например, 10.0)")

        self.le_polar_Xtr_pyl = QtWidgets.QLineEdit()
        self.le_polar_Xtr_pyl.setToolTip("Координата перехода ламинарного пограничного слоя в турбулентный для пилонов (%)")

        self.le_polar_Xtr_omz = QtWidgets.QLineEdit()
        self.le_polar_Xtr_omz.setToolTip("Координата перехода ламинарного пограничного слоя в турбулентный для ОМЗ (%)")

        self.le_polar_Kcorr_pyl = QtWidgets.QLineEdit("1.0")
        self.le_polar_Kcorr_pyl.setToolTip("Экспертная поправка на сопротивление пилонов (по умолчанию 1.0)")

        self.le_polar_Kcorr_omz = QtWidgets.QLineEdit("1.0")
        self.le_polar_Kcorr_omz.setToolTip("Экспертная поправка на сопротивление ОМЗ (по умолчанию 1.0)")

        self._add_input_row(self.form_omz, "Количество ОМЗ (шт.):", self.le_polar_Nomz)
        self._add_input_row(self.form_omz, "Длина ОМЗ (м):", self.le_polar_Lomz)
        self._add_input_row(self.form_omz, "Ширина ОМЗ (м):", self.le_polar_Tomz)
        self._add_input_row(self.form_omz, "Количество пилонов (шт.):", self.le_polar_Npyl)
        self._add_input_row(self.form_omz, "Площадь боковой<br>проекции пилона (м²):", self.le_polar_Sproj_pyl)
        self._add_input_row(self.form_omz, "Средняя относительная<br>толщина пилона (%):", self.le_polar_tcpyl)
        self._add_input_row(self.form_omz, "Точка перехода<br>X<sub>tr</sub> пилона (%):", self.le_polar_Xtr_pyl)
        self._add_input_row(self.form_omz, "Точка перехода<br>X<sub>tr</sub> ОМЗ (%):", self.le_polar_Xtr_omz)
        self._add_input_row(self.form_omz, "Экспертная поправка<br>Пилоны CD<sub>min</sub>:", self.le_polar_Kcorr_pyl)
        self._add_input_row(self.form_omz, "Экспертная поправка<br>ОМЗ CD<sub>min</sub>:", self.le_polar_Kcorr_omz)

        parent_layout.addWidget(self.group_polar_omz)

    # --------------------------------------------------------------------------
    # СЕКЦИЯ 4.7: ЗАКОНЦОВКИ КРЫЛА (WINGLETS GROUP)
    # --------------------------------------------------------------------------
    def _create_winglets_group(self, parent_layout):
        self.group_polar_extra = QtWidgets.QGroupBox("Законцовки")
        self.form_extra = QtWidgets.QFormLayout(self.group_polar_extra)

        self.cmb_polar_vzk = QtWidgets.QComboBox()
        self.cmb_polar_vzk.addItems(["Нет", "Вертикальные (ВЗК)", "Горизонтальные (ГЗК)"])

        self.le_polar_Hz = QtWidgets.QLineEdit()
        self.le_polar_Hz.setToolTip("Введите точное значение. Разделитель дробной части — точка (например, 1.5)")

        hbox_vzk = QtWidgets.QHBoxLayout()
        hbox_vzk.addStretch()
        hbox_vzk.addWidget(self.cmb_polar_vzk)
        hbox_vzk.setContentsMargins(0, 0, 0, 0)
        self.form_extra.addRow("Тип законцовок:", hbox_vzk)

        self._add_input_row(self.form_extra, "Высота/размах<br>законцовки H<sub>z</sub> (м):", self.le_polar_Hz)

        parent_layout.addWidget(self.group_polar_extra)

    # --------------------------------------------------------------------------
    # СЕКЦИЯ 4.8: РЕЖИМ ПОЛЕТА (FLIGHT MODE GROUP)
    # --------------------------------------------------------------------------
    def _create_flight_mode_group(self, parent_layout):
        self.group_polar_flight = QtWidgets.QGroupBox("Режим полета")
        self.form_flight = QtWidgets.QFormLayout(self.group_polar_flight)

        self.le_polar_H = QtWidgets.QLineEdit()
        self.le_polar_H.setToolTip("Введите высоту в метрах (например, 10600)")

        self.le_polar_Mdes = QtWidgets.QLineEdit()
        self.le_polar_Mdes.setToolTip("Оставьте пустым для авторасчета или введите значение (например, 0.78)")

        self.le_polar_M_from = QtWidgets.QLineEdit()
        self.le_polar_M_from.setToolTip("Введите значение в виде десятичной дроби (например, 0.7)")

        self.le_polar_M_to = QtWidgets.QLineEdit()
        self.le_polar_M_to.setToolTip("Введите значение в виде десятичной дроби (например, 0.85)")

        self.le_polar_M_step = QtWidgets.QLineEdit()
        self.le_polar_M_step.setToolTip("Введите значение в виде десятичной дроби (например, 0.05)")

        self.le_polar_M_list = QtWidgets.QLineEdit()
        self.le_polar_M_list.setObjectName("M_list_field")
        self.le_polar_M_list.setToolTip("Введите числа Маха через запятую (например, 0.7, 0.75, 0.78)")

        self.le_polar_CL_from = QtWidgets.QLineEdit()
        self.le_polar_CL_from.setToolTip("Введите значение в виде десятичной дроби (например, 0.0)")

        self.le_polar_CL_to = QtWidgets.QLineEdit()
        self.le_polar_CL_to.setToolTip("Введите значение в виде десятичной дроби (например, 0.8)")

        self.le_polar_CL_step = QtWidgets.QLineEdit()
        self.le_polar_CL_step.setToolTip("Введите значение в виде десятичной дроби (например, 0.05)")

        self.le_polar_e0 = QtWidgets.QLineEdit()
        self.le_polar_e0.setToolTip("Введите значение в виде десятичной дроби (например, 0.85)")

        self.le_polar_e0_cfe = QtWidgets.QLineEdit()
        self.le_polar_e0_cfe.setToolTip("Введите значение в виде десятичной дроби (например, 0.85)")

        self.le_polar_Kcorr_total = QtWidgets.QLineEdit("1.0")
        self.le_polar_Kcorr_total.setToolTip("Общая поправка на вредное сопротивление (множитель, по умолчанию 1.0)")

        self._add_input_row(self.form_flight, "Высота H (м):", self.le_polar_H)
        self._add_input_row(self.form_flight, "Расчетное число<br>Маха M<sub>des</sub>:", self.le_polar_Mdes)
        self._add_input_row(self.form_flight, "Мах (От):", self.le_polar_M_from)
        self._add_input_row(self.form_flight, "Мах (До):", self.le_polar_M_to)
        self._add_input_row(self.form_flight, "Мах (Шаг):", self.le_polar_M_step)
        self._add_input_row(self.form_flight, "Мах (Список):", self.le_polar_M_list)
        self._add_input_row(self.form_flight, "CL (От):", self.le_polar_CL_from)
        self._add_input_row(self.form_flight, "CL (До):", self.le_polar_CL_to)
        self._add_input_row(self.form_flight, "CL (Шаг):", self.le_polar_CL_step)
        self._add_input_row(self.form_flight, "Коэффициент Освальда e₀:", self.le_polar_e0)
        self._add_input_row(self.form_flight, "Коэффициент Освальда e₀ для<br>расчетов качества через Cfe:", self.le_polar_e0_cfe)
        self._add_input_row(self.form_flight, "Экспертная поправка<br>на общий CD<sub>min</sub>:", self.le_polar_Kcorr_total)

        parent_layout.addWidget(self.group_polar_flight)

    # ==========================================================================
    # СЕКЦИЯ 5: ГЕНЕРАТОР ГРАФИКОВ И HTML-ОТЧЕТОВ
    # ==========================================================================

    def _render_plot_to_base64_img(self, fig):
        """Рендерит Matplotlib Figure в PNG Base64 строку для тега <img>."""
        buf = io.BytesIO()
        fig.savefig(buf, format='png', bbox_inches='tight', dpi=100)
        buf.seek(0)
        img_b64 = base64.b64encode(buf.read()).decode('utf-8')
        return f'<img src="data:image/png;base64,{img_b64}" style="max-width:100%; border: 1px solid #E2E8F0; border-radius: 4px;">'

    def _create_curve_plot(self, df, x_col, y_col, title, x_label, y_label, M_list):
        """Построение семейства кривых по числам Маха."""
        fig = Figure(figsize=(11.0, 7.5))
        ax = fig.add_subplot(111)
        for M in M_list:
            df_m = df[df['M'] == M]
            if not df_m.empty:
                ax.plot(df_m[x_col], df_m[y_col], label=f"M = {M:.4f}", linewidth=1.8)
        
        apply_plot_style(ax)
        ax.set_title(title, fontsize=13, fontweight='bold', color='#1A3C6D')
        ax.set_xlabel(x_label, fontsize=11)
        ax.set_ylabel(y_label, fontsize=11)
        ax.legend(frameon=True, facecolor='white', framealpha=0.9)
        fig.tight_layout()
        return self._render_plot_to_base64_img(fig)

    def _create_kmax_plot(self, df_kmax):
        """Построение кривой K_max vs M."""
        fig = Figure(figsize=(11.0, 7.0))
        ax = fig.add_subplot(111)
        ax.plot(df_kmax['M'], df_kmax['K_max'], marker='o', markersize=6, linestyle='-', color='#1A73E8', linewidth=2)
        apply_plot_style(ax)
        ax.set_title('Максимальное аэродинамическое качество по числу Маха', fontsize=13, fontweight='bold', color='#1A3C6D')
        ax.set_xlabel('Число Маха', fontsize=11)
        ax.set_ylabel('$K_{max}$', fontsize=11)
        fig.tight_layout()
        return self._render_plot_to_base64_img(fig)

    def _create_merged_table_html(self, df, M_list, CL_array):
        """Генерация многоколоночной объединенной таблицы полной поляры."""
        cols = ['CL', 'CD_MIN', 'CD_I_base', 'CD_PROF', 'dCD_I_bal', 'CD_total', 'K']
        col_names = ['C<sub>L</sub>', 'CD<sub>min</sub>', 'CD<sub>i</sub>', 'CD<sub>prof</sub>', 'CD<sub>trim</sub>', 'CD<sub>total</sub>', 'K']

        html = '<table class="styled-table">\n'
        # Шапка 1: Числа Маха
        html += '<tr>'
        for M in M_list:
            html += f'<th colspan="{len(cols)}">M = {M:.4f}</th>'
        html += '</tr>\n'

        # Шапка 2: Названия параметров
        html += '<tr>'
        for M in M_list:
            for name in col_names:
                html += f'<th>{name}</th>'
        html += '</tr>\n'

        # Строки по каждому CL
        for cl in CL_array:
            html += '<tr>'
            for M in M_list:
                df_m = df[(df['M'] == M) & (np.isclose(df['CL'], cl, atol=1e-5))]
                if not df_m.empty:
                    row = df_m.iloc[0]
                    for c in cols:
                        html += f'<td>{row[c]:.4f}</td>'
                else:
                    for _ in cols:
                        html += '<td>-</td>'
            html += '</tr>\n'
        html += '</table>'
        return html

    # ==========================================================================
    # СЕКЦИЯ 6: ДЕЙСТВИЯ ПОЛЬЗОВАТЕЛЯ (CALC & EXPORT)
    # ==========================================================================

    def calculate_polars_action(self):
        """
        Основной обработчик расчета поляр.
        Парсит поля ввода, выполняет расчет (или подключает демо-движок)
        и формирует презентационный HTML-отчет в polar_output.
        """
        logging.info("Запуск расчета аэродинамических поляр...")

        # Вспомогательный парсер чисел
        def parse_val(text):
            if not text:
                return None
            t = text.strip().replace(',', '.')
            try:
                return float(t)
            except ValueError:
                return None

        # Проверка списков чисел Маха
        m_from_text = self.le_polar_M_from.text().strip()
        m_to_text = self.le_polar_M_to.text().strip()
        m_step_text = self.le_polar_M_step.text().strip()
        m_list_text = self.le_polar_M_list.text().strip()

        has_range = bool(m_from_text and m_to_text and m_step_text)
        has_list = bool(m_list_text)

        if has_range and has_list:
            self.polar_console.append("Ошибка: Заполните ЛИБО 'Мах (От, До, Шаг)', ЛИБО 'Мах (Список)', но не оба варианта сразу.")
            return
        if not has_range and not has_list:
            self.polar_console.append("Ошибка: Укажите числа Маха для расчета (диапазон или список).")
            return

        if has_list:
            try:
                M_list = [float(x.strip().replace(',', '.')) for x in m_list_text.split(',')]
            except Exception as e:
                self.polar_console.append(f"Ошибка парсинга списка Махов: {e}")
                return
        else:
            M_from = parse_val(m_from_text) or 0.7
            M_to = parse_val(m_to_text) or 0.82
            M_step = parse_val(m_step_text) or 0.04
            M_list = list(np.arange(M_from, M_to + M_step / 2, M_step))

        M_list = sorted(list(set(M_list)))

        CL_from = parse_val(self.le_polar_CL_from.text()) or 0.0
        CL_to = parse_val(self.le_polar_CL_to.text()) or 0.8
        CL_step = parse_val(self.le_polar_CL_step.text()) or 0.05
        CL_array = np.arange(CL_from, CL_to + CL_step / 2, CL_step)

        # Выполняем генерацию данных (в реальном COMETA вызывается AerodynamicDragCalculator)
        df, dp, breakdown = self._simulate_or_calculate(M_list, CL_array)
        if df is None or df.empty:
            self.polar_output.setHtml("<h3>Ошибка расчета или пустые входные данные.</h3>")
            return

        self._polar_df = df
        self._polar_M_list = M_list

        # Построение графиков
        img_prof = self._create_curve_plot(df, 'CD_PROF', 'CL', 'Профильное сопротивление', '$C_{D_{prof}}$', '$C_L$', M_list)
        img_tot = self._create_curve_plot(df, 'CD_total', 'CL', 'Полная поляра самолета', '$C_{D_{total}}$', '$C_L$', M_list)
        img_k_cl = self._create_curve_plot(df, 'CL', 'K', 'Аэродинамическое качество', '$C_L$', '$K$', M_list)

        # Таблица полной поляры
        html_tot_tables = self._create_merged_table_html(df, M_list, CL_array)

        # Таблица CD_min
        html_cdmin_table = '<table class="styled-table">\n<tr><th>Мах</th><th>Базовый CD<sub>min</sub></th><th>Итоговый CD<sub>min</sub> поляры</th></tr>\n'
        cdmin_rows = []
        for M in M_list:
            df_m = df[df['M'] == M]
            c_min = df_m.iloc[0]['CD_MIN']
            c_total_min = df_m['CD_total'].min()
            html_cdmin_table += f'<tr><td>{M:.4f}</td><td>{c_min:.4f}</td><td>{c_total_min:.4f}</td></tr>\n'
            cdmin_rows.append({'M': M, 'CD_MIN': c_min, 'CD_total_min': c_total_min})
        html_cdmin_table += '</table>'
        self._polar_df_cdmin = pd.DataFrame(cdmin_rows)

        # Данные K_max vs M
        kmax_data = []
        for M in M_list:
            df_m = df[df['M'] == M]
            kmax_data.append({'M': M, 'K_max': df_m['K'].max()})
        df_kmax = pd.DataFrame(kmax_data)
        self._polar_df_kmax = df_kmax
        img_kmax = self._create_kmax_plot(df_kmax)

        # Таблица K_max
        html_kmax_tables = '<table class="styled-table">\n<tr><th>Параметр</th>'
        for M in df_kmax['M']:
            html_kmax_tables += f'<th>M = {M:.4f}</th>'
        html_kmax_tables += '</tr>\n<tr><td>K<sub>max</sub></td>'
        for kmax in df_kmax['K_max']:
            html_kmax_tables += f'<td>{kmax:.4f}</td>'
        html_kmax_tables += '</tr>\n<tr><td>C<sub>L<sub>opt</sub></sub></td>'

        cl_opt = dp.get('CL_DES', 0.5)
        for M in df_kmax['M']:
            df_m = df[df['M'] == M]
            closest_idx = (df_m['CL'] - cl_opt).abs().idxmin()
            k_at_clopt = df_m.loc[closest_idx, 'K']
            html_kmax_tables += f'<td>{k_at_clopt:.4f}</td>'
        html_kmax_tables += '</tr>\n</table>'

        # Таблица распределения по агрегатам (Breakdown)
        breakdown_df = pd.DataFrame(breakdown)
        tot_area = breakdown_df['Омываемая площадь'].sum()
        tot_cdmin = breakdown_df['CD_MIN'].sum()
        total_row = pd.DataFrame([{'Агрегат': 'ОБЩЕЕ', 'Омываемая площадь': tot_area, 'Характерный размер (м)': '', 'Re': '', 'CD_MIN': tot_cdmin}])
        breakdown_df = pd.concat([breakdown_df, total_row], ignore_index=True)
        self._polar_breakdown = breakdown_df.copy()

        breakdown_table_df = breakdown_df.copy()
        breakdown_table_df['Re'] = breakdown_table_df['Re'].apply(lambda x: f"{x:.2e}" if pd.notnull(x) and isinstance(x, (int, float)) else str(x))
        breakdown_table_df.rename(columns={'CD_MIN': 'CD<sub>min</sub>'}, inplace=True)
        breakdown_html = breakdown_table_df.to_html(index=False, classes='styled-table', escape=False, float_format=lambda x: f"{x:.4f}")

        # Сборка финального HTML документа
        mdes_user_str = f"{dp['M_DES_user']:.4f}" if dp.get('M_DES_user') is not None else "Не задано (Авто)"

        html_content = f"""
        <html>
        <head>
        <style>
            body {{
                font-family: 'Roboto', 'Segoe UI', sans-serif;
                margin: 20px;
                background-color: #FFFFFF;
                color: #2E3A59;
            }}
            h2 {{
                color: #1A3C6D;
                text-align: center;
                margin-top: 25px;
                border-bottom: 2px solid #E2E8F0;
                padding-bottom: 6px;
            }}
            h3 {{
                color: #1A3C6D;
                margin-top: 0;
            }}
            .styled-table {{
                border-collapse: collapse;
                font-size: 15px;
                margin-top: 6px;
                margin-bottom: 12px;
                width: 100%;
            }}
            .styled-table th, .styled-table td {{
                border: 1px solid #D3DCE6;
                padding: 6px 12px;
                text-align: center;
                white-space: nowrap;
            }}
            .styled-table th {{
                background-color: #F5F7FA;
                color: #1A3C6D;
                font-weight: bold;
            }}
            .styled-table tr:nth-child(even) {{
                background-color: #F9FBFC;
            }}
            .styled-table tr:last-child {{
                font-weight: bold;
                background-color: #EBF1F6;
            }}
            .dp-box {{
                background-color: #F8FBFE;
                padding: 14px 18px;
                border-left: 5px solid #1A73E8;
                border-radius: 4px;
                margin-bottom: 18px;
                font-size: 15px;
                box-shadow: 0 1px 3px rgba(0,0,0,0.05);
            }}
        </style>
        </head>
        <body>
            <div class="dp-box">
                <h3>Параметры расчетного режима</h3>
                <p style="margin: 4px 0;"><b>Оптимальный коэфф. подъемной силы (C<sub>L<sub>opt</sub></sub>):</b> {dp['CL_DES']:.4f}</p>
                <p style="margin: 4px 0;"><b>Расчетное число Маха алгоритма (M<sub>des<sub>calc</sub></sub>):</b> {dp['M_DES_calc']:.4f}</p>
                <p style="margin: 4px 0;"><b>Расчетное число Маха заданное (M<sub>des<sub>user</sub></sub>):</b> {mdes_user_str}</p>
            </div>

            <div class="dp-box">
                <h3>Разбивка минимального сопротивления по агрегатам</h3>
            </div>
            {breakdown_html}

            <div class="dp-box">
                <h3>CD<sub>min</sub> для исследуемых чисел Маха</h3>
            </div>
            {html_cdmin_table}

            <div class="dp-box">
                <h3>Профильное сопротивление крыла</h3>
            </div>
            <div style="text-align: center; margin-bottom: 20px;">{img_prof}</div>

            <div class="dp-box">
                <h3>Полная поляра самолета</h3>
            </div>
            <div style="text-align: center; margin-bottom: 10px;">{img_tot}</div>
            <div style="overflow-x: auto;">
                {html_tot_tables}
            </div>

            <div class="dp-box" style="margin-top: 20px;">
                <h3>Максимальное аэродинамическое качество по числу Маха</h3>
            </div>
            <div style="text-align: center; margin-bottom: 10px;">{img_kmax}</div>
            <div style="overflow-x: auto;">
                {html_kmax_tables}
            </div>

            <div class="dp-box" style="margin-top: 20px;">
                <h3>Зависимость аэродинамического качества от C<sub>L</sub></h3>
            </div>
            <div style="text-align: center; margin-bottom: 20px;">{img_k_cl}</div>
        </body>
        </html>
        """
        self.polar_output.setHtml(html_content)
        logging.info("Расчет поляр успешно завершен. Отчет сформирован.")

    def export_polar_csv_action(self):
        """Экспорт результатов расчета в CSV."""
        if self._polar_df is None or self._polar_df.empty:
            QtWidgets.QMessageBox.warning(self, "Внимание", "Нет данных для экспорта. Сначала выполните расчет.")
            return

        folder = QtWidgets.QFileDialog.getExistingDirectory(self, "Выберите папку для сохранения CSV")
        if not folder:
            return

        try:
            full_path = os.path.join(folder, "polar_full_calculation.csv")
            self._polar_df.to_csv(full_path, index=False, sep=';', float_format='%.4f')

            if self._polar_breakdown is not None:
                brk_path = os.path.join(folder, "polar_breakdown.csv")
                self._polar_breakdown.to_csv(brk_path, index=False, sep=';', float_format='%.4f')

            if self._polar_df_kmax is not None:
                kmax_path = os.path.join(folder, "polar_kmax.csv")
                self._polar_df_kmax.to_csv(kmax_path, index=False, sep=';', float_format='%.4f')

            logging.info(f"Файлы успешно экспортированы в: {folder}")
            QtWidgets.QMessageBox.information(self, "Успех", f"Данные успешно экспортированы в:\n{folder}")
        except Exception as e:
            logging.error(f"Ошибка экспорта в CSV: {e}")
            QtWidgets.QMessageBox.critical(self, "Ошибка", f"Не удалось экспортировать: {e}")

    # ==========================================================================
    # СЕКЦИЯ 7: МОДЕЛИРОВАНИЕ ДАННЫХ (ДЕМО-ДВИЖОК ДЛЯ АВТОНОМНОГО ЗАПУСКА)
    # ==========================================================================

    def _simulate_or_calculate(self, M_list, CL_array):
        """
        Вызывает реальный AerodynamicDragCalculator проекта, если он доступен,
        либо генерирует физически корректную модель аэродинамических поляр.
        """
        # Попытка подключить ядро проекта COMETA
        try:
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            if project_root not in sys.path:
                sys.path.insert(0, project_root)
            from plane.dragpolar import AerodynamicDragCalculator
            opisanie_dir = os.path.join(project_root, 'opisanie')
            calc = AerodynamicDragCalculator(opisanie_dir)

            inputs = self._collect_inputs_dict()
            df, dp, breakdown = calc.calculate_polars(inputs, M_list, CL_array)
            return df, dp, breakdown
        except Exception as e:
            logging.info(f"Используется автономный эталонный расчет (демо-движок): {e}")

        # Физически корректная аэродинамическая демо-модель
        AR = float(self.le_polar_AR.text() or 9.4)
        e0 = float(self.le_polar_e0.text() or 0.85)
        mdes_val = float(self.le_polar_Mdes.text() or 0.78)

        # Базовое трение агрегатов
        breakdown = [
            {'Агрегат': 'Крыло', 'Омываемая площадь': 240.5, 'Характерный размер (м)': 4.2, 'Re': 2.5e7, 'CD_MIN': 0.0092},
            {'Агрегат': 'Фюзеляж', 'Омываемая площадь': 310.0, 'Характерный размер (м)': 37.5, 'Re': 2.1e8, 'CD_MIN': 0.0068},
            {'Агрегат': 'ГО', 'Омываемая площадь': 54.0, 'Характерный размер (м)': 2.5, 'Re': 1.5e7, 'CD_MIN': 0.0018},
            {'Агрегат': 'ВО', 'Омываемая площадь': 42.0, 'Характерный размер (м)': 3.1, 'Re': 1.8e7, 'CD_MIN': 0.0014},
            {'Агрегат': 'Гондолы', 'Омываемая площадь': 48.0, 'Характерный размер (м)': 5.2, 'Re': 3.1e7, 'CD_MIN': 0.0015},
            {'Агрегат': 'Пилоны и ОМЗ', 'Омываемая площадь': 12.0, 'Характерный размер (м)': 3.0, 'Re': 1.2e7, 'CD_MIN': 0.0005},
        ]
        base_cd0 = sum(item['CD_MIN'] for item in breakdown)

        rows = []
        for M in M_list:
            # Волновой кризис при приближении к Mdes
            dM = max(0.0, M - 0.76)
            cd_wave = 0.002 * (dM / 0.04)**2 if dM > 0 else 0.0
            cd_min_m = base_cd0 + cd_wave

            for cl in CL_array:
                cd_ind = (cl ** 2) / (np.pi * AR * e0)
                cd_prof = 0.0015 * (cl ** 2)
                cd_trim = 0.0004 + 0.0003 * cl
                cd_tot = cd_min_m + cd_ind + cd_prof + cd_trim
                k = cl / cd_tot if cd_tot > 0 else 0.0

                rows.append({
                    'M': M,
                    'CL': cl,
                    'CD_MIN': cd_min_m,
                    'CD_I_base': cd_ind,
                    'CD_PROF': cd_prof,
                    'dCD_I_bal': cd_trim,
                    'CD_total': cd_tot,
                    'K': k
                })

        df = pd.DataFrame(rows)
        dp = {
            'CL_DES': 0.52,
            'M_DES_calc': 0.78,
            'M_DES_user': mdes_val
        }
        return df, dp, breakdown

    def _collect_inputs_dict(self):
        """Сборка словаря параметров для передачи в расчетный класс COMETA."""
        def p(le, default=0.0):
            try:
                txt = le.text().strip().replace(',', '.')
                return float(txt) if txt else default
            except ValueError:
                return default

        return {
            'AR': p(self.le_polar_AR, 9.4),
            'Xi_25': p(self.le_polar_Xi, 25.0),
            'tc_wing': p(self.le_polar_tc, 11.5) / 100.0,
            'S_ref': p(self.le_polar_Sref, 122.6),
            'L_w': p(self.le_polar_Lw, 34.1),
            'L_wing_chord': p(self.le_polar_Lchord, 4.1),
            'S_pl_wing': p(self.le_polar_Spl_wing, 122.6),
            'K_pl': p(self.le_polar_Kpl, 1.0),
            'L_F': p(self.le_polar_LF, 37.5),
            'W_F': p(self.le_polar_WF, 3.95),
            'H_F': p(self.le_polar_HF, 4.1),
            'L_nos': p(self.le_polar_Lnos, 5.8),
            'L_aft': p(self.le_polar_Laft, 13.2),
            'S_bas': p(self.le_polar_Sbas, 1.2),
            'S_pl_HT': p(self.le_polar_Spl_HT, 27.0),
            'tc_HT': p(self.le_polar_tc_HT, 10.0) / 100.0,
            'L_chord_HT': p(self.le_polar_Lchord_HT, 2.8),
            'lt_c': p(self.le_polar_lt_c, 3.2),
            'S_pl_VT': p(self.le_polar_Spl_VT, 21.0),
            'tc_VT': p(self.le_polar_tc_VT, 10.0) / 100.0,
            'L_chord_VT': p(self.le_polar_Lchord_VT, 3.5),
            'N_nac': p(self.le_polar_Nnac, 2),
            'L_nac': p(self.le_polar_Lnac, 5.4),
            'W_N': p(self.le_polar_W_N, 2.1),
            'H_N': p(self.le_polar_H_N, 2.1),
            'D_inl_D_nac': p(self.le_polar_Dinl_Dnac, 0.8),
            'D_out_D_nac': p(self.le_polar_Dout_Dnac, 0.65),
            'L_mid': p(self.le_polar_Lmid, 0.35),
            'N_omz': p(self.le_polar_Nomz, 4),
            'L_omz': p(self.le_polar_Lomz, 3.5),
            'T_omz': p(self.le_polar_Tomz, 0.45),
            'N_pyl': p(self.le_polar_Npyl, 2),
            'S_proj_pyl': p(self.le_polar_Sproj_pyl, 1.5),
            'tc_pyl': p(self.le_polar_tcpyl, 10.0) / 100.0,
            'vzk_type': self.cmb_polar_vzk.currentText(),
            'Hz': p(self.le_polar_Hz, 1.5),
            'H_km': p(self.le_polar_H, 11000.0) / 1000.0,
            'e0': p(self.le_polar_e0, 0.85),
            'e0_cfe': p(self.le_polar_e0_cfe, 0.85),
            'M_DES': p(self.le_polar_Mdes, 0.78),
            'Xtr_wing': p(self.le_polar_Xtr_wing, 0.0) / 100.0,
            'Xtr_fus': p(self.le_polar_Xtr_fus, 0.0) / 100.0,
            'Xtr_HT': p(self.le_polar_Xtr_HT, 0.0) / 100.0,
            'Xtr_VT': p(self.le_polar_Xtr_VT, 0.0) / 100.0,
            'Xtr_nac': p(self.le_polar_Xtr_nac, 0.0) / 100.0,
            'Xtr_pyl': p(self.le_polar_Xtr_pyl, 0.0) / 100.0,
            'Xtr_omz': p(self.le_polar_Xtr_omz, 0.0) / 100.0,
            'Kcorr_wing': p(self.le_polar_Kcorr_wing, 1.0),
            'Kcorr_fus': p(self.le_polar_Kcorr_fus, 1.0),
            'Kcorr_HT': p(self.le_polar_Kcorr_HT, 1.0),
            'Kcorr_VT': p(self.le_polar_Kcorr_VT, 1.0),
            'Kcorr_nac': p(self.le_polar_Kcorr_nac, 1.0),
            'Kcorr_pyl': p(self.le_polar_Kcorr_pyl, 1.0),
            'Kcorr_omz': p(self.le_polar_Kcorr_omz, 1.0),
            'Kcorr_total': p(self.le_polar_Kcorr_total, 1.0),
        }

    def load_demo_data(self):
        """Заполнение полей ввода эталонными данными магистрального лайнера."""
        # Крыло
        self.le_polar_AR.setText("9.45")
        self.le_polar_Xi.setText("25.0")
        self.le_polar_tc.setText("11.5")
        self.le_polar_Fref.setText("2.1")
        self.le_polar_Sref.setText("122.6")
        self.le_polar_Lw.setText("34.1")
        self.le_polar_Lchord.setText("4.15")
        self.le_polar_Spl_wing.setText("122.6")
        self.le_polar_Kpl.setText("1.0")
        self.le_polar_Xtr_wing.setText("5.0")
        self.le_polar_Kcorr_wing.setText("1.03")

        # Фюзеляж
        self.le_polar_LF.setText("37.57")
        self.le_polar_WF.setText("3.95")
        self.le_polar_HF.setText("4.14")
        self.le_polar_Lnos.setText("5.8")
        self.le_polar_Laft.setText("13.2")
        self.le_polar_Sbas.setText("1.15")
        self.le_polar_Xtr_fus.setText("3.0")
        self.le_polar_Kcorr_fus.setText("1.35")

        # ГО
        self.le_polar_Spl_HT.setText("27.4")
        self.le_polar_tc_HT.setText("10.0")
        self.le_polar_Lchord_HT.setText("2.8")
        self.le_polar_lt_c.setText("3.25")
        self.le_polar_Xtr_HT.setText("5.0")
        self.le_polar_Kcorr_HT.setText("1.10")

        # ВО
        self.le_polar_Spl_VT.setText("21.5")
        self.le_polar_tc_VT.setText("10.0")
        self.le_polar_Lchord_VT.setText("3.6")
        self.le_polar_Xtr_VT.setText("5.0")
        self.le_polar_Kcorr_VT.setText("1.0")

        # Мотогондолы
        self.le_polar_Nnac.setText("2")
        self.le_polar_Lnac.setText("5.4")
        self.le_polar_W_N.setText("2.15")
        self.le_polar_H_N.setText("2.15")
        self.le_polar_Dinl_Dnac.setText("0.82")
        self.le_polar_Dout_Dnac.setText("0.65")
        self.le_polar_Lmid.setText("0.35")
        self.le_polar_Xtr_nac.setText("5.0")
        self.le_polar_Kcorr_nac.setText("1.50")

        # Пилоны и ОМЗ
        self.le_polar_Nomz.setText("4")
        self.le_polar_Lomz.setText("3.5")
        self.le_polar_Tomz.setText("0.45")
        self.le_polar_Npyl.setText("2")
        self.le_polar_Sproj_pyl.setText("1.5")
        self.le_polar_tcpyl.setText("10.0")
        self.le_polar_Xtr_pyl.setText("5.0")
        self.le_polar_Xtr_omz.setText("5.0")
        self.le_polar_Kcorr_pyl.setText("1.0")
        self.le_polar_Kcorr_omz.setText("1.0")

        # Законцовки
        self.cmb_polar_vzk.setCurrentText("Вертикальные (ВЗК)")
        self.le_polar_Hz.setText("1.5")

        # Режим полета
        self.le_polar_H.setText("11000")
        self.le_polar_Mdes.setText("0.7850")
        self.le_polar_M_from.setText("0.70")
        self.le_polar_M_to.setText("0.82")
        self.le_polar_M_step.setText("0.04")
        self.le_polar_M_list.setText("")
        self.le_polar_CL_from.setText("0.10")
        self.le_polar_CL_to.setText("0.75")
        self.le_polar_CL_step.setText("0.05")
        self.le_polar_e0.setText("0.85")
        self.le_polar_e0_cfe.setText("0.85")
        self.le_polar_Kcorr_total.setText("1.0")


# ==============================================================================
# СЕКЦИЯ 8: АВТОНОМНЫЙ ЗАПУСК И ДЕМОНСТРАЦИОННОЕ ОКНО
# ==============================================================================

class DemoMainWindow(QtWidgets.QMainWindow):
    """
    Демонстрационное окно для автономной проверки и исследования интерфейса.
    Содержит полноценный QTabWidget со стилями COMETA и вкладкой «Расчет поляр».
    """
    def __init__(self):
        super().__init__()
        self.setWindowTitle("COMETA - Демонстрационный интерфейс вкладки «Расчет поляр»")
        self.resize(1450, 920)

        # Центральный виджет с вкладками
        central_widget = QtWidgets.QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QtWidgets.QVBoxLayout(central_widget)
        main_layout.setContentsMargins(12, 12, 12, 12)

        # TabWidget
        self.tabs = QtWidgets.QTabWidget()
        main_layout.addWidget(self.tabs)

        # Добавляем вкладку поляр
        self.polar_tab = PolarTabWidget()
        self.tabs.addTab(self.polar_tab, "Расчет поляр")

        # Добавляем фиктивную вкладку для демонстрации вида активных/неактивных вкладок
        dummy_tab = QtWidgets.QWidget()
        self.tabs.addTab(dummy_tab, "Расчет масс самолета (демо)")

        # Загружаем эталонные данные
        self.polar_tab.load_demo_data()


if __name__ == '__main__':
    # Включение масштабирования для High-DPI экранов
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps, True)

    app = QtWidgets.QApplication(sys.argv)
    
    # Применение глобального QSS
    app.setStyleSheet(GLOBAL_QSS)

    window = DemoMainWindow()
    window.show()

    sys.exit(app.exec_())
