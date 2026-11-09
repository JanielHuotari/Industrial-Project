from PySide6.QtCore import Qt, Signal

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)


class ConversionProgress(QDialog):
    """
    Custom progress dialog for CSV -> binary conversion.
    """

    cancelled = Signal()

    def __init__(
        self,
        parent=None,
    ):
        super().__init__(
            parent
        )

        # ---------------------------------------------------------
        # COLORS
        # ---------------------------------------------------------

        self.main_color = "#07576D"
        self.secondary_color = "#34949B"
        self.background_color = "#F7F9FA"

        # ---------------------------------------------------------
        # WINDOW
        # ---------------------------------------------------------

        self.setWindowTitle(
            "Signal conversion"
        )

        self.setModal(
            True
        )

        self.setFixedWidth(
            460
        )

        self.setWindowFlag(
            Qt.WindowContextHelpButtonHint,
            False,
        )

        # ---------------------------------------------------------
        # MAIN LAYOUT
        # ---------------------------------------------------------

        layout = QVBoxLayout(
            self
        )

        layout.setContentsMargins(
            28,
            24,
            28,
            24,
        )

        layout.setSpacing(
            14
        )

        # ---------------------------------------------------------
        # TITLE
        # ---------------------------------------------------------

        self.title_label = QLabel(
            "Converting signal"
        )

        self.title_label.setStyleSheet(
            f"""
            QLabel {{
                color: {self.main_color};
                font-size: 22px;
                font-weight: bold;
                background: transparent;
            }}
            """
        )

        layout.addWidget(
            self.title_label
        )

        # ---------------------------------------------------------
        # DESCRIPTION
        # ---------------------------------------------------------

        self.description_label = QLabel(
            "Creating fast binary format for signal analysis"
        )

        self.description_label.setStyleSheet(
            """
            QLabel {
                color: #555555;
                font-size: 14px;
                background: transparent;
            }
            """
        )

        self.description_label.setWordWrap(
            True
        )

        layout.addWidget(
            self.description_label
        )

        # ---------------------------------------------------------
        # PROGRESS BAR
        # ---------------------------------------------------------

        self.progress_bar = QProgressBar()

        self.progress_bar.setRange(
            0,
            100,
        )

        self.progress_bar.setValue(
            0
        )

        self.progress_bar.setTextVisible(
            True
        )

        self.progress_bar.setFormat(
            "%p%"
        )

        self.progress_bar.setFixedHeight(
            22
        )

        self.progress_bar.setStyleSheet(
            f"""
            QProgressBar {{
                background-color: #E1E5E7;
                border: none;
                border-radius: 11px;
                text-align: center;
                color: #333333;
                font-weight: bold;
            }}

            QProgressBar::chunk {{
                background-color: {self.secondary_color};
                border-radius: 11px;
            }}
            """
        )

        layout.addWidget(
            self.progress_bar
        )

        # ---------------------------------------------------------
        # INFO
        # ---------------------------------------------------------

        self.info_label = QLabel(
            "Large signal files may take a moment."
        )

        self.info_label.setStyleSheet(
            """
            QLabel {
                color: #777777;
                font-size: 12px;
                background: transparent;
            }
            """
        )

        layout.addWidget(
            self.info_label
        )

        # ---------------------------------------------------------
        # CANCEL BUTTON
        # ---------------------------------------------------------

        button_layout = QHBoxLayout()

        button_layout.addStretch()

        self.cancel_button = QPushButton(
            "Cancel"
        )

        self.cancel_button.setMinimumWidth(
            100
        )

        self.cancel_button.setMinimumHeight(
            36
        )

        self.cancel_button.setCursor(
            Qt.PointingHandCursor
        )

        self.cancel_button.setStyleSheet(
            f"""
            QPushButton {{
                background-color: {self.main_color};
                color: white;
                border: none;
                border-radius: 8px;
                padding: 6px 18px;
                font-weight: bold;
            }}

            QPushButton:hover {{
                background-color: {self.secondary_color};
            }}

            QPushButton:pressed {{
                background-color: #064657;
            }}

            QPushButton:disabled {{
                background-color: #A0A0A0;
                color: #EEEEEE;
            }}
            """
        )

        self.cancel_button.clicked.connect(
            self._cancel
        )

        button_layout.addWidget(
            self.cancel_button
        )

        layout.addLayout(
            button_layout
        )

        # ---------------------------------------------------------
        # DIALOG STYLE
        # ---------------------------------------------------------

        self.setStyleSheet(
            f"""
            QDialog {{
                background-color: {self.background_color};
            }}
            """
        )

    # -------------------------------------------------------------
    # PROGRESS
    # -------------------------------------------------------------

    def set_progress(
        self,
        value: int,
    ):
        value = max(
            0,
            min(
                100,
                int(value),
            ),
        )

        self.progress_bar.setValue(
            value
        )

    # -------------------------------------------------------------
    # CANCEL
    # -------------------------------------------------------------

    def _cancel(
        self
    ):
        self.cancel_button.setEnabled(
            False
        )

        self.description_label.setText(
            "Cancelling conversion..."
        )

        self.info_label.setText(
            "Finishing the current operation safely."
        )

        self.cancelled.emit()