import logging
import time

import numpy as np

from PySide6.QtCharts import (
    QChart,
    QChartView,
    QLineSeries,
    QScatterSeries,
    QValueAxis,
)

from PySide6.QtCore import (
    Qt,
    Signal,
    Slot,
)

from PySide6.QtGui import (
    QColor,
    QCursor,
    QPainter,
)

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QWidget,
)


logger = logging.getLogger(__name__)


class PannableChartView(QChartView):
    def __init__(
        self,
        chart: QChart,
        owner,
    ):
        super().__init__(
            chart
        )

        self.owner = owner

        self.dragging = False
        self.last_mouse_x = 0.0

        self.setRenderHint(
            QPainter.Antialiasing
        )

        self.setMouseTracking(
            True
        )

        # QChartView is based on QGraphicsView.
        # The actual mouse surface is the viewport.
        self.viewport().setCursor(
            Qt.OpenHandCursor
        )

    # =============================================================
    # MOUSE PRESS
    # =============================================================

    def mousePressEvent(
        self,
        event,
    ):
        if (
            event.button()
            == Qt.LeftButton
        ):
            self.dragging = True

            self.last_mouse_x = (
                event.position().x()
            )

            self.viewport().setCursor(
                Qt.ClosedHandCursor
            )

            event.accept()

            return

        super().mousePressEvent(
            event
        )

    # =============================================================
    # MOUSE MOVE
    # =============================================================

    def mouseMoveEvent(
        self,
        event,
    ):
        if not self.dragging:
            super().mouseMoveEvent(
                event
            )

            return

        current_mouse_x = (
            event.position().x()
        )

        pixel_delta = (
            current_mouse_x
            - self.last_mouse_x
        )

        self.last_mouse_x = (
            current_mouse_x
        )

        plot_width = (
            self.chart()
            .plotArea()
            .width()
        )

        if plot_width <= 0:
            return

        visible_width = (
            float(
                self.owner.axis_x.max()
            )
            - float(
                self.owner.axis_x.min()
            )
        )

        if visible_width <= 0:
            return

        seconds_per_pixel = (
            visible_width
            / plot_width
        )

        seconds_delta = (
            -pixel_delta
            * seconds_per_pixel
        )

        self.owner.pan_by_seconds(
            seconds_delta
        )

        event.accept()

    # =============================================================
    # MOUSE RELEASE
    # =============================================================

    def mouseReleaseEvent(
        self,
        event,
    ):
        if (
            event.button()
            == Qt.LeftButton
            and self.dragging
        ):
            self.dragging = False

            self.viewport().setCursor(
                Qt.OpenHandCursor
            )

            self.owner.request_current_range()

            event.accept()

            return

        super().mouseReleaseEvent(
            event
        )

    # =============================================================
    # LEAVE VIEW
    # =============================================================

    def leaveEvent(
        self,
        event,
    ):
        if not self.dragging:
            self.viewport().setCursor(
                Qt.OpenHandCursor
            )

        super().leaveEvent(
            event
        )


