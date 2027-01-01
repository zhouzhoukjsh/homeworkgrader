// ZhouSys提醒您，本程序由AI生成

package com.zhousys.homeworkgrader

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.ColorDrawable
import android.graphics.drawable.GradientDrawable
import android.util.TypedValue
import android.view.Gravity
import android.view.LayoutInflater
import android.view.View
import android.view.Window
import android.widget.LinearLayout
import android.widget.TextView
import androidx.appcompat.app.AlertDialog
import androidx.core.content.ContextCompat
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat

fun applySystemBarsPadding(root: View) {
    ViewCompat.setOnApplyWindowInsetsListener(root) { v, insets ->
        val bars = insets.getInsets(
            WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.ime()
        )
        v.setPadding(bars.left, bars.top, bars.right, bars.bottom)
        insets
    }
}

fun Context.dp(v: Int): Int = (v * resources.displayMetrics.density + 0.5f).toInt()
fun Context.dpF(v: Float): Float = v * resources.displayMetrics.density

fun Context.color(id: Int): Int = ContextCompat.getColor(this, id)

fun Context.sp(v: Float): Float = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, v, resources.displayMetrics).let { it }

fun roundedBg(color: Int, radiusDp: Float, strokeColor: Int? = null, strokeDp: Float = 1f, ctx: Context): GradientDrawable {
    val g = GradientDrawable()
    g.shape = GradientDrawable.RECTANGLE
    g.cornerRadius = ctx.dpF(radiusDp)
    g.setColor(color)
    if (strokeColor != null) g.setStroke(ctx.dp(strokeDp.toInt()).coerceAtLeast(1), strokeColor)
    return g
}

fun infoDot(ctx: Context, text: String, sizeDp: Int = 18): TextView {
    val tv = TextView(ctx)
    tv.text = "i"
    tv.gravity = Gravity.CENTER
    tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11f)
    tv.typeface = Typeface.DEFAULT_BOLD
    tv.setTextColor(ctx.color(R.color.muted))
    val g = GradientDrawable()
    g.shape = GradientDrawable.OVAL
    g.setColor(Color.TRANSPARENT)
    g.setStroke(ctx.dp(1).coerceAtLeast(1), ctx.color(R.color.muted))
    tv.background = g
    tv.setOnClickListener { showInfo(ctx, text) }
    return tv
}

fun showInfo(ctx: Context, text: String, title: String = "说明") {
    AlertDialog.Builder(ctx, R.style.Dialog_HomeworkGrader)
        .setTitle(title)
        .setMessage(text)
        .setPositiveButton("知道了", null)
        .show()
}

fun showAbout(ctx: Context) {
    val view = LayoutInflater.from(ctx).inflate(R.layout.dialog_about, null)
    val dlg = android.app.Dialog(ctx)
    dlg.requestWindowFeature(Window.FEATURE_NO_TITLE)
    dlg.setContentView(view)
    val w = dlg.window
    if (w != null) {
        w.setBackgroundDrawable(ColorDrawable(Color.TRANSPARENT))
        val width = (ctx.resources.displayMetrics.widthPixels * 0.86f).toInt()
        w.setLayout(width, android.view.ViewGroup.LayoutParams.WRAP_CONTENT)
    }
    view.findViewById<TextView>(R.id.aboutVersion).text = "v" + AppInfo.VERSION
    view.findViewById<View>(R.id.btnAboutOk).setOnClickListener { dlg.dismiss() }
    dlg.show()
}
