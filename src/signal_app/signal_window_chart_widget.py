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
    QPainter,
)

from PySide6.QtWidgets import (
    QHBoxLayout,
    QSizePolicy,
    QWidget,
)


logger = logging.getLogger(
    __name__
)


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

            self.setCursor(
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

        axis = (
            self.owner.axis_x
        )

        visible_width = (
            float(
                axis.max()
            )
            - float(
                axis.min()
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

            self.setCursor(
                Qt.ArrowCursor
            )

            self.owner.request_current_range()

            event.accept()

            return

        super().mouseReleaseEvent(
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

    def __init__(
        self
    ):
        super().__init__()

        # ---------------------------------------------------------
        # SETTINGS
        # ---------------------------------------------------------

        self.minimum_y_range = (
            150.0
        )

        self.loaded_min_x = 0.0
        self.loaded_max_x = 0.0

        self.preserved_visible_range: (
            tuple[float, float]
            | None
        ) = None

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

        self.series = (
            QLineSeries()
        )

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

        # ---------------------------------------------------------
        # X AXIS
        # ---------------------------------------------------------

        self.axis_x = (
            QValueAxis()
        )

        self.axis_x.setTickCount(
            10
        )

        self.axis_x.setLabelFormat(
            "%.1f"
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

        self.axis_y = (
            QValueAxis()
        )

        self.axis_y.setTickCount(
            8
        )

        self.axis_y.setLabelFormat(
            "%.2f"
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

        # Initial ranges
        self.axis_x.setRange(
            0.0,
            20.0,
        )

        self.axis_y.setRange(
            -75.0,
            75.0,
        )

        # ---------------------------------------------------------
        # CHART VIEW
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

        self.main_layout = (
            QHBoxLayout(
                self
            )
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

    # =============================================================
    # SET Y AXIS
    # =============================================================

    @Slot(float, float)
    def set_axis_y(
        self,
        min_y: float,
        max_y: float,
    ):
        if (
            not np.isfinite(
                min_y
            )
            or not np.isfinite(
                max_y
            )
        ):
            return

        current_range = (
            max_y
            - min_y
        )

        if current_range <= 0:
            center = (
                min_y
            )

            min_y = (
                center
                - self.minimum_y_range
                / 2
            )

            max_y = (
                center
                + self.minimum_y_range
                / 2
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

            min_y -= (
                padding
            )

            max_y += (
                padding
            )

        self.axis_y.setRange(
            float(
                min_y
            ),
            float(
                max_y
            ),
        )

    # =============================================================
    # REPLACE SIGNAL DATA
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
        start_time = (
            time.time()
        )

        if (
            x.size == 0
            or y.size == 0
        ):
            return

        if (
            x.dtype
            != np.float64
            or x.base is not None
        ):
            x = (
                x.astype(
                    np.float64
                )
                .copy()
            )

        if (
            y.dtype
            != np.float64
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
            np.min(
                x
            )
        )

        self.loaded_max_x = float(
            np.max(
                x
            )
        )

        # ---------------------------------------------------------
        # KEEP REQUESTED VISIBLE RANGE
        # ---------------------------------------------------------

        if (
            self.preserved_visible_range
            is not None
        ):
            visible_min, visible_max = (
                self.preserved_visible_range
            )

            self.axis_x.setRange(
                visible_min,
                visible_max,
            )

            self.preserved_visible_range = (
                None
            )

        else:
            self.axis_x.setRange(
                self.loaded_min_x,
                self.loaded_max_x,
            )

        self.emit_visible_range()

        end_time = (
            time.time()
        )

        logger.debug(
            "Finished updating chart in %.2f ms",
            (
                end_time
                - start_time
            )
            * 1000,
        )

    # =============================================================
    # REPLACE PEAK MARKERS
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
        self.peak_series.clear()

        if (
            peak_x.size == 0
            or peak_y.size == 0
        ):
            return

        point_count = min(
            len(
                peak_x
            ),
            len(
                peak_y
            ),
        )

        for index in range(
            point_count
        ):
            self.peak_series.append(
                float(
                    peak_x[
                        index
                    ]
                ),
                float(
                    peak_y[
                        index
                    ]
                ),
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
            float(
                start_seconds
            ),
            float(
                end_seconds
            ),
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

        # Keep panning inside currently loaded data.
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

    # =============================================================
    # EMIT CURRENT RANGE
    # =============================================================

    def emit_visible_range(
        self
    ):
        self.visible_range_changed.emit(
            float(
                self.axis_x.min()
            ),
            float(
                self.axis_x.max()
            ),
        )

    # =============================================================
    # REQUEST NEW DATA
    # =============================================================

    def request_current_range(
        self
    ):
        start_seconds = float(
            self.axis_x.min()
        )

        end_seconds = float(
            self.axis_x.max()
        )

        self.buffer_load_requested.emit(
            start_seconds,
            end_seconds,
        )