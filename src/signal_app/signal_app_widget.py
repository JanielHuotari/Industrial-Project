from pathlib import Path

import numpy as np

from PySide6.QtCore import (
    Qt,
    QThreadPool,
    QTimer,
    QVariantAnimation,
    QEasingCurve,
    QRectF,
    Signal,
    Slot,
)

from PySide6.QtGui import (
    QIntValidator,
    QColor,
    QPainter,
    QPen,
    QKeySequence,
    QShortcut,
)

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from signal_app.signal_analyzer import SignalAnalyzer
from signal_app.signal_window_chart_widget import SignalWindowChartWidget
from signal_app.peak_overview_widget import PeakOverviewWidget
from signal_app.worker import Worker


# ================================================================
# COMBO BOX WITH CUSTOM ARROW
# ================================================================

class LoadingPeakOverviewWidget(PeakOverviewWidget):
    """Show the sequential analysis frontier without blocking navigation."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.analysis_active = False
        self.display_progress = 0.0
        self.target_progress = 0.0
        self.progress_animation = QVariantAnimation(self)
        self.progress_animation.setDuration(240)
        self.progress_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.progress_animation.valueChanged.connect(self._animate_progress)

    def _animate_progress(self, value):
        self.display_progress = float(value)
        self.update()

    def start_analysis(self):
        self.progress_animation.stop()
        self.analysis_active = True
        self.display_progress = 0.0
        self.target_progress = 0.0
        self.update()

    def set_analysis_progress(self, percent):
        if not self.analysis_active:
            return
        target = max(self.target_progress, min(1.0, max(0.0, float(percent) / 100.0)))
        if target == self.target_progress:
            return
        self.target_progress = target
        self.progress_animation.stop()
        self.progress_animation.setStartValue(self.display_progress)
        self.progress_animation.setEndValue(target)
        self.progress_animation.start()

    def stop_analysis(self):
        self.progress_animation.stop()
        self.analysis_active = False
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.analysis_active or self.duration <= 0:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        left, top = 5.0, 5.0
        right = max(left + 1.0, self.width() - 5.0)
        bottom = max(top + 1.0, self.height() - 5.0)
        x = left + self.display_progress * (right - left)
        # A subtle tint distinguishes the remaining sequential scan area.
        painter.fillRect(QRectF(x, top, max(0.0, right - x), bottom - top),
                         QColor(7, 87, 109, 16))
        painter.setPen(QPen(QColor("#34949B"), 3.0, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QRectF(x, top, 0.0, bottom - top).topLeft(),
                         QRectF(x, top, 0.0, bottom - top).bottomLeft())
        painter.end()


class ArrowComboBox(QComboBox):
    def __init__(
        self,
        parent=None,
    ):
        super().__init__(
            parent
        )

        self.arrow_label = QLabel(
            "▼",
            self,
        )

        self.arrow_label.setAlignment(
            Qt.AlignCenter
        )

        self.arrow_label.setFixedSize(
            24,
            24,
        )

        self.arrow_label.setStyleSheet(
            """
            QLabel {
                color: #07576D;
                background: transparent;
                border: none;
                font-size: 10px;
            }
            """
        )

        # Let mouse clicks pass through the arrow
        # so the whole combo box remains clickable.
        self.arrow_label.setAttribute(
            Qt.WA_TransparentForMouseEvents,
            True,
        )

        self.arrow_label.raise_()

    def resizeEvent(
        self,
        event,
    ):
        super().resizeEvent(
            event
        )

        self.arrow_label.move(
            self.width()
            - self.arrow_label.width()
            - 6,
            (
                self.height()
                - self.arrow_label.height()
            ) // 2,
        )

        self.arrow_label.raise_()




# ================================================================
# CUSTOM VIEW RANGE DIALOG
# ================================================================

class CustomViewRangeDialog(QDialog):
    MIN_MINUTES = 1
    MAX_MINUTES = 30

    def __init__(
        self,
        default_minutes: int = 1,
        parent=None,
    ):
        super().__init__(parent)

        self.setWindowTitle("Custom view range")
        self.setModal(True)
        self.setFixedWidth(350)

        self.setStyleSheet(
            """
            QDialog {
                background-color: #F2F2F2;
            }

            QLabel {
                color: #17363D;
                background: transparent;
            }

            QLineEdit {
                background-color: white;
                color: #17363D;
                border: 1px solid #BFDDE0;
                border-radius: 8px;
                padding: 8px 10px;
                font-size: 14px;
                min-height: 24px;
            }

            QLineEdit:focus {
                border: 2px solid #34949B;
            }

            QPushButton {
                min-height: 36px;
                border-radius: 8px;
                padding: 0 16px;
                font-weight: bold;
            }

            QPushButton#cancelButton {
                background-color: white;
                color: #07576D;
                border: 1px solid #BFDDE0;
            }

            QPushButton#cancelButton:hover {
                background-color: #E7F2F3;
            }

            QPushButton#okButton {
                background-color: #07576D;
                color: white;
                border: none;
            }

            QPushButton#okButton:hover {
                background-color: #0A6F79;
            }

            QPushButton#okButton:disabled {
                background-color: #AFC7CC;
                color: #EEF4F5;
            }
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)

        title = QLabel("Set custom view range")
        title.setStyleSheet(
            """
            QLabel {
                color: #07576D;
                font-size: 18px;
                font-weight: bold;
            }
            """
        )
        layout.addWidget(title)

        description = QLabel(
            "Choose how many minutes of the signal are shown at once."
        )
        description.setWordWrap(True)
        description.setStyleSheet(
            """
            QLabel {
                color: #5A6B70;
                font-size: 12px;
            }
            """
        )
        layout.addWidget(description)

        minutes_label = QLabel("Minutes")
        minutes_label.setStyleSheet(
            """
            QLabel {
                color: #17363D;
                font-size: 12px;
                font-weight: bold;
            }
            """
        )
        layout.addWidget(minutes_label)

        input_layout = QHBoxLayout()
        input_layout.setSpacing(8)

        self.minutes_input = QLineEdit()
        self.minutes_input.setValidator(
            QIntValidator(
                self.MIN_MINUTES,
                self.MAX_MINUTES,
                self,
            )
        )
        self.minutes_input.setText(
            str(
                max(
                    self.MIN_MINUTES,
                    min(
                        self.MAX_MINUTES,
                        int(default_minutes),
                    ),
                )
            )
        )
        self.minutes_input.selectAll()
        self.minutes_input.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        unit_label = QLabel("min")
        unit_label.setStyleSheet(
            """
            QLabel {
                color: #5A6B70;
                font-size: 13px;
            }
            """
        )

        input_layout.addWidget(self.minutes_input, stretch=1)
        input_layout.addWidget(unit_label)
        layout.addLayout(input_layout)

        hint = QLabel(
            f"Allowed range: {self.MIN_MINUTES}–{self.MAX_MINUTES} minutes"
        )
        hint.setStyleSheet(
            """
            QLabel {
                color: #6F7F83;
                font-size: 11px;
            }
            """
        )
        layout.addWidget(hint)

        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(10)
        buttons_layout.addStretch()

        cancel_button = QPushButton("Cancel")
        cancel_button.setObjectName("cancelButton")
        cancel_button.clicked.connect(self.reject)

        self.ok_button = QPushButton("Apply")
        self.ok_button.setObjectName("okButton")
        self.ok_button.setDefault(True)
        self.ok_button.clicked.connect(self.accept_if_valid)

        self.minutes_input.textChanged.connect(
            self.update_apply_state
        )
        self.minutes_input.returnPressed.connect(
            self.accept_if_valid
        )

        buttons_layout.addWidget(cancel_button)
        buttons_layout.addWidget(self.ok_button)
        layout.addLayout(buttons_layout)

        self.update_apply_state()

    def update_apply_state(self):
        self.ok_button.setEnabled(
            self.minutes_input.hasAcceptableInput()
        )

    def accept_if_valid(self):
        if not self.minutes_input.hasAcceptableInput():
            self.minutes_input.setFocus()
            self.minutes_input.selectAll()
            return

        self.accept()

    def minutes(self) -> int:
        return int(self.minutes_input.text())


# ================================================================
# FIND ALL PEAKS POPUP
# ================================================================

