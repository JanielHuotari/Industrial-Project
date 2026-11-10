import logging
import sys

from pathlib import Path

from PySide6.QtCore import (
    QThreadPool,
    QTimer,
)

from PySide6.QtGui import (
    QCloseEvent,
)

from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QMainWindow,
    QMessageBox,
)

from signal_app.conversion_progress import ConversionProgress
from signal_app.signal_app_widget import SignalAppWidget
from signal_app.signal_converter import SignalConverter
from signal_app.worker import Worker


logging.basicConfig(
    level=logging.DEBUG
)

logger = logging.getLogger(
    __name__
)


class SignalAppMainWindow(QMainWindow):
    signal_path: Path | None = None

    last_dir: Path = Path.home()

    def __init__(
        self
    ):
        super().__init__()

        # =========================================================
        # WINDOW
        # =========================================================

        self.setWindowTitle(
            "Signal Analyzer"
        )

        # =========================================================
        # THREAD POOL
        # =========================================================

        self.threadpool = (
            QThreadPool.globalInstance()
        )

        # =========================================================
        # CONVERSION STATE
        # =========================================================

        self.conversion_progress: (
            ConversionProgress | None
        ) = None

        self.active_converter: (
            SignalConverter | None
        ) = None

        self.conversion_target: (
            Path | None
        ) = None

        self.load_after_conversion = (
            False
        )

        # =========================================================
        # MAIN WIDGET
        # =========================================================

        self.signal_app_widget = (
            SignalAppWidget()
        )

        self.setCentralWidget(
            self.signal_app_widget
        )

        self.signal_app_widget.open_file_requested.connect(
            self.file_open_action
        )

        # =========================================================
        # FILE MENU
        # =========================================================

        self.file_menu = (
            self.menuBar()
            .addMenu(
                "&File"
            )
        )

        # ---------------------------------------------------------
        # OPEN
        # ---------------------------------------------------------

        file_open_action = (
            self.file_menu.addAction(
                "Open",
                self.file_open_action,
            )
        )

        file_open_action.setShortcut(
            "Ctrl+O"
        )

        # ---------------------------------------------------------
        # CONVERT
        # ---------------------------------------------------------

        file_convert_action = (
            self.file_menu.addAction(
                "Convert",
                self.file_convert_action,
            )
        )

        file_convert_action.setShortcut(
            "Ctrl+Alt+C"
        )

        self.file_menu.addSeparator()

        # ---------------------------------------------------------
        # QUIT
        # ---------------------------------------------------------

        file_quit_action = (
            self.file_menu.addAction(
                "Quit",
                self.close,
            )
        )

        file_quit_action.setShortcut(
            "Ctrl+Q"
        )

    # =============================================================
    # OPEN FILE
    # =============================================================

    def file_open_action(
        self
    ):
        file_name, _ = (
            QFileDialog.getOpenFileName(
                self,
                "Open signal file",
                str(
                    self.last_dir
                ),
                (
                    "Signal files (*.csv *.npy);;"
                    "CSV files (*.csv);;"
                    "Binary files (*.npy)"
                ),
            )
        )

        if not file_name:
            logger.debug(
                "File->Open: user cancelled file selection."
            )

            return

        signal_path = Path(
            file_name
        )

        self.last_dir = (
            signal_path.parent
        )

        # ---------------------------------------------------------
        # NPY
        # ---------------------------------------------------------

        if (
            signal_path.suffix.lower()
            == ".npy"
        ):
            self.signal_path = (
                signal_path
            )

            logger.debug(
                "Opened binary file '%s'",
                signal_path,
            )

            self.signal_app_widget.set_signal_path(
                signal_path
            )

            return

        # ---------------------------------------------------------
        # CSV
        # ---------------------------------------------------------

        if (
            signal_path.suffix.lower()
            == ".csv"
        ):
            self.signal_path = (
                signal_path
            )

            binary_path = (
                signal_path.with_suffix(
                    ".npy"
                )
            )

            # -----------------------------------------------------
            # EXISTING NPY
            # -----------------------------------------------------

            if binary_path.is_file():
                logger.debug(
                    "Found existing binary cache: '%s'",
                    binary_path,
                )

                self.signal_path = (
                    binary_path
                )

                self.signal_app_widget.set_signal_path(
                    binary_path
                )

                return

            # -----------------------------------------------------
            # AUTO CONVERT CSV -> NPY
            # -----------------------------------------------------

            logger.debug(
                (
                    "Binary cache not found. "
                    "Auto-converting CSV to .npy..."
                )
            )

            self._start_conversion(
                source_path=signal_path,
                target_path=binary_path,
                load_after=True,
            )

            return

        # ---------------------------------------------------------
        # UNSUPPORTED
        # ---------------------------------------------------------

        QMessageBox.warning(
            self,
            "Unsupported file",
            (
                "Please select a CSV "
                "or NPY signal file."
            ),
        )

    # =============================================================
    # MANUAL CONVERT
    # =============================================================

    def file_convert_action(
        self
    ):
        file_name, _ = (
            QFileDialog.getOpenFileName(
                self,
                "Select CSV file",
                str(
                    self.last_dir
                ),
                "CSV files (*.csv)",
            )
        )

        if not file_name:
            logger.debug(
                "File->Convert: user cancelled file selection."
            )

            return

        source_path = Path(
            file_name
        )

        self.last_dir = (
            source_path.parent
        )

        default_target = (
            source_path.with_suffix(
                ".npy"
            )
        )

        target_name, _ = (
            QFileDialog.getSaveFileName(
                self,
                "Save binary signal",
                str(
                    default_target
                ),
                "Binary files (*.npy)",
            )
        )

        if not target_name:
            logger.debug(
                "File->Convert: user cancelled output selection."
            )

            return

        target_path = Path(
            target_name
        )

        if (
            target_path.suffix.lower()
            != ".npy"
        ):
            target_path = (
                target_path.with_suffix(
                    ".npy"
                )
            )

        # ---------------------------------------------------------
        # EXISTING TARGET
        # ---------------------------------------------------------

        if target_path.exists():
            answer = (
                QMessageBox.question(
                    self,
                    "Replace existing file?",
                    (
                        f"{target_path.name} "
                        "already exists.\n\n"
                        "Do you want to replace it?"
                    ),
                    QMessageBox.Yes
                    | QMessageBox.No,
                    QMessageBox.No,
                )
            )

            if (
                answer
                != QMessageBox.Yes
            ):
                return

            try:
                target_path.unlink()

            except OSError as error:
                QMessageBox.critical(
                    self,
                    "Unable to replace file",
                    str(
                        error
                    ),
                )

                return

        self._start_conversion(
            source_path=source_path,
            target_path=target_path,
            load_after=True,
        )

    # =============================================================
    # START CONVERSION
    # =============================================================

    def _start_conversion(
        self,
        source_path: Path,
        target_path: Path,
        load_after: bool,
    ):
        if (
            self.active_converter
            is not None
        ):
            QMessageBox.information(
                self,
                "Conversion already running",
                (
                    "A signal conversion "
                    "is already running."
                ),
            )

            return

        self.conversion_target = (
            target_path
        )

        self.load_after_conversion = (
            load_after
        )

        # ---------------------------------------------------------
        # CONVERTER
        # ---------------------------------------------------------

        self.active_converter = (
            SignalConverter()
        )

        # ---------------------------------------------------------
        # PROGRESS DIALOG
        # ---------------------------------------------------------

        self.conversion_progress = (
            ConversionProgress(
                self
            )
        )

        self.conversion_progress.set_progress(
            0
        )

        self.conversion_progress.cancelled.connect(
            self.active_converter.cancel
        )

        # ---------------------------------------------------------
        # WORKER
        # ---------------------------------------------------------

        worker = Worker(
            self.active_converter.start,
            source_signal_path=source_path,
            target_signal_path=target_path,
        )

        worker.signals.progress.connect(
            self.conversion_progress.set_progress
        )

        worker.signals.result.connect(
            self._conversion_result
        )

        worker.signals.error.connect(
            self._conversion_error
        )

        worker.signals.finished.connect(
            self._conversion_finished
        )

        self.conversion_progress.show()

        self.threadpool.start(
            worker
        )

        logger.debug(
            "Conversion started: '%s' -> '%s'",
            source_path,
            target_path,
        )

    # =============================================================
    # CONVERSION RESULT
    # =============================================================

    def _conversion_result(
        self,
        success,
    ):
        if not success:
            logger.debug(
                (
                    "Signal conversion "
                    "cancelled or failed."
                )
            )

            return

        if (
            self.conversion_target
            is None
        ):
            return

        if (
            not self.conversion_target
            .is_file()
        ):
            logger.error(
                (
                    "Conversion finished but "
                    "output file does not exist: '%s'"
                ),
                self.conversion_target,
            )

            return

        logger.debug(
            (
                "Conversion finished "
                "successfully: '%s'"
            ),
            self.conversion_target,
        )

        if self.load_after_conversion:
            target_path = (
                self.conversion_target
            )

            self.signal_path = (
                target_path
            )

            # Give the progress dialog time to close
            # before loading the new signal.
            QTimer.singleShot(
                100,
                lambda: (
                    self.signal_app_widget
                    .set_signal_path(
                        target_path
                    )
                ),
            )

    # =============================================================
    # CONVERSION ERROR
    # =============================================================

    def _conversion_error(
        self,
        error_data,
    ):
        logger.error(
            "Signal conversion failed: %s",
            error_data,
        )

        QMessageBox.critical(
            self,
            "Conversion failed",
            (
                "The signal could not "
                "be converted.\n\n"
                "Check the terminal "
                "for more information."
            ),
        )

    # =============================================================
    # CONVERSION FINISHED
    # =============================================================

    def _conversion_finished(
        self
    ):
        if (
            self.conversion_progress
            is not None
        ):
            self.conversion_progress.close()

            self.conversion_progress.deleteLater()

            self.conversion_progress = (
                None
            )

        self.active_converter = (
            None
        )

        self.conversion_target = (
            None
        )

        self.load_after_conversion = (
            False
        )

    # =============================================================
    # CLOSE APPLICATION
    # =============================================================

    def closeEvent(
        self,
        event: QCloseEvent,
    ) -> None:
        if (
            self.active_converter
            is not None
        ):
            self.active_converter.cancel()

        self.signal_app_widget.stop_signal_analyser()

        logger.debug(
            "Closing application."
        )

        event.accept()


# =================================================================
# APPLICATION ENTRY POINT
# =================================================================

def run():
    app = QApplication(
        []
    )

    main_window = (
        SignalAppMainWindow()
    )

    main_window.resize(
        1200,
        800,
    )

    main_window.show()

    sys.exit(
        app.exec()
    )


if __name__ == "__main__":
    run()