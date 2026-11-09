# SPDX-FileCopyrightText: 2023 Joni Hyttinen <joni.hyttinen@uef.fi>
# SPDX-License-Identifier: MIT

import numpy as np
from scipy.signal import savgol_filter, find_peaks  # <--- Lisää find_peaks tähän
from scipy.ndimage import uniform_filter1d

class SignalProcessor:
    """
    Handles signal preprocessing: baseline removal, smoothing, and peak detection.
    """

    @staticmethod
    def remove_baseline(signal_chunk: np.ndarray, window_size: int = 250000) -> np.ndarray:
        data_f = signal_chunk.astype(float)
        baseline = uniform_filter1d(data_f, size=window_size, axis=0, mode='reflect')
        corrected = data_f - baseline
        return corrected

    @staticmethod
    def smooth_signal(signal_chunk: np.ndarray, window_length: int = 51, polyorder: int = 3) -> np.ndarray:
        return savgol_filter(signal_chunk, window_length=window_length, polyorder=polyorder, axis=0)

    # ---> LISÄÄ TÄMÄ METODI LUOKAN LOPPUUN <---
    @staticmethod
    def detect_peaks(signal_chunk: np.ndarray, height: float | None = 100.0, prominence: float | None = 50.0) -> tuple[np.ndarray, dict]:
        """
        Detects peaks in the signal chunk using scipy.signal.find_peaks 
        with height and prominence thresholds to ignore background noise.
        """
        peaks, properties = find_peaks(signal_chunk, height=height, prominence=prominence)
        return peaks, properties