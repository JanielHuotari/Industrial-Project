# SPDX-FileCopyrightText: 2023 Joni Hyttinen <joni.hyttinen@uef.fi>
# SPDX-FileContributor: 2019 Martin Fitzpatrick
#
# SPDX-License-Identifier: MIT
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt, QThreadPool, Signal, Slot
from PySide6.QtWidgets import QGridLayout, QPushButton, QWidget, QFileDialog, QProgressDialog

from signal_app.signal_analyzer import SignalAnalyzer
from signal_app.signal_window_chart_widget import SignalWindowChartWidget
from signal_app.signal_converter import SignalConverter
from signal_app.worker import Worker


class SignalAppWidget(QWidget):
    signal_path: Path | None = None

    chart_set_axis_y = Signal(float, float)
    chart_update_data = Signal(np.ndarray, np.ndarray)

    def __init__(self):
        super().__init__()

        self.signal_window_chart = SignalWindowChartWidget()

        self.chart_set_axis_y.connect(
            self.signal_window_chart.set_axis_y, type=Qt.BlockingQueuedConnection
        )
        self.chart_update_data.connect(
            self.signal_window_chart.replace_array, type=Qt.BlockingQueuedConnection
        )

        self.start_button = QPushButton("Start")
        self.stop_button = QPushButton("Stop")
        self.previous_window_button = QPushButton("Previous window")
        self.next_window_button = QPushButton("Next window")
        self.open_csv_button = QPushButton("Open CSV")

        self.previous_window_button.setEnabled(False)
        self.next_window_button.setEnabled(False)

        self.open_csv_button.pressed.connect(self.open_csv_file)
        self.start_button.pressed.connect(self.start_signal_analyser)
        self.stop_button.pressed.connect(self.stop_signal_analyser)
        self.previous_window_button.pressed.connect(self.previous_window_signal_analyzer)
        self.next_window_button.pressed.connect(self.next_window_signal_analyzer)

        self.grid_layout = QGridLayout(self)
        self.grid_layout.addWidget(self.open_csv_button, 0, 2)
        self.grid_layout.addWidget(self.start_button, 0, 0)
        self.grid_layout.addWidget(self.stop_button, 0, 1)
        self.grid_layout.addWidget(self.previous_window_button, 1, 0)
        self.grid_layout.addWidget(self.next_window_button, 1, 1)
        self.grid_layout.addWidget(self.signal_window_chart, 2, 0, 1, 3)

        self.threadpool = QThreadPool.globalInstance()
        self.signal_analyzer = SignalAnalyzer()
        self.conversion_progress: QProgressDialog | None = None

    @Slot()
    def open_csv_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select signal CSV or NPY file",
            "",
            "Signal files (*.csv *.npy);;All files (*)",
        )
        if file_path:
            path = Path(file_path)
            if path.suffix.lower() == ".csv":
                npy_path = path.with_suffix(".npy")
                if npy_path.is_file():
                    self.set_signal_path(npy_path)
                else:
                    self._run_auto_conversion(path, npy_path)
            else:
                self.set_signal_path(path)

    def _run_auto_conversion(self, source_path: Path, target_path: Path):
        self.conversion_progress = QProgressDialog(
            "Converting large CSV to fast binary format...", "Cancel", 0, 100, self
        )
        self.conversion_progress.setWindowModality(Qt.WindowModal)

        converter = SignalConverter()
        worker = Worker(
            converter.start,
            source_signal_path=source_path,
            target_signal_path=target_path,
        )
        worker.signals.progress.connect(self.conversion_progress.setValue)
        worker.signals.result.connect(lambda success: self._auto_conversion_finished(success, target_path))
        self.conversion_progress.canceled.connect(converter.cancel)
        self.conversion_progress.setValue(0)
        self.threadpool.start(worker)

    def _auto_conversion_finished(self, finished_successfully: bool, target_path: Path):
            if self.conversion_progress:
                self.conversion_progress.close()
                self.conversion_progress = None

            if finished_successfully:
                print(f"Conversion complete. Loading signal from: {target_path}")
                self.set_signal_path(target_path)
            else:
                print("Conversion failed or was cancelled.")

    def set_signal_path(self, signal_path: Path):
        self.signal_path = signal_path
        self.signal_analyzer.x = 0

        self.previous_window_button.setEnabled(False)
        self.next_window_button.setEnabled(False)

        if self.signal_path and self.signal_path.suffix.lower() == ".npy":
            self.previous_window_button.setEnabled(True)
            self.next_window_button.setEnabled(True)
            self.current_window_signal_analyzer()

    @Slot()
    def start_signal_analyser(self):
        if not self.signal_path:
            return
        # Jos Start-nappia halutaan käyttää ikkunan lataamiseen tai tarkasteluun
        self.current_window_signal_analyzer()

    @Slot()
    def stop_signal_analyser(self):
        self.signal_analyzer.stop()

    @Slot()
    def current_window_signal_analyzer(self):
        if not self.signal_path:
            return
        worker = Worker(
            self.signal_analyzer.current_window,
            signal_path=self.signal_path,
            set_chart_axis_y=self.chart_set_axis_y,
            update_chart=self.chart_update_data,
        )
        worker.signals.finished.connect(self._updated_window_signal_analyzer)
        self.threadpool.start(worker)

    @Slot()
    def previous_window_signal_analyzer(self):
        if not self.signal_path:
            return
        worker = Worker(
            self.signal_analyzer.previous_window,
            signal_path=self.signal_path,
            set_chart_axis_y=self.chart_set_axis_y,
            update_chart=self.chart_update_data,
        )
        worker.signals.finished.connect(self._updated_window_signal_analyzer)
        self.threadpool.start(worker)

    @Slot()
    def next_window_signal_analyzer(self):
        if not self.signal_path:
            return
        worker = Worker(
            self.signal_analyzer.next_window,
            signal_path=self.signal_path,
            set_chart_axis_y=self.chart_set_axis_y,
            update_chart=self.chart_update_data,
        )
        worker.signals.finished.connect(self._updated_window_signal_analyzer)
        self.threadpool.start(worker)

    @Slot()
    def _updated_window_signal_analyzer(self):
        self.previous_window_button.setEnabled(
            self.signal_analyzer.has_previous_window()
        )
        self.next_window_button.setEnabled(self.signal_analyzer.has_next_window())