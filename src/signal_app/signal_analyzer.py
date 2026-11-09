import logging
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)


class SignalAnalyzer:
    SAMPLE_RATE = 50000

    def __init__(self):
        self.signal_path: Path | None = None

        self.running = False

        # Backend window size used for current_window().
        # UI navigation is handled separately.
        self.window_size = 60 * self.SAMPLE_RATE

        self.x = 0
        self.max_x = 0

        self.y_min = np.inf
        self.y_max = -np.inf

        # Maximum number of points sent to the chart.
        self.max_chart_points = 300_000

    # -------------------------------------------------------------
    # MEMMAP
    # -------------------------------------------------------------

    def _get_memmap_signal(self):
        if (
            self.signal_path is None
            or not self.signal_path.is_file()
        ):
            return None

        flat_signal = np.memmap(
            self.signal_path,
            dtype=np.int16,
            mode="r",
            order="C",
        )

        num_rows = (
            flat_signal.shape[0] // 2
        )

        if num_rows <= 0:
            return None

        signal = np.memmap(
            self.signal_path,
            dtype=np.int16,
            mode="r",
            shape=(num_rows, 2),
            order="C",
        )

        self.max_x = num_rows

        return signal

    # -------------------------------------------------------------
    # DURATION
    # -------------------------------------------------------------

    def get_duration_seconds(
        self,
        signal_path: Path | None = None,
    ) -> float:
        if signal_path is not None:
            self.signal_path = signal_path

        signal = self._get_memmap_signal()

        if signal is None:
            return 0.0

        return (
            signal.shape[0]
            / self.SAMPLE_RATE
        )

    # -------------------------------------------------------------
    # STOP
    # -------------------------------------------------------------

    def stop(self):
        self.running = False

    # -------------------------------------------------------------
    # LOAD WINDOW
    # -------------------------------------------------------------

    def load_window(
        self,
        signal_path: Path,
        start_x: int,
        end_x: int,
        set_chart_axis_y=None,
        update_chart=None,
        progress_callback=None,
        update_position: bool = True,
    ):
        """
        Load a requested part of the memmap signal.

        update_position=False is used by frontend navigation
        such as panning, slider and keyboard shortcuts.
        """

        self.signal_path = signal_path

        signal = self._get_memmap_signal()

        if signal is None:
            logger.error(
                "Unable to open signal file: %s",
                signal_path,
            )
            return

        total_samples = signal.shape[0]

        start_x = max(
            0,
            int(start_x),
        )

        end_x = min(
            total_samples,
            int(end_x),
        )

        if end_x <= start_x:
            return

        if update_position:
            self.x = start_x

        self.max_x = total_samples

        sample_count = (
            end_x
            - start_x
        )

        step = max(
            1,
            sample_count
            // self.max_chart_points,
        )

        sample_indices = np.arange(
            start_x,
            end_x,
            step,
            dtype=np.int64,
        )

        y_array = (
            signal[
                start_x:end_x:step,
                1,
            ]
            .astype(
                np.float64,
                copy=True,
            )
        )

        x_array = (
            sample_indices.astype(
                np.float64
            )
            / self.SAMPLE_RATE
        )

        if y_array.size == 0:
            return

        valid = np.isfinite(
            y_array
        )

        if np.any(valid):
            current_min = float(
                np.min(
                    y_array[valid]
                )
            )

            current_max = float(
                np.max(
                    y_array[valid]
                )
            )

            self.y_min = current_min
            self.y_max = current_max

            if set_chart_axis_y is not None:
                set_chart_axis_y.emit(
                    current_min,
                    current_max,
                )

        if update_chart is not None:
            update_chart.emit(
                x_array,
                y_array,
            )

        if progress_callback is not None:
            progress_callback.emit(
                100
            )

        logger.debug(
            "Read signal from %s to %s, displayed %s points",
            start_x,
            end_x,
            len(x_array),
        )

    # -------------------------------------------------------------
    # CURRENT WINDOW
    # -------------------------------------------------------------

    def current_window(
        self,
        signal_path: Path,
        set_chart_axis_y=None,
        update_chart=None,
        progress_callback=None,
    ):
        self.signal_path = signal_path

        signal = self._get_memmap_signal()

        if signal is None:
            return

        end_x = min(
            self.x
            + self.window_size,
            self.max_x,
        )

        self.load_window(
            signal_path=signal_path,
            start_x=self.x,
            end_x=end_x,
            set_chart_axis_y=set_chart_axis_y,
            update_chart=update_chart,
            progress_callback=progress_callback,
            update_position=True,
        )

    # -------------------------------------------------------------
    # PREVIOUS BACKEND WINDOW
    # -------------------------------------------------------------

    def previous_window(
        self,
        signal_path: Path,
        set_chart_axis_y=None,
        update_chart=None,
        progress_callback=None,
    ):
        self.x = max(
            0,
            self.x
            - self.window_size,
        )

        self.current_window(
            signal_path=signal_path,
            set_chart_axis_y=set_chart_axis_y,
            update_chart=update_chart,
            progress_callback=progress_callback,
        )

    # -------------------------------------------------------------
    # NEXT BACKEND WINDOW
    # -------------------------------------------------------------

    def next_window(
        self,
        signal_path: Path,
        set_chart_axis_y=None,
        update_chart=None,
        progress_callback=None,
    ):
        self.signal_path = signal_path

        signal = self._get_memmap_signal()

        if signal is None:
            return

        last_start = max(
            0,
            self.max_x
            - self.window_size,
        )

        self.x = min(
            self.x
            + self.window_size,
            last_start,
        )

        self.current_window(
            signal_path=signal_path,
            set_chart_axis_y=set_chart_axis_y,
            update_chart=update_chart,
            progress_callback=progress_callback,
        )

    # -------------------------------------------------------------
    # BACKEND NAVIGATION STATE
    # -------------------------------------------------------------

    def has_previous_window(
        self,
    ) -> bool:
        return self.x > 0

    def has_next_window(
        self,
    ) -> bool:
        return (
            self.x
            + self.window_size
            < self.max_x
        )