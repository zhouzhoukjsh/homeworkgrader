// ZhouSys提醒您，本程序由AI生成

package com.zhousys.homeworkgrader

import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PointF
import android.graphics.RectF
import android.graphics.Typeface
import kotlin.math.max
import kotlin.math.min

object MarkDraw {
    private const val GREEN = "#16A05A"
    private const val RED = "#EF4B43"
    private const val ORANGE = "#F59A18"

    fun markRadius(m: Mark, ir: RectF, density: Float): Float {
        return max(7f * density, (m.size * min(ir.width(), ir.height()) * 0.5).toFloat())
    }

    fun markCenter(m: Mark, ir: RectF, density: Float): PointF {
        val rad = markRadius(m, ir, density)
        var cx = ir.left + (m.x * ir.width()).toFloat()
        var cy = ir.top + (m.y * ir.height()).toFloat()
        val leftExt = when (m.type) {
            TICK -> 0.86f
            CROSS -> 0.68f
            else -> 0.55f
        }
        val answer = m.userAnswer.trim()
        val n = answer.length.coerceIn(1, 8)
        val halfW = 0.5f + 0.42f * (n - 1)
        cx += rad * (halfW + leftExt + 0.18f)
        cy -= rad * 0.15f
        if (ir.width() > 0) cx = min(cx, ir.right - rad * 0.95f)
        return PointF(cx, cy)
    }

    fun drawMarks(canvas: Canvas, marks: List<Mark>, ir: RectF, density: Float) {
        if (marks.isEmpty() || ir.width() <= 0f) return
        for (m in marks) {
            val rad = markRadius(m, ir, density)
            val c = markCenter(m, ir, density)
            if (m.type == UNCLEAR || m.type == UNANSWERED) {
                drawQuestionMark(canvas, c, rad, density)
                continue
            }
            val w = max(3f * density, rad * 0.26f)
            val halo = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                style = Paint.Style.STROKE
                color = Color.argb(215, 255, 255, 255)
                strokeWidth = w + 3.2f * density
                strokeCap = Paint.Cap.ROUND
                strokeJoin = Paint.Join.ROUND
            }
            val ink = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                style = Paint.Style.STROKE
                color = Color.parseColor(if (m.type == TICK) GREEN else RED)
                strokeWidth = w
                strokeCap = Paint.Cap.ROUND
                strokeJoin = Paint.Join.ROUND
            }
            if (m.type == TICK) {
                val path = Path().apply {
                    moveTo(c.x - rad * 0.86f, c.y + rad * 0.02f)
                    lineTo(c.x - rad * 0.22f, c.y + rad * 0.70f)
                    lineTo(c.x + rad * 0.92f, c.y - rad * 0.70f)
                }
                canvas.drawPath(path, halo)
                canvas.drawPath(path, ink)
            } else {
                val x1 = c.x - rad * 0.68f
                val y1 = c.y - rad * 0.68f
                val x2 = c.x + rad * 0.68f
                val y2 = c.y + rad * 0.68f
                canvas.drawLine(x1, y1, x2, y2, halo)
                canvas.drawLine(x2, y1, x1, y2, halo)
                canvas.drawLine(x1, y1, x2, y2, ink)
                canvas.drawLine(x2, y1, x1, y2, ink)
            }
        }
    }

    private fun drawQuestionMark(canvas: Canvas, c: PointF, rad: Float, density: Float) {
        val size = max(14f * density, rad * 2.4f)
        val tp = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            textSize = size
            typeface = Typeface.DEFAULT_BOLD
            textAlign = Paint.Align.CENTER
        }
        val fm = tp.fontMetrics
        val baseline = c.y - (fm.ascent + fm.descent) / 2f
        val halo = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.STROKE
            textSize = size
            typeface = Typeface.DEFAULT_BOLD
            textAlign = Paint.Align.CENTER
            color = Color.argb(225, 255, 255, 255)
            strokeWidth = max(2.5f * density, rad * 0.18f)
            strokeCap = Paint.Cap.ROUND
            strokeJoin = Paint.Join.ROUND
        }
        canvas.drawText("?", c.x, baseline, halo)
        tp.color = Color.parseColor(ORANGE)
        canvas.drawText("?", c.x, baseline, tp)
    }
}
