package de.epimediahub.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.ColorMatrix
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.unit.dp
import de.epimediahub.app.customskin.CustomSkinPalette

/** Premium glass and flowing light, restricted to the public skin home tiles.
 * Cached geometry, bounded gradients, no image allocation, shaders requiring newer APIs,
 * backdrop blur or continuously running animation. The center stays dark for readable text. */
internal fun Modifier.v2201HomeTileSurface(skin: V2150StandardSkin, focused: Boolean): Modifier = drawWithCache {
    val w = size.width.coerceAtLeast(1f)
    val h = size.height.coerceAtLeast(1f)
    val accent = skin.accent
    val dark = skin.tileEnd.copy(alpha = 1f)
    fun readable(candidate: Color): Color = (0..20).asSequence()
        .map { lerp(candidate, dark, it / 20f) }
        .firstOrNull { CustomSkinPalette.contrast(Color.White.toArgb(), it.toArgb()) >= 5.5 }
        ?: dark
    val left = readable(lerp(skin.tileStart.copy(alpha = 1f), accent, if (focused) .24f else .10f))
    val center = readable(lerp(dark, accent, if (focused) .18f else .045f))
    val right = readable(lerp(dark, accent, if (focused) .25f else .12f))
    val base = Brush.linearGradient(
        0f to left.copy(alpha = .96f), .48f to center.copy(alpha = .96f),
        1f to right.copy(alpha = .93f), start = Offset.Zero, end = Offset(w,h))
    // Right-edge glass crest: the title and icon stay away from the brightest area.
    val crest = Path().apply {
        moveTo(w * .47f, 0f)
        cubicTo(w * .66f, h * .12f, w * .79f, h * .39f, w, h * .14f)
        lineTo(w, 0f); close()
    }
    val flow = Path().apply {
        moveTo(w * .33f, h)
        cubicTo(w * .58f, h * .88f, w * .86f, h * .70f, w, h * .38f)
        lineTo(w, h * .66f)
        cubicTo(w * .83f, h * .89f, w * .66f, h * 1.03f, w * .54f, h)
        close()
    }
    val edge = Path().apply {
        moveTo(w * .35f, h)
        cubicTo(w * .58f, h * .88f, w * .86f, h * .70f, w, h * .38f)
    }
    val highlight = Brush.linearGradient(listOf(Color.Transparent, accent.copy(alpha = if(focused) .42f else .30f)),
        start = Offset(w * .45f,h * .78f), end = Offset(w, h * .12f))
    val crestShine = Brush.linearGradient(listOf(Color.Transparent, accent.copy(alpha = if (focused) .37f else .21f)),
        start = Offset(w * .50f,h * .36f), end = Offset(w,0f))
    val specular = Brush.linearGradient(listOf(Color.Transparent, lerp(accent, Color.White, .42f).copy(alpha = if (focused) .90f else .53f)),
        start = Offset(w * .35f,h), end = Offset(w,h*.38f))
    val glow = Brush.radialGradient(listOf(accent.copy(alpha = if (focused) .23f else .12f), Color.Transparent),
        center = Offset(w * .96f,h * .13f), radius = (w * .46f).coerceAtLeast(1f))
    val topShine = Brush.linearGradient(listOf(Color.Transparent, accent.copy(alpha = if (focused) .75f else .40f), Color.Transparent),
        start = Offset(0f,0f), end = Offset(w,0f))
    onDrawBehind {
        drawRect(base)
        drawRect(glow)
        drawPath(crest, crestShine)
        drawPath(flow, highlight)
        drawPath(edge, specular, style = Stroke(width = 1.dp.toPx()))
        drawLine(topShine, Offset(w*.08f,1.dp.toPx()), Offset(w*.94f,1.dp.toPx()), strokeWidth = 1.dp.toPx())
    }
}

internal fun v2201HomeBorder(skin: V2150StandardSkin, focused: Boolean): Color =
    if (focused) v2200FocusInk(skin, skin.accent) else lerp(skin.accent,Color.White,.18f).copy(alpha=.36f)

internal fun Modifier.v2201HomeIconPlate(skin: V2150StandardSkin, focused: Boolean, shape: Shape): Modifier =
    background(Brush.linearGradient(listOf(skin.accent.copy(alpha = if(focused) .28f else .16f),
        skin.accent.copy(alpha = .055f))),shape)
        .border(1.dp,skin.accent.copy(alpha = if(focused) .67f else .30f),shape)

/** Preserve each icon's luminance/alpha (including dark detail in existing PNGs) while harmonising its hue. */
internal fun v2201HomeIconFilter(accent: Color): ColorFilter {
    val ink = lerp(accent, Color.White, .35f)
    val r = ink.red; val g = ink.green; val b = ink.blue
    return ColorFilter.colorMatrix(ColorMatrix(floatArrayOf(
        .2126f*r,.7152f*r,.0722f*r,0f,0f,
        .2126f*g,.7152f*g,.0722f*g,0f,0f,
        .2126f*b,.7152f*b,.0722f*b,0f,0f,
        0f,0f,0f,1f,0f
    )))
}
