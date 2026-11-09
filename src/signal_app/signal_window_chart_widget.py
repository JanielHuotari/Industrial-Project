import logging
import time

import numpy as np

from PySide6.QtCharts import (
    QChart,
    QChartView,
    QLineSeries,
    QValueAxis,
)

from PySide6.QtCore import (
    QPoint,
    Qt,
    Signal,
    Slot,
)

from PySide6.QtGui import QPainter

from PySide6.QtWidgets import (
    QHBoxLayout,
    QSizePolicy,
    QWidget,
)

logger = logging.getLogger(__name__)


class PannableChartView(QChartView):
    """
    QChartView that supports horizontal panning
    with the left mouse button.
    """

    visible_range_changed = Signal(
        float,
        float,
    )

    buffer_load_requested = Signal(
        float,
        float,
    )

    def __init__(
        self,
        chart: QChart,
        axis_x: QValueAxis,
    ):
        super().__init__(
            chart
        )

        self.axis_x = axis_x

        self.dragging = False

        self.last_mouse_position = QPoint()

        # Currently loaded signal buffer boundaries
        self.data_min_x = 0.0
        self.data_max_x = 0.0

        # Prevent several simultaneous buffer requests
        self.load_request_pending = False

        self.setMouseTracking(
            True
        )

    # -------------------------------------------------------------
    # DATA BOUNDS
    # -------------------------------------------------------------

    def set_data_bounds(
        self,
        minimum: float,
        maximum: float,
    ):
        self.data_min_x = minimum
        self.data_max_x = maximum

        # New buffer has arrived
        self.load_request_pending = False

    # -------------------------------------------------------------
    # MOUSE PRESS
    # -------------------------------------------------------------

    def mousePressEvent(
        self,
        event,
    ):
        if (
            event.button()
            == Qt.LeftButton
        ):
            self.dragging = True

            self.last_mouse_position = (
                event.position()
                .toPoint()
            )

            self.setCursor(
                Qt.ClosedHandCursor
            )

            event.accept()
            return

        super().mousePressEvent(
            event
        )

    # -------------------------------------------------------------
    # MOUSE MOVE
    # -------------------------------------------------------------

    def mouseMoveEvent(
        self,
        event,
    ):
        if not self.dragging:

            super().mouseMoveEvent(
                event
            )

            return

        current_position = (
            event.position()
            .toPoint()
        )

        delta_pixels = (
            current_position.x()
            - self.last_mouse_position.x()
        )

        plot_width = (
            self.chart()
            .plotArea()
            .width()
        )

        if plot_width <= 0:
            return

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

        # Convert horizontal mouse movement
        # from pixels to seconds
        seconds_per_pixel = (
            visible_width
            / plot_width
        )

        time_delta = (
            -delta_pixels
            * seconds_per_pixel
        )

        new_min = (
            current_min
            + time_delta
        )

        new_max = (
            current_max
            + time_delta
        )

        # Signal cannot have negative time
        if new_min < 0:

            new_max -= new_min

            new_min = 0.0

        self.axis_x.setRange(
            new_min,
            new_max,
        )

        self.visible_range_changed.emit(
            new_min,
            new_max,
        )

        self.last_mouse_position = (
            current_position
        )

        self._check_buffer_edges(
            new_min,
            new_max,
        )

        event.accept()

    # -------------------------------------------------------------
    # MOUSE RELEASE
    # -------------------------------------------------------------

    def mouseReleaseEvent(
        self,
        event,
    ):
        if (
            event.button()
            == Qt.LeftButton
        ):
            self.dragging = False

            self.setCursor(
                Qt.ArrowCursor
            )

            event.accept()
            return

        super().mouseReleaseEvent(
            event
        )

    # -------------------------------------------------------------
    # BUFFER EDGE CHECK
    # -------------------------------------------------------------

    def _check_buffer_edges(
        self,
        visible_min: float,
        visible_max: float,
    ):
        """
        Request another data buffer before the visible
        area reaches the edge of currently loaded data.
        """

        if self.load_request_pending:
            return

        if (
            self.data_max_x
            <= self.data_min_x
        ):
            return

        loaded_width = (
            self.data_max_x
            - self.data_min_x
        )

        # Start loading before actual edge is reached
        preload_margin = (
            loaded_width
            * 0.20
        )

        near_left = (
            visible_min
            <= (
                self.data_min_x
                + preload_margin
            )
            and self.data_min_x > 0
        )

        near_right = (
            visible_max
            >= (
                self.data_max_x
                - preload_margin
            )
        )

        if (
            near_left
            or near_right
        ):
            self.load_request_pending = True

            self.buffer_load_requested.emit(
                visible_min,
                visible_max,
            )


