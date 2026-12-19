"""Главное окно Awave (PySide6)."""
from __future__ import annotations

import copy
import os
import sys
import tempfile

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
    QMainWindow, QMenu, QMessageBox, QPlainTextEdit, QProgressBar,
    QPushButton, QSlider, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget,
    QToolBar, QVBoxLayout, QWidget,
)

from .. import APP_NAME, __version__
from ..core.model import (  # только чистый Python: никакого numpy в процессе интерфейса
    DRIVERS, FILTER_KINDS, ROT_MODES, SIDES, SLOPES, Channel, FilterSpec, Project, preset_channels,
)
from .charts import PlotsView
from .engine_client import EngineClient
from .extra_tabs import CalibTab, CompareDialog, VerifyTab

MAX_CHANNELS = 10


def _dspin(lo, hi, step, val, dec=2, suffix=""):
    w = QDoubleSpinBox()
    w.setRange(lo, hi)
    w.setSingleStep(step)
    w.setDecimals(dec)
    w.setValue(val)
    if suffix:
        w.setSuffix(suffix)
    return w


def _combo(mapping, current):
    c = QComboBox()
    for k, v in mapping.items():
        c.addItem(v, k)
    c.setCurrentIndex(max(0, list(mapping).index(current)) if current in mapping else 0)
    return c


class FilterRow(QWidget):
    changed = Signal()

    def __init__(self, title):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.kind = _combo(FILTER_KINDS, "none")
        self.freq = _dspin(10, 20000, 10, 1000, 0, " Гц")
        self.slope = QComboBox()
        for s in SLOPES:
            self.slope.addItem(f"{s} дБ/окт", s)
        self.slope.setCurrentIndex(SLOPES.index(24))
        lay.addWidget(QLabel(title))
        lay.addWidget(self.kind, 2)
        lay.addWidget(self.freq, 1)
        lay.addWidget(self.slope, 1)
        for w in (self.kind, self.slope):
            w.currentIndexChanged.connect(self._upd)
        self.freq.valueChanged.connect(self._upd)
        self._upd()

    def _upd(self):
        on = self.kind.currentData() != "none"
        self.freq.setEnabled(on)
        self.slope.setEnabled(on)
        self.changed.emit()

    def get(self) -> FilterSpec:
        return FilterSpec(self.kind.currentData(), self.freq.value(), int(self.slope.currentData()))

    def set(self, f: FilterSpec):
        self.kind.setCurrentIndex(list(FILTER_KINDS).index(f.kind) if f.kind in FILTER_KINDS else 0)
        self.freq.setValue(f.freq)
        i = SLOPES.index(f.slope) if f.slope in SLOPES else SLOPES.index(24)
        self.slope.setCurrentIndex(i)


