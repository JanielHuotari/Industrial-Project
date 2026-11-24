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

        # Cache peak times for fixed 60-second analysis windows.
        # This does not change peak detection; it only avoids
        # analyzing the same signal window repeatedly.
        self._peak_window_cache: dict[int, np.ndarray] = {}
        self._peak_window_cache_path: Path | None = None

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

        # Base downsample indices are local to y_array.
        display_indices = np.arange(
            0,
            sample_count,
            step,
            dtype=np.int64,
        )

        # Always keep detected peak samples in the displayed line.
        # Also keep one sample on both sides of each peak so the
        # blue signal visibly connects to the red peak marker.
        if peaks.size > 0:
            peak_display_indices = np.concatenate(
                (
                    peaks.astype(np.int64) - 1,
                    peaks.astype(np.int64),
                    peaks.astype(np.int64) + 1,
                )
            )

            peak_display_indices = peak_display_indices[
                (peak_display_indices >= 0)
                & (peak_display_indices < sample_count)
            ]

            display_indices = np.unique(
                np.concatenate(
                    (
                        display_indices,
                        peak_display_indices,
                    )
                )
            )

        sample_indices = (
            start_x
            + display_indices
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
                display_indices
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
    # FAST DISPLAY WINDOW FOR LARGE VIEWS
    # =============================================================

    def load_display_window_fast(
        self,
        signal_path: Path,
        start_x: int,
        end_x: int,
        set_chart_axis_y=None,
        update_chart=None,
        update_peaks=None,
        progress_callback=None,
        update_position: bool = False,
    ):
        """
        Lightweight display path for large time ranges.

        This method does NOT replace or modify peak detection. Peak
        locations come only from the existing 60-second analysis cache.
        The blue line is a display approximation built from a limited
        number of memmap samples so a 30-minute view does not process
        tens of millions of samples through the full analysis chain.
        """

        self.signal_path = signal_path
        self._ensure_peak_cache_for_path(signal_path)

        signal = self._get_memmap_signal()

        if signal is None:
            return 0

        total_samples = signal.shape[0]
        start_x = max(0, int(start_x))
        end_x = min(total_samples, int(end_x))

        if end_x <= start_x:
            return 0

        if update_position:
            self.x = start_x

        self.max_x = total_samples
        sample_count = end_x - start_x

        # Keep the wide view intentionally lighter than the normal
        # chart path. 120k points is enough for a desktop overview and
        # keeps QtCharts responsive during navigation.
        target_points = min(120_000, sample_count)

        if target_points <= 1:
            base_indices = np.array([start_x], dtype=np.int64)
        else:
            base_indices = np.linspace(
                start_x,
                end_x - 1,
                num=target_points,
                dtype=np.int64,
            )
            base_indices = np.unique(base_indices)

        base_y = signal[base_indices, 1].astype(
            np.float64,
            copy=True,
        )
        base_y = np.nan_to_num(base_y, nan=0.0)

        base_x = (
            base_indices.astype(np.float64)
            / self.SAMPLE_RATE
        )

        # Approximate the same one-second baseline timescale used by
        # the full-resolution processing chain, but on display samples.
        span_seconds = max(
            1.0 / self.SAMPLE_RATE,
            (end_x - start_x) / self.SAMPLE_RATE,
        )
        display_rate = max(
            1.0,
            len(base_indices) / span_seconds,
        )
        baseline_window = max(
            3,
            int(round(display_rate)),
        )
        baseline_window = min(
            baseline_window,
            len(base_y),
        )

        if baseline_window > 1:
            baseline = (
                SignalProcessor.remove_baseline(
                    base_y,
                    window_size=baseline_window,
                )
            )
            display_y_base = np.maximum(
                baseline,
                0.0,
            )
            # Reconstruct the estimated baseline itself so exact cached
            # peak sample positions can be inserted into the blue line.
            estimated_baseline = base_y - baseline
        else:
            display_y_base = np.maximum(base_y, 0.0)
            estimated_baseline = np.zeros_like(base_y)

        cached_peak_times = self.get_cached_peak_times(signal_path)
        peak_mask = (
            (cached_peak_times >= start_x / self.SAMPLE_RATE)
            & (cached_peak_times <= end_x / self.SAMPLE_RATE)
        )
        peak_x = cached_peak_times[peak_mask].astype(
            np.float64,
            copy=True,
        )

        if peak_x.size > 0:
            peak_sample_indices = np.rint(
                peak_x * self.SAMPLE_RATE
            ).astype(np.int64)
            peak_sample_indices = np.clip(
                peak_sample_indices,
                start_x,
                end_x - 1,
            )

            # Include one neighboring sample on each side so the red
            # marker remains visibly connected to the blue line.
            extra_indices = np.concatenate(
                (
                    peak_sample_indices - 1,
                    peak_sample_indices,
                    peak_sample_indices + 1,
                )
            )
            extra_indices = extra_indices[
                (extra_indices >= start_x)
                & (extra_indices < end_x)
            ]

            all_indices = np.unique(
                np.concatenate(
                    (base_indices, extra_indices)
                )
            )
            all_x = (
                all_indices.astype(np.float64)
                / self.SAMPLE_RATE
            )
            all_raw_y = signal[all_indices, 1].astype(
                np.float64,
                copy=True,
            )
            all_raw_y = np.nan_to_num(all_raw_y, nan=0.0)

            baseline_at_all = np.interp(
                all_x,
                base_x,
                estimated_baseline,
            )
            display_y = np.maximum(
                all_raw_y - baseline_at_all,
                0.0,
            )
            x_array = all_x

            peak_y = np.interp(
                peak_x,
                x_array,
                display_y,
            )
        else:
            x_array = base_x
            display_y = display_y_base
            peak_y = np.array([], dtype=np.float64)

        valid = np.isfinite(display_y)

        if np.any(valid):
            current_min = float(np.min(display_y[valid]))
            current_max = float(np.max(display_y[valid]))
            self.y_min = current_min
            self.y_max = current_max

            if set_chart_axis_y is not None:
                set_chart_axis_y.emit(
                    current_min,
                    current_max,
                )

        if update_chart is not None:
            update_chart.emit(
                x_array.astype(np.float64, copy=True),
                display_y.astype(np.float64, copy=True),
            )

        if update_peaks is not None:
            update_peaks.emit(
                peak_x,
                peak_y.astype(np.float64, copy=True),
            )

        if progress_callback is not None:
            progress_callback.emit(100)

        logger.debug(
            "Fast display window %s-%s: %s display points, %s cached peaks",
            start_x,
            end_x,
            len(x_array),
            len(peak_x),
        )

        return int(len(peak_x))

    # =============================================================
    # COUNT PEAKS UNTIL TIME
    # =============================================================

    def _ensure_peak_cache_for_path(
        self,
        signal_path: Path,
    ):
        if self._peak_window_cache_path != signal_path:
            self._peak_window_cache.clear()
            self._peak_window_cache_path = signal_path

    def _get_peak_times_for_window(
        self,
        signal: np.memmap,
        window_index: int,
    ) -> np.ndarray:
        cached = self._peak_window_cache.get(window_index)

        if cached is not None:
            return cached

        start_x = window_index * self.window_size
        end_x = min(
            start_x + self.window_size,
            signal.shape[0],
        )

        if end_x <= start_x:
            peak_times = np.array([], dtype=np.float64)
            self._peak_window_cache[window_index] = peak_times
            return peak_times

        y_array = (
            signal[start_x:end_x, 1]
            .astype(np.float64, copy=True)
        )

        y_array = np.nan_to_num(
            y_array,
            nan=0.0,
        )

        # Existing processing chain stays unchanged.
        y_array = SignalProcessor.remove_baseline(
            y_array,
            window_size=50000,
        )

        y_array = SignalProcessor.smooth_signal(
            y_array,
            window_length=51,
            polyorder=3,
        )

        y_array = np.maximum(
            y_array,
            0.0,
        )

        peaks, _ = SignalProcessor.detect_peaks(
            y_array,
            height=100.0,
            prominence=50.0,
        )

        peak_times = (
            (start_x + peaks.astype(np.int64))
            .astype(np.float64)
            / self.SAMPLE_RATE
        )

        peak_times = peak_times.astype(
            np.float64,
            copy=True,
        )

        self._peak_window_cache[window_index] = peak_times

        return peak_times

    def get_cached_peak_count_until(
        self,
        signal_path: Path,
        end_seconds: float,
    ) -> int | None:
        if self._peak_window_cache_path != signal_path:
            return None

        requested_end = max(
            0.0,
            float(end_seconds),
        )

        end_sample = int(
            requested_end * self.SAMPLE_RATE
        )

        if end_sample <= 0:
            return 0

        last_window_index = (
            end_sample - 1
        ) // self.window_size

        total_peaks = 0

        for window_index in range(
            last_window_index + 1
        ):
            peak_times = self._peak_window_cache.get(
                window_index
            )

            if peak_times is None:
                return None

            if window_index < last_window_index:
                total_peaks += int(peak_times.size)
            else:
                total_peaks += int(
                    np.searchsorted(
                        peak_times,
                        requested_end,
                        side="right",
                    )
                )

        return total_peaks

    def get_cached_peak_times(
        self,
        signal_path: Path,
    ) -> np.ndarray:
        """
        Return all peak times currently available in the fixed-window
        cache for this signal. This does not run peak detection.
        """
        if self._peak_window_cache_path != signal_path:
            return np.array([], dtype=np.float64)

        if not self._peak_window_cache:
            return np.array([], dtype=np.float64)

        cached_arrays = [
            self._peak_window_cache[index]
            for index in sorted(self._peak_window_cache)
            if self._peak_window_cache[index].size > 0
        ]

        if not cached_arrays:
            return np.array([], dtype=np.float64)

        return np.concatenate(cached_arrays).astype(
            np.float64,
            copy=True,
        )

    def count_peaks_until(
        self,
        signal_path: Path,
        end_seconds: float,
        progress_callback=None,
    ) -> dict:
        """
        Count all peaks from signal start to end_seconds.

        Peak detection is unchanged. Fixed 60-second windows are
        cached so moving around the graph does not repeatedly run
        the same analysis.
        """

        self.signal_path = signal_path
        self._ensure_peak_cache_for_path(signal_path)

        signal = self._get_memmap_signal()

        if signal is None:
            return {
                "peak_count": 0,
                "end_seconds": float(end_seconds),
            }

        requested_end = max(
            0.0,
            float(end_seconds),
        )

        end_sample = min(
            signal.shape[0],
            int(requested_end * self.SAMPLE_RATE),
        )

        if end_sample <= 0:
            return {
                "peak_count": 0,
                "end_seconds": requested_end,
            }

        last_window_index = (
            end_sample - 1
        ) // self.window_size

        total_windows = last_window_index + 1
        total_peaks = 0

        for window_index in range(total_windows):
            peak_times = self._get_peak_times_for_window(
                signal,
                window_index,
            )

            if window_index < last_window_index:
                total_peaks += int(peak_times.size)
            else:
                total_peaks += int(
                    np.searchsorted(
                        peak_times,
                        requested_end,
                        side="right",
                    )
                )

            if progress_callback is not None:
                progress_callback.emit(
                    min(
                        100,
                        int(
                            ((window_index + 1) / total_windows)
                            * 100
                        ),
                    )
                )

        return {
            "peak_count": int(total_peaks),
            "end_seconds": requested_end,
        }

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

        # Use the same fixed-window cache as cumulative peak counting.
        # This lets the UI update the Peak overview progressively while
        # the full-file analysis is still running.
        self._ensure_peak_cache_for_path(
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

        # Make sure the progressive full-file analysis writes into
        # the cache belonging to this exact signal file.
        self._ensure_peak_cache_for_path(
            signal_path
        )

        signal = (
            self._get_memmap_signal()
        )

        if signal is None:
            return {
                "total_peaks": 0,
                "peak_times": np.array(
                    [],
                    dtype=np.float64,
                ),
                "status": "Error: File not loaded",
                "total_windows": 0,
            }

        self.running = True

        total_rows = (
            signal.shape[0]
        )

        total_peaks = 0

        # Keep the time of every peak found by the existing
        # SignalProcessor algorithm. This does not change peak
        # detection; it only stores the already detected peaks.
        all_peak_times = []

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

            # Convert the peak sample indices returned by the existing
            # detector into absolute times in seconds.
            peak_times = (
                (
                    current_start
                    + peaks.astype(
                        np.int64
                    )
                )
                .astype(
                    np.float64
                )
                / self.SAMPLE_RATE
            )

            all_peak_times.extend(
                peak_times.tolist()
            )

            # Store this completed 60-second window in the cache.
            # Peak detection itself is unchanged.
            window_index = (
                current_start
                // window_step
            )

            self._peak_window_cache[
                window_index
            ] = peak_times.astype(
                np.float64,
                copy=True,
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
                "peak_times": np.asarray(
                    all_peak_times,
                    dtype=np.float64,
                ),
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
            "peak_times": np.asarray(
                all_peak_times,
                dtype=np.float64,
            ),
            "status": "Analysis completed",
            "total_windows": window_count,
        }