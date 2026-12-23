"""Vector QPainter BrandMark widget matching MobiDesk Android BrandMark.kt."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QWidget


class BrandMarkWidget(QWidget):
    """MobiDesk phone-to-monitor circuit badge rendered crisply at any DPI."""

    def __init__(self, size: int = 44, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._size = size
        self.setFixedSize(size, size)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        dim = min(self.width(), self.height())
        s = dim / 64.0
        bg = QColor("#F8FAFC")
        navy = QColor("#0A2E5C")
        teal = QColor("#00A896")

        # Rounded off-white badge background
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(QRectF(0, 0, dim, dim), 15.0 * s, 15.0 * s)

        gradient = QLinearGradient(8.0 * s, 32.0 * s, 56.0 * s, 32.0 * s)
        gradient.setColorAt(0.0, navy)
        gradient.setColorAt(1.0, teal)

        stroke_pen = QPen(gradient, 3.2 * s)
        stroke_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        stroke_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(stroke_pen)

        # Phone outline (left)
        painter.drawRoundedRect(QRectF(9.0 * s, 14.0 * s, 16.0 * s, 36.0 * s), 3.5 * s, 3.5 * s)

        # Phone speaker notch & home dot
        notch_pen = QPen(navy, 2.2 * s)
        notch_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(notch_pen)
        painter.drawLine(QPointF(14.5 * s, 18.5 * s), QPointF(19.5 * s, 18.5 * s))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(navy)
        painter.drawEllipse(QPointF(17.0 * s, 45.5 * s), 1.5 * s, 1.5 * s)

        # Desktop monitor (right)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(stroke_pen)
        painter.drawRoundedRect(QRectF(31.0 * s, 17.0 * s, 24.0 * s, 23.0 * s), 3.0 * s, 3.0 * s)
        painter.drawLine(QPointF(43.0 * s, 40.0 * s), QPointF(43.0 * s, 46.5 * s))
        painter.drawLine(QPointF(36.5 * s, 46.5 * s), QPointF(49.5 * s, 46.5 * s))

        # Stepped circuit line
        circuit_pen = QPen(gradient, 2.8 * s)
        circuit_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        circuit_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(circuit_pen)
        path = QPainterPath()
        path.moveTo(20.5 * s, 32.5 * s)
        path.lineTo(28.5 * s, 32.5 * s)
        path.lineTo(32.5 * s, 28.5 * s)
        path.lineTo(39.5 * s, 28.5 * s)
        painter.drawPath(path)

        # Phone node
        node1_pen = QPen(navy, 2.6 * s)
        painter.setPen(node1_pen)
        painter.setBrush(bg)
        painter.drawEllipse(QPointF(17.5 * s, 32.5 * s), 3.2 * s, 3.2 * s)

        # Monitor node
        node2_pen = QPen(teal, 2.6 * s)
        painter.setPen(node2_pen)
        painter.setBrush(bg)
        painter.drawEllipse(QPointF(43.0 * s, 28.5 * s), 3.4 * s, 3.4 * s)
