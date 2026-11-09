# SPDX-FileCopyrightText: 2023 Joni Hyttinen <joni.hyttinen@uef.fi>
# SPDX-License-Identifier: MIT
import logging
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import Signal
from signal_app.signal_processor import SignalProcessor

logger = logging.getLogger(__name__)


class SignalAnalyzer:
    """
    A signal analyzer that reads large signal files using NumPy memory mapping (.npy)
    for instant access and windowed viewing without loading the whole file into RAM.
    """

    def __init__(self):
        self.signal_path = None
        self.running = False
        self.window_size = 60 * 50000  # 10 seconds of signal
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
        """Loads a specific window of the signal, applies preprocessing, detects peaks, and pushes data to the chart."""
        
        # ---> TARKISTETAAN ONKO KYSEESSÄ UUSI TIEDOSTO JA HAETAAN GLOBAALI MAKSIMI <---
        if self.signal_path != signal_path:
            self.signal_path = signal_path
            self.y_min = 0.0
            
            signal = self._get_memmap_signal()
            if signal is not None:
                self.max_x = signal.shape[0]
                global_max = float(np.max(signal[:, 1]))
                
                # Lasketaan kattoa hieman alemmas, esim. 1800.0 (tai sopivammaksi todettu arvo)
                self.y_max = max(1800.0, global_max * 0.75)  # Säädä tätä tarvittaessa
            else:
                self.y_max = 1800.0
        # --------------------------------------------------------------------------

        # Get data slice
        raw_x, raw_y = self._read_signal_at(start_x, end_x)
        
        # Convert x to seconds (50k samples per second) and pick channel 1 (index 1)
        x_array = raw_x / 50000.0
        y_array = raw_y[:, 1]

        y_array = np.nan_to_num(y_array, nan=0.0)

        # Esikäsittely ja piikkien haku
        y_array = SignalProcessor.remove_baseline(y_array, window_size=50000)
        y_array = SignalProcessor.smooth_signal(y_array, window_length=51, polyorder=3)
        y_array = np.maximum(y_array, 0.0)
        
        peaks, _ = SignalProcessor.detect_peaks(y_array, height=100.0, prominence=50.0)
        peak_count = len(peaks)

        # Update min/max bounds (päivitetään tarvittaessa, jos löytyy vielä isompi)
        valid_y = y_array[~np.isnan(y_array)]
        if valid_y.size > 0:
            self.y_min = 0.0
            self.y_max = max(self.y_max, np.max(valid_y))

        # Downsample for visualization (take every 100th point to keep UI responsive)
        vis_x = x_array[::100].copy()
        vis_y = y_array[::100].copy()

        if set_chart_axis_y and self.y_min != np.inf and self.y_max != -np.inf:
            set_chart_axis_y.emit(self.y_min, self.y_max)

        if update_chart:
            update_chart.emit(vis_x, vis_y)

        return peak_count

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
            
        return self.load_window(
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
        return self.load_window(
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

        return self.load_window(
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

    def run_full_analysis(self, signal_path: Path, progress_callback=None) -> dict:
        """
        Käy koko tiedoston läpi ikkuna kerrallaan, laskee piikit yhteen 
        ja palauttaa valmiin yhteenvetopaketin frontille.
        """
        self.signal_path = signal_path
        signal = self._get_memmap_signal()
        if signal is None:
            return {"total_peaks": 0, "status": "Error: File not loaded"}

        total_rows = signal.shape[0]
        total_peaks = 0
        window_step = self.window_size
        
        current_start = 0
        window_count = 0
        total_windows = max(1, total_rows // window_step)

        while current_start < total_rows:
            current_end = min(current_start + window_step, total_rows)
            
            # Luetaan ja esikäsitellään ikkuna samalla logiikalla kuin ennenkin
            raw_x, raw_y = self._read_signal_at(current_start, current_end)
            y_array = np.nan_to_num(raw_y[:, 1], nan=0.0)
            
            y_array = SignalProcessor.remove_baseline(y_array, window_size=50000)
            y_array = SignalProcessor.smooth_signal(y_array, window_length=51, polyorder=3)
            y_array = np.maximum(y_array, 0.0)
            
            peaks, _ = SignalProcessor.detect_peaks(y_array, height=100.0, prominence=50.0)
            total_peaks += len(peaks)
            
            current_start += window_step
            window_count += 1
            
            # Jos frontti haluaa progress-palkkia, sitä voi päivittää tässä:
            if progress_callback:
                progress_percent = int((window_count / total_windows) * 100)
                progress_callback.emit(progress_percent)

        return {
            "total_peaks": total_peaks,
            "status": "Analysis completed",
            "total_windows": window_count
        }