class SignalWindowChartWidget(QWidget):
    visible_range_changed = Signal(
        float,
        float,
    )

    buffer_load_requested = Signal(
        float,
        float,
    )

    visible_peak_count_changed = Signal(
        int
    )

    def __init__(
        self
    ):
        super().__init__()

        # ---------------------------------------------------------
        # SETTINGS
        # ---------------------------------------------------------

        self.minimum_y_range = 150.0

        # Request a new buffer when the visible range gets
        # this close to the loaded buffer edge.
        self.buffer_prefetch_margin = 5.0

        # ---------------------------------------------------------
        # BUFFER STATE
        # ---------------------------------------------------------

        self.loaded_min_x = 0.0
        self.loaded_max_x = 0.0

        self.signal_duration = 0.0

        self.buffer_request_pending = False

        self.preserved_visible_range: (
            tuple[float, float]
            | None
        ) = None

        # ---------------------------------------------------------
        # PEAK STATE
        # ---------------------------------------------------------

        self.all_peak_x = np.array(
            [],
            dtype=np.float64,
        )

        self.all_peak_y = np.array(
            [],
            dtype=np.float64,
        )

        self.peak_number_provider = None

        # ---------------------------------------------------------
        # CHART
        # ---------------------------------------------------------

        self.chart = QChart()

        self.chart.setAnimationOptions(
            QChart.NoAnimation
        )

        # ---------------------------------------------------------
        # SIGNAL SERIES
        # ---------------------------------------------------------

        self.series = QLineSeries()

        self.series.setName(
            "Amplitude"
        )

        self.chart.addSeries(
            self.series
        )

        # ---------------------------------------------------------
        # PEAK SERIES
        # ---------------------------------------------------------

        self.peak_series = (
            QScatterSeries()
        )

        self.peak_series.setName(
            "Detected peaks"
        )

        self.peak_series.setMarkerShape(
            QScatterSeries.MarkerShapeCircle
        )

        self.peak_series.setMarkerSize(
            8.0
        )

        self.peak_series.setColor(
            QColor(
                "#E53935"
            )
        )

        self.peak_series.setBorderColor(
            QColor(
                "#B71C1C"
            )
        )

        self.chart.addSeries(
            self.peak_series
        )

        self.peak_series.hovered.connect(
            self.show_peak_tooltip
        )

        # ---------------------------------------------------------
        # X AXIS
        # ---------------------------------------------------------

        self.axis_x = QValueAxis()

        self.axis_x.setTickCount(
            10
        )

        self.axis_x.setLabelFormat(
            "%.0f"
        )

        self.axis_x.setTitleText(
            "Time (s)"
        )

        self.chart.addAxis(
            self.axis_x,
            Qt.AlignBottom,
        )

        self.series.attachAxis(
            self.axis_x
        )

        self.peak_series.attachAxis(
            self.axis_x
        )

        # ---------------------------------------------------------
        # Y AXIS
        # ---------------------------------------------------------

        self.axis_y = QValueAxis()

        self.axis_y.setTickCount(
            8
        )

        self.axis_y.setLabelFormat(
            "%.0f"
        )

        self.axis_y.setTitleText(
            "Amplitude"
        )

        self.chart.addAxis(
            self.axis_y,
            Qt.AlignLeft,
        )

        self.series.attachAxis(
            self.axis_y
        )

        self.peak_series.attachAxis(
            self.axis_y
        )

        # ---------------------------------------------------------
        # INITIAL RANGE
        # ---------------------------------------------------------

        self.axis_x.setRange(
            0.0,
            20.0,
        )

        self.axis_y.setRange(
            -75.0,
            75.0,
        )

        # ---------------------------------------------------------
        # VIEW
        # ---------------------------------------------------------

        self.chart_view = (
            PannableChartView(
                self.chart,
                self,
            )
        )

        self.chart_view.setSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Expanding,
        )

        # ---------------------------------------------------------
        # LAYOUT
        # ---------------------------------------------------------

        self.main_layout = QHBoxLayout(
            self
        )

        self.main_layout.setContentsMargins(
            0,
            0,
            0,
            0,
        )

        self.main_layout.addWidget(
            self.chart_view
        )

        # Custom peak tooltip. A normal QToolTip has a platform-defined
        # timeout, so this QLabel stays visible for the whole hover.
        self.peak_tooltip = QLabel(
            self.chart_view.viewport()
        )
        self.peak_tooltip.setAttribute(
            Qt.WA_TransparentForMouseEvents,
            True,
        )
        self.peak_tooltip.setStyleSheet(
            """
            QLabel {
                background-color: #F4FAFB;
                color: #17363D;
                border: 1px solid #07576D;
                border-radius: 8px;
                padding: 7px 10px;
                font-size: 12px;
            }
            """
        )
        self.peak_tooltip.hide()

    # =============================================================
    # PEAK TOOLTIP
    # =============================================================

    def set_peak_number_provider(
        self,
        provider,
    ):
        self.peak_number_provider = provider

    def show_peak_tooltip(
        self,
        point,
        state: bool,
    ):
        if not state:
            self.peak_tooltip.hide()
            return

        time_seconds = int(round(point.x()))
        amplitude = int(round(point.y()))

        peak_number = None

        if self.peak_number_provider is not None:
            try:
                peak_number = self.peak_number_provider(
                    float(point.x())
                )
            except Exception:
                peak_number = None

        peak_title = (
            f"Peak {peak_number}"
            if peak_number is not None
            else "Peak"
        )

        self.peak_tooltip.setText(
            f"{peak_title}\n"
            f"Time: {time_seconds} s\n"
            f"Amplitude: {amplitude}"
        )
        self.peak_tooltip.adjustSize()

        viewport = self.chart_view.viewport()
        cursor_pos = viewport.mapFromGlobal(
            QCursor.pos()
        )

        x = cursor_pos.x() + 14
        y = cursor_pos.y() + 14

        # Keep the tooltip inside the chart viewport.
        max_x = max(
            0,
            viewport.width()
            - self.peak_tooltip.width()
            - 4,
        )
        max_y = max(
            0,
            viewport.height()
            - self.peak_tooltip.height()
            - 4,
        )

        x = max(4, min(x, max_x))
        y = max(4, min(y, max_y))

        self.peak_tooltip.move(x, y)
        self.peak_tooltip.raise_()
        self.peak_tooltip.show()

    # =============================================================
    # SIGNAL DURATION
    # =============================================================

    def set_signal_duration(
        self,
        duration: float,
    ):
        self.signal_duration = max(
            0.0,
            float(duration),
        )

    # =============================================================
    # Y AXIS
    # =============================================================

    @Slot(float, float)
    def set_axis_y(
        self,
        min_y: float,
        max_y: float,
    ):
        if (
            not np.isfinite(min_y)
            or not np.isfinite(max_y)
        ):
            return

        current_range = (
            max_y
            - min_y
        )

        if current_range <= 0:
            center = min_y

            min_y = (
                center
                - self.minimum_y_range / 2
            )

            max_y = (
                center
                + self.minimum_y_range / 2
            )

        elif (
            current_range
            < self.minimum_y_range
        ):
            center = (
                min_y
                + max_y
            ) / 2.0

            half_range = (
                self.minimum_y_range
                / 2.0
            )

            min_y = (
                center
                - half_range
            )

            max_y = (
                center
                + half_range
            )

        else:
            padding = (
                current_range
                * 0.05
            )

            min_y -= padding
            max_y += padding

        self.axis_y.setRange(
            float(min_y),
            float(max_y),
        )

    # =============================================================
    # SIGNAL BUFFER
    # =============================================================

    @Slot(
        np.ndarray,
        np.ndarray,
    )
    def replace_array(
        self,
        x: np.ndarray,
        y: np.ndarray,
    ):
        start_time = time.time()

        if (
            x.size == 0
            or y.size == 0
        ):
            return

        current_visible_min = float(
            self.axis_x.min()
        )

        current_visible_max = float(
            self.axis_x.max()
        )

        current_visible_width = (
            current_visible_max
            - current_visible_min
        )

        if (
            x.dtype != np.float64
            or x.base is not None
        ):
            x = (
                x.astype(
                    np.float64
                )
                .copy()
            )

        if (
            y.dtype != np.float64
            or y.base is not None
        ):
            y = (
                y.astype(
                    np.float64
                )
                .copy()
            )

        self.series.replaceNp(
            x,
            y,
        )

        self.loaded_min_x = float(
            np.min(x)
        )

        self.loaded_max_x = float(
            np.max(x)
        )

        self.buffer_request_pending = False

        # Clear old peak data until new peak data for this
        # buffer arrives.
        self.all_peak_x = np.array(
            [],
            dtype=np.float64,
        )

        self.all_peak_y = np.array(
            [],
            dtype=np.float64,
        )

        self.peak_series.clear()

        # ---------------------------------------------------------
        # SELECT VISIBLE RANGE
        # ---------------------------------------------------------

        if (
            self.preserved_visible_range
            is not None
        ):
            visible_min, visible_max = (
                self.preserved_visible_range
            )

            self.preserved_visible_range = (
                None
            )

        elif current_visible_width > 0:
            visible_min = (
                current_visible_min
            )

            visible_max = (
                current_visible_max
            )

        else:
            visible_min = (
                self.loaded_min_x
            )

            visible_max = min(
                self.loaded_min_x + 20.0,
                self.loaded_max_x,
            )

        # ---------------------------------------------------------
        # SIGNAL BOUNDARIES
        # ---------------------------------------------------------

        if visible_min < 0:
            visible_max -= visible_min
            visible_min = 0.0

        if (
            self.signal_duration > 0
            and visible_max
            > self.signal_duration
        ):
            shift = (
                visible_max
                - self.signal_duration
            )

            visible_min -= shift

            visible_max = (
                self.signal_duration
            )

            visible_min = max(
                0.0,
                visible_min,
            )

        self.axis_x.setRange(
            visible_min,
            visible_max,
        )

        self.emit_visible_range()

        logger.debug(
            "Finished updating chart in %.2f ms",
            (
                time.time()
                - start_time
            )
            * 1000,
        )

    # =============================================================
    # PEAK BUFFER
    # =============================================================

    @Slot(
        np.ndarray,
        np.ndarray,
    )
    def replace_peaks(
        self,
        peak_x: np.ndarray,
        peak_y: np.ndarray,
    ):
        self.all_peak_x = (
            np.asarray(
                peak_x,
                dtype=np.float64,
            )
            .copy()
        )

        self.all_peak_y = (
            np.asarray(
                peak_y,
                dtype=np.float64,
            )
            .copy()
        )

        self.update_visible_peaks()

    # =============================================================
    # FILTER VISIBLE PEAKS
    # =============================================================

    def update_visible_peaks(
        self
    ):
        self.peak_series.clear()

        if (
            self.all_peak_x.size == 0
            or self.all_peak_y.size == 0
        ):
            self.visible_peak_count_changed.emit(
                0
            )

            return

        visible_min = float(
            self.axis_x.min()
        )

        visible_max = float(
            self.axis_x.max()
        )

        mask = (
            (self.all_peak_x >= visible_min)
            & (self.all_peak_x <= visible_max)
        )

        visible_peak_x = (
            self.all_peak_x[
                mask
            ]
        )

        visible_peak_y = (
            self.all_peak_y[
                mask
            ]
        )

        for (
            peak_x,
            peak_y,
        ) in zip(
            visible_peak_x,
            visible_peak_y,
        ):
            self.peak_series.append(
                float(peak_x),
                float(peak_y),
            )

        self.visible_peak_count_changed.emit(
            int(
                visible_peak_x.size
            )
        )

    # =============================================================
    # PRESERVE RANGE
    # =============================================================

    def preserve_visible_range(
        self,
        start_seconds: float,
        end_seconds: float,
    ):
        if (
            end_seconds
            <= start_seconds
        ):
            return

        self.preserved_visible_range = (
            float(start_seconds),
            float(end_seconds),
        )

    # =============================================================
    # PAN
    # =============================================================

    def pan_by_seconds(
        self,
        seconds: float,
    ):
        current_min = float(
            self.axis_x.min()
        )

        current_max = float(
            self.axis_x.max()
        )

        visible_width = (
            current_max
            - current_min
        )

        if visible_width <= 0:
            return

        new_min = (
            current_min
            + seconds
        )

        new_max = (
            current_max
            + seconds
        )

        # ---------------------------------------------------------
        # SIGNAL BOUNDARIES
        # ---------------------------------------------------------

        if new_min < 0:
            new_min = 0.0
            new_max = visible_width

        if (
            self.signal_duration > 0
            and new_max
            > self.signal_duration
        ):
            new_max = (
                self.signal_duration
            )

            new_min = max(
                0.0,
                new_max
                - visible_width,
            )

        # ---------------------------------------------------------
        # BUFFER BOUNDARIES
        # ---------------------------------------------------------

        if (
            self.loaded_max_x
            > self.loaded_min_x
        ):
            if (
                new_min
                < self.loaded_min_x
            ):
                new_min = (
                    self.loaded_min_x
                )

                new_max = (
                    new_min
                    + visible_width
                )

            if (
                new_max
                > self.loaded_max_x
            ):
                new_max = (
                    self.loaded_max_x
                )

                new_min = (
                    new_max
                    - visible_width
                )

        self.axis_x.setRange(
            new_min,
            new_max,
        )

        self.emit_visible_range()

        self.maybe_request_new_buffer(
            new_min,
            new_max,
            direction=seconds,
        )

    # =============================================================
    # BUFFER PREFETCH
    # =============================================================

    def maybe_request_new_buffer(
        self,
        visible_min: float,
        visible_max: float,
        direction: float = 0.0,
    ):
        if self.buffer_request_pending:
            return

        if (
            self.loaded_max_x
            <= self.loaded_min_x
        ):
            return

        request_buffer = False

        # Moving right and approaching the right edge.
        if (
            direction >= 0
            and visible_max
            >= (
                self.loaded_max_x
                - self.buffer_prefetch_margin
            )
            and (
                self.signal_duration <= 0
                or self.loaded_max_x
                < self.signal_duration
                - 0.001
            )
        ):
            request_buffer = True

        # Moving left and approaching the left edge.
        if (
            direction <= 0
            and visible_min
            <= (
                self.loaded_min_x
                + self.buffer_prefetch_margin
            )
            and self.loaded_min_x
            > 0.001
        ):
            request_buffer = True

        if not request_buffer:
            return

        self.buffer_request_pending = True

        self.buffer_load_requested.emit(
            visible_min,
            visible_max,
        )

    # =============================================================
    # VISIBLE RANGE
    # =============================================================

    def emit_visible_range(
        self
    ):
        visible_min = float(
            self.axis_x.min()
        )

        visible_max = float(
            self.axis_x.max()
        )

        self.update_visible_peaks()

        self.visible_range_changed.emit(
            visible_min,
            visible_max,
        )

    # =============================================================
    # MOUSE RELEASE CHECK
    # =============================================================

    def request_current_range(
        self
    ):
        self.maybe_request_new_buffer(
            float(
                self.axis_x.min()
            ),
            float(
                self.axis_x.max()
            ),
            direction=0.0,
        )