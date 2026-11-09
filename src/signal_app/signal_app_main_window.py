# SPDX-FileCopyrightText: 2023 Joni Hyttinen <joni.hyttinen@uef.fi>
# SPDX-License-Identifier: MIT

import logging
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QThreadPool, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication, QFileDialog, QMainWindow, QProgressDialog

from signal_app.signal_app_widget import SignalAppWidget
from signal_app.signal_converter import SignalConverter
from signal_app.worker import Worker
from signal_app.signal_processor import SignalProcessor

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


class SignalAppMainWindow(QMainWindow):
    signal_path: Path | None = None
    converted_signal_path: Path | None = None
    last_dir: Path = Path.home()  # Keep track of the last opened directory
    selected_open_filter = None
    selected_save_filter = None

    def __init__(self):
        super().__init__()

        # FILE MENU
        self.file_menu = self.menuBar().addMenu("&File")

        file_open_action = self.file_menu.addAction("Open", self.file_open_action)
        file_open_action.setShortcut("Ctrl+O")

        file_convert_action = self.file_menu.addAction("Convert", self.file_convert_action)
        file_convert_action.setShortcut("Ctrl+Alt+C")

        file_quit_action = self.file_menu.addAction("Quit", self.close)
        file_quit_action.setShortcut("Ctrl+Q")

        # MAIN WIDGET
        self.signal_app_widget = SignalAppWidget()

        if hasattr(self.signal_app_widget, "open_file_requested"):
            self.signal_app_widget.open_file_requested.connect(self.file_open_action)

        self.setCentralWidget(self.signal_app_widget)
        self.setWindowTitle("Signal Analyzer")

        self.conversion_progress: QProgressDialog | None = None
        self.auto_worker: Worker | None = None
        self.manual_worker: Worker | None = None

    def closeEvent(self, event: QCloseEvent) -> None:
        self.signal_app_widget.stop_signal_analyser()
        event.accept()
        logger.debug("Closing application.")

    # OPEN FILE
    def file_open_action(self):
        signal_path, self.selected_open_filter = QFileDialog.getOpenFileName(
            self,
            self.tr("Open Industrial Project signal file"),
            str(self.last_dir),
            self.tr("Signal files (*.csv *.npy)"),
            self.selected_open_filter,
        )
        if not signal_path:
            logger.debug("File->Open: user cancelled file selection.")
            return

        signal_path = Path(signal_path)
        self.last_dir = signal_path.parent

        # Jos käyttäjä valitsi CSV-tiedoston
        if signal_path.suffix.lower() == ".csv":
            npy_path = signal_path.with_suffix(".npy")
            if npy_path.is_file():
                # .npy löytyy valmiina -> Avataan se suoraan kuvaajaan!
                logger.debug("Found existing binary cache. Opening directly: '%s'", npy_path)
                self.signal_path = npy_path
                self.signal_app_widget.set_signal_path(npy_path)
            else:
                # .npy ei löydy -> Tehdään taustamuunnos
                logger.debug("Binary cache not found. Converting CSV to .npy...")
                self.signal_path = signal_path
                self._run_auto_conversion(signal_path, npy_path)
        else:
            # Käyttäjä valitsi suoraan .npy-tiedoston -> Avataan heti turvallisesti
            self.signal_path = signal_path
            self.signal_app_widget.set_signal_path(signal_path)
            logger.debug("Opened binary file '%s'", signal_path)

    def _run_auto_conversion(self, source_path: Path, target_path: Path):
        self.conversion_progress = QProgressDialog(
            "Converting CSV to fast binary format...", 
            "Cancel", 0, 100, self
        )
        self.conversion_progress.setWindowModality(Qt.WindowModal)

        threadpool = QThreadPool.globalInstance()
        converter = SignalConverter()
        
        # Tallennetaan worker attribuutiksi ettei roskienkeruu tuhoa sitä
        self.auto_worker = Worker(
            converter.start,
            source_signal_path=source_path,
            target_signal_path=target_path,
        )
        self.auto_worker.signals.progress.connect(self.conversion_progress.setValue)
        self.auto_worker.signals.result.connect(
            lambda success: self._auto_conversion_finished(success, target_path),
            type=Qt.QueuedConnection
        )
        self.conversion_progress.canceled.connect(converter.cancel)
        self.conversion_progress.setValue(0)
        threadpool.start(self.auto_worker)

    def _auto_conversion_finished(self, finished_successfully: bool, target_path: Path):
        if self.conversion_progress:
            self.conversion_progress.close()
            self.conversion_progress = None

        if finished_successfully:
            logger.debug("Auto-conversion finished successfully. Ready for manual open.")
            self.signal_path = target_path
            # EI avata automaattisesti, vaan näytetään valmiustila
            self.signal_app_widget.file_label.setText(f"Converted & Ready:\n{target_path.name}")
            self.signal_app_widget.status_value_label.setText("Ready (Open via menu)")
        else:
            logger.debug("Auto-conversion was cancelled or failed.")

    # CONVERT FILE (Manuaalinen muunnosvalikko)
    def file_convert_action(self):
        if not self.signal_path or self.signal_path.suffix.lower() != ".csv":
            logger.debug("File->Convert: loaded file is not a CSV-file.")
            return

        converted_signal_path, self.selected_save_filter = QFileDialog.getSaveFileName(
            self,
            self.tr("Save Industrial Project signal file"),
            str(self.signal_path.with_suffix(".npy")),
            self.tr("Signal files (*.npy)"),
            self.selected_save_filter,
        )
        if not converted_signal_path:
            return

        self.converted_signal_path = Path(converted_signal_path)

        progress = QProgressDialog("Converting to binary format...", "Cancel", 0, 100, self)
        progress.setWindowModality(Qt.WindowModal)

        threadpool = QThreadPool.globalInstance()
        converter = SignalConverter()
        
        self.manual_worker = Worker(
            converter.start,
            source_signal_path=self.signal_path,
            target_signal_path=self.converted_signal_path,
        )
        self.manual_worker.signals.progress.connect(progress.setValue)
        self.manual_worker.signals.result.connect(
            self._converter_finished,
            type=Qt.QueuedConnection
        )
        progress.canceled.connect(converter.cancel)
        progress.setValue(0)
        threadpool.start(self.manual_worker)

        self.conversion_progress = progress

    def _converter_finished(self, finished_successfully: bool):
        if self.conversion_progress:
            self.conversion_progress.close()
            self.conversion_progress = None

        if finished_successfully:
            logger.debug("File->Convert: conversion finished successfully.")
            self.signal_path = self.converted_signal_path
            self.signal_app_widget.file_label.setText(f"Converted & Ready:\n{self.signal_path.name}")
            self.signal_app_widget.status_value_label.setText("Ready (Open via menu)")

    # Käynnistää koko signaalitiedoston eräajon taustasäikeessä
    def handle_start_analysis(self):
        if not self.signal_path:
            logger.debug("Start analysis: No signal path loaded.")
            return

        logger.debug("--> Aloitetaan koko tiedoston analyysi taustalla...")
        threadpool = QThreadPool.globalInstance()

        analyzer = getattr(self.signal_app_widget, "signal_analyzer", None)
        if not analyzer:
            return

        worker = Worker(
            analyzer.run_full_analysis, 
            signal_path=self.signal_path
        )
        worker.signals.result.connect(self.on_analysis_finished)
        threadpool.start(worker)

    def on_analysis_finished(self, results: dict):
        print(f"Analyysi valmis! Piikkejä yhteensä: {results['total_peaks']}")
        logger.debug(f"Analyysi valmis! Tulokset: {results}")

def run():
    app = QApplication([])
    main_window = SignalAppMainWindow()
    main_window.resize(1024, 768)
    main_window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    run()