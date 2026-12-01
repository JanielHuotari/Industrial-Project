import logging
from pathlib import Path

import numpy as np

from signal_app.signal_processor import SignalProcessor


logger = logging.getLogger(__name__)


class SignalAnalyzer:
    """Loads binary signal recordings via memmap, runs filtering and peak detection, and manages window caches."""

    SAMPLE_RATE = 50000

    def __init__(self):
        self.signal_path: Path | None = None
        self.running = False
        self.window_size = (
            60
            * self.SAMPLE_RATE
        )

        self.x = 0
        self.max_x = 0

        self.y_min = np.inf
        self.y_max = -np.inf

        self.max_chart_points = 300_000

        # Cache detected peak timestamps per fixed window index for the active file
        self._peak_window_cache: dict[int, np.ndarray] = {}
        self._peak_window_cache_path: Path | None = None

    def _get_memmap_signal(self):
        if (
            self.signal_path is None
            or not self.signal_path.is_file()
        ):
            return None

        # Read as 2-column int16 pairs; drop any trailing partial row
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

    def stop(
        self
    ):
        self.running = False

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

        """Load a sample range, run preprocessing and peak detection, and emit chart/peak updates."""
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

        peak_count = (
            len(peaks)
        )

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

        sample_count = (
            end_x
            - start_x
        )

        step = max(
            1,
            sample_count
            // self.max_chart_points,
        )

        display_indices = np.arange(
            0,
            sample_count,
            step,
            dtype=np.int64,
        )

        # Keep neighbor samples around peaks so downsampled line connects cleanly to peak markers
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

        if (
            update_chart
            is not None
        ):
            update_chart.emit(
                x_array,
                display_y,
            )

        if (
            update_peaks
            is not None
        ):
            update_peaks.emit(
                peak_x,
                peak_y,
            )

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

        """Render a downsampled signal preview over wide ranges using cached peak timestamps."""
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

        # Cap overview point count to keep QtCharts responsive on long recordings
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
        """Return all cached peak timestamps for the given signal file."""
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
        """Count peaks from the start of the recording up to end_seconds using window caching."""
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

    def run_full_analysis(
        self,
        signal_path: Path,
        progress_callback=None,
    ) -> dict:
        """Scan the recording window by window and return detected peak counts and timestamps."""
        self.signal_path = (
            signal_path
        )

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