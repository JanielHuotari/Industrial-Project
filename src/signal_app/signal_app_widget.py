# SPDX-FileCopyrightText: 2023 Joni Hyttinen <joni.hyttinen@uef.fi>
# SPDX-FileContributor: 2019 Martin Fitzpatrick
#
# SPDX-License-Identifier: MIT
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt, QThreadPool, Signal, Slot
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
    QFileDialog,
    QProgressDialog,
)

from signal_app.signal_analyzer import SignalAnalyzer
from signal_app.signal_window_chart_widget import SignalWindowChartWidget
from signal_app.signal_converter import SignalConverter
from signal_app.worker import Worker
from signal_app.signal_processor import SignalProcessor


class SignalAppWidget(QWidget):
    signal_path: Path | None = None

    # updating chart axis
    chart_set_axis_y = Signal(float, float)
    chart_update_data = Signal(np.ndarray, np.ndarray)

    open_file_requested = Signal()

    def __init__(self):
        super().__init__()

        ## Color scheme 
        self.main_color = "#07576D"
        self.secondary_color = "#34949B"
        self.light_color = "#BFDDE0"
        self.background_color = "#F2F2F2"
        self.highlight_color = "#FFB45B"

        # Layout
        self.main_layout = QHBoxLayout(self)
        self.main_layout.setContentsMargins(8, 8, 8, 8)
        self.main_layout.setSpacing(15)

        self.setStyleSheet(
            f"""
            QWidget {{
                background-color: {self.background_color};
                font-size: 14px;
            }}
            """
        )

        # Sidebar
        self.sidebar = QFrame()
        self.sidebar.setFixedWidth(180)

        self.sidebar.setStyleSheet(
            f"""
            QFrame {{
                background-color: {self.main_color};
                border-radius: 12px;
            }}
            """
        )

        self.sidebar_layout = QVBoxLayout(self.sidebar)
        self.sidebar_layout.setContentsMargins(15, 20, 15, 15)
        self.sidebar_layout.setSpacing(12)

        self.sidebar_title = QLabel("Signal Analyzer")
        self.sidebar_title.setStyleSheet(
            """
            QLabel {
                color: white;
                font-size: 20px;
                font-weight: bold;
                background: transparent;
            }
            """
        )

        self.sidebar_layout.addWidget(self.sidebar_title)
        
        # BUTTONS
        self.open_file_button = QPushButton("Open signal file")
        self.start_button = QPushButton("Start analysis")
        self.stop_button = QPushButton("Stop")
        self.previous_window_button = QPushButton("Previous window")
        self.next_window_button = QPushButton("Next window")

        buttons = [
            self.open_file_button,
            self.start_button,
            self.stop_button,
            self.previous_window_button,
            self.next_window_button,
        ]

        for button in buttons:
            button.setMinimumHeight(42)
            button.setCursor(Qt.PointingHandCursor)

            button.setStyleSheet(
                f"""
                QPushButton {{
                    background-color: white;
                    color: {self.main_color};
                    border: none;
                    border-radius: 8px;
                    padding: 8px;
                    font-weight: bold;
                }}

                QPushButton:hover {{
                    background-color: {self.light_color};
                }}

                QPushButton:pressed {{
                    background-color: {self.highlight_color};
                }}

                QPushButton:disabled {{
                    background-color: #BBBBBB;
                    color: #666666;
                }}
                """
            )

        self.sidebar_layout.addSpacing(20)
        self.sidebar_layout.addWidget(self.open_file_button)

        self.sidebar_layout.addSpacing(10)
        self.sidebar_layout.addWidget(self.start_button)
        self.sidebar_layout.addWidget(self.stop_button)

        self.sidebar_layout.addSpacing(15)
        self.sidebar_layout.addWidget(self.previous_window_button)
        self.sidebar_layout.addWidget(self.next_window_button)

        self.sidebar_layout.addStretch()

        # File label to show the loaded signal file
        self.file_label = QLabel("No signal file loaded")
        self.file_label.setWordWrap(True)

        self.file_label.setStyleSheet(
            """
            QLabel {
                color: white;
                font-size: 12px;
                background: transparent;
            }
            """
        )

        self.sidebar_layout.addWidget(self.file_label)

        # Content widget to hold the chart and info boxes
        self.content_widget = QWidget()

        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(15)

        # Header label for the content area
        self.header_label = QLabel("Dashboard")

        self.header_label.setStyleSheet(
            """
            QLabel {
                font-size: 26px;
                font-weight: bold;
                background: transparent;
            }
            """
        )

        self.content_layout.addWidget(self.header_label)

        # Chart frame to hold the signal chart
        self.chart_frame = QFrame()

        self.chart_frame.setStyleSheet(
            """
            QFrame {
                background-color: white;
                border-radius: 12px;
            }
            """
        )

        self.chart_layout = QVBoxLayout(self.chart_frame)
        self.chart_layout.setContentsMargins(15, 15, 15, 15)

        self.chart_title = QLabel("Signal")

        self.chart_title.setStyleSheet(
            """
            QLabel {
                font-size: 16px;
                font-weight: bold;
                background: transparent;
            }
            """
        )

        self.chart_layout.addWidget(self.chart_title)

        self.signal_window_chart = SignalWindowChartWidget()

        self.signal_window_chart.setSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Expanding,
        )

        self.chart_layout.addWidget(self.signal_window_chart)

        self.content_layout.addWidget(
            self.chart_frame,
            stretch=1,
        )

        # Info boxes to show peaks found, current range, and analysis status
        self.info_layout = QHBoxLayout()
        self.info_layout.setSpacing(15)

        self.peaks_box = self.create_info_box(
            "Peaks found",
            "0",
            self.secondary_color,
        )

        self.range_box = self.create_info_box(
            "Current range",
            "--:-- - --:--",
            "#86BBC0",
        )

        self.status_box = self.create_info_box(
            "Analysis status",
            "Ready",
            "#BEDBDE",
        )

        self.info_layout.addWidget(self.peaks_box)
        self.info_layout.addWidget(self.range_box)
        self.info_layout.addWidget(self.status_box)

        self.content_layout.addLayout(self.info_layout)

        # Main layout to hold the sidebar and content area
        self.main_layout.addWidget(self.sidebar)
        self.main_layout.addWidget(
            self.content_widget,
            stretch=1,
        )

        # Chart signals to update the chart in the main thread
        self.chart_set_axis_y.connect(
            self.signal_window_chart.set_axis_y,
            type=Qt.BlockingQueuedConnection,
        )

        self.chart_update_data.connect(
            self.signal_window_chart.replace_array,
            type=Qt.BlockingQueuedConnection,
        )

        self.chart_update_data.connect(
            self.update_current_range
        )

        # BUTTON CONNECTIONS
        self.open_file_button.clicked.connect(
            self.open_file_requested.emit
        )

        self.start_button.pressed.connect(
            self.start_signal_analyser
        )

        self.stop_button.pressed.connect(
            self.stop_signal_analyser
        )

        self.previous_window_button.pressed.connect(
            self.previous_window_signal_analyzer
        )

        self.next_window_button.pressed.connect(
            self.next_window_signal_analyzer
        )

        self.previous_window_button.setEnabled(False)
        self.next_window_button.setEnabled(False)

        # ANALYZER 
        self.threadpool = QThreadPool.globalInstance()
        self.signal_analyzer = SignalAnalyzer()
        self.conversion_progress: QProgressDialog | None = None

    def create_info_box(
        self,
        title: str,
        value: str,
        color: str,
    ) -> QFrame:

        frame = QFrame()
        frame.setMinimumHeight(110)

        frame.setStyleSheet(
            f"""
            QFrame {{
                background-color: {color};
                border-radius: 12px;
            }}
            """
        )

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(18, 15, 18, 15)

        title_label = QLabel(title)

        title_label.setStyleSheet(
            """
            QLabel {
                font-size: 13px;
                font-weight: bold;
                background: transparent;
            }
            """
        )

        value_label = QLabel(value)

        value_label.setStyleSheet(
            """
            QLabel {
                font-size: 24px;
                font-weight: bold;
                background: transparent;
            }
            """
        )

        layout.addWidget(title_label)
        layout.addStretch()
        layout.addWidget(value_label)

        if title == "Peaks found":
            self.peaks_value_label = value_label

        elif title == "Current range":
            self.range_value_label = value_label

        elif title == "Analysis status":
            self.status_value_label = value_label

        return frame

    # SIGNAL FILE HANDLING & AUTO-CONVERSION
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

        self.file_label.setText(
            f"Loaded:\n{signal_path.name}"
        )

        self.status_value_label.setText(
            "Signal loaded"
        )

        self.range_value_label.setText(
            "--:-- - --:--"
        )

        self.previous_window_button.setEnabled(False)
        self.next_window_button.setEnabled(False)

        if self.signal_path and self.signal_path.suffix.lower() == ".npy":
            self.previous_window_button.setEnabled(True)
            self.next_window_button.setEnabled(True)
            self.current_window_signal_analyzer()

    @Slot(np.ndarray, np.ndarray)
    def update_current_range(
        self,
        x: np.ndarray,
        y: np.ndarray,
    ):
        if x.size == 0 or y.size == 0:
            return

        valid = np.isfinite(y)

        if not np.any(valid):
            return

        valid_x = x[valid]

        start_seconds = float(
            np.min(valid_x)
        )

        end_seconds = float(
            np.max(valid_x)
        )

        start_seconds = max(
            0.0,
            start_seconds,
        )

        end_seconds = max(
            0.0,
            end_seconds,
        )

        self.range_value_label.setText(
            f"{self.format_time(start_seconds)}"
            f" - "
            f"{self.format_time(end_seconds)}"
        )

    @Slot()
    def start_signal_analyser(self):
        if self.signal_path is None:
            self.status_value_label.setText(
                "No signal loaded"
            )
            return

        self.status_value_label.setText(
            "Analyzing... 0%"
        )

        # Ajetaan uusi run_full_analysis taustasäikeessä Workerin kautta
        worker = Worker(
            self.signal_analyzer.run_full_analysis,
            signal_path=self.signal_path,
        )

        worker.signals.progress.connect(self.update_analysis_progress)

        # Kun eräajo valmistuu, otetaan tulokset vastaan täällä
        worker.signals.result.connect(self.on_full_analysis_finished)
        worker.signals.finished.connect(self.analysis_finished)

        self.threadpool.start(worker)

    @Slot(int)
    def update_analysis_progress(self, progress: int):
        self.status_value_label.setText(f"Analyzing... {progress}%")    

    @Slot(dict)
    def on_full_analysis_finished(self, results: dict):
        total_peaks = results.get("total_peaks", 0)
        status = results.get("status", "Done")
        
        # Päivitetään UI-elementit
        self.peaks_value_label.setText(str(total_peaks))
        self.status_value_label.setText("Completed")
        
        print(f"Koko tiedoston analyysi valmis! Löydetyt piikit yhteensä: {total_peaks}")

    @Slot()
    def stop_signal_analyser(self):
        self.signal_analyzer.stop()
        self.status_value_label.setText(
            "Stopped"
        )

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
        worker.signals.result.connect(self.set_peak_count)  # <--- Varmista että tämä on täällä
        worker.signals.finished.connect(
            self._updated_window_signal_analyzer
        )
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
        worker.signals.result.connect(self.set_peak_count)  # <--- LISÄÄ TÄMÄ TÄNNE (puuttui aiemmin!)

        worker.signals.finished.connect(
            self._updated_window_signal_analyzer
        )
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
        worker.signals.result.connect(self.set_peak_count)  # <--- Varmista että tämä on täällä
        worker.signals.finished.connect(
            self._updated_window_signal_analyzer
        )
        self.threadpool.start(worker)

    @Slot()
    def _updated_window_signal_analyzer(self):
        self.previous_window_button.setEnabled(
            self.signal_analyzer.has_previous_window()
        )

        self.next_window_button.setEnabled(
            self.signal_analyzer.has_next_window()
        )

    @Slot()
    def analysis_finished(self):
        self.status_value_label.setText(
            "Finished"
        )

    def set_peak_count(
        self,
        peak_count: int,
    ):
        self.peaks_value_label.setText(
            str(peak_count)
        )

    def format_time(
        self,
        seconds: float,
    ) -> str:
        seconds = max(
            0,
            int(seconds),
        )

        hours = seconds // 3600

        minutes = (
            seconds % 3600
        ) // 60

        seconds = seconds % 60

        if hours > 0:
            return (
                f"{hours:02d}:"
                f"{minutes:02d}:"
                f"{seconds:02d}"
            )

        return (
            f"{minutes:02d}:"
            f"{seconds:02d}"
        )