# SPDX-FileCopyrightText: 2023 Joni Hyttinen <joni.hyttinen@uef.fi>
# SPDX-License-Identifier: MIT
import logging
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import Signal

logger = logging.getLogger(__name__)


class SignalAnalyzer:
    """
    A signal analyzer that reads large signal files using NumPy memory mapping (.npy)
    for instant access and windowed viewing without loading the whole file into RAM.
    """

    def __init__(self):
        self.signal_path = None
        self.running = False
        self.window_size = 100 * 50000  # 100 seconds of signal (50k samples/sec)
        self.x = 0
        self.max_x = 0
        self.y_min = np.inf
        self.y_max = -np.inf

    def _get_memmap_signal(self):
        """Helper to open the .npy file as a memory-mapped array with shape (N, 2)."""
        if self.signal_path is None or not self.signal_path.is_file():
            return None
        
        try:
            # Open once to get flat length, then reopen with correct (N, 2) shape
            flat_signal = np.memmap(self.signal_path, dtype=np.int16, mode="r", order="C")
            num_rows = flat_signal.shape[0] // 2
            signal = np.memmap(
                self.signal_path,
                dtype=np.int16,
                mode="r",
                shape=(num_rows, 2),
                order="C",
            )
            return signal
        except Exception as e:
            logger.error(f"Failed to create memory map: {e}")
            return None

    def _read_signal_at(self, start_x, end_x) -> tuple[np.ndarray, np.ndarray]:
        logger.debug("Read signal from %s to %s", start_x, end_x)
        x_array = np.linspace(start_x, end_x - 1, end_x - start_x)
        
        signal = self._get_memmap_signal()
        if signal is None:
            return x_array, np.ones((end_x - start_x, 2)) * np.nan

        self.max_x = signal.shape[0]

        if end_x <= self.max_x:
            return x_array, signal[start_x:end_x, :].astype(np.float64)
        elif start_x < self.max_x:
            y_array = np.ones((end_x - start_x, 2)) * np.nan
            y_array[: self.max_x - start_x] = signal[start_x:, :]
            return x_array, y_array
        else:
            return x_array, np.ones((end_x - start_x, 2)) * np.nan

    def stop(self):
        self.running = False

    def load_window(
        self,
        start_x: int,
        end_x: int,
        signal_path: Path,
        set_chart_axis_y: Signal | None = None,
        update_chart: Signal | None = None,
        progress_callback: Signal | None = None,
    ):
        """Loads a specific window of the signal and pushes it to the chart."""
        self.signal_path = signal_path
        
        # Get data slice
        raw_x, raw_y = self._read_signal_at(start_x, end_x)
        
        # Convert x to seconds (50k samples per second) and pick sensor 2 (or channel 1)
        x_array = raw_x / 50000.0
        y_array = raw_y[:, 1]

        # Update min/max bounds safely ignoring NaNs
        valid_y = y_array[~np.isnan(y_array)]
        if valid_y.size > 0:
            self.y_min = min(self.y_min, np.min(valid_y))
            self.y_max = max(self.y_max, np.max(valid_y))

        # Downsample for visualization (take every 100th point to keep UI responsive)
        vis_x = x_array[::100].copy()
        vis_y = y_array[::100].copy()

        if set_chart_axis_y and self.y_min != np.inf and self.y_max != -np.inf:
            set_chart_axis_y.emit(self.y_min, self.y_max)

        if update_chart:
            update_chart.emit(vis_x, vis_y)

    def current_window(
        self,
        signal_path: Path,
        set_chart_axis_y: Signal | None = None,
        update_chart: Signal | None = None,
        progress_callback: Signal | None = None,
    ):
        signal = self._get_memmap_signal()
        if signal is not None:
            self.max_x = signal.shape[0]
        self.load_window(
            self.x,
            self.x + self.window_size,
            signal_path,
            set_chart_axis_y,
            update_chart,
            progress_callback,
        )

    def previous_window(
        self,
        signal_path: Path,
        set_chart_axis_y: Signal | None = None,
        update_chart: Signal | None = None,
        progress_callback: Signal | None = None,
    ):
        self.x = self.x - self.window_size if self.x > self.window_size else 0
        self.load_window(
            self.x,
            self.x + self.window_size,
            signal_path,
            set_chart_axis_y,
            update_chart,
            progress_callback,
        )

    def next_window(
        self,
        signal_path: Path,
        set_chart_axis_y: Signal | None = None,
        update_chart: Signal | None = None,
        progress_callback: Signal | None = None,
    ):
        signal = self._get_memmap_signal()
        if signal is not None:
            self.max_x = signal.shape[0]

        if self.max_x > self.x + self.window_size:
            self.x += self.window_size

        self.load_window(
            self.x,
            self.x + self.window_size,
            signal_path,
            set_chart_axis_y,
            update_chart,
            progress_callback,
        )

    def has_previous_window(self):
        return self.x > 0

    def has_next_window(self):
        return self.x + self.window_size < self.max_x