class SignalWindowChartWidget(QWidget):
    """
    Signal chart widget.

    Handles:
    - drawing the signal
    - horizontal panning
    - visible time range
    - automatic buffer requests
    - Y-axis visualization
    """

    visible_range_changed = Signal(
        float,
        float,
    )

    buffer_load_requested = Signal(
        float,
        float,
    )

    def __init__(self):
        super().__init__()

        self.series: QLineSeries | None = None
        self.axis_x: QValueAxis | None = None
        self.axis_y: QValueAxis | None = None

        # When a new buffer is loaded while panning,
        # keep the user's current visible range.
        self.keep_visible_range = False

        self.saved_visible_min = 0.0
        self.saved_visible_max = 0.0

        # Minimum vertical range shown in the chart.
        #
        # This prevents small background noise from
        # filling the whole chart vertically.
        self.minimum_y_range = 150.0

        # ---------------------------------------------------------
        # CHART
        # ---------------------------------------------------------

        self.chart = QChart()

        self.add_series(
            "Amplitude"
        )

        # ---------------------------------------------------------
        # CHART VIEW
        # ---------------------------------------------------------

        self.chart_view = (
            PannableChartView(
                self.chart,
                self.axis_x,
            )
        )

        self.chart_view.setRenderHint(
            QPainter.Antialiasing
        )

        self.chart_view.visible_range_changed.connect(
            self.visible_range_changed.emit
        )

        self.chart_view.buffer_load_requested.connect(
            self._buffer_requested
        )

        # ---------------------------------------------------------
        # LAYOUT
        # ---------------------------------------------------------

        self.main_layout = QHBoxLayout()

        self.main_layout.setContentsMargins(
            0,
            0,
            0,
            0,
        )

        size = QSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Expanding,
        )

        self.chart_view.setSizePolicy(
            size
        )

        self.main_layout.addWidget(
            self.chart_view
        )

        self.setLayout(
            self.main_layout
        )

    # -------------------------------------------------------------
    # PRESERVE CURRENT VIEW
    # -------------------------------------------------------------

    def preserve_visible_range(
        self,
        start_seconds: float,
        end_seconds: float,
    ):
        """
        Preserve current visible X-axis range after
        another signal buffer is loaded.
        """

        self.saved_visible_min = (
            start_seconds
        )

        self.saved_visible_max = (
            end_seconds
        )

        self.keep_visible_range = True

    # -------------------------------------------------------------
    # BUFFER REQUEST
    # -------------------------------------------------------------

    @Slot(float, float)
    def _buffer_requested(
        self,
        start_seconds: float,
        end_seconds: float,
    ):
        self.preserve_visible_range(
            start_seconds,
            end_seconds,
        )

        self.buffer_load_requested.emit(
            start_seconds,
            end_seconds,
        )

    # -------------------------------------------------------------
    # Y AXIS
    # -------------------------------------------------------------

    @Slot(float, float)
    def set_axis_y(
        self,
        min_y: float,
        max_y: float,
    ):
        """
        Update the Y-axis.

        Small background noise should not fill the entire
        chart vertically, so a minimum visible Y range is used.
        """

        # Safety check
        if not (
            np.isfinite(min_y)
            and np.isfinite(max_y)
        ):
            return

        data_range = (
            max_y
            - min_y
        )

        # If the signal variation is small,
        # use a larger fixed Y range.
        if (
            data_range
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

            axis_min = (
                center
                - half_range
            )

            axis_max = (
                center
                + half_range
            )

        else:

            # Real larger signal changes or peaks exist.
            # Use actual signal range with 5 % padding.
            padding = (
                data_range
                * 0.05
            )

            axis_min = (
                min_y
                - padding
            )

            axis_max = (
                max_y
                + padding
            )

        self.axis_y.setRange(
            axis_min,
            axis_max,
        )

    # -------------------------------------------------------------
    # CREATE SERIES AND AXES
    # -------------------------------------------------------------

    def add_series(
        self,
        name: str,
    ):
        self.series = QLineSeries()

        self.series.setName(
            name
        )

        self.chart.addSeries(
            self.series
        )

        # ---------------------------------------------------------
        # X AXIS
        # ---------------------------------------------------------

        self.axis_x = QValueAxis()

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

        # ---------------------------------------------------------
        # Y AXIS
        # ---------------------------------------------------------

        self.axis_y = QValueAxis()

        self.axis_y.setTickCount(
            10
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

    # -------------------------------------------------------------
    # UPDATE SIGNAL DATA
    # -------------------------------------------------------------

    @Slot(
        np.ndarray,
        np.ndarray,
    )
    def replace_array(
        self,
        x: np.ndarray,
        y: np.ndarray,
    ):
        """
        Replace signal data shown in the chart.

        This method only affects visualization.
        It does not modify the original signal data.
        """

        start_time = (
            time.time()
        )

        if (
            x.size == 0
            or y.size == 0
        ):
            return

        # QtChart replaceNp works most reliably
        # with independent float64 arrays.
        if (
            x.dtype != np.float64
            or x.base is not None
        ):
            x = np.asarray(
                x,
                dtype=np.float64,
            ).copy()

        if (
            y.dtype != np.float64
            or y.base is not None
        ):
            y = np.asarray(
                y,
                dtype=np.float64,
            ).copy()

        self.series.replaceNp(
            x,
            y,
        )

        # ---------------------------------------------------------
        # CURRENT DATA BOUNDS
        # ---------------------------------------------------------

        data_min = float(
            np.nanmin(x)
        )

        data_max = float(
            np.nanmax(x)
        )

        self.chart_view.set_data_bounds(
            data_min,
            data_max,
        )

        # ---------------------------------------------------------
        # X AXIS
        # ---------------------------------------------------------

        if self.keep_visible_range:

            visible_min = (
                self.saved_visible_min
            )

            visible_max = (
                self.saved_visible_max
            )

            visible_width = (
                visible_max
                - visible_min
            )

            # Keep view inside available data
            if visible_min < data_min:

                visible_min = (
                    data_min
                )

                visible_max = (
                    visible_min
                    + visible_width
                )

            if visible_max > data_max:

                visible_max = (
                    data_max
                )

                visible_min = max(
                    data_min,
                    visible_max
                    - visible_width,
                )

            self.keep_visible_range = False

        else:

            data_width = (
                data_max
                - data_min
            )

            # Initially show 20 seconds
            visible_width = min(
                20.0,
                data_width,
            )

            visible_min = (
                data_min
            )

            visible_max = (
                data_min
                + visible_width
            )

        if (
            visible_max
            <= visible_min
        ):
            visible_max = (
                visible_min
                + 1.0
            )

        self.axis_x.setRange(
            visible_min,
            visible_max,
        )

        # ---------------------------------------------------------
        # CURRENT RANGE SIGNAL
        # ---------------------------------------------------------

        self.visible_range_changed.emit(
            visible_min,
            visible_max,
        )

        logger.debug(
            "Finished updating chart in %.2f ms",
            (
                time.time()
                - start_time
            )
            * 1000,
        )