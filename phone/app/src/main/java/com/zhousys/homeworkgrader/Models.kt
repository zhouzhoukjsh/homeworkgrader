// ZhouSys提醒您，本程序由AI生成

package com.zhousys.homeworkgrader

import org.json.JSONArray
import org.json.JSONObject

const val TICK = "tick"
const val CROSS = "cross"
const val UNCLEAR = "unclear"
const val UNANSWERED = "unanswered"

private val TICK_WORDS = setOf("tick", "check", "correct", "right", "✓", "√", "对钩", "对")
private val CROSS_WORDS = setOf("cross", "wrong", "×", "✗", "x", "叉")
private val UNCLEAR_WORDS = setOf("unclear", "unknown", "illegible", "看不清", "不清晰", "?")
private val UNANSWERED_WORDS = setOf(
    "unanswered", "no_answer", "noanswer", "blank", "empty", "missing",
    "未作答", "未答", "空白", "没做", "未做"
)

data class Mark(
    val type: String,
    val x: Double,
    val y: Double,
    val size: Double = 0.06,
    val question: String = "",
    val correctAnswer: String = "",
    val userAnswer: String = "",
    val note: String = ""
)

data class ResultData(
    val summary: String = "",
    val marks: List<Mark> = emptyList(),
    val done: Boolean = true
) {
    fun toJson(): JSONObject {
        val o = JSONObject()
        o.put("summary", summary)
        o.put("done", done)
        val arr = JSONArray()
        for (m in marks) {
            val mo = JSONObject()
            mo.put("type", m.type)
            mo.put("x", m.x)
            mo.put("y", m.y)
            mo.put("size", m.size)
            mo.put("question", m.question)
            mo.put("correct_answer", m.correctAnswer)
            mo.put("user_answer", m.userAnswer)
            mo.put("note", m.note)
            arr.put(mo)
        }
        o.put("marks", arr)
        return o
    }

    companion object {
        fun fromJson(obj: JSONObject?): ResultData? {
            if (obj == null) return null
            var summary = obj.optString("summary", "")
            if (summary.isEmpty()) summary = obj.optString("comment", "")
            if (summary.isEmpty()) summary = obj.optString("overall", "")
            summary = summary.trim()
            var rawMarks = obj.optJSONArray("marks")
            if (rawMarks == null) rawMarks = obj.optJSONArray("annotations")
            val marks = normalizeMarks(rawMarks, 0f, 0f)
            val doneVal = obj.opt("done")
            val done = when {
                doneVal == null || doneVal == JSONObject.NULL -> {
                    val st = obj.optString("status", "").trim().lowercase()
                    st != "partial" && st != "in_progress" && st != "批改中"
                }
                doneVal is String -> {
                    val s = doneVal.trim().lowercase()
                    s != "false" && s != "0" && s != "no" && s != "partial"
                }
                else -> obj.optBoolean("done", true)
            }
            return ResultData(summary, marks, done)
        }
    }
}

fun normalizeMarks(raw: JSONArray?, imgW: Float, imgH: Float): List<Mark> {
    if (raw == null) return emptyList()
    val out = ArrayList<Mark>()
    for (i in 0 until raw.length()) {
        val m = raw.optJSONObject(i) ?: continue
        val kind0 = m.optString("type", "").trim().lowercase()
        val kind = when {
            kind0 in TICK_WORDS -> TICK
            kind0 in CROSS_WORDS -> CROSS
            kind0 in UNCLEAR_WORDS -> UNCLEAR
            kind0 in UNANSWERED_WORDS -> UNANSWERED
            else -> continue
        }
        var x: Double? = null
        var y: Double? = null

        val region = m.optJSONArray("region")
        if (region != null && region.length() == 4) {
            try {
                val x0 = region.getDouble(0)
                val y0 = region.getDouble(1)
                val x1 = region.getDouble(2)
                val y1 = region.getDouble(3)
                if (x1 > x0 && y1 > y0) {
                    val bx = m.getDouble("bx")
                    val by = m.getDouble("by")
                    x = (x0 + bx * (x1 - x0)).coerceIn(0.0, 1.0)
                    y = (y0 + by * (y1 - y0)).coerceIn(0.0, 1.0)
                }
            } catch (_: Exception) {
            }
        }
        if (x == null || y == null) {
            if (!m.has("x") || !m.has("y")) continue
            var xx: Double
            var yy: Double
            try {
                xx = m.getDouble("x")
                yy = m.getDouble("y")
            } catch (_: Exception) {
                continue
            }
            if ((kotlin.math.abs(xx) > 1.0 || kotlin.math.abs(yy) > 1.0) && imgW > 0 && imgH > 0) {
                xx /= imgW.toDouble()
                yy /= imgH.toDouble()
            }
            x = xx.coerceIn(0.0, 1.0)
            y = yy.coerceIn(0.0, 1.0)
        }
        val size = (m.optDouble("size", 0.06).let { if (it.isNaN()) 0.06 else it }).coerceIn(0.025, 0.25)
        var question = m.optString("question", "")
        if (question.isEmpty()) question = m.optString("stem", "")
        var correct = m.optString("correct_answer", "")
        if (correct.isEmpty()) correct = m.optString("answer", "")
        var user = m.optString("user_answer", "")
        if (user.isEmpty()) user = m.optString("student_answer", "")
        out.add(
            Mark(
                type = kind, x = x, y = y, size = size,
                question = question.trim(),
                correctAnswer = correct.trim(),
                userAnswer = user.trim(),
                note = m.optString("note", "").trim()
            )
        )
    }
    return out
}

fun marksToJson(marks: List<Mark>): String {
    return ResultData("", marks, true).toJson().getJSONArray("marks").toString()
}

fun marksFromJson(text: String): List<Mark> {
    return try {
        normalizeMarks(JSONArray(text), 0f, 0f)
    } catch (_: Exception) {
        emptyList()
    }
}

data class Item(
    var path: String,
    var name: String,
    var taskId: String = "",
    var result: ResultData? = null,
    var recheck: Boolean = false
) {
    fun toJson(): JSONObject {
        val o = JSONObject()
        o.put("path", path)
        o.put("name", name)
        o.put("taskId", taskId)
        o.put("recheck", recheck)
        if (result != null) o.put("result", result!!.toJson()) else o.put("result", JSONObject.NULL)
        return o
    }

    companion object {
        fun fromJson(o: JSONObject): Item {
            return Item(
                path = o.optString("path", ""),
                name = o.optString("name", ""),
                taskId = o.optString("taskId", ""),
                result = if (o.has("result") && !o.isNull("result")) ResultData.fromJson(o.optJSONObject("result")) else null,
                recheck = o.optBoolean("recheck", false)
            )
        }
    }
}