class FindAllPeaksPopup(QDialog):
    def __init__(
        self,
        parent=None,
    ):
        super().__init__(
            parent
        )

        self.setWindowFlags(
            Qt.Popup
            | Qt.FramelessWindowHint
        )

        self.setAttribute(
            Qt.WA_DeleteOnClose,
            False,
        )

        self.setAttribute(
            Qt.WA_TranslucentBackground,
            True,
        )

        self.setFixedWidth(
            360
        )

        self.setStyleSheet(
            """
            QDialog {
                background: transparent;
            }
            """
        )

        # ---------------------------------------------------------
        # OUTER LAYOUT
        # ---------------------------------------------------------

        self.outer_layout = QVBoxLayout(
            self
        )

        self.outer_layout.setContentsMargins(
            0,
            0,
            0,
            0,
        )

        self.outer_layout.setSpacing(
            0
        )

        # ---------------------------------------------------------
        # ROUNDED CONTENT FRAME
        # ---------------------------------------------------------

        self.content_frame = QFrame()

        self.content_frame.setObjectName(
            "popupContent"
        )

        self.content_frame.setStyleSheet(
            """
            QFrame#popupContent {
                background-color: white;
                border: 1px solid #BFDDE0;
                border-radius: 12px;
            }

            QLabel {
                background: transparent;
            }
            """
        )

        self.outer_layout.addWidget(
            self.content_frame
        )

        # ---------------------------------------------------------
        # MAIN CONTENT LAYOUT
        # ---------------------------------------------------------

        self.main_layout = QVBoxLayout(
            self.content_frame
        )

        self.main_layout.setContentsMargins(
            20,
            16,
            20,
            20,
        )

        self.main_layout.setSpacing(
            14
        )

        # ---------------------------------------------------------
        # HEADER
        # ---------------------------------------------------------

        self.header_layout = QHBoxLayout()

        self.header_layout.setContentsMargins(
            0,
            0,
            0,
            0,
        )

        self.title_label = QLabel(
            "Find all peaks"
        )

        self.title_label.setStyleSheet(
            """
            QLabel {
                color: #07576D;
                font-size: 17px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
            """
        )

        self.close_button = QPushButton(
            "×"
        )

        self.close_button.setFixedSize(
            28,
            28,
        )

        self.close_button.setCursor(
            Qt.PointingHandCursor
        )

        self.close_button.setStyleSheet(
            """
            QPushButton {
                background: transparent;
                color: #555555;
                border: none;
                font-size: 22px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #EEF5F6;
                border-radius: 6px;
                color: #07576D;
            }

            QPushButton:pressed {
                background-color: #D7E4E6;
            }
            """
        )

        self.close_button.clicked.connect(
            self.close
        )

        self.header_layout.addWidget(
            self.title_label
        )

        self.header_layout.addStretch()

        self.header_layout.addWidget(
            self.close_button
        )

        self.main_layout.addLayout(
            self.header_layout
        )

        # ---------------------------------------------------------
        # STATUS
        # ---------------------------------------------------------

        self.status_label = QLabel(
            "Finding peaks..."
        )

        self.status_label.setStyleSheet(
            """
            QLabel {
                color: #333333;
                font-size: 14px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
            """
        )

        self.main_layout.addWidget(
            self.status_label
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

        self.progress_bar.setFixedHeight(
            18
        )

        self.progress_bar.setStyleSheet(
            """
            QProgressBar {
                background-color: #D7E4E6;
                border: none;
                border-radius: 9px;
                text-align: center;
                color: #07576D;
                font-size: 11px;
                font-weight: bold;
            }

            QProgressBar::chunk {
                background-color: #34949B;
                border-radius: 9px;
            }
            """
        )

        self.main_layout.addWidget(
            self.progress_bar
        )

        # ---------------------------------------------------------
        # RESULT
        # ---------------------------------------------------------

        self.result_label = QLabel(
            ""
        )

        self.result_label.setAlignment(
            Qt.AlignCenter
        )

        self.result_label.setStyleSheet(
            """
            QLabel {
                color: #07576D;
                font-size: 26px;
                font-weight: bold;
                background: transparent;
                border: none;
                padding-top: 8px;
                padding-bottom: 6px;
            }
            """
        )

        self.result_label.hide()

        self.main_layout.addWidget(
            self.result_label
        )

    def show_running(
        self,
        progress: int = 0,
    ):
        self.title_label.setText(
            "Find all peaks"
        )

        self.status_label.setText(
            "Finding peaks..."
        )

        self.status_label.setStyleSheet(
            """
            QLabel {
                color: #333333;
                font-size: 14px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
            """
        )

        self.progress_bar.show()

        self.progress_bar.setValue(
            max(
                0,
                min(
                    100,
                    int(progress),
                ),
            )
        )

        self.result_label.hide()

        self.adjustSize()

    def set_progress(
        self,
        progress: int,
    ):
        self.progress_bar.setValue(
            max(
                0,
                min(
                    100,
                    int(progress),
                ),
            )
        )

    def show_result(
        self,
        peak_count: int,
    ):
        self.title_label.setText(
            "All peaks"
        )

        self.status_label.setText(
            "✓ Analysis complete"
        )

        self.status_label.setStyleSheet(
            """
            QLabel {
                color: #07576D;
                font-size: 14px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
            """
        )

        self.progress_bar.hide()

        self.result_label.setText(
            f"{int(peak_count)} peaks found"
        )

        self.result_label.show()

        self.adjustSize()

    def show_error(
        self,
        message: str = "Analysis failed",
    ):
        self.title_label.setText(
            "Find all peaks"
        )

        self.status_label.setText(
            message
        )

        self.status_label.setStyleSheet(
            """
            QLabel {
                color: #A52828;
                font-size: 14px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
            """
        )

        self.progress_bar.hide()
        self.result_label.hide()

        self.adjustSize()


# ================================================================
# SIGNAL APP WIDGET
# ================================================================

class SignalAppWidget(QWidget):
    signal_path: Path | None = None

    DEFAULT_VISIBLE_SECONDS = 60.0

    chart_set_axis_y = Signal(
        float,
        float,
    )

    chart_update_data = Signal(
        np.ndarray,
        np.ndarray,
    )

    chart_update_peaks = Signal(
        np.ndarray,
        np.ndarray,
    )

    open_file_requested = Signal()

    def __init__(
        self
    ):
        super().__init__()

        # ---------------------------------------------------------
        # COLORS
        # ---------------------------------------------------------

        self.main_color = "#07576D"
        self.secondary_color = "#34949B"
        self.light_color = "#BFDDE0"
        self.background_color = "#F2F2F2"
        self.highlight_color = "#0A6F79"

        # ---------------------------------------------------------
        # ANALYSIS STATE
        # ---------------------------------------------------------

        self.analysis_running = False
        self.analysis_progress = 0

        self.full_analysis_peak_count: (
            int | None
        ) = None

        # Absolute peak times from the completed full-file analysis.
        # Peaks are still detected by SignalAnalyzer/SignalProcessor.
        self.full_analysis_peak_times = np.array(
            [],
            dtype=np.float64,
        )

        # Cumulative peak count state for 0 -> visible end time.
        self.cumulative_count_running = False
        self.pending_cumulative_end_seconds: float | None = None

        self.cumulative_count_timer = QTimer(
            self
        )
        self.cumulative_count_timer.setSingleShot(
            True
        )
        self.cumulative_count_timer.setInterval(
            75
        )
        self.cumulative_count_timer.timeout.connect(
            self.start_cumulative_peak_count
        )

        # Animated loading indicator shown in the Peaks found card
        # while missing peak windows are being analyzed.
        self.peak_loading_frames = [
            "◐",
            "◓",
            "◑",
            "◒",
        ]
        self.peak_loading_frame_index = 0
        self.peak_loading_active = False

        self.peak_loading_timer = QTimer(
            self
        )
        self.peak_loading_timer.setInterval(
            120
        )
        self.peak_loading_timer.timeout.connect(
            self.update_peak_loading_spinner
        )

        # Debounced refresh for wide/fast display views. The full-file
        # peak analysis may discover peaks after the user has already
        # navigated to that area. Refresh only when the visible wide
        # view actually gains new cached peaks.
        self.fast_peak_refresh_timer = QTimer(
            self
        )
        self.fast_peak_refresh_timer.setSingleShot(
            True
        )
        self.fast_peak_refresh_timer.setInterval(
            250
        )
        self.fast_peak_refresh_timer.timeout.connect(
            self.refresh_visible_fast_view_peaks
        )
        self.fast_peak_refresh_running = False
        self.fast_peak_refresh_last_count = -1

        self.analysis_failed = False

        # ---------------------------------------------------------
        # MAIN LAYOUT
        # ---------------------------------------------------------

        self.main_layout = QHBoxLayout(
            self
        )

        self.main_layout.setContentsMargins(
            8,
            8,
            8,
            8,
        )

        self.main_layout.setSpacing(
            15
        )

        self.setStyleSheet(
            f"""
            QWidget {{
                background-color: {self.background_color};
                font-size: 14px;
            }}
            """
        )

        # ---------------------------------------------------------
        # SIDEBAR
        # ---------------------------------------------------------

        self.sidebar = QFrame()

        self.sidebar.setFixedWidth(
            180
        )

        self.sidebar.setStyleSheet(
            f"""
            QFrame {{
                background-color: {self.main_color};
                border-radius: 12px;
            }}
            """
        )

        self.sidebar_layout = QVBoxLayout(
            self.sidebar
        )

        self.sidebar_layout.setContentsMargins(
            15,
            20,
            15,
            15,
        )

        self.sidebar_layout.setSpacing(
            12
        )

        # ---------------------------------------------------------
        # SIDEBAR TITLE
        # ---------------------------------------------------------

        self.sidebar_title = QLabel(
            "Signal Analyzer"
        )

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

        self.sidebar_layout.addWidget(
            self.sidebar_title
        )

        # ---------------------------------------------------------
        # BUTTONS
        # ---------------------------------------------------------

        self.open_file_button = QPushButton(
            "Open signal file"
        )

        self.find_all_peaks_button = QPushButton(
            "Find all peaks"
        )

        self.previous_window_button = QPushButton(
            "Previous window"
        )

        self.next_window_button = QPushButton(
            "Next window"
        )

        buttons = [
            self.open_file_button,
            self.find_all_peaks_button,
            self.previous_window_button,
            self.next_window_button,
        ]

        for button in buttons:
            button.setMinimumHeight(
                42
            )

            button.setCursor(
                Qt.PointingHandCursor
            )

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
                    color: white;
                }}

                QPushButton:disabled {{
                    background-color: #BBBBBB;
                    color: #666666;
                }}
                """
            )

        # ---------------------------------------------------------
        # VIEW RANGE
        # ---------------------------------------------------------

        self.view_range_label = QLabel(
            "View range"
        )

        self.view_range_label.setStyleSheet(
            """
            QLabel {
                color: #BFDDE0;
                font-size: 12px;
                font-weight: bold;
                background: transparent;
            }
            """
        )

        # Custom combo box with guaranteed visible arrow.
        self.view_range_combo = ArrowComboBox()

        self.view_range_combo.addItem(
            "30 s",
            30.0,
        )

        self.view_range_combo.addItem(
            "1 min",
            60.0,
        )

        self.view_range_combo.addItem(
            "3 min",
            180.0,
        )

        self.view_range_combo.addItem(
            "5 min",
            300.0,
        )

        self.view_range_combo.addItem(
            "10 min",
            600.0,
        )

        # Keep exactly one custom item in the list. Its text is
        # updated after a custom range is chosen; no extra rows are added.
        self.view_range_combo.addItem(
            "Custom...",
            "custom",
        )

        self.custom_view_range_index = (
            self.view_range_combo.count() - 1
        )
        self.custom_view_range_seconds = 60.0
        # Keep 1 minute as the default view even though 30 s is
        # listed first in chronological order.
        self.last_view_range_index = 1

        self.view_range_combo.setCurrentIndex(
            1
        )

        self.view_range_combo.setMinimumHeight(
            38
        )

        self.view_range_combo.setCursor(
            Qt.PointingHandCursor
        )

        self.view_range_combo.setStyleSheet(
            f"""
            QComboBox {{
                background-color: white;
                color: {self.main_color};
                border: none;
                border-radius: 8px;
                padding: 7px 34px 7px 10px;
                font-weight: bold;
            }}

            QComboBox:hover {{
                background-color: {self.light_color};
            }}

            QComboBox::drop-down {{
                width: 32px;
                border: none;
            }}

            QComboBox::down-arrow {{
                image: none;
                border: none;
            }}

            QComboBox QAbstractItemView {{
                background-color: white;
                color: {self.main_color};
                selection-background-color: {self.light_color};
                selection-color: {self.main_color};
                border: 1px solid {self.light_color};
            }}
            """
        )

        # ---------------------------------------------------------
        # SIDEBAR ORDER
        # ---------------------------------------------------------

        self.sidebar_layout.addSpacing(
            20
        )

        self.sidebar_layout.addWidget(
            self.open_file_button
        )

        self.sidebar_layout.addSpacing(
            10
        )

        self.sidebar_layout.addWidget(
            self.find_all_peaks_button
        )

        self.sidebar_layout.addSpacing(
            20
        )

        self.sidebar_layout.addWidget(
            self.view_range_label
        )

        self.sidebar_layout.addWidget(
            self.view_range_combo
        )

        self.sidebar_layout.addSpacing(
            10
        )

        self.sidebar_layout.addWidget(
            self.previous_window_button
        )

        self.sidebar_layout.addWidget(
            self.next_window_button
        )

        self.sidebar_layout.addStretch()

        # ---------------------------------------------------------
        # FILE CARD
        # ---------------------------------------------------------

        self.file_info_frame = QFrame()

        self.file_info_frame.setStyleSheet(
            """
            QFrame {
                background-color: rgba(255, 255, 255, 0.10);
                border-radius: 10px;
            }
            """
        )

        self.file_info_layout = QVBoxLayout(
            self.file_info_frame
        )

        self.file_info_layout.setContentsMargins(
            12,
            10,
            12,
            10,
        )

        self.file_info_layout.setSpacing(
            4
        )

        self.file_info_title = QLabel(
            "Loaded signal"
        )

        self.file_info_title.setStyleSheet(
            """
            QLabel {
                color: #BFDDE0;
                font-size: 11px;
                font-weight: bold;
                background: transparent;
            }
            """
        )

        self.file_label = QLabel(
            "No signal loaded"
        )

        self.file_label.setWordWrap(
            True
        )

        self.file_label.setStyleSheet(
            """
            QLabel {
                color: white;
                font-size: 13px;
                font-weight: bold;
                background: transparent;
            }
            """
        )

        self.file_type_label = QLabel(
            ""
        )

        self.file_type_label.setStyleSheet(
            """
            QLabel {
                color: #BFDDE0;
                font-size: 11px;
                background: transparent;
            }
            """
        )

        self.file_info_layout.addWidget(
            self.file_info_title
        )

        self.file_info_layout.addWidget(
            self.file_label
        )

        self.file_info_layout.addWidget(
            self.file_type_label
        )

        self.sidebar_layout.addWidget(
            self.file_info_frame
        )

        # ---------------------------------------------------------
        # CONTENT
        # ---------------------------------------------------------

        self.content_widget = QWidget()

        self.content_layout = QVBoxLayout(
            self.content_widget
        )

        self.content_layout.setContentsMargins(
            0,
            0,
            0,
            0,
        )

        self.content_layout.setSpacing(
            15
        )

        self.header_label = QLabel(
            "Dashboard"
        )

        self.header_label.setStyleSheet(
            """
            QLabel {
                font-size: 26px;
                font-weight: bold;
                background: transparent;
            }
            """
        )

        self.content_layout.addWidget(
            self.header_label
        )

        # ---------------------------------------------------------
        # CHART FRAME
        # ---------------------------------------------------------

        self.chart_frame = QFrame()

        self.chart_frame.setStyleSheet(
            """
            QFrame {
                background-color: white;
                border-radius: 12px;
            }
            """
        )

        self.chart_layout = QVBoxLayout(
            self.chart_frame
        )

        self.chart_layout.setContentsMargins(
            15,
            15,
            15,
            15,
        )

        self.chart_title = QLabel(
            "Signal"
        )

        self.chart_title.setStyleSheet(
            """
            QLabel {
                font-size: 16px;
                font-weight: bold;
                background: transparent;
            }
            """
        )

        self.chart_layout.addWidget(
            self.chart_title
        )

        # ---------------------------------------------------------
        # CHART
        # ---------------------------------------------------------

        self.signal_window_chart = (
            SignalWindowChartWidget()
        )

        self.signal_window_chart.set_peak_number_provider(
            self.get_peak_number_at_time
        )

        self.signal_window_chart.setSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Expanding,
        )

        self.chart_layout.addWidget(
            self.signal_window_chart
        )

        # ---------------------------------------------------------
        # PEAK OVERVIEW
        # ---------------------------------------------------------

        self.peak_overview_label = QLabel(
            "Peak overview"
        )

        self.peak_overview_label.setStyleSheet(
            """
            QLabel {
                color: #07576D;
                font-size: 11px;
                font-weight: bold;
                background: transparent;
            }
            """
        )

        self.peak_overview = LoadingPeakOverviewWidget()
        self.chart_layout.addWidget(self.peak_overview_label)
        self.chart_layout.addWidget(self.peak_overview)

        # ---------------------------------------------------------
        # TIMELINE
        # ---------------------------------------------------------

        self.timeline_slider = QSlider(
            Qt.Horizontal
        )

        self.timeline_slider.setMinimum(
            0
        )

        self.timeline_slider.setMaximum(
            0
        )

        self.timeline_slider.setValue(
            0
        )

        self.timeline_slider.setSingleStep(
            1000
        )

        self.timeline_slider.setPageStep(
            10000
        )

        self.timeline_slider.setEnabled(
            False
        )

        self.timeline_slider.setToolTip(
            "Move through the signal"
        )

        self.timeline_slider.setStyleSheet(
            f"""
            QSlider {{
                background: transparent;
            }}

            QSlider::groove:horizontal {{
                height: 6px;
                background: #D5D5D5;
                border-radius: 3px;
                margin-left: 8px;
                margin-right: 8px;
            }}

            QSlider::handle:horizontal {{
                background: {self.main_color};
                width: 16px;
                height: 16px;
                margin: -5px -8px;
                border-radius: 8px;
            }}

            QSlider::sub-page:horizontal {{
                background: {self.secondary_color};
                border-radius: 3px;
                margin-left: 8px;
            }}

            QSlider::add-page:horizontal {{
                background: #D5D5D5;
                border-radius: 3px;
                margin-right: 8px;
            }}
            """
        )

        self.chart_layout.addWidget(
            self.timeline_slider
        )

        # ---------------------------------------------------------
        # SLIDER BUBBLE
        # ---------------------------------------------------------

        self.slider_time_label = QLabel(
            "00:00",
            self.chart_frame,
        )

        self.slider_time_label.setAlignment(
            Qt.AlignCenter
        )

        self.slider_time_label.setFixedSize(
            82,
            30,
        )

        self.slider_time_label.setStyleSheet(
            f"""
            QLabel {{
                background-color: {self.main_color};
                color: white;
                border-radius: 7px;
                padding: 3px 6px;
                font-size: 12px;
                font-weight: bold;
            }}
            """
        )

        self.slider_time_label.hide()

        # ---------------------------------------------------------
        # TIMELINE LABELS
        # ---------------------------------------------------------

        self.slider_labels_layout = QHBoxLayout()

        self.slider_start_label = QLabel(
            "00:00"
        )

        self.slider_end_label = QLabel(
            "00:00"
        )

        self.slider_labels_layout.addWidget(
            self.slider_start_label
        )

        self.slider_labels_layout.addStretch()

        self.slider_labels_layout.addWidget(
            self.slider_end_label
        )

        self.chart_layout.addLayout(
            self.slider_labels_layout
        )

        # ---------------------------------------------------------
        # LOADING OVERLAY
        # ---------------------------------------------------------

        self.loading_jobs = 0

        self.loading_frame = QFrame(
            self.chart_frame
        )

        self.loading_frame.setFixedSize(
            280,
            42,
        )

        self.loading_frame.setStyleSheet(
            f"""
            QFrame {{
                background-color: #EEF5F6;
                border: 1px solid {self.secondary_color};
                border-radius: 8px;
            }}
            """
        )

        self.loading_layout = QHBoxLayout(
            self.loading_frame
        )

        self.loading_layout.setContentsMargins(
            12,
            7,
            12,
            7,
        )

        self.loading_layout.setSpacing(
            10
        )

        self.loading_label = QLabel(
            "Loading data..."
        )

        self.loading_label.setStyleSheet(
            f"""
            QLabel {{
                color: {self.main_color};
                font-size: 12px;
                font-weight: bold;
                background: transparent;
                border: none;
            }}
            """
        )

        self.loading_progress = QProgressBar()

        self.loading_progress.setRange(
            0,
            0,
        )

        self.loading_progress.setTextVisible(
            False
        )

        self.loading_progress.setFixedHeight(
            8
        )

        self.loading_progress.setFixedWidth(
            120
        )

        self.loading_progress.setStyleSheet(
            f"""
            QProgressBar {{
                background-color: #D7E4E6;
                border: none;
                border-radius: 4px;
            }}

            QProgressBar::chunk {{
                background-color: {self.secondary_color};
                border-radius: 4px;
            }}
            """
        )

        self.loading_layout.addWidget(
            self.loading_label
        )

        self.loading_layout.addWidget(
            self.loading_progress
        )

        self.loading_frame.hide()

        self.content_layout.addWidget(
            self.chart_frame,
            stretch=1,
        )

        # ---------------------------------------------------------
        # INFO CARDS
        # ---------------------------------------------------------

        self.info_layout = QHBoxLayout()

        self.info_layout.setSpacing(
            15
        )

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
            "Status",
            "Ready",
            "#BEDBDE",
        )

        self.info_layout.addWidget(
            self.peaks_box
        )

        self.info_layout.addWidget(
            self.range_box
        )

        self.info_layout.addWidget(
            self.status_box
        )

        self.content_layout.addLayout(
            self.info_layout
        )

        self.main_layout.addWidget(
            self.sidebar
        )

        self.main_layout.addWidget(
            self.content_widget,
            stretch=1,
        )

        # ---------------------------------------------------------
        # ANALYZER
        # ---------------------------------------------------------

        self.threadpool = (
            QThreadPool.globalInstance()
        )

        self.signal_analyzer = (
            SignalAnalyzer()
        )

        self.find_all_peaks_popup = (
            FindAllPeaksPopup(
                self
            )
        )

        # ---------------------------------------------------------
        # CHART CONNECTIONS
        # ---------------------------------------------------------

        self.chart_set_axis_y.connect(
            self.signal_window_chart.set_axis_y,
            type=Qt.BlockingQueuedConnection,
        )

        self.chart_update_data.connect(
            self.signal_window_chart.replace_array,
            type=Qt.BlockingQueuedConnection,
        )

        self.chart_update_peaks.connect(
            self.signal_window_chart.replace_peaks,
            type=Qt.BlockingQueuedConnection,
        )

        self.signal_window_chart.visible_range_changed.connect(
            self.update_visible_range
        )

        self.signal_window_chart.buffer_load_requested.connect(
            self.load_pan_buffer
        )

        # ---------------------------------------------------------
        # BUTTON CONNECTIONS
        # ---------------------------------------------------------

        self.open_file_button.clicked.connect(
            self.open_file_requested.emit
        )

        self.find_all_peaks_button.clicked.connect(
            self.find_all_peaks
        )

        self.previous_window_button.clicked.connect(
            self.previous_window_signal_analyzer
        )

        self.next_window_button.clicked.connect(
            self.next_window_signal_analyzer
        )

        self.view_range_combo.activated.connect(
            self.change_view_range
        )

        self.find_all_peaks_button.setEnabled(
            False
        )

        self.previous_window_button.setEnabled(
            False
        )

        self.next_window_button.setEnabled(
            False
        )

        # ---------------------------------------------------------
        # SLIDER CONNECTIONS
        # ---------------------------------------------------------

        self.timeline_slider.sliderPressed.connect(
            self.show_slider_time
        )

        self.timeline_slider.sliderMoved.connect(
            self.update_slider_time
        )

        self.timeline_slider.sliderReleased.connect(
            self.hide_slider_time
        )

        self.peak_overview.time_selected.connect(
            self.jump_to_overview_time
        )

        # ---------------------------------------------------------
        # KEYBOARD
        # ---------------------------------------------------------

        self.left_shortcut = QShortcut(
            QKeySequence(
                Qt.Key_Left
            ),
            self,
        )

        self.left_shortcut.activated.connect(
            self.move_view_left
        )

        self.right_shortcut = QShortcut(
            QKeySequence(
                Qt.Key_Right
            ),
            self,
        )

        self.right_shortcut.activated.connect(
            self.move_view_right
        )

        self.shift_left_shortcut = QShortcut(
            QKeySequence(
                "Shift+Left"
            ),
            self,
        )

        self.shift_left_shortcut.activated.connect(
            self.move_view_left_fast
        )

        self.shift_right_shortcut = QShortcut(
            QKeySequence(
                "Shift+Right"
            ),
            self,
        )

        self.shift_right_shortcut.activated.connect(
            self.move_view_right_fast
        )

    # =============================================================
    # RESIZE
    # =============================================================

    def resizeEvent(
        self,
        event,
    ):
        super().resizeEvent(
            event
        )

        self.position_loading_indicator()

    # =============================================================
    # INFO BOX
    # =============================================================

    def create_info_box(
        self,
        title: str,
        value: str,
        color: str,
    ) -> QFrame:
        frame = QFrame()

        frame.setMinimumHeight(
            110
        )

        frame.setStyleSheet(
            f"""
            QFrame {{
                background-color: {color};
                border-radius: 12px;
            }}
            """
        )

        layout = QVBoxLayout(
            frame
        )

        layout.setContentsMargins(
            18,
            15,
            18,
            15,
        )

        title_label = QLabel(
            title
        )

        title_label.setStyleSheet(
            """
            QLabel {
                font-size: 13px;
                font-weight: bold;
                background: transparent;
            }
            """
        )

        value_label = QLabel(
            value
        )

        value_label.setStyleSheet(
            """
            QLabel {
                font-size: 24px;
                font-weight: bold;
                background: transparent;
            }
            """
        )

        layout.addWidget(
            title_label
        )

        layout.addStretch()

        layout.addWidget(
            value_label
        )

        if title == "Peaks found":
            self.peaks_value_label = value_label

        elif title == "Current range":
            self.range_value_label = value_label

        elif title == "Status":
            self.status_value_label = value_label

        return frame

    # =============================================================
    # VIEW RANGE
    # =============================================================

    def get_selected_view_range(
        self
    ) -> float:
        value = (
            self.view_range_combo.currentData()
        )

        if isinstance(
            value,
            (int, float),
        ):
            return float(value)

        if (
            self.view_range_combo.currentIndex()
            == self.custom_view_range_index
        ):
            return float(self.custom_view_range_seconds)

        return self.DEFAULT_VISIBLE_SECONDS

    @Slot(int)
    def change_view_range(
        self,
        index: int,
    ):
        if index < 0:
            return

        selected_value = (
            self.view_range_combo.itemData(index)
        )

        # Custom... opens its own dialog. Restore the previous real
        # selection immediately so the combo popup can close cleanly
        # before the modal dialog is opened (important on macOS).
        if selected_value == "custom":
            previous_index = self.last_view_range_index

            self.view_range_combo.blockSignals(True)
            self.view_range_combo.setCurrentIndex(previous_index)
            self.view_range_combo.blockSignals(False)

            QTimer.singleShot(
                0,
                self.open_custom_view_range_dialog,
            )
            return

        if not isinstance(selected_value, (int, float)):
            return

        self.last_view_range_index = index
        self.apply_view_range(float(selected_value))

    def open_custom_view_range_dialog(self):
        default_minutes = max(
            CustomViewRangeDialog.MIN_MINUTES,
            min(
                CustomViewRangeDialog.MAX_MINUTES,
                int(round(self.custom_view_range_seconds / 60.0)),
            ),
        )

        dialog = CustomViewRangeDialog(
            default_minutes=default_minutes,
            parent=self,
        )

        if dialog.exec() != QDialog.Accepted:
            return

        minutes = dialog.minutes()
        custom_seconds = float(minutes * 60)
        self.custom_view_range_seconds = custom_seconds

        # Reuse the same Custom item every time. This prevents the
        # dropdown from filling with old custom values.
        self.view_range_combo.setItemText(
            self.custom_view_range_index,
            f"Custom: {minutes} min",
        )

        self.view_range_combo.blockSignals(True)
        self.view_range_combo.setCurrentIndex(
            self.custom_view_range_index
        )
        self.view_range_combo.blockSignals(False)

        self.last_view_range_index = (
            self.custom_view_range_index
        )

        # QComboBox keeps keyboard focus after the custom dialog on
        # macOS. Clear it so Left/Right shortcuts control the chart
        # instead of trying to change the combo-box selection.
        self.view_range_combo.clearFocus()

        self.apply_view_range(custom_seconds)

        QTimer.singleShot(
            0,
            self.signal_window_chart.chart_view.setFocus,
        )

    def apply_view_range(
        self,
        visible_seconds: float,
    ):
        if self.signal_path is None:
            return

        total_seconds = self.get_total_duration()

        if total_seconds <= 0:
            return

        # Never request more time than the recording actually contains.
        visible_seconds = min(
            max(1.0, float(visible_seconds)),
            total_seconds,
        )

        axis = self.signal_window_chart.axis_x
        current_min = float(axis.min())
        current_max = float(axis.max())
        current_center = (current_min + current_max) / 2.0

        start_seconds = (
            current_center - visible_seconds / 2.0
        )
        end_seconds = (
            current_center + visible_seconds / 2.0
        )

        if start_seconds < 0:
            start_seconds = 0.0
            end_seconds = min(
                total_seconds,
                visible_seconds,
            )

        if end_seconds > total_seconds:
            end_seconds = total_seconds
            start_seconds = max(
                0.0,
                end_seconds - visible_seconds,
            )

        self.load_buffer(
            start_seconds,
            end_seconds,
            preserve_target=True,
        )

    # =============================================================
    # POPUP POSITION
    # =============================================================

    def show_find_all_peaks_popup(
        self
    ):
        popup = self.find_all_peaks_popup

        popup.adjustSize()

        center = self.mapToGlobal(
            self.rect().center()
        )

        x = (
            center.x()
            - popup.width() // 2
        )

        y = (
            center.y()
            - popup.height() // 2
        )

        popup.move(
            x,
            y,
        )

        popup.show()
        popup.raise_()

    # =============================================================
    # LOADING OVERLAY
    # =============================================================

    def position_loading_indicator(
        self
    ):
        if not hasattr(
            self,
            "loading_frame",
        ):
            return

        margin = 20

        x = (
            self.chart_frame.width()
            - self.loading_frame.width()
            - margin
        )

        self.loading_frame.move(
            max(
                margin,
                x,
            ),
            15,
        )

        self.loading_frame.raise_()

    def show_loading_indicator(
        self,
        message: str = "Loading data...",
    ):
        self.loading_jobs += 1

        self.loading_label.setText(
            message
        )

        self.position_loading_indicator()

        self.loading_frame.show()
        self.loading_frame.raise_()

    def hide_loading_indicator(
        self
    ):
        self.loading_jobs = max(
            0,
            self.loading_jobs - 1,
        )

        if self.loading_jobs == 0:
            self.loading_frame.hide()

    # =============================================================
    # SIGNAL PATH
    # =============================================================

    def set_signal_path(
        self,
        signal_path: Path,
    ):
        self.signal_path = signal_path

        self.signal_analyzer.signal_path = (
            signal_path
        )

        self.signal_analyzer.x = 0

        self.analysis_running = False
        self.analysis_progress = 0
        self.analysis_failed = False

        self.full_analysis_peak_count = (
            None
        )

        self.full_analysis_peak_times = np.array(
            [],
            dtype=np.float64,
        )

        self.stop_overview_loading()
        self.peak_overview.clear_peaks()
        self.peak_overview.set_visible_range(0.0, 0.0)

        self.cumulative_count_timer.stop()
        self.cumulative_count_running = False
        self.pending_cumulative_end_seconds = None
        self.stop_peak_loading_spinner()
        self.fast_peak_refresh_timer.stop()
        self.fast_peak_refresh_running = False
        self.fast_peak_refresh_last_count = -1

        self.view_range_combo.blockSignals(
            True
        )

        self.view_range_combo.setCurrentIndex(
            1
        )
        self.last_view_range_index = 1

        self.view_range_combo.blockSignals(
            False
        )

        self.find_all_peaks_button.setText(
            "Find all peaks"
        )

        self.find_all_peaks_popup.close()

        file_name = signal_path.stem

        if len(file_name) > 24:
            display_name = (
                file_name[:24]
                + "..."
            )
        else:
            display_name = file_name

        self.file_label.setText(
            display_name
        )

        self.file_label.setToolTip(
            signal_path.name
        )

        self.file_info_frame.setToolTip(
            signal_path.name
        )

        self.file_type_label.setText(
            signal_path.suffix.upper()
        )

        self.peaks_value_label.setText(
            "0"
        )

        self.status_value_label.setText(
            "Ready"
        )

        self.timeline_slider.setValue(
            0
        )

        is_npy = (
            signal_path.suffix.lower()
            == ".npy"
        )

        self.find_all_peaks_button.setEnabled(
            is_npy
        )

        if is_npy:
            total_duration = (
                self.get_total_duration()
            )

            self.peak_overview.set_duration(
                total_duration
            )

            self.signal_window_chart.set_signal_duration(
                total_duration
            )

            self.update_timeline_slider_range()

            self.current_window_signal_analyzer()

            # Start indexing the entire signal immediately in the
            # background so Peak overview fills automatically.
            self.start_background_peak_analysis()

    # =============================================================
    # DURATION
    # =============================================================

    def get_total_duration(
        self
    ) -> float:
        if self.signal_path is None:
            return 0.0

        return (
            self.signal_analyzer
            .get_duration_seconds(
                self.signal_path
            )
        )

    def update_timeline_slider_range(
        self
    ):
        total_seconds = (
            self.get_total_duration()
        )

        if total_seconds <= 0:
            return

        self.timeline_slider.setMaximum(
            int(
                total_seconds
                * 1000
            )
        )

        self.timeline_slider.setEnabled(
            True
        )

        self.slider_end_label.setText(
            self.format_time(
                total_seconds
            )
        )

    # =============================================================
    # BUFFER RANGE
    # =============================================================

    def calculate_buffer_range(
        self,
        visible_start: float,
        visible_end: float,
    ) -> tuple[float, float]:
        total_seconds = (
            self.get_total_duration()
        )

        visible_center = (
            visible_start
            + visible_end
        ) / 2.0

        visible_seconds = max(
            0.0,
            visible_end
            - visible_start,
        )

        # Load only a small margin around the visible range.
        # The previous 3x buffer made even a 2-minute view process
        # 6 minutes of 50 kHz data, which made the UI appear stuck.
        buffer_margin = min(
            30.0,
            max(5.0, visible_seconds * 0.10),
        )

        buffer_width = min(
            visible_seconds + 2.0 * buffer_margin,
            total_seconds,
        )

        buffer_start = (
            visible_center
            - buffer_width / 2.0
        )

        buffer_end = (
            buffer_start
            + buffer_width
        )

        if buffer_start < 0:
            buffer_start = 0.0

            buffer_end = min(
                total_seconds,
                buffer_width,
            )

        if buffer_end > total_seconds:
            buffer_end = total_seconds

            buffer_start = max(
                0.0,
                buffer_end
                - buffer_width,
            )

        return (
            buffer_start,
            buffer_end,
        )

    # =============================================================
    # LOAD BUFFER
    # =============================================================

    def load_buffer(
        self,
        visible_start: float,
        visible_end: float,
        preserve_target: bool,
    ):
        if self.signal_path is None:
            return

        buffer_start, buffer_end = (
            self.calculate_buffer_range(
                visible_start,
                visible_end,
            )
        )

        if preserve_target:
            self.signal_window_chart.preserve_visible_range(
                visible_start,
                visible_end,
            )

        start_sample = int(
            buffer_start
            * self.signal_analyzer.SAMPLE_RATE
        )

        end_sample = int(
            buffer_end
            * self.signal_analyzer.SAMPLE_RATE
        )

        if end_sample <= start_sample:
            return

        if not self.analysis_running:
            self.status_value_label.setText(
                "Loading..."
            )

        self.show_loading_indicator(
            "Loading data..."
        )

        visible_seconds = max(
            0.0,
            visible_end - visible_start,
        )

        # Views from 3 minutes upward use the lightweight display path.
        # Running the full-resolution processing chain already becomes
        # expensive at 3 minutes (about 9 million samples at 50 kHz).
        # Peak detection itself continues independently in the existing
        # background analysis/cache.
        if visible_seconds >= 180.0:
            loader = self.signal_analyzer.load_display_window_fast
            loading_message = "Loading overview..."
        else:
            loader = self.signal_analyzer.load_window
            loading_message = "Loading data..."

        self.loading_label.setText(
            loading_message
        )

        worker = Worker(
            loader,
            signal_path=self.signal_path,
            start_x=start_sample,
            end_x=end_sample,
            set_chart_axis_y=self.chart_set_axis_y,
            update_chart=self.chart_update_data,
            update_peaks=self.chart_update_peaks,
            update_position=False,
        )

        worker.signals.error.connect(
            self.buffer_error
        )

        worker.signals.finished.connect(
            self._buffer_loaded
        )

        self.threadpool.start(
            worker
        )

    @Slot()
    def _buffer_loaded(
        self
    ):
        self.signal_window_chart.buffer_request_pending = (
            False
        )

        self.hide_loading_indicator()

        if not self.analysis_running:
            self.status_value_label.setText(
                "Ready"
            )

        self.update_navigation_buttons()

    @Slot(tuple)
    def buffer_error(
        self,
        error_data,
    ):
        self.signal_window_chart.buffer_request_pending = (
            False
        )

        self.hide_loading_indicator()

        if not self.analysis_running:
            self.status_value_label.setText(
                "Error"
            )

        print(
            "Signal loading failed:",
            error_data,
        )

    # =============================================================
    # PAN BUFFER
    # =============================================================

    @Slot(float, float)
    def load_pan_buffer(
        self,
        visible_start: float,
        visible_end: float,
    ):
        self.load_buffer(
            visible_start,
            visible_end,
            preserve_target=False,
        )

    # =============================================================
    # INITIAL WINDOW
    # =============================================================

    @Slot()
    def current_window_signal_analyzer(
        self
    ):
        if self.signal_path is None:
            return

        total_seconds = (
            self.get_total_duration()
        )

        visible_seconds = min(
            self.get_selected_view_range(),
            total_seconds,
        )

        if visible_seconds <= 0:
            return

        self.load_buffer(
            0.0,
            visible_seconds,
            preserve_target=True,
        )

    # =============================================================
    # VISIBLE RANGE
    # =============================================================

    @Slot(float, float)
    def update_visible_range(
        self,
        start_seconds: float,
        end_seconds: float,
    ):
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

        self.peak_overview.set_visible_range(
            start_seconds,
            end_seconds,
        )

        # Peaks found means every detected peak from the beginning
        # of the signal up to the end of the currently visible range.
        self.update_cumulative_peak_count(
            end_seconds
        )

        if (
            not self.timeline_slider
            .isSliderDown()
        ):
            center_seconds = (
                start_seconds
                + end_seconds
            ) / 2.0

            self.timeline_slider.setValue(
                min(
                    int(
                        center_seconds
                        * 1000
                    ),
                    self.timeline_slider.maximum(),
                )
            )

        self.update_navigation_buttons()

    # =============================================================
    # MOVE VIEW
    # =============================================================

    def move_view_by_seconds(
        self,
        seconds: float,
    ):
        if self.signal_path is None:
            return

        axis = (
            self.signal_window_chart.axis_x
        )

        current_min = float(
            axis.min()
        )

        current_max = float(
            axis.max()
        )

        visible_width = (
            current_max
            - current_min
        )

        if visible_width <= 0:
            return

        total_seconds = (
            self.get_total_duration()
        )

        new_min = (
            current_min
            + seconds
        )

        new_max = (
            current_max
            + seconds
        )

        if new_min < 0:
            new_min = 0.0

            new_max = (
                visible_width
            )

        if new_max > total_seconds:
            new_max = total_seconds

            new_min = max(
                0.0,
                new_max
                - visible_width,
            )

        if (
            abs(
                new_min
                - current_min
            ) < 0.0001
            and abs(
                new_max
                - current_max
            ) < 0.0001
        ):
            return

        # Moving the visible axis directly is much lighter than
        # re-running load_window for every keyboard press. The chart
        # requests a new data buffer only when the visible range gets
        # close to (or moves beyond) the currently loaded data.
        self.signal_window_chart.pan_by_seconds(
            seconds,
            request_buffer=True,
        )

    # =============================================================
    # KEYBOARD
    # =============================================================

    @Slot()
    def move_view_left(
        self
    ):
        # Match the Previous window button exactly: move one full
        # currently visible window to the left.
        self.previous_window_signal_analyzer()

    @Slot()
    def move_view_right(
        self
    ):
        # Match the Next window button exactly: move one full
        # currently visible window to the right.
        self.next_window_signal_analyzer()

    @Slot()
    def move_view_left_fast(
        self
    ):
        self.move_view_by_seconds(
            -20.0
        )

    @Slot()
    def move_view_right_fast(
        self
    ):
        self.move_view_by_seconds(
            20.0
        )

    # =============================================================
    # PREVIOUS / NEXT
    # =============================================================

    @Slot()
    def previous_window_signal_analyzer(
        self
    ):
        axis = (
            self.signal_window_chart.axis_x
        )

        width = (
            float(
                axis.max()
            )
            - float(
                axis.min()
            )
        )

        if width > 0:
            self.move_view_by_seconds(
                -width
            )

    @Slot()
    def next_window_signal_analyzer(
        self
    ):
        axis = (
            self.signal_window_chart.axis_x
        )

        width = (
            float(
                axis.max()
            )
            - float(
                axis.min()
            )
        )

        if width > 0:
            self.move_view_by_seconds(
                width
            )

    # =============================================================
    # NAVIGATION
    # =============================================================

    def update_navigation_buttons(
        self
    ):
        if self.signal_path is None:
            self.previous_window_button.setEnabled(
                False
            )

            self.next_window_button.setEnabled(
                False
            )

            return

        current_min = float(
            self.signal_window_chart
            .axis_x
            .min()
        )

        current_max = float(
            self.signal_window_chart
            .axis_x
            .max()
        )

        total_seconds = (
            self.get_total_duration()
        )

        self.previous_window_button.setEnabled(
            current_min > 0.001
        )

        self.next_window_button.setEnabled(
            current_max
            < total_seconds - 0.001
        )

    @Slot(float)
    def jump_to_overview_time(
        self,
        center_seconds: float,
    ):
        if self.signal_path is None:
            return

        total_seconds = self.get_total_duration()
        visible_width = min(
            self.get_selected_view_range(),
            total_seconds,
        )

        if visible_width <= 0:
            return

        center_seconds = min(
            max(0.0, float(center_seconds)),
            total_seconds,
        )

        start_seconds = max(
            0.0,
            center_seconds - visible_width / 2.0,
        )
        end_seconds = start_seconds + visible_width

        if end_seconds > total_seconds:
            end_seconds = total_seconds
            start_seconds = max(
                0.0,
                end_seconds - visible_width,
            )

        self.load_buffer(
            start_seconds,
            end_seconds,
            preserve_target=True,
        )

    # =============================================================
    # SLIDER
    # =============================================================

    @Slot()
    def show_slider_time(
        self
    ):
        self.slider_time_label.show()

        self.update_slider_time(
            self.timeline_slider.value()
        )

    @Slot(int)
    def update_slider_time(
        self,
        value: int,
    ):
        seconds = (
            value
            / 1000.0
        )

        self.slider_time_label.setText(
            self.format_time(
                seconds
            )
        )

        slider_width = (
            self.timeline_slider.width()
        )

        slider_minimum = (
            self.timeline_slider.minimum()
        )

        slider_maximum = (
            self.timeline_slider.maximum()
        )

        if slider_maximum <= slider_minimum:
            return

        handle_width = 16

        usable_width = max(
            1,
            slider_width
            - handle_width,
        )

        ratio = (
            value
            - slider_minimum
        ) / (
            slider_maximum
            - slider_minimum
        )

        handle_x = (
            handle_width / 2
            + ratio
            * usable_width
        )

        slider_position = (
            self.timeline_slider.mapTo(
                self.chart_frame,
                self.timeline_slider
                .rect()
                .topLeft(),
            )
        )

        label_x = int(
            slider_position.x()
            + handle_x
            - self.slider_time_label.width()
            / 2
        )

        label_y = (
            slider_position.y()
            - self.slider_time_label.height()
            - 8
        )

        maximum_x = (
            self.chart_frame.width()
            - self.slider_time_label.width()
            - 5
        )

        label_x = max(
            5,
            min(
                label_x,
                maximum_x,
            ),
        )

        self.slider_time_label.move(
            label_x,
            label_y,
        )

        self.slider_time_label.raise_()

    @Slot()
    def hide_slider_time(
        self
    ):
        self.slider_time_label.hide()

        self.timeline_slider_released()

    @Slot()
    def timeline_slider_released(
        self
    ):
        if self.signal_path is None:
            return

        center_seconds = (
            self.timeline_slider.value()
            / 1000.0
        )

        visible_width = (
            self.get_selected_view_range()
        )

        total_seconds = (
            self.get_total_duration()
        )

        visible_width = min(
            visible_width,
            total_seconds,
        )

        start_seconds = max(
            0.0,
            center_seconds
            - visible_width / 2.0,
        )

        end_seconds = (
            start_seconds
            + visible_width
        )

        if end_seconds > total_seconds:
            end_seconds = total_seconds

            start_seconds = max(
                0.0,
                end_seconds
                - visible_width,
            )

        self.load_buffer(
            start_seconds,
            end_seconds,
            preserve_target=True,
        )

    # =============================================================
    # BACKGROUND PEAK INDEXING
    # =============================================================

    def start_overview_loading(self):
        self.peak_overview.start_analysis()
        self.status_value_label.setText("Loading... 0%")

    def stop_overview_loading(self):
        self.peak_overview.stop_analysis()

    def start_background_peak_analysis(
        self
    ):
        """
        Start the same full-file peak analysis automatically when an
        NPY signal is opened, but do not open the results popup.
        """
        if self.signal_path is None:
            return

        if self.analysis_running:
            return

        if self.full_analysis_peak_count is not None:
            return

        self.analysis_running = True
        self.analysis_progress = 0
        self.analysis_failed = False
        self.start_overview_loading()

        self.find_all_peaks_button.setText(
            "Finding peaks..."
        )

        worker = Worker(
            self.signal_analyzer.run_full_analysis,
            signal_path=self.signal_path,
        )

        worker.signals.progress.connect(
            self.update_full_analysis_progress
        )

        worker.signals.result.connect(
            self.full_analysis_result
        )

        worker.signals.error.connect(
            self.full_analysis_error
        )

        worker.signals.finished.connect(
            self.full_analysis_finished
        )

        self.threadpool.start(
            worker
        )

    # =============================================================
    # FIND / VIEW ALL PEAKS
    # =============================================================

    @Slot()
    def find_all_peaks(
        self
    ):
        if self.signal_path is None:
            return

        if (
            self.full_analysis_peak_count
            is not None
        ):
            self.find_all_peaks_popup.show_result(
                self.full_analysis_peak_count
            )

            self.show_find_all_peaks_popup()

            return

        if self.analysis_running:
            self.find_all_peaks_popup.show_running(
                self.analysis_progress
            )

            self.show_find_all_peaks_popup()

            return

        self.analysis_running = True
        self.analysis_progress = 0
        self.analysis_failed = False
        self.start_overview_loading()

        self.find_all_peaks_button.setText(
            "Finding peaks..."
        )

        self.find_all_peaks_popup.show_running(
            0
        )

        self.show_find_all_peaks_popup()

        worker = Worker(
            self.signal_analyzer.run_full_analysis,
            signal_path=self.signal_path,
        )

        worker.signals.progress.connect(
            self.update_full_analysis_progress
        )

        worker.signals.result.connect(
            self.full_analysis_result
        )

        worker.signals.error.connect(
            self.full_analysis_error
        )

        worker.signals.finished.connect(
            self.full_analysis_finished
        )

        self.threadpool.start(
            worker
        )

    @Slot(int)
    def update_full_analysis_progress(
        self,
        progress: int,
    ):
        if not self.analysis_running:
            return

        self.analysis_progress = max(
            0,
            min(
                100,
                int(progress),
            ),
        )

        self.find_all_peaks_popup.set_progress(
            self.analysis_progress
        )
        self.peak_overview.set_analysis_progress(self.analysis_progress)
        self.status_value_label.setText(f"Loading... {self.analysis_progress}%")

        # Full-file analysis stores each completed 60-second window
        # in SignalAnalyzer's cache. Refresh the overview immediately
        # so it fills from left to right while analysis is running.
        if self.signal_path is not None:
            self.peak_overview.set_peak_times(
                self.signal_analyzer.get_cached_peak_times(
                    self.signal_path
                )
            )
            self.schedule_visible_fast_view_peak_refresh()

    # =============================================================
    # LIVE PEAK REFRESH FOR WIDE / FAST DISPLAY VIEWS
    # =============================================================

    def schedule_visible_fast_view_peak_refresh(
        self
    ):
        if self.signal_path is None:
            return

        axis = self.signal_window_chart.axis_x
        visible_start = float(axis.min())
        visible_end = float(axis.max())
        visible_seconds = max(0.0, visible_end - visible_start)

        # Only 3-minute and wider views use the fast display path.
        if visible_seconds < 180.0:
            self.fast_peak_refresh_last_count = -1
            return

        cached_peak_times = (
            self.signal_analyzer.get_cached_peak_times(
                self.signal_path
            )
        )

        if cached_peak_times.size == 0:
            visible_peak_count = 0
        else:
            visible_peak_count = int(
                np.count_nonzero(
                    (cached_peak_times >= visible_start)
                    & (cached_peak_times <= visible_end)
                )
            )

        if (
            visible_peak_count
            == self.fast_peak_refresh_last_count
        ):
            return

        self.fast_peak_refresh_last_count = visible_peak_count
        self.fast_peak_refresh_timer.start()

    @Slot()
    def refresh_visible_fast_view_peaks(
        self
    ):
        if (
            self.signal_path is None
            or self.fast_peak_refresh_running
        ):
            return

        axis = self.signal_window_chart.axis_x
        visible_start = float(axis.min())
        visible_end = float(axis.max())
        visible_seconds = max(0.0, visible_end - visible_start)

        if visible_seconds < 180.0:
            return

        buffer_start, buffer_end = (
            self.calculate_buffer_range(
                visible_start,
                visible_end,
            )
        )

        start_sample = int(
            buffer_start * self.signal_analyzer.SAMPLE_RATE
        )
        end_sample = int(
            buffer_end * self.signal_analyzer.SAMPLE_RATE
        )

        if end_sample <= start_sample:
            return

        # Keep the exact user view in place while the lightweight
        # display data is rebuilt with the newly cached peak samples.
        self.signal_window_chart.preserve_visible_range(
            visible_start,
            visible_end,
        )

        self.fast_peak_refresh_running = True

        worker = Worker(
            self.signal_analyzer.load_display_window_fast,
            signal_path=self.signal_path,
            start_x=start_sample,
            end_x=end_sample,
            set_chart_axis_y=self.chart_set_axis_y,
            update_chart=self.chart_update_data,
            update_peaks=self.chart_update_peaks,
            update_position=False,
        )

        worker.signals.finished.connect(
            self.fast_peak_refresh_finished
        )
        worker.signals.error.connect(
            self.fast_peak_refresh_error
        )

        self.threadpool.start(worker)

    @Slot()
    def fast_peak_refresh_finished(
        self
    ):
        self.fast_peak_refresh_running = False

        # If additional cache windows completed while this refresh was
        # running, schedule one more coalesced update.
        self.schedule_visible_fast_view_peak_refresh()

    @Slot(tuple)
    def fast_peak_refresh_error(
        self,
        error_data,
    ):
        self.fast_peak_refresh_running = False
        print(
            "Fast peak refresh failed:",
            error_data,
        )

    @Slot(object)
    def full_analysis_result(
        self,
        results,
    ):
        if not isinstance(
            results,
            dict,
        ):
            self.analysis_failed = True

            self.find_all_peaks_popup.show_error(
                "Invalid analysis result"
            )

            return

        status = results.get(
            "status",
            "Analysis completed",
        )

        if status == "Analysis stopped":
            self.analysis_failed = True

            self.find_all_peaks_popup.show_error(
                "Analysis stopped"
            )

            return

        total_peaks = int(
            results.get(
                "total_peaks",
                0,
            )
        )

        self.full_analysis_peak_count = (
            total_peaks
        )

        self.full_analysis_peak_times = np.sort(
            np.asarray(
                results.get(
                    "peak_times",
                    [],
                ),
                dtype=np.float64,
            )
        )

        self.peak_overview.set_peak_times(
            self.full_analysis_peak_times
        )
        self.schedule_visible_fast_view_peak_refresh()

        self.update_cumulative_peak_count(
            float(
                self.signal_window_chart.axis_x.max()
            )
        )

        self.find_all_peaks_button.setText(
            "View all peaks"
        )

        self.find_all_peaks_popup.show_result(
            total_peaks
        )

    @Slot(tuple)
    def full_analysis_error(
        self,
        error_data,
    ):
        self.analysis_failed = True
        self.stop_overview_loading()

        self.full_analysis_peak_count = (
            None
        )

        self.full_analysis_peak_times = np.array(
            [],
            dtype=np.float64,
        )

        self.find_all_peaks_button.setText(
            "Find all peaks"
        )

        self.status_value_label.setText(
            "Error"
        )

        self.find_all_peaks_popup.show_error(
            "Analysis failed"
        )

        print(
            "Signal analysis failed:",
            error_data,
        )

    @Slot()
    def full_analysis_finished(
        self
    ):
        self.stop_overview_loading()
        self.analysis_running = False

        if self.analysis_failed:
            self.find_all_peaks_button.setText(
                "Find all peaks"
            )
            self.status_value_label.setText("Error")

            return

        self.analysis_progress = 100

        self.status_value_label.setText(
            "Ready"
        )

        if (
            self.full_analysis_peak_count
            is not None
        ):
            self.find_all_peaks_button.setText(
                "View all peaks"
            )

    # =============================================================
    # STOP ANALYSIS
    # =============================================================

    def stop_signal_analyser(
        self
    ):
        self.signal_analyzer.stop()

    # =============================================================
    # PEAK LOADING SPINNER
    # =============================================================

    def start_peak_loading_spinner(
        self
    ):
        if self.peak_loading_active:
            return

        self.peak_loading_active = True
        self.peak_loading_frame_index = 0
        self.update_peak_loading_spinner()
        self.peak_loading_timer.start()

    def update_peak_loading_spinner(
        self
    ):
        if not self.peak_loading_active:
            return

        frame = self.peak_loading_frames[
            self.peak_loading_frame_index
        ]

        self.peaks_value_label.setText(
            f"Loading {frame}"
        )

        self.peak_loading_frame_index = (
            self.peak_loading_frame_index + 1
        ) % len(self.peak_loading_frames)

    def stop_peak_loading_spinner(
        self
    ):
        self.peak_loading_timer.stop()
        self.peak_loading_active = False

    # =============================================================
    # CUMULATIVE PEAK COUNT
    # =============================================================

    def get_peak_number_at_time(
        self,
        time_seconds: float,
    ) -> int | None:
        if self.signal_path is None:
            return None

        return self.signal_analyzer.get_cached_peak_count_until(
            self.signal_path,
            float(time_seconds),
        )

    def update_cumulative_peak_count(
        self,
        end_seconds: float,
    ):
        end_seconds = max(
            0.0,
            float(end_seconds),
        )

        # Reuse cached full-analysis peak times when available.
        if (
            self.full_analysis_peak_count
            is not None
        ):
            if self.full_analysis_peak_times.size == 0:
                self.peaks_value_label.setText(
                    "0"
                )
                return

            peak_count = int(
                np.searchsorted(
                    self.full_analysis_peak_times,
                    end_seconds,
                    side="right",
                )
            )

            self.stop_peak_loading_spinner()
            self.peaks_value_label.setText(
                str(peak_count)
            )
            return

        # If all required 60-second windows are already cached in
        # SignalAnalyzer, update immediately without starting a worker.
        cached_count = self.signal_analyzer.get_cached_peak_count_until(
            self.signal_path,
            end_seconds,
        )

        if cached_count is not None:
            self.stop_peak_loading_spinner()
            self.peaks_value_label.setText(
                str(cached_count)
            )

            self.peak_overview.set_peak_times(
                self.signal_analyzer.get_cached_peak_times(
                    self.signal_path
                )
            )
            return

        # Otherwise calculate only the missing fixed windows in the
        # background. The short debounce avoids starting workers for
        # every mouse pixel while still keeping the card responsive.
        self.pending_cumulative_end_seconds = (
            end_seconds
        )

        self.cumulative_count_timer.start()

    @Slot()
    def start_cumulative_peak_count(
        self
    ):
        if self.signal_path is None:
            return

        if self.full_analysis_peak_count is not None:
            self.update_cumulative_peak_count(
                float(
                    self.signal_window_chart
                    .axis_x
                    .max()
                )
            )
            return

        if self.cumulative_count_running:
            return

        if self.pending_cumulative_end_seconds is None:
            return

        end_seconds = float(
            self.pending_cumulative_end_seconds
        )

        self.pending_cumulative_end_seconds = None
        self.cumulative_count_running = True
        self.start_peak_loading_spinner()

        worker = Worker(
            self.signal_analyzer.count_peaks_until,
            signal_path=self.signal_path,
            end_seconds=end_seconds,
        )

        worker.signals.result.connect(
            self.cumulative_peak_count_result
        )

        worker.signals.error.connect(
            self.cumulative_peak_count_error
        )

        worker.signals.finished.connect(
            self.cumulative_peak_count_finished
        )

        self.threadpool.start(
            worker
        )

    @Slot(object)
    def cumulative_peak_count_result(
        self,
        result,
    ):
        if not isinstance(
            result,
            dict,
        ):
            return

        result_end = float(
            result.get(
                "end_seconds",
                -1.0,
            )
        )

        peak_count = int(
            result.get(
                "peak_count",
                0,
            )
        )

        self.peak_overview.set_peak_times(
            self.signal_analyzer.get_cached_peak_times(
                self.signal_path
            )
        )

        current_end = float(
            self.signal_window_chart
            .axis_x
            .max()
        )

        # Only show this result if it still belongs to the current
        # graph position. An older worker must not overwrite a newer
        # requested position.
        if abs(
            result_end
            - current_end
        ) <= 0.05:
            self.stop_peak_loading_spinner()
            self.peaks_value_label.setText(
                str(peak_count)
            )


    @Slot(tuple)
    def cumulative_peak_count_error(
        self,
        error_data,
    ):
        self.stop_peak_loading_spinner()

        print(
            "Cumulative peak count failed:",
            error_data,
        )

    @Slot()
    def cumulative_peak_count_finished(
        self
    ):
        self.cumulative_count_running = False

        # If the user moved while the previous calculation was
        # running, immediately calculate the newest requested end.
        if (
            self.pending_cumulative_end_seconds
            is not None
            and self.full_analysis_peak_count
            is None
        ):
            self.cumulative_count_timer.start()
            return

        self.stop_peak_loading_spinner()

    # =============================================================
    # TIME FORMAT
    # =============================================================

    def format_time(
        self,
        seconds: float,
    ) -> str:
        seconds = max(
            0,
            int(seconds),
        )

        hours = (
            seconds // 3600
        )

        minutes = (
            seconds % 3600
        ) // 60

        seconds = (
            seconds % 60
        )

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