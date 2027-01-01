// ZhouSys提醒您，本程序由AI生成

package com.zhousys.homeworkgrader

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Typeface
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.text.TextUtils
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import com.zhousys.homeworkgrader.databinding.ActivityProcessBinding
import java.io.File
import java.util.concurrent.Executors
import kotlin.math.min

class ProcessActivity : AppCompatActivity() {
    private lateinit var b: ActivityProcessBinding
    private lateinit var store: PhoneStore
    private val handler = Handler(Looper.getMainLooper())
    private val imgExec = Executors.newFixedThreadPool(3)
    private var sinceLine = 0
    private var busy = false
    private var emptyView: TextView? = null

    private val emptyText = "暂无批改过程记录，AI 开始批改后，这里会按顺序显示所有照片的批改过程。"

    private val pollRunnable = object : Runnable {
        override fun run() {
            poll()
            handler.postDelayed(this, 1000)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        b = ActivityProcessBinding.inflate(layoutInflater)
        setContentView(b.root)
        applySystemBarsPadding(b.root)
        store = PhoneStore(this)
        b.btnBack.setOnClickListener { finish() }
        val dot = infoDot(this, "AI 按顺序批改所有照片的全局过程：思考、步骤与过程图片都会实时追加到这里。", 18)
        b.procInfoHost.addView(dot, LinearLayout.LayoutParams(dp(18), dp(18)))
        showEmpty()
    }

    override fun onResume() {
        super.onResume()
        handler.removeCallbacks(pollRunnable)
        handler.post(pollRunnable)
    }

    override fun onPause() {
        super.onPause()
        handler.removeCallbacks(pollRunnable)
    }

    override fun onDestroy() {
        super.onDestroy()
        handler.removeCallbacksAndMessages(null)
        imgExec.shutdownNow()
    }

    private fun showEmpty() {
        b.procBox.removeAllViews()
        val tv = TextView(this).apply {
            text = emptyText
            textSize = 12f
            setTextColor(color(R.color.muted))
            setLineSpacing(0f, 1.15f)
        }
        emptyView = tv
        b.procBox.addView(tv)
    }

    private fun poll() {
        if (busy || !store.paired) return
        busy = true
        val ip = store.pcIp
        val port = store.pcPort
        val id = store.phoneId
        val token = store.pcToken
        val since = sinceLine
        Thread {
            val resp = LanClient.pollResults(ip, port, id, token, emptyList(), since)
            runOnUiThread {
                busy = false
                if (!resp.ok) return@runOnUiThread
                if (resp.total < since) {

                    sinceLine = 0
                    showEmpty()
                }
                if (emptyView != null && resp.progress.isNotEmpty()) {
                    b.procBox.removeAllViews()
                    emptyView = null
                }
                for (e in resp.progress) {
                    val v = buildEntry(e) ?: continue
                    b.procBox.addView(v)
                }
                sinceLine = resp.total
                if (resp.progress.isNotEmpty()) {
                    b.procScroll.post { b.procScroll.fullScroll(View.FOCUS_DOWN) }
                }
            }
        }.start()
    }

    private fun buildEntry(e: LanClient.ProgressEntry): View? {
        return when (e.type) {
            "image" -> buildImage(e.image, if (e.title.isNotEmpty()) e.title else e.text, e.file)
            "think" -> buildText("思考", color(R.color.blue), color(R.color.blue_light), e.text, e.file)
            "done" -> buildText("完成", color(R.color.primary_dark), color(R.color.primary_light), e.text.ifEmpty { "批改完成" }, e.file)
            else -> {
                val body = e.text.ifEmpty { e.title }
                if (body.isEmpty()) null else buildText("步骤", color(R.color.muted), color(R.color.page), body, e.file)
            }
        }
    }

    private fun buildText(tag: String, fg: Int, bg: Int, text: String, file: String): View? {
        if (text.isEmpty()) return null
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.TOP
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                bottomMargin = dp(10)
            }
        }
        val tagTv = TextView(this).apply {
            this.text = tag
            textSize = 11f
            typeface = Typeface.DEFAULT_BOLD
            setTextColor(fg)
            background = roundedBg(bg, 6f, null, ctx = this@ProcessActivity)
            setPadding(dp(6), dp(2), dp(6), dp(2))
        }
        row.addView(tagTv)
        if (file.isNotEmpty()) {
            val ftv = TextView(this).apply {
                this.text = file
                textSize = 11f
                setTextColor(color(R.color.muted))
                maxWidth = dp(110)
                ellipsize = TextUtils.TruncateAt.END
                isSingleLine = true
                setPadding(dp(6), dp(2), 0, 0)
            }
            row.addView(ftv)
        }
        val tv = TextView(this).apply {
            this.text = text
            textSize = 13f
            setTextColor(color(R.color.ink))
            setLineSpacing(0f, 1.15f)
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply {
                marginStart = dp(6)
            }
        }
        row.addView(tv)
        return row
    }

    private fun buildImage(raw: String, caption: String, file: String): View {
        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                bottomMargin = dp(12)
            }
        }
        val head = listOf(file, caption).filter { it.isNotEmpty() }.joinToString("　")
        if (head.isNotEmpty()) {
            val tv = TextView(this).apply {
                text = head
                textSize = 12f
                setTextColor(color(R.color.muted))
                setLineSpacing(0f, 1.1f)
            }
            col.addView(tv)
        }
        val iv = ImageView(this).apply {
            scaleType = ImageView.ScaleType.FIT_CENTER
            setBackgroundColor(color(R.color.image_ph))
            contentDescription = null
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(120)).apply {
                topMargin = dp(4)
            }
        }
        col.addView(iv)
        val name = basename(raw)
        if (name.isNotEmpty()) {
            val cached = File(store.procCacheDir, name)
            if (cached.exists()) {
                val bmp = BitmapFactory.decodeFile(cached.absolutePath)
                if (bmp != null) {
                    showImage(iv, bmp)
                    return col
                }
            }
            loadImage(name, iv)
        }
        return col
    }

    private fun showImage(iv: ImageView, bmp: Bitmap) {
        iv.setImageBitmap(bmp)
        val availW = resources.displayMetrics.widthPixels - dp(32)
        var h = if (bmp.width > 0) (availW.toLong() * bmp.height / bmp.width).toInt() else dp(120)
        val maxH = dp(440)
        h = min(h, maxH).coerceAtLeast(dp(60))
        iv.layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, h)
    }

    private fun loadImage(name: String, iv: ImageView) {
        if (!store.paired) return
        val ip = store.pcIp
        val port = store.pcPort
        val id = store.phoneId
        val token = store.pcToken
        imgExec.execute {
            val data = LanClient.fetchImage(ip, port, id, token, name) ?: return@execute
            try {
                val f = File(store.procCacheDir, name)
                f.writeBytes(data)
                val bmp = BitmapFactory.decodeFile(f.absolutePath) ?: return@execute
                runOnUiThread {
                    if (!isFinishing && !isDestroyed) showImage(iv, bmp)
                }
            } catch (_: Exception) {
            }
        }
    }

    private fun basename(p: String): String {
        return p.replace('\\', '/').substringAfterLast('/').trim()
    }
}
