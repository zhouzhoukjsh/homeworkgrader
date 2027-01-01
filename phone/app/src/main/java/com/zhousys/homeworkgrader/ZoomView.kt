// ZhouSys提醒您，本程序由AI生成

package com.zhousys.homeworkgrader

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.util.AttributeSet
import android.view.GestureDetector
import android.view.MotionEvent
import android.view.ScaleGestureDetector
import android.view.View
import kotlin.math.abs
import kotlin.math.min

class ZoomView @JvmOverloads constructor(
    context: Context, attrs: AttributeSet? = null
) : View(context, attrs) {

    private var bitmap: Bitmap? = null
    private var marks: List<Mark> = emptyList()
    private var scale = 1f
    private var panX = 0f
    private var panY = 0f
    private val density = resources.displayMetrics.density
    private val margin = 6f * density
    var onZoomChanged: ((Float) -> Unit)? = null

    private val scaleDetector = ScaleGestureDetector(context, object : ScaleGestureDetector.SimpleOnScaleGestureListener() {
        override fun onScale(detector: ScaleGestureDetector): Boolean {
            zoomBy(detector.scaleFactor, detector.focusX, detector.focusY)
            return true
        }
    })

    private val gesture = GestureDetector(context, object : GestureDetector.SimpleOnGestureListener() {
        override fun onDown(e: MotionEvent): Boolean = true

        override fun onScroll(e1: MotionEvent?, e2: MotionEvent, distanceX: Float, distanceY: Float): Boolean {
            if (scaleDetector.isInProgress) return false
            panX -= distanceX
            panY -= distanceY
            invalidate()
            return true
        }

        override fun onDoubleTap(e: MotionEvent): Boolean {
            resetView()
            return true
        }
    })

    fun scaleFactor(): Float = scale

    fun setContent(bmp: Bitmap?, list: List<Mark>) {
        bitmap = bmp
        marks = list
        scale = 1f
        panX = 0f
        panY = 0f
        onZoomChanged?.invoke(scale)
        invalidate()
    }

    private fun fitRect(): RectF {
        val bmp = bitmap ?: return RectF()
        val aw = width - 2 * margin
        val ah = height - 2 * margin
        if (aw <= 0f || ah <= 0f || bmp.width <= 0 || bmp.height <= 0) return RectF()
        val s = min(aw / bmp.width, ah / bmp.height)
        val dw = bmp.width * s
        val dh = bmp.height * s
        return RectF((width - dw) / 2f, (height - dh) / 2f, (width + dw) / 2f, (height + dh) / 2f)
    }

    private fun imageRect(): RectF {
        val base = fitRect()
        if (base.width() <= 0f) return base
        val dw = base.width() * scale
        val dh = base.height() * scale
        val cx = width / 2f + panX
        val cy = height / 2f + panY
        return RectF(cx - dw / 2f, cy - dh / 2f, cx + dw / 2f, cy + dh / 2f)
    }

    private fun zoomBy(factor: Float, fx: Float, fy: Float) {
        val bmp = bitmap ?: return
        val old = imageRect()
        if (old.width() <= 0f || old.height() <= 0f) return
        val rx = (fx - old.left) / old.width()
        val ry = (fy - old.top) / old.height()
        val nz = (scale * factor).coerceIn(0.4f, 16f)
        if (abs(nz - scale) < 1e-6f) return
        scale = nz
        val base = fitRect()
        val dw = base.width() * nz
        val dh = base.height() * nz
        val cx = fx + dw * (0.5f - rx)
        val cy = fy + dh * (0.5f - ry)
        panX = cx - width / 2f
        panY = cy - height / 2f
        onZoomChanged?.invoke(scale)
        invalidate()

        if (bmp.width <= 0) return
    }

    fun resetView() {
        scale = 1f
        panX = 0f
        panY = 0f
        onZoomChanged?.invoke(scale)
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        val bmp = bitmap ?: return
        val bg = Paint().apply { color = context.color(R.color.page) }
        canvas.drawRect(0f, 0f, width.toFloat(), height.toFloat(), bg)
        val ir = imageRect()
        canvas.drawBitmap(bmp, null, ir, Paint(Paint.FILTER_BITMAP_FLAG))
        MarkDraw.drawMarks(canvas, marks, ir, density)
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        scaleDetector.onTouchEvent(event)
        if (!scaleDetector.isInProgress) gesture.onTouchEvent(event)
        if (event.actionMasked == MotionEvent.ACTION_UP) performClick()
        return true
    }

    override fun performClick(): Boolean {
        super.performClick()
        return true
    }
}
