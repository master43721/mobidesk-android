package com.mobidesk.android.ui

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowForward
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.launch

private data class OnboardingSlide(
    val title: String,
    val subtitle: String
)

private val onboardingSlides = listOf(
    OnboardingSlide(
        title = "Your Cloud PC, Anywhere",
        subtitle = "Access your dedicated cloud desktop, coding tools, and 50 GB personal storage straight from your phone."
    ),
    OnboardingSlide(
        title = "Smooth Trackpad & Controls",
        subtitle = "Navigate effortlessly with laptop-style trackpad gestures, 2-finger scrolling, pinch-to-zoom, and full PC keyboard keys."
    ),
    OnboardingSlide(
        title = "Private & Instant Access",
        subtitle = "One-tap institutional sign-in connects you securely to your own isolated cloud workspace in seconds."
    )
)

/**
 * Dedicated full-screen 3-page onboarding flow (v0.8.0).
 */
@Composable
fun OnboardingScreen(
    onComplete: () -> Unit,
    modifier: Modifier = Modifier
) {
    val pagerState = rememberPagerState(pageCount = { onboardingSlides.size })
    val scope = rememberCoroutineScope()
    val bg = Color(0xFF0B0F19)
    val accent = Color(0xFF00A896)
    val emerald = Color(0xFF10B981)

    Column(
        modifier = modifier
            .fillMaxSize()
            .background(bg)
            .padding(bottom = 24.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        // Top bar with "Skip" on pages 1 & 2
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .height(52.dp)
                .padding(horizontal = 16.dp),
            horizontalArrangement = Arrangement.End,
            verticalAlignment = Alignment.CenterVertically
        ) {
            if (pagerState.currentPage < onboardingSlides.lastIndex) {
                TextButton(onClick = onComplete) {
                    Text(
                        text = "Skip",
                        color = Color(0xFF94A3B8),
                        fontSize = 15.sp,
                        fontWeight = FontWeight.Medium
                    )
                }
            }
        }

        // Swipeable full-screen pages
        HorizontalPager(
            state = pagerState,
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth()
        ) { page ->
            val slide = onboardingSlides[page]
            Column(
                modifier = Modifier.fillMaxSize(),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                // Upper half (~45% height): Clean custom Canvas illustration
                Box(
                    modifier = Modifier
                        .weight(0.55f)
                        .fillMaxWidth()
                        .padding(horizontal = 32.dp),
                    contentAlignment = Alignment.Center
                ) {
                    OnboardingIllustration(
                        page = page,
                        modifier = Modifier.size(220.dp)
                    )
                }

                // Middle section: Title + crisp 2-3 line subtitle
                Column(
                    modifier = Modifier
                        .weight(0.45f)
                        .fillMaxWidth()
                        .padding(horizontal = 28.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.Top
                ) {
                    Spacer(Modifier.height(12.dp))
                    Text(
                        text = slide.title,
                        color = Color(0xFFF8FAFC),
                        fontSize = 24.sp,
                        fontWeight = FontWeight.Bold,
                        textAlign = TextAlign.Center,
                        lineHeight = 30.sp
                    )
                    Spacer(Modifier.height(14.dp))
                    Text(
                        text = slide.subtitle,
                        color = Color(0xFF94A3B8),
                        fontSize = 15.sp,
                        textAlign = TextAlign.Center,
                        lineHeight = 22.sp
                    )
                }
            }
        }

        // Bottom section: Pill/dot page indicator + primary CTA
        Row(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            repeat(onboardingSlides.size) { index ->
                val selected = pagerState.currentPage == index
                val width by animateDpAsState(
                    targetValue = if (selected) 24.dp else 8.dp,
                    label = "dot_width"
                )
                val color by animateColorAsState(
                    targetValue = if (selected) emerald else Color(0xFF334155),
                    label = "dot_color"
                )
                Box(
                    modifier = Modifier
                        .height(8.dp)
                        .width(width)
                        .clip(CircleShape)
                        .background(color)
                )
            }
        }

        Spacer(Modifier.height(28.dp))

        if (pagerState.currentPage < onboardingSlides.lastIndex) {
            Button(
                onClick = {
                    scope.launch {
                        pagerState.animateScrollToPage(pagerState.currentPage + 1)
                    }
                },
                modifier = Modifier.size(56.dp),
                shape = CircleShape,
                colors = ButtonDefaults.buttonColors(
                    containerColor = accent,
                    contentColor = Color(0xFFFFFFFF)
                ),
                contentPadding = androidx.compose.foundation.layout.PaddingValues(0.dp)
            ) {
                Icon(
                    imageVector = Icons.AutoMirrored.Rounded.ArrowForward,
                    contentDescription = "Next",
                    modifier = Modifier.size(24.dp)
                )
            }
        } else {
            Button(
                onClick = onComplete,
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 32.dp)
                    .height(54.dp),
                shape = RoundedCornerShape(28.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = accent,
                    contentColor = Color(0xFFFFFFFF)
                )
            ) {
                Text(
                    text = "Get Started",
                    fontSize = 16.sp,
                    fontWeight = FontWeight.SemiBold
                )
                Spacer(Modifier.width(8.dp))
                Icon(
                    imageVector = Icons.AutoMirrored.Rounded.ArrowForward,
                    contentDescription = null,
                    modifier = Modifier.size(20.dp)
                )
            }
        }
    }
}

