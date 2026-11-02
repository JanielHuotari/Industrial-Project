# SPDX-FileCopyrightText: 2023 Joni Hyttinen <joni.hyttinen@uef.fi>
# SPDX-License-Identifier: MIT
import logging
import time
from pathlib import Path

import numpy as np
import pandas as pd
from PySide6.QtCore import Signal

logger = logging.getLogger(__name__)


class SignalConverter:
    """
    CSV to binary converter using Pandas C-engine and chunked reading,
    with performance logging and timing metrics.
    """

    cancelled: bool = False

    def cancel(self):
        self.cancelled = True

    def start(
        self,
        source_signal_path: Path,
        target_signal_path: Path,
        progress_callback: Signal | None = None,
    ) -> bool:
        self.cancelled = False

        if progress_callback:
            progress_callback.emit(0)

        start_time = time.perf_counter()
        logger.debug("Starting Pandas conversion for '%s'", source_signal_path.name)

        # 1. Fast row count using raw byte reading
        row_count = 0
        buffer_size = 1024 * 1024 * 10  # 10 MB buffer
        try:
            with source_signal_path.open("rb") as f:
                f.readline()  # Skip header
                while chunk := f.read(buffer_size):
                    row_count += chunk.count(b'\n')
                    if self.cancelled:
                        return False
        except Exception as e:
            logger.error("Error counting rows: %s", e)
            return False

        if row_count == 0:
            logger.error("CSV file is empty.")
            return False

        logger.debug("Total rows to convert: {:,}", row_count)

        # 2. Create memory-mapped target file
        try:
            data = np.memmap(
                target_signal_path,
                dtype=np.int16,
                mode="w+",
                offset=0,
                shape=(row_count, 2),
                order="C",
            )
        except Exception as e:
            logger.error("Failed to create memory map: %s", e)
            return False

        # 3. Read and write using Pandas chunked reader (C-optimized)
        chunk_size = 500_000
        written_rows = 0

        try:
            chunk_iter = pd.read_csv(
                source_signal_path,
                chunksize=chunk_size,
                header=0,
                usecols=[0, 1],
                dtype=np.int16
            )

            for chunk_df in chunk_iter:
                if self.cancelled:
                    del data
                    if target_signal_path.is_file():
                        target_signal_path.unlink()
                    return False

                batch_arr = chunk_df.to_numpy(dtype=np.int16)
                batch_len = batch_arr.shape[0]

                data[written_rows:written_rows + batch_len, :] = batch_arr
                written_rows += batch_len

                if progress_callback:
                    progress_percent = int((written_rows / row_count) * 100)
                    progress_callback.emit(min(progress_percent, 100))

            data.flush()
            del data

        except Exception as e:
            logger.error("Error during Pandas CSV conversion: %s", e)
            if target_signal_path.is_file():
                target_signal_path.unlink()
            return False

        # Laske kokonaisaika ja tulosta näyttävät tilastot terminaaliin
        elapsed_time = time.perf_counter() - start_time
        file_size_gb = source_signal_path.stat().st_size / (1024**3)
        
        print("\n" + "="*50)
        print(" 🚀 BINARY CONVERSION COMPLETED SUCCESSFULLY")
        print("="*50)
        print(f" Source file      : {source_signal_path.name} ({file_size_gb:.2f} GB)")
        print(f" Target file      : {target_signal_path.name}")
        print(f" Rows converted   : {row_count:,}")
        print(f" Total time       : {elapsed_time:.2f} seconds")
        print(f" Processing speed : {row_count / elapsed_time:,.0f} rows/sec")
        print("="*50 + "\n")

        if progress_callback:
            progress_callback.emit(100)

        return not self.cancelled