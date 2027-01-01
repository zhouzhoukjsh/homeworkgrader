// ZhouSys提醒您，本程序由AI生成

package com.zhousys.homeworkgrader

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.DashPathEffect
import android.graphics.Paint
import android.graphics.RectF
import android.util.AttributeSet
import android.view.GestureDetector
import android.view.MotionEvent
import android.view.View
import kotlin.math.min

class AnnotatedView @JvmOverloads constructor(
    context: Context, attrs: AttributeSet? = null
) : View(context, attrs) {

    private var bitmap: Bitmap? = null
    private var marks: List<Mark> = emptyList()
    private val density = resources.displayMetrics.density
    private val margin = 6f * density
    var onClickImage: (() -> Unit)? = null

    private val gesture = GestureDetector(context, object : GestureDetector.SimpleOnGestureListener() {
        override fun onDown(e: MotionEvent): Boolean = true

        override fun onSingleTapUp(e: MotionEvent): Boolean {
            onClickImage?.invoke()
            return true
        }
    })

    fun hasImage(): Boolean = bitmap != null
    fun imageSize(): Pair<Int, Int>? = bitmap?.let { Pair(it.width, it.height) }

    fun setImage(bmp: Bitmap?) {
        bitmap = bmp
        invalidate()
    }

    fun setMarks(list: List<Mark>) {
        marks = list
        invalidate()
    }

    private fun imageRect(): RectF {
        val bmp = bitmap ?: return RectF()
        val aw = width - 2 * margin
        val ah = height - 2 * margin
        if (aw <= 0f || ah <= 0f || bmp.width <= 0 || bmp.height <= 0) return RectF()
        val s = min(aw / bmp.width, ah / bmp.height)
        val dw = bmp.width * s
        val dh = bmp.height * s
        return RectF((width - dw) / 2f, (height - dh) / 2f, (width + dw) / 2f, (height + dh) / 2f)
    }

    override fun onDraw(canvas: Canvas) {
        val bmp = bitmap
        if (bmp == null) {
            drawEmpty(canvas)
            return
        }
        val ir = imageRect()
        canvas.drawBitmap(bmp, null, ir, Paint(Paint.FILTER_BITMAP_FLAG))
        MarkDraw.drawMarks(canvas, marks, ir, density)
    }

    private fun drawEmpty(canvas: Canvas) {
        val r = RectF(10f * density, 10f * density, width - 10f * density, height - 10f * density)
        if (r.width() <= 0f || r.height() <= 0f) return
        val fill = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = context.color(R.color.canvas_empty_bg) }
        canvas.drawRoundRect(r, 12f * density, 12f * density, fill)
        val p = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.STROKE
            color = context.color(R.color.canvas_empty_stroke)
            strokeWidth = 1.4f * density
            pathEffect = DashPathEffect(floatArrayOf(6f * density, 4f * density), 0f)
        }
        canvas.drawRoundRect(r, 12f * density, 12f * density, p)
        val tp = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = context.color(R.color.muted)
            textSize = 13f * resources.displayMetrics.scaledDensity
            textAlign = Paint.Align.CENTER
        }
        val fm = tp.fontMetrics
        canvas.drawText("未选择图片", r.centerX(), r.centerY() - (fm.ascent + fm.descent) / 2f, tp)
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        gesture.onTouchEvent(event)
        if (event.actionMasked == MotionEvent.ACTION_UP) performClick()
        return true
    }

    override fun performClick(): Boolean {
        super.performClick()
        return true
    }
}
