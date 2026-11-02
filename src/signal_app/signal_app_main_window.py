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
        # Handles file open, convert, and quit actions
        self.file_menu = self.menuBar().addMenu("&File")

        file_open_action = self.file_menu.addAction("Open", self.file_open_action)
        file_open_action.setShortcut("Ctrl+O")

        file_convert_action = self.file_menu.addAction("Convert", self.file_convert_action)
        file_convert_action.setShortcut("Ctrl+Alt+C")

        file_quit_action = self.file_menu.addAction("Quit", self.close)
        file_quit_action.setShortcut("Ctrl+Q")

        # MAIN WIDGET
        # The main widget of the application, which contains the signal analyzer and related controls.
        self.signal_app_widget = SignalAppWidget()

        # Connect sidebar button request to file dialog (Kaverin lisäys mukana!)
        if hasattr(self.signal_app_widget, "open_file_requested"):
            self.signal_app_widget.open_file_requested.connect(self.file_open_action)

        self.setCentralWidget(self.signal_app_widget)
        self.setWindowTitle("Signal Analyzer")

        # Pidetään progress dialogia tallessa tässä
        self.conversion_progress: QProgressDialog | None = None

    # CLOSE
    # Handles the close event of the main window, ensuring that the signal analyzer is stopped before the application exits.
    def closeEvent(self, event: QCloseEvent) -> None:
        self.signal_app_widget.stop_signal_analyser()
        event.accept()
        logger.debug("Closing application.")

    # OPEN FILE
    # Handles the action of opening a signal file with automatic .npy caching check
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

        # Jos käyttäjä valitsi CSV-tiedoston, tarkistetaanko onko .npy olemassa
        if signal_path.suffix.lower() == ".csv":
            npy_path = signal_path.with_suffix(".npy")
            if npy_path.is_file():
                # Binääri löytyy valmiina! Käytetään suoraan sitä.
                logger.debug("Found existing binary cache: '%s'", npy_path)
                self.signal_path = npy_path
                self.signal_app_widget.set_signal_path(npy_path)
            else:
                # Binääriä ei vielä ole -> Tehdään automaattinen muunnos
                logger.debug("Binary cache not found. Auto-converting CSV to .npy...")
                self.signal_path = signal_path
                self._run_auto_conversion(signal_path, npy_path)
        else:
            # Käyttäjä valitsi suoraan .npy-tiedoston
            self.signal_path = signal_path
            self.signal_app_widget.set_signal_path(signal_path)
            logger.debug("Opened binary file '%s'", signal_path)

    def _run_auto_conversion(self, source_path: Path, target_path: Path):
        self.conversion_progress = QProgressDialog(
            "Converting large CSV to fast binary format (first time only)...", 
            "Cancel", 0, 100, self
        )
        self.conversion_progress.setWindowModality(Qt.WindowModal)

        threadpool = QThreadPool.globalInstance()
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
        threadpool.start(worker)

    def _auto_conversion_finished(self, finished_successfully: bool, target_path: Path):
        if self.conversion_progress:
            self.conversion_progress.close()
            self.conversion_progress = None

        if finished_successfully:
            logger.debug("Auto-conversion finished successfully. Opening binary file.")
            self.signal_path = target_path
            # Pieni viive varmistaa turvallisen latauksen
            QTimer.singleShot(100, lambda: self.signal_app_widget.set_signal_path(target_path))
        else:
            logger.debug("Auto-conversion was cancelled or failed.")

    # CONVERT FILE
    # Handles the action of converting a CSV signal file to a binary format (.npy)
    def file_convert_action(self):
        if not self.signal_path or self.signal_path.suffix.lower() != ".csv":
            logger.debug(
                "File->Convert: loaded file '%s' is not a CSV-file.",
                self.signal_path.name if self.signal_path else "None",
            )
            return

        converted_signal_path, self.selected_save_filter = QFileDialog.getSaveFileName(
            self,
            self.tr("Save Industrial Project signal file"),
            str(self.signal_path.with_suffix(".npy")),
            self.tr("Signal files (*.npy)"),
            self.selected_save_filter,
        )
        if not converted_signal_path:
            logger.debug("File->Convert: user cancelled file selection.")
            return

        self.converted_signal_path = Path(converted_signal_path)

        progress = QProgressDialog(
            "Converting to binary format...",
            "Cancel",
            0,
            100,
            self,
        )
        progress.setWindowModality(Qt.WindowModal)

        threadpool = QThreadPool.globalInstance()
        converter = SignalConverter()
        worker = Worker(
            converter.start,
            source_signal_path=self.signal_path,
            target_signal_path=self.converted_signal_path,
        )
        worker.signals.progress.connect(progress.setValue)
        worker.signals.result.connect(self._converter_finished)
        progress.canceled.connect(converter.cancel)
        progress.setValue(0)
        threadpool.start(worker)

        # Tallennetaan progress väliaikaisesti
        self.conversion_progress = progress
        logger.debug("File->Convert: conversion process launched")

    def _converter_finished(self, finished_successfully: bool):
        if self.conversion_progress:
            self.conversion_progress.close()
            self.conversion_progress = None

        if finished_successfully:
            logger.debug("File->Convert: conversion finished successfully.")
            self.signal_path = self.converted_signal_path
            QTimer.singleShot(100, lambda: self.signal_app_widget.set_signal_path(self.signal_path))
        else:
            logger.debug("File->Convert: conversion was cancelled.")


def run():
    app = QApplication([])

    main_window = SignalAppMainWindow()
    main_window.resize(1024, 768)
    main_window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    run()