// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
// Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
package com.therudywolf.nocturne.pusher

import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ColorFilter
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PixelFormat
import android.graphics.Rect
import android.graphics.drawable.Drawable

/**
 * Плитка платы (STYLE_CYBER): тонкий контур со срезанным правым верхним углом
 * и толстый акцент слева сверху — как плитки на циферблате.
 */
class CutCorner(
    private val stroke: Int,
    private val fill: Int,
    private val dp: Float,
) : Drawable() {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val path = Path()
    private var pressed = false
    private var enabled = true

    override fun onBoundsChange(bounds: Rect) {
        val inset = dp // половина двухпиксельного (в dp) контура
        val cut = 10 * dp
        val l = bounds.left + inset
        val t = bounds.top + inset
        val r = bounds.right - inset
        val b = bounds.bottom - inset
        path.rewind()
        path.moveTo(l, t)
        path.lineTo(r - cut, t)
        path.lineTo(r, t + cut)
        path.lineTo(r, b)
        path.lineTo(l, b)
        path.close()
    }

    override fun draw(canvas: Canvas) {
        val dim = if (enabled) 255 else 80
        paint.style = Paint.Style.FILL
        paint.color = fill
        val base = Color.alpha(fill)
        paint.alpha = (if (pressed) minOf(255, base * 2 + 70) else base) * dim / 255
        canvas.drawPath(path, paint)

        paint.style = Paint.Style.STROKE
        paint.strokeWidth = 2 * dp
        paint.color = stroke
        paint.alpha = dim
        canvas.drawPath(path, paint)

        paint.style = Paint.Style.FILL
        val b = bounds
        canvas.drawRect(b.left.toFloat(), b.top.toFloat(), b.left + b.width() * 0.28f, b.top + 4 * dp, paint)
    }

    override fun isStateful() = true

    override fun onStateChange(state: IntArray): Boolean {
        val p = android.R.attr.state_pressed in state
        val e = android.R.attr.state_enabled in state
        if (p == pressed && e == enabled) return false
        pressed = p
        enabled = e
        invalidateSelf()
        return true
    }

    override fun setAlpha(alpha: Int) = Unit

    override fun setColorFilter(colorFilter: ColorFilter?) = Unit

    @Deprecated("Deprecated in Java")
    override fun getOpacity() = PixelFormat.TRANSLUCENT
}

/** Пунктирная полоса платы — под заголовком. */
class Dashes(color: Int, private val dp: Float) : Drawable() {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { this.color = color }

    override fun draw(canvas: Canvas) {
        val b = bounds
        val dash = 7 * dp
        val gap = 3 * dp
        var x = b.left.toFloat()
        while (x < b.right) {
            canvas.drawRect(x, b.top.toFloat(), minOf(x + dash, b.right.toFloat()), b.bottom.toFloat(), paint)
            x += dash + gap
        }
    }

    override fun setAlpha(alpha: Int) = Unit

    override fun setColorFilter(colorFilter: ColorFilter?) = Unit

    @Deprecated("Deprecated in Java")
    override fun getOpacity() = PixelFormat.TRANSLUCENT
}