@Composable
private fun OnboardingIllustration(
    page: Int,
    modifier: Modifier = Modifier
) {
    Canvas(modifier = modifier) {
        val w = size.width
        val h = size.height
        val s = size.minDimension / 200f
        val gradient = Brush.linearGradient(
            colors = listOf(Color(0xFF38BDF8), Color(0xFF00A896), Color(0xFF10B981)),
            start = Offset(0f, 0f),
            end = Offset(w, h)
        )
        val cardBg = Color(0xFF131A2A)
        val cardBorder = Color(0xFF243047)

        // Subtle ambient halo
        drawCircle(
            brush = Brush.radialGradient(
                colors = listOf(Color(0xFF00A896).copy(alpha = 0.16f), Color.Transparent),
                center = Offset(w / 2f, h / 2f),
                radius = 96f * s
            ),
            radius = 96f * s,
            center = Offset(w / 2f, h / 2f)
        )

        when (page) {
            0 -> {
                // Slide 1: Cloud desktop monitor + 50 GB storage block
                drawRoundRect(
                    color = cardBg,
                    topLeft = Offset(28f * s, 44f * s),
                    size = Size(144f * s, 96f * s),
                    cornerRadius = CornerRadius(14f * s)
                )
                drawRoundRect(
                    brush = gradient,
                    topLeft = Offset(28f * s, 44f * s),
                    size = Size(144f * s, 96f * s),
                    cornerRadius = CornerRadius(14f * s),
                    style = Stroke(width = 4.5f * s)
                )
                // Monitor stand
                drawLine(
                    brush = gradient,
                    start = Offset(100f * s, 140f * s),
                    end = Offset(100f * s, 160f * s),
                    strokeWidth = 5f * s,
                    cap = StrokeCap.Round
                )
                drawLine(
                    brush = gradient,
                    start = Offset(72f * s, 160f * s),
                    end = Offset(128f * s, 160f * s),
                    strokeWidth = 5f * s,
                    cap = StrokeCap.Round
                )
                // Terminal / code window inside screen
                drawRoundRect(
                    color = Color(0xFF1E293B),
                    topLeft = Offset(44f * s, 60f * s),
                    size = Size(112f * s, 64f * s),
                    cornerRadius = CornerRadius(8f * s)
                )
                // Prompt chevron + code lines
                val chevron = Path().apply {
                    moveTo(56f * s, 78f * s)
                    lineTo(66f * s, 86f * s)
                    lineTo(56f * s, 94f * s)
                }
                drawPath(
                    path = chevron,
                    color = Color(0xFF10B981),
                    style = Stroke(width = 3.5f * s, cap = StrokeCap.Round, join = StrokeJoin.Round)
                )
                drawLine(
                    color = Color(0xFF38BDF8),
                    start = Offset(74f * s, 86f * s),
                    end = Offset(118f * s, 86f * s),
                    strokeWidth = 3.5f * s,
                    cap = StrokeCap.Round
                )
                drawLine(
                    color = Color(0xFF64748B),
                    start = Offset(56f * s, 108f * s),
                    end = Offset(138f * s, 108f * s),
                    strokeWidth = 3.5f * s,
                    cap = StrokeCap.Round
                )
            }

            1 -> {
                // Slide 2: Trackpad surface + touch ripples + keycaps
                drawRoundRect(
                    color = cardBg,
                    topLeft = Offset(34f * s, 52f * s),
                    size = Size(132f * s, 104f * s),
                    cornerRadius = CornerRadius(18f * s)
                )
                drawRoundRect(
                    brush = gradient,
                    topLeft = Offset(34f * s, 52f * s),
                    size = Size(132f * s, 104f * s),
                    cornerRadius = CornerRadius(18f * s),
                    style = Stroke(width = 4.5f * s)
                )
                // Trackpad divider for left/right click zones
                drawLine(
                    color = cardBorder,
                    start = Offset(34f * s, 130f * s),
                    end = Offset(166f * s, 130f * s),
                    strokeWidth = 2.5f * s
                )
                drawLine(
                    color = cardBorder,
                    start = Offset(100f * s, 130f * s),
                    end = Offset(100f * s, 156f * s),
                    strokeWidth = 2.5f * s
                )
                // Two-finger gesture nodes + swipe arc
                drawCircle(
                    color = Color(0xFF10B981).copy(alpha = 0.25f),
                    radius = 18f * s,
                    center = Offset(82f * s, 92f * s)
                )
                drawCircle(
                    color = Color(0xFF10B981),
                    radius = 7f * s,
                    center = Offset(82f * s, 92f * s)
                )
                drawCircle(
                    color = Color(0xFF38BDF8).copy(alpha = 0.25f),
                    radius = 18f * s,
                    center = Offset(118f * s, 92f * s)
                )
                drawCircle(
                    color = Color(0xFF38BDF8),
                    radius = 7f * s,
                    center = Offset(118f * s, 92f * s)
                )
            }

            else -> {
                // Slide 3: Shield + circuit lock node
                val shield = Path().apply {
                    moveTo(100f * s, 32f * s)
                    lineTo(156f * s, 54f * s)
                    lineTo(156f * s, 102f * s)
                    cubicTo(156f * s, 138f * s, 124f * s, 158f * s, 100f * s, 168f * s)
                    cubicTo(76f * s, 158f * s, 44f * s, 138f * s, 44f * s, 102f * s)
                    lineTo(44f * s, 54f * s)
                    close()
                }
                drawPath(path = shield, color = cardBg)
                drawPath(
                    path = shield,
                    brush = gradient,
                    style = Stroke(width = 5f * s, join = StrokeJoin.Round)
                )
                // Checkmark inside shield
                val check = Path().apply {
                    moveTo(76f * s, 100f * s)
                    lineTo(94f * s, 118f * s)
                    lineTo(126f * s, 82f * s)
                }
                drawPath(
                    path = check,
                    color = Color(0xFF10B981),
                    style = Stroke(width = 6f * s, cap = StrokeCap.Round, join = StrokeJoin.Round)
                )
            }
        }
    }
}
