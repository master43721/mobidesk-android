package com.mobidesk.android.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.unit.Dp

/**
 * MobiDesk Phone-to-Monitor Circuit BrandMark (v0.8.0).
 */
@Composable
fun BrandMark(size: Dp, modifier: Modifier = Modifier) {
    val bgColor = Color(0xFFF8FAFC)
    val navy = Color(0xFF0A2E5C)
    val teal = Color(0xFF00A896)

    Box(
        modifier = modifier
            .size(size)
            .clip(RoundedCornerShape(size * 0.24f))
    ) {
        Canvas(Modifier.size(size)) {
            val s = this.size.minDimension / 64f
            val stroke = 3.2f * s
            val gradient = Brush.linearGradient(
                colors = listOf(navy, teal),
                start = Offset(8f * s, 32f * s),
                end = Offset(56f * s, 32f * s)
            )

            // Crisp off-white rounded badge background
            drawRoundRect(
                color = bgColor,
                topLeft = Offset.Zero,
                size = this.size,
                cornerRadius = CornerRadius(15f * s)
            )

            // Phone outline (left)
            drawRoundRect(
                brush = gradient,
                topLeft = Offset(9f * s, 14f * s),
                size = Size(16f * s, 36f * s),
                cornerRadius = CornerRadius(3.5f * s),
                style = Stroke(width = stroke, cap = StrokeCap.Round, join = StrokeJoin.Round)
            )
            // Phone speaker notch & home dot
            drawLine(
                color = navy,
                start = Offset(14.5f * s, 18.5f * s),
                end = Offset(19.5f * s, 18.5f * s),
                strokeWidth = 2.2f * s,
                cap = StrokeCap.Round
            )
            drawCircle(
                color = navy,
                radius = 1.5f * s,
                center = Offset(17f * s, 45.5f * s)
            )

            // Desktop monitor (right)
            drawRoundRect(
                brush = gradient,
                topLeft = Offset(31f * s, 17f * s),
                size = Size(24f * s, 23f * s),
                cornerRadius = CornerRadius(3f * s),
                style = Stroke(width = stroke, cap = StrokeCap.Round, join = StrokeJoin.Round)
            )
            // Monitor stand
            drawLine(
                brush = gradient,
                start = Offset(43f * s, 40f * s),
                end = Offset(43f * s, 46.5f * s),
                strokeWidth = stroke,
                cap = StrokeCap.Round
            )
            drawLine(
                brush = gradient,
                start = Offset(36.5f * s, 46.5f * s),
                end = Offset(49.5f * s, 46.5f * s),
                strokeWidth = stroke,
                cap = StrokeCap.Round
            )

            // Stepped circuit line connecting phone node to monitor node
            val circuit = Path().apply {
                moveTo(20.5f * s, 32.5f * s)
                lineTo(28.5f * s, 32.5f * s)
                lineTo(32.5f * s, 28.5f * s)
                lineTo(39.5f * s, 28.5f * s)
            }
            drawPath(
                path = circuit,
                brush = gradient,
                style = Stroke(width = 2.8f * s, cap = StrokeCap.Round, join = StrokeJoin.Round)
            )

            // Phone circuit node
            drawCircle(color = bgColor, radius = 3.2f * s, center = Offset(17.5f * s, 32.5f * s))
            drawCircle(
                color = navy,
                radius = 3.2f * s,
                center = Offset(17.5f * s, 32.5f * s),
                style = Stroke(width = 2.6f * s)
            )

            // Monitor circuit node
            drawCircle(color = bgColor, radius = 3.4f * s, center = Offset(43f * s, 28.5f * s))
            drawCircle(
                color = teal,
                radius = 3.4f * s,
                center = Offset(43f * s, 28.5f * s),
                style = Stroke(width = 2.6f * s)
            )
        }
    }
}
