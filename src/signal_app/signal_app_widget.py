from pathlib import Path

import numpy as np

from PySide6.QtCore import (
    Qt,
    QThreadPool,
    Signal,
    Slot,
)

from PySide6.QtGui import (
    QKeySequence,
    QShortcut,
)

from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from signal_app.signal_analyzer import SignalAnalyzer
from signal_app.signal_window_chart_widget import SignalWindowChartWidget
from signal_app.worker import Worker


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

        # Popup closes automatically when clicking outside it.
        self.setWindowFlags(
            Qt.Popup
            | Qt.FramelessWindowHint
        )

        self.setAttribute(
            Qt.WA_DeleteOnClose,
            False,
        )

        # Make the real dialog transparent.
        # The rounded QFrame below is the visible popup.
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

    # ============================================================
    # RUNNING STATE
    # ============================================================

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

    # ============================================================
    # UPDATE PROGRESS
    # ============================================================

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

    # ============================================================
    # COMPLETED RESULT
    # ============================================================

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

    # ============================================================
    # ERROR
    # ============================================================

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

    DEFAULT_VISIBLE_SECONDS = 20.0
    BUFFER_SECONDS = 60.0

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
        # TITLE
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
            15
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

        self.signal_window_chart.setSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Expanding,
        )

        self.chart_layout.addWidget(
            self.signal_window_chart
        )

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
        # SLIDER TIME BUBBLE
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

        # ---------------------------------------------------------
        # POPUP
        # ---------------------------------------------------------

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

        self.signal_window_chart.visible_peak_count_changed.connect(
            self.set_peak_count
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
            self.peaks_value_label = (
                value_label
            )

        elif title == "Current range":
            self.range_value_label = (
                value_label
            )

        elif title == "Status":
            self.status_value_label = (
                value_label
            )

        return frame

    # =============================================================
    # POPUP POSITION
    # =============================================================

    def show_find_all_peaks_popup(
        self
    ):
        popup = (
            self.find_all_peaks_popup
        )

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

        # New file -> clear old full-analysis result.
        self.analysis_running = False
        self.analysis_progress = 0
        self.analysis_failed = False

        self.full_analysis_peak_count = (
            None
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

            self.signal_window_chart.set_signal_duration(
                total_duration
            )

            self.update_timeline_slider_range()

            self.current_window_signal_analyzer()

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

        buffer_width = min(
            self.BUFFER_SECONDS,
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
            buffer_end = (
                total_seconds
            )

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

        worker = Worker(
            self.signal_analyzer.load_window,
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

        visible_end = min(
            self.DEFAULT_VISIBLE_SECONDS,
            total_seconds,
        )

        if visible_end <= 0:
            return

        self.load_buffer(
            0.0,
            visible_end,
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

        self.load_buffer(
            new_min,
            new_max,
            preserve_target=True,
        )

    # =============================================================
    # KEYBOARD
    # =============================================================

    @Slot()
    def move_view_left(
        self
    ):
        self.move_view_by_seconds(
            -5.0
        )

    @Slot()
    def move_view_right(
        self
    ):
        self.move_view_by_seconds(
            5.0
        )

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
            self.DEFAULT_VISIBLE_SECONDS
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

        total_seconds = (
            self.get_total_duration()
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
    # FIND / VIEW ALL PEAKS
    # =============================================================

    @Slot()
    def find_all_peaks(
        self
    ):
        if self.signal_path is None:
            return

        # ---------------------------------------------------------
        # RESULT ALREADY EXISTS
        # ---------------------------------------------------------

        if (
            self.full_analysis_peak_count
            is not None
        ):
            self.find_all_peaks_popup.show_result(
                self.full_analysis_peak_count
            )

            self.show_find_all_peaks_popup()

            return

        # ---------------------------------------------------------
        # ANALYSIS CURRENTLY RUNNING
        # ---------------------------------------------------------

        if self.analysis_running:
            self.find_all_peaks_popup.show_running(
                self.analysis_progress
            )

            self.show_find_all_peaks_popup()

            return

        # ---------------------------------------------------------
        # START NEW FULL ANALYSIS
        # ---------------------------------------------------------

        self.analysis_running = True

        self.analysis_progress = 0

        self.analysis_failed = False

        self.find_all_peaks_button.setText(
            "Finding peaks..."
        )

        self.status_value_label.setText(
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

    # =============================================================
    # FULL ANALYSIS PROGRESS
    # =============================================================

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

    # =============================================================
    # FULL ANALYSIS RESULT
    # =============================================================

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

        self.find_all_peaks_button.setText(
            "View all peaks"
        )

        self.find_all_peaks_popup.show_result(
            total_peaks
        )

    # =============================================================
    # FULL ANALYSIS ERROR
    # =============================================================

    @Slot(tuple)
    def full_analysis_error(
        self,
        error_data,
    ):
        self.analysis_failed = True

        self.full_analysis_peak_count = (
            None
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

    # =============================================================
    # FULL ANALYSIS FINISHED
    # =============================================================

    @Slot()
    def full_analysis_finished(
        self
    ):
        self.analysis_running = False

        if self.analysis_failed:
            self.find_all_peaks_button.setText(
                "Find all peaks"
            )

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
        # No visible Stop button.
        # MainWindow can still stop processing when closing the app.
        self.signal_analyzer.stop()

    # =============================================================
    # VISIBLE PEAK COUNT
    # =============================================================

    @Slot(int)
    @Slot(object)
    def set_peak_count(
        self,
        peak_count,
    ):
        if peak_count is None:
            return

        self.peaks_value_label.setText(
            str(
                int(peak_count)
            )
        )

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