class ChannelEditor(QWidget):
    changed = Signal()

    def __init__(self, engine: EngineClient):
        super().__init__()
        self._loading = False
        self.engine = engine
        self._inspect_token = 0
        self.ch: Channel | None = None
        root = QVBoxLayout(self)

        g1 = QGroupBox("Канал")
        f1 = QFormLayout(g1)
        self.enabled = QCheckBox("Использовать канал в расчёте")
        self.name = QLineEdit()
        self.side = _combo(SIDES, "L")
        self.driver = _combo(DRIVERS, "fullrange")
        f1.addRow(self.enabled)
        f1.addRow("Название", self.name)
        f1.addRow("Сторона", self.side)
        f1.addRow("Тип излучателя", self.driver)
        root.addWidget(g1)

        g2 = QGroupBox("Замер REW (текстовый экспорт АЧХ+фаза или проект .mdat)")
        v2 = QVBoxLayout(g2)
        row = QHBoxLayout()
        self.file = QLineEdit()
        self.file.setPlaceholderText("Файл .txt или .mdat из REW…")
        b = QPushButton("Выбрать…")
        b.clicked.connect(self._browse)
        row.addWidget(self.file, 1)
        row.addWidget(b)
        v2.addLayout(row)
        self.meas_row = QWidget()
        mr = QHBoxLayout(self.meas_row)
        mr.setContentsMargins(0, 0, 0, 0)
        mr.addWidget(QLabel("Измерение в файле .mdat:"))
        self.meas = QComboBox()
        mr.addWidget(self.meas, 1)
        v2.addWidget(self.meas_row)
        self.meas_row.setVisible(False)
        self.file_status = QLabel("")
        self.file_status.setWordWrap(True)
        v2.addWidget(self.file_status)
        root.addWidget(g2)

        g3 = QGroupBox("Фильтры, включённые в DSP при замере")
        v3 = QVBoxLayout(g3)
        self.hp = FilterRow("ВЧ-фильтр (HP)")
        self.lp = FilterRow("НЧ-фильтр (LP)")
        v3.addWidget(self.hp)
        v3.addWidget(self.lp)
        root.addWidget(g3)

        g4 = QGroupBox("Настройки DSP на момент замера")
        f4 = QFormLayout(g4)
        self.b_delay = _dspin(0, 15, 0.01, 0.0, 2, " мс")
        self.b_pol = QComboBox()
        self.b_pol.addItem("0°", 0)
        self.b_pol.addItem("180°", 1)
        self.b_rot = _dspin(0, 180, 6, 0, 0, "°")
        self.anchor = _dspin(0, 20000, 10, 0, 0, " Гц")
        self.anchor.setSpecialValueText("авто")
        f4.addRow("Задержка", self.b_delay)
        f4.addRow("Полярность", self.b_pol)
        f4.addRow("Phase rotation", self.b_rot)
        f4.addRow("Частота привязки rotation", self.anchor)
        root.addWidget(g4)
        root.addStretch(1)

        for w in (self.enabled,):
            w.toggled.connect(self._edited)
        self.name.textChanged.connect(self._edited)
        self.file.editingFinished.connect(self._file_changed)
        self.meas.currentIndexChanged.connect(self._meas_changed)
        for w in (self.side, self.driver, self.b_pol):
            w.currentIndexChanged.connect(self._edited)
        for w in (self.b_delay, self.b_rot, self.anchor):
            w.valueChanged.connect(self._edited)
        self.hp.changed.connect(self._edited)
        self.lp.changed.connect(self._edited)

    def set_channel(self, ch: Channel | None):
        self._loading = True
        self.ch = ch
        self.setEnabled(ch is not None)
        if ch is not None:
            self.enabled.setChecked(ch.enabled)
            self.name.setText(ch.name)
            self.side.setCurrentIndex(list(SIDES).index(ch.side))
            self.driver.setCurrentIndex(list(DRIVERS).index(ch.driver))
            self.file.setText(ch.file)
            self.hp.set(ch.hp)
            self.lp.set(ch.lp)
            self.b_delay.setValue(ch.base_delay_ms)
            self.b_pol.setCurrentIndex(1 if ch.base_pol else 0)
            self.b_rot.setValue(ch.base_rot)
            self.anchor.setValue(ch.rot_anchor_hz)
            self._check_file(ch.file)
        self._loading = False

    def _edited(self, *_):
        if self._loading or self.ch is None:
            return
        c = self.ch
        c.enabled = self.enabled.isChecked()
        c.name = self.name.text()
        c.side = self.side.currentData()
        c.driver = self.driver.currentData()
        c.file = self.file.text().strip()
        c.meas_index = int(self.meas.currentData()) if not self.meas_row.isHidden() and self.meas.count() else -1
        c.hp, c.lp = self.hp.get(), self.lp.get()
        c.base_delay_ms = self.b_delay.value()
        c.base_pol = int(self.b_pol.currentData())
        c.base_rot = self.b_rot.value()
        c.rot_anchor_hz = self.anchor.value()
        self.changed.emit()

    def _file_changed(self):
        if self.ch is not None and self.ch.file != self.file.text().strip():
            self.ch.meas_index = -1  # другой файл — выбор измерения сбрасываем
        self._edited()
        if self.ch is not None:
            self._check_file(self.ch.file)
            if not self.meas_row.isHidden() and self.meas.count():
                self.ch.meas_index = int(self.meas.currentData())  # явный номер измерения

    def _meas_changed(self, *_):
        if self._loading or self.ch is None:
            return
        self._edited()
        self._check_file(self.ch.file)

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Замер REW", "", "Замеры REW (*.txt *.csv *.mdat);;Все файлы (*)")
        if path:
            self.file.setText(path)
            self._file_changed()

    def _status(self, text, color):
        self.file_status.setText(text)
        self.file_status.setStyleSheet(f"color:{color}")

    def _check_file(self, path):
        """Проверка файла выполняется в процессе движка; окно при этом не блокируется."""
        is_mdat = bool(path) and path.lower().endswith(".mdat")
        self.meas_row.setVisible(is_mdat)
        self._inspect_token += 1
        token, ch = self._inspect_token, self.ch
        if not path:
            self._status("Файл не выбран", "#b26a00")
            return
        if not os.path.isfile(path):
            self._status("✘ Файл не найден", "#d93025")
            return
        self._status("Проверка файла…", "#5f6368")
        want = ch.meas_index if (ch is not None and ch.meas_index >= 0) else 0
        self.engine.request(
            "inspect", {"path": path, "index": want},
            on_result=lambda d, t=token, c=ch: self._inspected(t, c, d),
            on_error=lambda m, user, t=token: self._inspect_failed(t, m),
        )

    def _inspect_failed(self, token, msg):
        if token == self._inspect_token:
            self._status(f"✘ {msg}", "#d93025")

    def _inspected(self, token, ch, d):
        if token != self._inspect_token or ch is not self.ch:
            if d.get("kind") == "mdat" and ch is not None and ch.meas_index < 0:
                ch.meas_index = d["index"]
            return
        if d["kind"] == "mdat":
            self.meas.blockSignals(True)
            self.meas.clear()
            for i, title in enumerate(d["titles"]):
                self.meas.addItem(f"{i + 1}. {title}", i)
            self.meas.setCurrentIndex(d["index"])
            self.meas.blockSignals(False)
            if ch is not None:
                ch.meas_index = d["index"]
        msg = f"✔ {d['n']} точек, {d['f_lo']:.0f}–{d['f_hi']:.0f} Гц"
        color = "#188038"
        if d.get("aliasing"):
            msg += (" — внимание: слишком редкая сетка частот для надёжной развёртки фазы. "
                    "Экспортируйте с шагом не реже 1/48 окт.")
            color = "#b26a00"
        self._status(msg, color)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.project = Project()
        self.result: dict | None = None
        self.path: str | None = None
        self._calc_id: int | None = None
        self.engine = EngineClient(self)
        self.resize(1250, 800)
        self._build_ui()
        self.engine.ready.connect(self._engine_ready)
        self.engine.failed.connect(self._engine_failed)
        self._refresh_title()
        self.statusBar().showMessage(
            "Начните с шаблона («Шаблон» на панели) или откройте демо-проект, чтобы посмотреть, как это работает."
        )

    # ---------- UI ----------
    def _build_ui(self):
        tb = QToolBar("Главная")
        tb.setMovable(False)
        self.addToolBar(tb)
        for text, slot in (("Новый", self.on_new), ("Открыть…", self.on_open), ("Сохранить", self.on_save)):
            a = QAction(text, self)
            a.triggered.connect(slot)
            tb.addAction(a)
        tb.addSeparator()
        tpl = QPushButton("Шаблон ▾")
        m = QMenu(self)
        for key, label in (
            ("3way_rear_sub2", "3-way фронт + rear fill + 2 саба (10 каналов)"),
            ("3way_rear_sub1", "3-way фронт + rear fill + 1 саб (9 каналов)"),
            ("2way_rear_sub1", "2-way фронт + rear fill + 1 саб (7 каналов)"),
        ):
            m.addAction(label, lambda k=key: self.on_template(k))
        tpl.setMenu(m)
        tb.addWidget(tpl)
        demo = QAction("Демо-проект", self)
        demo.triggered.connect(self.on_demo)
        tb.addAction(demo)
        tb.addSeparator()
        self.calc_btn = QPushButton("  Рассчитать  ")
        self.calc_btn.setStyleSheet("font-weight:600;background:#1a73e8;color:white;padding:4px 10px;")
        self.calc_btn.clicked.connect(self.on_calc)
        tb.addWidget(self.calc_btn)
        cmp_ = QAction("Сравнить варианты", self)
        cmp_.triggered.connect(self.on_compare)
        tb.addAction(cmp_)
        exp = QAction("Экспорт результата…", self)
        exp.triggered.connect(self.on_export)
        tb.addAction(exp)
        self.export_action = exp
        exp.setEnabled(False)
        tb.addSeparator()
        about = QAction("О программе", self)
        about.triggered.connect(self.on_about)
        tb.addAction(about)

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        self.tabs.addTab(self._build_channels_tab(), "1. Каналы")
        self.tabs.addTab(self._build_settings_tab(), "2. Параметры расчёта")
        self.tabs.addTab(self._build_result_tab(), "3. Результат")
        self.tabs.addTab(self._build_plots_tab(), "4. Графики")
        self.verify_tab = VerifyTab(self)
        self.calib_tab = CalibTab(self)
        self.tabs.addTab(self.verify_tab, "5. Проверка")
        self.tabs.addTab(self.calib_tab, "6. Калибровка rotation")
        self.tabs.currentChanged.connect(lambda i: self.verify_tab.refresh() if i == 4 else self.calib_tab.show_state() if i == 5 else None)

        self.progress = QProgressBar()
        self.progress.setMaximumWidth(220)
        self.progress.setVisible(False)
        self.statusBar().addPermanentWidget(self.progress)
        self.engine_lbl = QLabel("Вычислительный модуль: запуск…")
        self.engine_lbl.setStyleSheet("color:#5f6368;padding:0 8px")
        self.statusBar().addPermanentWidget(self.engine_lbl)

    def _build_channels_tab(self):
        w = QSplitter()
        left = QWidget()
        lv = QVBoxLayout(left)
        self.chlist = QListWidget()
        self.chlist.currentRowChanged.connect(self._select_channel)
        lv.addWidget(QLabel("Каналы DSP (до 10):"))
        lv.addWidget(self.chlist, 1)
        row = QHBoxLayout()
        for text, slot in (("Добавить", self.add_channel), ("Дублировать", self.dup_channel), ("Удалить", self.del_channel)):
            b = QPushButton(text)
            b.clicked.connect(slot)
            row.addWidget(b)
        lv.addLayout(row)
        hint = QLabel(
            "Для каждого канала укажите тип излучателя, фильтры, которые были включены в DSP при замере, "
            "и файл REW (АЧХ+фаза)."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#5f6368")
        lv.addWidget(hint)
        w.addWidget(left)
        self.editor = ChannelEditor(self.engine)
        self.editor.changed.connect(self._channel_edited)
        self.editor.set_channel(None)
        w.addWidget(self.editor)
        w.setSizes([320, 800])
        return w

    def _build_settings_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        g = QGroupBox("Возможности DSP")
        f = QFormLayout(g)
        self.s_step = _dspin(0.005, 1.0, 0.005, 0.02, 3, " мс")
        self.s_dmax = _dspin(1, 100, 1, 15, 1, " мс")
        self.s_rstep = _dspin(1, 30, 1, 6, 0, "°")
        self.s_rmax = _dspin(6, 360, 6, 354, 0, "°")
        self.s_rmode = _combo(ROT_MODES, "a10d")
        f.addRow("Шаг задержки", self.s_step)
        f.addRow("Максимум задержки", self.s_dmax)
        f.addRow("Шаг phase rotation", self.s_rstep)
        f.addRow("Максимум phase rotation", self.s_rmax)
        f.addRow("Модель phase rotation", self.s_rmode)
        self.s_userot = QCheckBox("Использовать phase rotation (если выключить — только задержка и полярность)")
        self.s_userot.setChecked(True)
        f.addRow(self.s_userot)
        lay.addWidget(g)

        g2 = QGroupBox("Сцена")
        f2 = QFormLayout(g2)
        self.s_scene = QSlider(Qt.Horizontal)
        self.s_scene.setRange(0, 100)
        self.s_scene.setValue(70)
        self.s_scene_lbl = QLabel("70 %")
        self.s_scene.valueChanged.connect(lambda v: self.s_scene_lbl.setText(f"{v} %"))
        r = QHBoxLayout()
        r.addWidget(self.s_scene, 1)
        r.addWidget(self.s_scene_lbl)
        f2.addRow("Приоритет сцены (симметрия L/R) против кроссоверов", r)
        self.s_bias = _dspin(-2, 2, 0.05, 0.0, 2, " мс")
        f2.addRow("Желаемый сдвиг прихода (R − L)", self.s_bias)
        self.s_lrlo = _dspin(20, 5000, 10, 80, 0, " Гц")
        self.s_lrhi = _dspin(100, 20000, 100, 1600, 0, " Гц")
        f2.addRow("Полоса сравнения фазы L/R: от", self.s_lrlo)
        f2.addRow("до", self.s_lrhi)
        lay.addWidget(g2)

        g3 = QGroupBox("Rear fill")
        f3 = QFormLayout(g3)
        self.s_rl0 = _dspin(0, 30, 0.1, 1.5, 1, " мс")
        self.s_rl1 = _dspin(0, 30, 0.1, 4.0, 1, " мс")
        self.s_rb0 = _dspin(20, 5000, 10, 100, 0, " Гц")
        self.s_rb1 = _dspin(50, 20000, 10, 500, 0, " Гц")
        f3.addRow("Запаздывание относительно фронта: от", self.s_rl0)
        f3.addRow("до", self.s_rl1)
        f3.addRow("Полоса сложения с фронтом: от", self.s_rb0)
        f3.addRow("до", self.s_rb1)
        lay.addWidget(g3)
        lay.addStretch(1)
        return w

    def _build_result_tab(self):
        w = QSplitter(Qt.Vertical)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Канал", "Сторона", "Излучатель", "Задержка, мс", "Полярность", "Rotation"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        w.addWidget(self.table)
        self.report = QPlainTextEdit()
        self.report.setReadOnly(True)
        self.report.setStyleSheet("font-family:Consolas,monospace")
        w.addWidget(self.report)
        w.setSizes([300, 400])
        return w

    def _build_plots_tab(self):
        self.plots = PlotsView()
        return self.plots

    # ---------- вычислительный модуль ----------
    def _engine_ready(self, version):
        self.engine_lbl.setText("Вычислительный модуль: готов")
        self.engine_lbl.setStyleSheet("color:#188038;padding:0 8px")

    def _engine_failed(self, msg):
        self.engine_lbl.setText("Вычислительный модуль: недоступен")
        self.engine_lbl.setStyleSheet("color:#d93025;padding:0 8px")
        self.statusBar().showMessage(msg, 15000)

    # ---------- проект ----------
    def _refresh_title(self):
        nm = os.path.basename(self.path) if self.path else "без имени"
        self.setWindowTitle(f"{APP_NAME} {__version__} — {self.project.name} [{nm}]")

    def _reload_list(self, select=0):
        self.chlist.blockSignals(True)
        self.chlist.clear()
        for c in self.project.channels:
            self.chlist.addItem(self._item_text(c))
        self.chlist.blockSignals(False)
        if self.project.channels:
            self.chlist.setCurrentRow(min(select, len(self.project.channels) - 1))
            self._select_channel(self.chlist.currentRow())
        else:
            self.editor.set_channel(None)

    @staticmethod
    def _item_text(c: Channel):
        mark = "" if c.enabled else " (выкл.)"
        return f"{c.name} — {SIDES.get(c.side, c.side)}, {DRIVERS.get(c.driver, c.driver)}{mark}"

    def _select_channel(self, row):
        ch = self.project.channels[row] if 0 <= row < len(self.project.channels) else None
        self.editor.set_channel(ch)

    def _channel_edited(self):
        row = self.chlist.currentRow()
        if 0 <= row < len(self.project.channels):
            self.chlist.item(row).setText(self._item_text(self.project.channels[row]))

    def add_channel(self):
        if len(self.project.channels) >= MAX_CHANNELS:
            QMessageBox.information(self, APP_NAME, f"Максимум {MAX_CHANNELS} каналов (по числу каналов DSP).")
            return
        self.project.channels.append(Channel(name=f"Канал {len(self.project.channels) + 1}"))
        self._reload_list(len(self.project.channels) - 1)

    def dup_channel(self):
        row = self.chlist.currentRow()
        if row < 0 or len(self.project.channels) >= MAX_CHANNELS:
            return
        c = copy.deepcopy(self.project.channels[row])
        c.name += " (копия)"
        self.project.channels.insert(row + 1, c)
        self._reload_list(row + 1)

    def del_channel(self):
        row = self.chlist.currentRow()
        if row >= 0:
            del self.project.channels[row]
            self._reload_list(row)

    def on_new(self):
        self.project, self.path, self.result = Project(), None, None
        self._settings_to_ui()
        self._reload_list()
        self._refresh_title()

    def on_template(self, key):
        self.project.channels = preset_channels(key)
        self._reload_list()
        self.tabs.setCurrentIndex(0)
        self.statusBar().showMessage("Шаблон создан. Отредактируйте фильтры и выберите файлы замеров для каждого канала.")

    def on_demo(self):
        d = os.path.join(tempfile.gettempdir(), "awave_demo")
        self.statusBar().showMessage("Создаю демо-проект…")
        self.engine.request(
            "demo", {"dir": d},
            on_result=self._demo_ready,
            on_error=lambda m, user: QMessageBox.critical(self, APP_NAME, f"Не удалось создать демо-проект:\n{m}"),
        )

    def _demo_ready(self, data):
        self.project = Project.from_dict(data["project"])
        self.path, self.result = None, None
        self._settings_to_ui()
        self._reload_list()
        self._refresh_title()
        self.statusBar().showMessage("Демо-проект: 10 синтетических замеров. Нажмите «Рассчитать».")

    def on_open(self):
        path, _ = QFileDialog.getOpenFileName(self, "Открыть проект", "", "Проект Awave (*.awave *.json)")
        if path:
            self.load_project(path)

    def load_project(self, path):
        try:
            self.project = Project.load(path)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, APP_NAME, f"Не удалось открыть проект:\n{e}")
            return
        self.path, self.result = path, None
        self._settings_to_ui()
        self._reload_list()
        self._refresh_title()

    def on_save(self):
        self._settings_from_ui()
        path = self.path
        if not path:
            path, _ = QFileDialog.getSaveFileName(self, "Сохранить проект", "project.awave", "Проект Awave (*.awave)")
            if not path:
                return
        self.project.save(path)
        self.path = path
        self._refresh_title()
        self.statusBar().showMessage(f"Сохранено: {path}", 5000)

    def on_about(self):
        QMessageBox.about(
            self, APP_NAME,
            f"<b>{APP_NAME} {__version__}</b><br>Согласование многоканальной автомобильной акустики "
            "по замерам REW: задержка, полярность, phase rotation.<br><br>"
            "Приоритет — сцена: симметрия L/R, синфазные кроссоверы, rear fill позже фронта.",
        )

    # ---------- настройки ----------
    def _settings_from_ui(self):
        s = self.project.settings
        s.delay_step_ms, s.delay_max_ms = self.s_step.value(), self.s_dmax.value()
        s.rot_step_deg, s.rot_max_deg = self.s_rstep.value(), self.s_rmax.value()
        s.rot_mode = self.s_rmode.currentData()
        s.use_rotation = self.s_userot.isChecked()
        s.scene_priority = self.s_scene.value() / 100.0
        s.lr_bias_ms = self.s_bias.value()
        s.lr_band_lo, s.lr_band_hi = self.s_lrlo.value(), self.s_lrhi.value()
        s.rear_lag_min_ms, s.rear_lag_max_ms = self.s_rl0.value(), self.s_rl1.value()
        s.rear_band_lo, s.rear_band_hi = self.s_rb0.value(), self.s_rb1.value()

    def _settings_to_ui(self):
        s = self.project.settings
        self.s_step.setValue(s.delay_step_ms)
        self.s_dmax.setValue(s.delay_max_ms)
        self.s_rstep.setValue(s.rot_step_deg)
        self.s_rmax.setValue(s.rot_max_deg)
        self.s_rmode.setCurrentIndex(list(ROT_MODES).index(s.rot_mode) if s.rot_mode in ROT_MODES else 0)
        self.s_userot.setChecked(bool(s.use_rotation))
        self.s_scene.setValue(int(round(s.scene_priority * 100)))
        self.s_bias.setValue(s.lr_bias_ms)
        self.s_lrlo.setValue(s.lr_band_lo)
        self.s_lrhi.setValue(s.lr_band_hi)
        self.s_rl0.setValue(s.rear_lag_min_ms)
        self.s_rl1.setValue(s.rear_lag_max_ms)
        self.s_rb0.setValue(s.rear_band_lo)
        self.s_rb1.setValue(s.rear_band_hi)

    # ---------- расчёт ----------
    def on_calc(self):
        self._settings_from_ui()
        act = [c for c in self.project.channels if c.enabled]
        if not act:
            QMessageBox.warning(self, APP_NAME, "Добавьте хотя бы один канал.")
            return
        for c in act:
            if not c.file or not os.path.isfile(c.file):
                QMessageBox.warning(self, APP_NAME, f"Канал «{c.name}»: файл замера не найден.")
                self.tabs.setCurrentIndex(0)
                return
        self.calc_btn.setEnabled(False)
        self.progress.setVisible(True)
        self.progress.setValue(0)
        if not self.engine.is_ready:
            self.statusBar().showMessage("Ожидание запуска вычислительного модуля…")
        self._calc_id = self.engine.request(
            "calculate", {"project": self.project.to_dict()},
            on_result=self._on_done, on_progress=self._on_progress, on_error=self._on_failed,
        )

    def _on_progress(self, msg, frac):
        self.statusBar().showMessage(msg)
        self.progress.setValue(int(frac * 100))

    def _on_failed(self, msg, user=False):
        self.calc_btn.setEnabled(True)
        self.progress.setVisible(False)
        QMessageBox.critical(self, APP_NAME, f"Ошибка расчёта:\n{msg}")

    def _on_done(self, data: dict):
        self.calc_btn.setEnabled(True)
        self.progress.setVisible(False)
        self.result = data
        self.export_action.setEnabled(True)
        rows = data["rows"]
        self.table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                it = QTableWidgetItem(val)
                if j >= 3:
                    it.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(i, j, it)
        self.report.setPlainText(data["report_text"])
        self.plots.show_result(data)
        self.tabs.setCurrentIndex(2)
        sm = data["summary"]
        if sm.get("coh_after") is not None:
            self.statusBar().showMessage(
                f"Готово. Когерентность кроссоверов: {sm['coh_before']:.2f} → {sm['coh_after']:.2f}", 10000
            )

    # ---------- сравнение вариантов ----------
    def on_compare(self):
        self._settings_from_ui()
        for c in (c for c in self.project.channels if c.enabled):
            if not c.file or not os.path.isfile(c.file):
                QMessageBox.warning(self, APP_NAME, f"Канал «{c.name}»: файл замера не найден.")
                return
        self.progress.setVisible(True)
        self.progress.setValue(0)
        self.engine.request(
            "compare", {"project": self.project.to_dict()},
            on_result=self._compare_done, on_progress=self._on_progress,
            on_error=lambda m, u: (self.progress.setVisible(False), QMessageBox.critical(self, APP_NAME, f"Ошибка сравнения:\n{m}")),
        )

    def _compare_done(self, data):
        self.progress.setVisible(False)
        self.statusBar().clearMessage()
        CompareDialog(self, data).exec()

    # ---------- экспорт ----------
    def on_export(self):
        if not self.result:
            return
        d = QFileDialog.getExistingDirectory(self, "Папка для результатов")
        if not d:
            return
        try:
            with open(os.path.join(d, "dsp_settings.csv"), "w", encoding="utf-8-sig", newline="") as fh:
                fh.write(self.result["csv_text"])
            with open(os.path.join(d, "report.txt"), "w", encoding="utf-8") as fh:
                fh.write(self.result["report_text"])
            for title, pix in self.plots.render_pngs():
                safe = "".join(ch if ch.isalnum() else "_" for ch in title)
                if not pix.save(os.path.join(d, f"plot_{safe}.png")):
                    raise OSError(f"не удалось сохранить график «{title}»")
            self._settings_from_ui()
            self.project.save(os.path.join(d, "project.awave"))
        except OSError as e:
            QMessageBox.critical(self, APP_NAME, f"Не удалось записать файлы:\n{e}")
            return
        self.statusBar().showMessage(f"Результаты сохранены в {d}", 8000)

    def closeEvent(self, event):
        self.engine.stop()
        super().closeEvent(event)


def run():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    w = MainWindow()
    w.show()
    # Окно уже на экране; вычислительный модуль стартует в фоне, пока пользователь заполняет каналы.
    QTimer.singleShot(0, w.engine.start)
    app.aboutToQuit.connect(w.engine.stop)
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        w.load_project(sys.argv[1])
    sys.exit(app.exec())
