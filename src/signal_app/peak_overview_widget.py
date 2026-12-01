import numpy as np

from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget


class PeakOverviewWidget(QWidget):
    """Overview bar showing peak density across the recording and the active viewport."""

    time_selected = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.duration = 0.0
        self.peak_times = np.array([], dtype=np.float64)
        self.visible_start = 0.0
        self.visible_end = 0.0

        self.setFixedHeight(52)
        self.setMinimumWidth(100)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Click to jump to a position in the signal")

    def set_duration(self, duration: float):
        self.duration = max(0.0, float(duration))
        self.update()

    def set_peak_times(self, peak_times):
        self.peak_times = np.asarray(peak_times, dtype=np.float64)
        self.peak_times = self.peak_times[np.isfinite(self.peak_times)]
        self.update()

    def clear_peaks(self):
        self.peak_times = np.array([], dtype=np.float64)
        self.update()

    def set_visible_range(self, start_seconds: float, end_seconds: float):
        self.visible_start = max(0.0, float(start_seconds))
        self.visible_end = max(self.visible_start, float(end_seconds))
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.duration > 0:
            # Map horizontal click position to recording time
            width = max(1.0, float(self.width()))
            ratio = min(1.0, max(0.0, event.position().x() / width))
            self.time_selected.emit(ratio * self.duration)
            event.accept()
            return

        super().mousePressEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        width = float(self.width())
        height = float(self.height())

        if width <= 0 or height <= 0:
            return

        background = QRectF(0.5, 0.5, width - 1.0, height - 1.0)

        painter.setPen(QPen(QColor("#BFDDE0"), 1.0))
        painter.setBrush(QColor("#F5FAFA"))
        painter.drawRoundedRect(background, 8.0, 8.0)

        if self.duration <= 0:
            return

        left = 5.0
        right = max(left + 1.0, width - 5.0)
        top = 5.0
        bottom = max(top + 1.0, height - 5.0)
        graph_width = right - left
        graph_height = bottom - top

        if self.peak_times.size > 0:
            bin_count = max(20, min(500, int(graph_width / 3.0)))

            counts, _ = np.histogram(
                self.peak_times,
                bins=bin_count,
                range=(0.0, self.duration),
            )

            maximum = int(counts.max()) if counts.size else 0

            if maximum > 0:
                # log1p keeps both sparse and dense peak regions visible.
                denominator = np.log1p(maximum)
                bin_width = graph_width / bin_count

                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor("#E53935"))

                for index, count in enumerate(counts):
                    if count <= 0:
                        continue

                    normalized = np.log1p(count) / denominator
                    bar_height = max(2.0, normalized * graph_height)
                    x = left + index * bin_width

                    painter.drawRect(
                        QRectF(
                            x,
                            bottom - bar_height,
                            max(1.0, bin_width),
                            bar_height,
                        )
                    )

        if self.visible_end > self.visible_start:
            start_ratio = min(
                1.0,
                max(0.0, self.visible_start / self.duration),
            )
            end_ratio = min(
                1.0,
                max(0.0, self.visible_end / self.duration),
            )

            viewport_x = left + start_ratio * graph_width
            viewport_width = max(3.0, (end_ratio - start_ratio) * graph_width)

            painter.setBrush(QColor(7, 87, 109, 28))
            painter.setPen(QPen(QColor("#07576D"), 2.0))
            painter.drawRoundedRect(
                QRectF(
                    viewport_x,
                    top,
                    viewport_width,
                    graph_height,
                ),
                4.0,
                4.0,
            )
