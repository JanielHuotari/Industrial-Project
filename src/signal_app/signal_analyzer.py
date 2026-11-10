import logging
from pathlib import Path

import numpy as np

from signal_app.signal_processor import SignalProcessor


logger = logging.getLogger(__name__)


class SignalAnalyzer:
    SAMPLE_RATE = 50000

    def __init__(self):
        self.signal_path: Path | None = None

        self.running = False

        # 60 seconds at 50 kHz
        self.window_size = (
            60
            * self.SAMPLE_RATE
        )

        self.x = 0
        self.max_x = 0

        self.y_min = np.inf
        self.y_max = -np.inf

        # Maximum number of points sent to the chart.
        self.max_chart_points = 300_000

    # =============================================================
    # MEMMAP
    # =============================================================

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
            flat_signal.shape[0]
            // 2
        )

        if num_rows <= 0:
            return None

        signal = np.memmap(
            self.signal_path,
            dtype=np.int16,
            mode="r",
            shape=(
                num_rows,
                2,
            ),
            order="C",
        )

        self.max_x = num_rows

        return signal

    # =============================================================
    # DURATION
    # =============================================================

    def get_duration_seconds(
        self,
        signal_path: Path | None = None,
    ) -> float:
        if signal_path is not None:
            self.signal_path = signal_path

        signal = (
            self._get_memmap_signal()
        )

        if signal is None:
            return 0.0

        return (
            signal.shape[0]
            / self.SAMPLE_RATE
        )

    # =============================================================
    # STOP
    # =============================================================

    def stop(
        self
    ):
        self.running = False

    # =============================================================
    # LOAD WINDOW
    # =============================================================

    def load_window(
        self,
        signal_path: Path,
        start_x: int,
        end_x: int,
        set_chart_axis_y=None,
        update_chart=None,
        update_peaks=None,
        progress_callback=None,
        update_position: bool = True,
    ):
        """
        Loads the requested signal range, applies the existing
        preprocessing and peak detection, updates the graph and
        returns the number of detected peaks.
        """

        self.signal_path = signal_path

        signal = (
            self._get_memmap_signal()
        )

        if signal is None:
            logger.error(
                "Unable to open signal file: %s",
                signal_path,
            )
            return 0

        total_samples = (
            signal.shape[0]
        )

        start_x = max(
            0,
            int(start_x),
        )

        end_x = min(
            total_samples,
            int(end_x),
        )

        if end_x <= start_x:
            return 0

        if update_position:
            self.x = start_x

        self.max_x = (
            total_samples
        )

        # ---------------------------------------------------------
        # READ SIGNAL
        # ---------------------------------------------------------

        y_array = (
            signal[
                start_x:end_x,
                1,
            ]
            .astype(
                np.float64,
                copy=True,
            )
        )

        if y_array.size == 0:
            return 0

        y_array = np.nan_to_num(
            y_array,
            nan=0.0,
        )

        # ---------------------------------------------------------
        # SIGNAL PROCESSING
        # ---------------------------------------------------------

        y_array = (
            SignalProcessor
            .remove_baseline(
                y_array,
                window_size=50000,
            )
        )

        y_array = (
            SignalProcessor
            .smooth_signal(
                y_array,
                window_length=51,
                polyorder=3,
            )
        )

        y_array = np.maximum(
            y_array,
            0.0,
        )

        # ---------------------------------------------------------
        # PEAK DETECTION
        # ---------------------------------------------------------

        peaks, _ = (
            SignalProcessor
            .detect_peaks(
                y_array,
                height=100.0,
                prominence=50.0,
            )
        )

        peak_count = (
            len(peaks)
        )

        # ---------------------------------------------------------
        # PEAK MARKER COORDINATES
        # ---------------------------------------------------------

        peak_x = (
            (
                start_x
                + peaks.astype(
                    np.int64
                )
            )
            .astype(
                np.float64
            )
            / self.SAMPLE_RATE
        )

        peak_y = (
            y_array[
                peaks
            ]
            .astype(
                np.float64,
                copy=True,
            )
        )

        peak_x = (
            peak_x.astype(
                np.float64,
                copy=True,
            )
        )

        # ---------------------------------------------------------
        # DOWNSAMPLE FOR DISPLAY
        # ---------------------------------------------------------

        sample_count = (
            end_x
            - start_x
        )

        step = max(
            1,
            sample_count
            // self.max_chart_points,
        )

        sample_indices = (
            np.arange(
                start_x,
                end_x,
                step,
                dtype=np.int64,
            )
        )

        x_array = (
            sample_indices
            .astype(
                np.float64
            )
            / self.SAMPLE_RATE
        )

        display_y = (
            y_array[
                ::step
            ]
            .astype(
                np.float64,
                copy=True,
            )
        )

        # ---------------------------------------------------------
        # Y AXIS
        # ---------------------------------------------------------

        valid = (
            np.isfinite(
                display_y
            )
        )

        if np.any(valid):
            current_min = float(
                np.min(
                    display_y[
                        valid
                    ]
                )
            )

            current_max = float(
                np.max(
                    display_y[
                        valid
                    ]
                )
            )

            self.y_min = (
                current_min
            )

            self.y_max = (
                current_max
            )

            if (
                set_chart_axis_y
                is not None
            ):
                set_chart_axis_y.emit(
                    current_min,
                    current_max,
                )

        # ---------------------------------------------------------
        # UPDATE SIGNAL GRAPH
        # ---------------------------------------------------------

        if (
            update_chart
            is not None
        ):
            update_chart.emit(
                x_array,
                display_y,
            )

        # ---------------------------------------------------------
        # UPDATE PEAK MARKERS
        # ---------------------------------------------------------

        if (
            update_peaks
            is not None
        ):
            update_peaks.emit(
                peak_x,
                peak_y,
            )

        # ---------------------------------------------------------
        # PROGRESS
        # ---------------------------------------------------------

        if (
            progress_callback
            is not None
        ):
            progress_callback.emit(
                100
            )

        logger.debug(
            (
                "Read signal from %s to %s, "
                "displayed %s points, "
                "found %s peaks"
            ),
            start_x,
            end_x,
            len(x_array),
            peak_count,
        )

        return peak_count

    # =============================================================
    # CURRENT WINDOW
    # =============================================================

    def current_window(
        self,
        signal_path: Path,
        set_chart_axis_y=None,
        update_chart=None,
        update_peaks=None,
        progress_callback=None,
    ):
        self.signal_path = (
            signal_path
        )

        signal = (
            self._get_memmap_signal()
        )

        if signal is None:
            return 0

        end_x = min(
            self.x
            + self.window_size,
            self.max_x,
        )

        return self.load_window(
            signal_path=signal_path,
            start_x=self.x,
            end_x=end_x,
            set_chart_axis_y=set_chart_axis_y,
            update_chart=update_chart,
            update_peaks=update_peaks,
            progress_callback=progress_callback,
            update_position=True,
        )

    # =============================================================
    # PREVIOUS BACKEND WINDOW
    # =============================================================

    def previous_window(
        self,
        signal_path: Path,
        set_chart_axis_y=None,
        update_chart=None,
        update_peaks=None,
        progress_callback=None,
    ):
        self.x = max(
            0,
            self.x
            - self.window_size,
        )

        return self.current_window(
            signal_path=signal_path,
            set_chart_axis_y=set_chart_axis_y,
            update_chart=update_chart,
            update_peaks=update_peaks,
            progress_callback=progress_callback,
        )

    # =============================================================
    # NEXT BACKEND WINDOW
    # =============================================================

    def next_window(
        self,
        signal_path: Path,
        set_chart_axis_y=None,
        update_chart=None,
        update_peaks=None,
        progress_callback=None,
    ):
        self.signal_path = (
            signal_path
        )

        signal = (
            self._get_memmap_signal()
        )

        if signal is None:
            return 0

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

        return self.current_window(
            signal_path=signal_path,
            set_chart_axis_y=set_chart_axis_y,
            update_chart=update_chart,
            update_peaks=update_peaks,
            progress_callback=progress_callback,
        )

    # =============================================================
    # NAVIGATION STATE
    # =============================================================

    def has_previous_window(
        self
    ) -> bool:
        return (
            self.x > 0
        )

    def has_next_window(
        self
    ) -> bool:
        return (
            self.x
            + self.window_size
            < self.max_x
        )

    # =============================================================
    # FULL ANALYSIS
    # =============================================================

    def run_full_analysis(
        self,
        signal_path: Path,
        progress_callback=None,
    ) -> dict:
        """
        Goes through the entire signal file one window at a time
        using the existing peak detection and returns the total
        number of detected peaks.
        """

        self.signal_path = (
            signal_path
        )

        signal = (
            self._get_memmap_signal()
        )

        if signal is None:
            return {
                "total_peaks": 0,
                "status": "Error: File not loaded",
                "total_windows": 0,
            }

        self.running = True

        total_rows = (
            signal.shape[0]
        )

        total_peaks = 0

        window_step = (
            self.window_size
        )

        current_start = 0
        window_count = 0

        total_windows = max(
            1,
            (
                total_rows
                + window_step
                - 1
            )
            // window_step,
        )

        while (
            current_start
            < total_rows
            and self.running
        ):
            current_end = min(
                current_start
                + window_step,
                total_rows,
            )

            y_array = (
                signal[
                    current_start:current_end,
                    1,
                ]
                .astype(
                    np.float64,
                    copy=True,
                )
            )

            y_array = np.nan_to_num(
                y_array,
                nan=0.0,
            )

            y_array = (
                SignalProcessor
                .remove_baseline(
                    y_array,
                    window_size=50000,
                )
            )

            y_array = (
                SignalProcessor
                .smooth_signal(
                    y_array,
                    window_length=51,
                    polyorder=3,
                )
            )

            y_array = np.maximum(
                y_array,
                0.0,
            )

            peaks, _ = (
                SignalProcessor
                .detect_peaks(
                    y_array,
                    height=100.0,
                    prominence=50.0,
                )
            )

            total_peaks += (
                len(peaks)
            )

            current_start += (
                window_step
            )

            window_count += 1

            if (
                progress_callback
                is not None
            ):
                progress_percent = int(
                    (
                        window_count
                        / total_windows
                    )
                    * 100
                )

                progress_callback.emit(
                    min(
                        100,
                        progress_percent,
                    )
                )

        stopped = (
            not self.running
        )

        self.running = False

        if stopped:
            return {
                "total_peaks": total_peaks,
                "status": "Analysis stopped",
                "total_windows": window_count,
            }

        if (
            progress_callback
            is not None
        ):
            progress_callback.emit(
                100
            )

        return {
            "total_peaks": total_peaks,
            "status": "Analysis completed",
            "total_windows": window_count,
        }