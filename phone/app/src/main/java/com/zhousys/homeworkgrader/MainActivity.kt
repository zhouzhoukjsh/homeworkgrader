// ZhouSys提醒您，本程序由AI生成

package com.zhousys.homeworkgrader

import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Typeface
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.text.Editable
import android.text.TextWatcher
import android.util.LruCache
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.appcompat.app.AppCompatDelegate
import androidx.core.content.FileProvider
import com.zhousys.homeworkgrader.databinding.ActivityMainBinding
import java.io.File
import java.util.UUID
import kotlin.math.min

class MainActivity : AppCompatActivity() {
    private lateinit var b: ActivityMainBinding
    private lateinit var store: PhoneStore
    private val items = ArrayList<Item>()
    private var index = 0
    private var batch = ""
    private var noteText = ""
    private var polling = false
    private var uploading = false
    private var captureFile: File? = null
    private val handler = Handler(Looper.getMainLooper())

    private val bitmapCache = object : LruCache<String, Bitmap>(24 * 1024 * 1024) {
        override fun sizeOf(key: String, value: Bitmap): Int = value.allocationByteCount
    }

    private val takePicture = registerForActivityResult(ActivityResultContracts.TakePicture()) { ok ->
        if (ok) onCaptured()
    }

    private val pickImages = registerForActivityResult(ActivityResultContracts.PickMultipleVisualMedia(20)) { uris ->
        if (uris.isNotEmpty()) onPicked(uris)
    }

    private val saveRunnable = Runnable { saveNow() }

    private val pollRunnable = object : Runnable {
        override fun run() {
            pollOnce()
            handler.postDelayed(this, 1500)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {

        val darkMode = getSharedPreferences("hw_grader", MODE_PRIVATE).getBoolean("dark_mode", false)
        AppCompatDelegate.setDefaultNightMode(
            if (darkMode) AppCompatDelegate.MODE_NIGHT_YES else AppCompatDelegate.MODE_NIGHT_NO
        )
        super.onCreate(savedInstanceState)
        b = ActivityMainBinding.inflate(layoutInflater)
        setContentView(b.root)
        applySystemBarsPadding(b.root)
        store = PhoneStore(this)

        b.swDark.isChecked = darkMode
        b.swDark.setOnCheckedChangeListener { _, checked ->
            store.darkMode = checked
            AppCompatDelegate.setDefaultNightMode(
                if (checked) AppCompatDelegate.MODE_NIGHT_YES else AppCompatDelegate.MODE_NIGHT_NO
            )
        }

        val dot = infoDot(this, TITLE_NOTE, 18)
        b.titleInfoHost.addView(dot, LinearLayout.LayoutParams(dp(18), dp(18)))

        b.pairBar.setOnClickListener { startActivity(Intent(this, PairActivity::class.java)) }
        b.btnAbout.setOnClickListener { showAbout(this) }
        b.canvas.onClickImage = { openZoom() }
        b.btnPrev.setOnClickListener { step(-1) }
        b.btnNext.setOnClickListener { step(1) }
        b.btnJump.setOnClickListener { jumpToDoing() }
        b.btnProcess.setOnClickListener { startActivity(Intent(this, ProcessActivity::class.java)) }
        b.btnPick.setOnClickListener { showPickMenu() }
        b.btnSend.setOnClickListener { send() }
        b.noteEdit.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {}
            override fun afterTextChanged(s: Editable?) {
                noteText = s?.toString() ?: ""
                handler.removeCallbacks(saveRunnable)
                handler.postDelayed(saveRunnable, 500)
            }
        })

        val st = store.loadState()
        items.addAll(st.items)
        index = st.current
        noteText = st.note
        batch = st.batch
        if (items.isNotEmpty() && batch.isEmpty()) batch = store.newBatchId()
        b.noteEdit.setText(noteText)
        refreshPairBar()
        renderAll()
    }

    override fun onResume() {
        super.onResume()
        refreshPairBar()
        handler.removeCallbacks(pollRunnable)
        handler.post(pollRunnable)
        renderAll()
    }

    override fun onPause() {
        super.onPause()
        handler.removeCallbacks(pollRunnable)
        handler.removeCallbacks(saveRunnable)
        saveNow()
    }

    override fun onDestroy() {
        super.onDestroy()
        handler.removeCallbacksAndMessages(null)
    }

    private fun saveNow() {
        store.saveState(items, index, noteText, batch)
    }

    private fun toast(msg: String) {
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()
    }

    private fun refreshPairBar() {
        b.pairText.text = if (store.paired) "已配对电脑：${store.pcName}（${store.pcIp}）" else "未配对电脑，点击配对"
    }

    private fun showPickMenu() {
        AlertDialog.Builder(this, R.style.Dialog_HomeworkGrader)
            .setItems(arrayOf("拍照", "从相册选择")) { _, which ->
                if (which == 0) launchCamera() else launchGallery()
            }
            .show()
    }

    private fun launchCamera() {
        val f = File(store.cameraDir, "capture.jpg")
        try {
            if (f.exists()) f.delete()
        } catch (_: Exception) {
        }
        captureFile = f
        try {
            val uri = FileProvider.getUriForFile(this, "$packageName.fileprovider", f)
            takePicture.launch(uri)
        } catch (e: Exception) {
            captureFile = null
            toast("无法打开相机")
        }
    }

    private fun launchGallery() {
        try {
            pickImages.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
        } catch (e: Exception) {
            toast("无法打开相册")
        }
    }

    private fun onCaptured() {
        val f = captureFile ?: return
        captureFile = null
        Thread {
            val saved = store.saveCameraFile(f)
            runOnUiThread {
                try {
                    f.delete()
                } catch (_: Exception) {
                }
                if (saved == null) {
                    toast("照片读取失败")
                    return@runOnUiThread
                }
                applyPicked(listOf(saved))
            }
        }.start()
    }

    private fun onPicked(uris: List<Uri>) {
        if (uris.isEmpty()) return
        Thread {
            val saved = ArrayList<Pair<String, String>>()
            for (u in uris) {
                val s = store.saveUriImage(u)
                if (s != null) saved.add(s)
            }
            runOnUiThread {
                if (saved.isEmpty()) {
                    toast("没有可打开的图片")
                    return@runOnUiThread
                }
                applyPicked(saved)
            }
        }.start()
    }

    private fun applyPicked(list: List<Pair<String, String>>) {

        for (it in items) store.deleteLocalImage(it.path)
        items.clear()
        for ((path, name) in list) items.add(Item(path, name))
        index = 0
        batch = store.newBatchId()
        saveNow()
        renderAll()
        if (items.size > 1) toast("已选择 ${items.size} 张图片，可用「上一张」「下一张」切换")
    }

    private fun step(delta: Int) {
        val ni = index + delta
        if (ni < 0 || ni >= items.size) return
        index = ni
        saveNow()
        renderAll()
    }

    private fun doingIndex(): Int {
        for ((i, it) in items.withIndex()) {
            if (it.taskId.isEmpty()) continue
            if (it.recheck || it.result == null || !it.result!!.done) return i
        }
        return -1
    }

    private fun jumpToDoing() {
        val di = doingIndex()
        if (di < 0 || di == index) return
        index = di
        saveNow()
        renderAll()
    }

    private fun renderAll() {
        b.btnSend.isEnabled = !uploading
        if (items.isEmpty()) {
            b.btnSend.isEnabled = false
            b.btnSend.alpha = 0.45f
            b.imgName.text = "未选择图片"
            b.lblIndex.visibility = View.GONE
            b.btnPrev.visibility = View.GONE
            b.btnNext.visibility = View.GONE
            b.lblDoing.visibility = View.GONE
            b.btnJump.visibility = View.GONE
            b.canvas.setImage(null)
            b.canvas.setMarks(emptyList())
            b.btnSend.text = "发送给 AI"
            b.statusLb.text = "未选择图片"
            renderResultEmpty()
            return
        }
        b.btnSend.alpha = 1f
        if (index < 0) index = 0
        if (index >= items.size) index = items.size - 1
        val item = items[index]

        val multi = items.size > 1
        b.lblIndex.visibility = if (multi) View.VISIBLE else View.GONE
        b.btnPrev.visibility = if (multi) View.VISIBLE else View.GONE
        b.btnNext.visibility = if (multi) View.VISIBLE else View.GONE
        b.lblIndex.text = "${index + 1} / ${items.size}"
        b.btnPrev.isEnabled = index > 0
        b.btnNext.isEnabled = index < items.size - 1
        b.imgName.text = "图片：" + item.name

        val di = doingIndex()
        if (di >= 0) {
            b.lblDoing.visibility = View.VISIBLE
            b.lblDoing.text = "正在批改：" + items[di].name
            b.btnJump.visibility = if (multi && di != index) View.VISIBLE else View.GONE
        } else {
            b.lblDoing.visibility = View.GONE
            b.btnJump.visibility = View.GONE
        }

        b.canvas.setImage(loadBitmap(item.path))
        b.canvas.setMarks(item.result?.marks ?: emptyList())
        b.btnSend.isEnabled = !uploading

        val res = item.result
        if (res != null) {
            renderResult(res)
            val n = res.marks.size
            b.statusLb.text = when {
                item.recheck -> "重新批改中"
                res.done -> if (n == 0) "批改完成" else "完成，共 $n 处"
                else -> "批改中，已出 $n 题"
            }
        } else if (item.taskId.isNotEmpty()) {
            renderResultEmpty()
            b.statusLb.text = "等待批改"
        } else {
            renderResultEmpty()
            b.statusLb.text = "未发送"
        }

        val waiting = items.count { it.taskId.isEmpty() && it.path.isNotEmpty() && File(it.path).exists() }
        b.btnSend.text = if (multi && waiting >= 1) "发送给 AI（还有 $waiting 张）" else "发送给 AI"
    }

    private fun loadBitmap(path: String): Bitmap? {
        if (path.isEmpty()) return null
        bitmapCache.get(path)?.let { return it }
        val bmp = try {
            if (File(path).exists()) BitmapFactory.decodeFile(path) else null
        } catch (_: Exception) {
            null
        }
        if (bmp != null) bitmapCache.put(path, bmp)
        return bmp
    }

    private fun clearResultBox() {
        b.resultBox.removeAllViews()
    }

    private fun smallLabel(text: String, sp: Float, colorRes: Int): TextView {
        return TextView(this).apply {
            this.text = text
            textSize = sp
            setTextColor(color(colorRes))
        }
    }

    private fun renderResultEmpty() {
        clearResultBox()
        b.resultBox.addView(smallLabel("暂无结果", 12f, R.color.muted))
    }

    private fun renderResult(res: ResultData) {
        clearResultBox()
        val marks = res.marks
        val unclear = marks.count { it.type == UNCLEAR }
        if (unclear > 0) {
            val tip = TextView(this).apply {
                text = "有 $unclear 处看不清：请在下方备注区写下正确答案（注明题号），再点「发送给 AI」重新批改，将重新输出完整结果。"
                textSize = 12f
                setTextColor(color(R.color.orange_dark))
                background = roundedBg(color(R.color.orange_light), 8f, null, ctx = this@MainActivity)
                setPadding(dp(10), dp(8), dp(10), dp(8))
                setLineSpacing(0f, 1.15f)
            }
            b.resultBox.addView(tip, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                bottomMargin = dp(10)
            })
        }
        if (res.summary.isNotEmpty()) {
            val tv = smallLabel(res.summary, 13f, R.color.ink)
            tv.setLineSpacing(0f, 1.15f)
            b.resultBox.addView(tv, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                bottomMargin = dp(10)
            })
        }
        if (marks.isNotEmpty() && (res.summary.isNotEmpty() || unclear > 0)) {
            val div = View(this).apply { setBackgroundColor(color(R.color.line)) }
            b.resultBox.addView(div, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1)).apply {
                bottomMargin = dp(10)
            })
        }
        for (m in marks) addMarkBlock(m)
        if (res.summary.isEmpty() && marks.isEmpty()) {
            b.resultBox.addView(smallLabel("批改完成，没有批注", 12f, R.color.muted))
        }
    }

    private fun addMarkBlock(m: Mark) {
        val kind = m.type
        val col = when (kind) {
            TICK -> color(R.color.ok_text)
            CROSS -> color(R.color.danger)
            else -> color(R.color.orange)
        }
        val sym = when (kind) {
            TICK -> "✓"
            CROSS -> "✗"
            else -> "?"
        }
        val tag = when (kind) {
            TICK -> "正确"
            CROSS -> "错误"
            UNANSWERED -> "未作答"
            else -> "不清晰"
        }
        val noteCol = if (kind == CROSS) color(R.color.danger) else color(R.color.orange_text)

        val block = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                bottomMargin = dp(12)
            }
        }
        val head = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.TOP
        }
        val q = m.question
        if (q.isNotEmpty()) {
            val qtv = TextView(this).apply {
                text = q
                textSize = 13f
                setTextColor(color(R.color.ink))
                setLineSpacing(0f, 1.12f)
            }
            head.addView(qtv, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        } else if (m.note.isNotEmpty() && kind == CROSS) {

            val ntv = TextView(this).apply {
                text = m.note
                textSize = 13f
                setTextColor(noteCol)
                setLineSpacing(0f, 1.12f)
            }
            head.addView(ntv, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        } else {
            head.addView(View(this), LinearLayout.LayoutParams(0, 1, 1f))
        }

        val stateCol = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.TOP
            setPadding(dp(8), 0, 0, 0)
        }
        stateCol.addView(TextView(this).apply {
            text = sym
            textSize = 13f
            typeface = Typeface.DEFAULT_BOLD
            setTextColor(col)
        })
        stateCol.addView(TextView(this).apply {
            text = tag
            textSize = 13f
            typeface = Typeface.DEFAULT_BOLD
            setTextColor(col)
            setPadding(dp(3), 0, 0, 0)
        })
        if ((kind == UNCLEAR || kind == UNANSWERED) && m.note.isNotEmpty()) {
            val dot = infoDot(this, m.note, 16)
            stateCol.addView(dot, LinearLayout.LayoutParams(dp(16), dp(16)).apply {
                marginStart = dp(4)
                topMargin = dp(1)
            })
        }
        head.addView(stateCol)
        block.addView(head)

        val ansParts = ArrayList<String>()
        if (m.correctAnswer.isNotEmpty()) ansParts.add("正确答案：" + m.correctAnswer)
        if (m.userAnswer.isNotEmpty()) ansParts.add("用户答案：" + m.userAnswer)
        if (ansParts.isNotEmpty()) {
            val atv = TextView(this).apply {
                text = ansParts.joinToString("　")
                textSize = 12f
                setTextColor(color(R.color.muted))
                setLineSpacing(0f, 1.12f)
            }
            block.addView(atv, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                topMargin = dp(2)
            })
        }
        if (q.isNotEmpty() && kind == CROSS && m.note.isNotEmpty()) {
            val ntv = TextView(this).apply {
                text = m.note
                textSize = 13f
                setTextColor(noteCol)
                setLineSpacing(0f, 1.12f)
            }
            block.addView(ntv, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                topMargin = dp(2)
            })
        }
        b.resultBox.addView(block)
    }

    private fun send() {
        if (items.isEmpty()) {
            toast("请先选择图片")
            return
        }
        if (uploading) return
        if (!store.paired) {
            toast("请先配对电脑，点上方配对条")
            return
        }
        val pending = items.indices.filter {
            items[it].taskId.isEmpty() && items[it].path.isNotEmpty() && File(items[it].path).exists()
        }

        if (items.size > 1 && pending.isNotEmpty()) {
            doUpload(pending, recheck = false)
            return
        }
        val cur = items[index]
        if (!File(cur.path).exists()) {
            toast("请先选择一张存在的图片")
            return
        }
        doUpload(listOf(index), recheck = cur.taskId.isNotEmpty())
    }

    private fun doUpload(targets: List<Int>, recheck: Boolean) {
        if (!store.paired) {
            toast("请先配对电脑")
            return
        }
        uploading = true
        b.btnSend.isEnabled = false
        val ip = store.pcIp
        val port = store.pcPort
        val id = store.phoneId
        val token = store.pcToken
        val note = noteText
        val batchNow = batch
        Thread {
            var okCount = 0
            var lastErr = ""
            for (ti in targets) {
                val item = items.getOrNull(ti) ?: continue
                val bytes = try {
                    File(item.path).readBytes()
                } catch (e: Exception) {
                    lastErr = "读取图片失败"
                    continue
                }
                val sendRecheck = recheck && item.taskId.isNotEmpty()
                val reqId = UUID.randomUUID().toString().take(8)
                val r = LanClient.upload(ip, port, id, token, reqId, batchNow, item.name, note, sendRecheck, bytes)
                runOnUiThread {
                    if (r.ok) {
                        okCount++
                        val hadResult = item.result != null
                        item.taskId = r.taskId
                        if (sendRecheck && hadResult) {
                            item.recheck = true
                        } else {
                            item.recheck = false
                            item.result = null
                        }
                        saveNow()
                        renderAll()
                    } else {
                        lastErr = r.message
                    }
                }
            }
            runOnUiThread {
                uploading = false
                b.btnSend.isEnabled = items.isNotEmpty()
                if (okCount > 0) {
                    if (recheck) {
                        val cur = items.getOrNull(index)
                        if (cur != null && cur.recheck) toast("已重新上传给电脑，当前批改结果先保留")
                        else toast("已上传到电脑，等待批改")
                    } else if (targets.size > 1) {
                        if (okCount < targets.size) {
                            toast("已一起上传 $okCount 张图片，${targets.size - okCount} 张上传失败")
                        } else {
                            toast("已一起上传 $okCount 张图片，等待批改")
                        }
                    } else {
                        toast("已上传到电脑，等待批改")
                    }
                } else {
                    toast(if (lastErr.isNotEmpty()) lastErr else "上传失败")
                }
                renderAll()
                pollOnce()
            }
        }.start()
    }

    private fun pollOnce() {
        if (polling) return
        val tasks = items.filter { it.taskId.isNotEmpty() }.map { it.taskId }
        if (tasks.isEmpty() || !store.paired) return
        polling = true
        val ip = store.pcIp
        val port = store.pcPort
        val id = store.phoneId
        val token = store.pcToken
        Thread {
            val resp = LanClient.pollResults(ip, port, id, token, tasks, null)
            runOnUiThread {
                polling = false
                if (!resp.ok) return@runOnUiThread
                applyResults(resp.results)
            }
        }.start()
    }

    private fun applyResults(results: Map<String, ResultData?>) {
        var changed = false
        val finished = ArrayList<Int>()
        for ((i, it) in items.withIndex()) {
            val tid = it.taskId
            if (tid.isEmpty()) continue
            val raw = results[tid] ?: continue
            if (it.recheck) {
                it.result = raw
                it.recheck = false
                changed = true
                if (raw.done) finished.add(i)
            } else if (it.result != raw) {
                val wasDone = it.result?.done == true
                it.result = raw
                changed = true
                if (raw.done && !wasDone) finished.add(i)
            }
        }
        if (!changed) return
        saveNow()
        renderAll()
        if (finished.isEmpty()) return
        if (finished.contains(index)) {
            val marks = items[index].result?.marks ?: emptyList()
            val unclear = marks.count { it.type == UNCLEAR }
            if (unclear > 0) toast("有 $unclear 处看不清，请在备注区写下正确答案后重新发送")
            else toast("已收到批改结果")
        } else if (finished.size == 1) {
            toast("《${items[finished[0]].name}》已收到批改结果")
        } else {
            toast("已收到 ${finished.size} 张图片的批改结果")
        }
    }

    private fun openZoom() {
        if (items.isEmpty()) return
        val item = items[index]
        if (item.path.isEmpty() || !File(item.path).exists()) return
        val it = Intent(this, ZoomActivity::class.java)
            .putExtra("image_path", item.path)
            .putExtra("image_name", item.name)
            .putExtra("marks_json", marksToJson(item.result?.marks ?: emptyList()))
        startActivity(it)
    }

    companion object {
        private const val TITLE_NOTE = "AI 边批改边把深度思考（think）、步骤说明（text）与中间图片（image）按批改顺序写进电脑上的全局过程流水，" +
            "点「批改过程」查看所有照片的完整过程。结果可逐题更新，done 为 false 表示还在批改中、true 表示完成。" +
            "marks 每项含 type（tick 对、cross 错、unclear 看不清、unanswered 未作答）、x、y（用户答案所在位置的中心，按图片宽高 0 到 1 归一化；" +
            "钩叉会挪到答案右侧紧挨答案绘制，不遮住答案）、question（原题目）、correct_answer（正确答案）、user_answer（用户答案）、" +
            "note（解析或评语：错误题直接显示在下方，正确题不重复显示，看不清与未作答的说明收进旁边的 ⓘ 图标）。" +
            "看不清的题目计入结果卡片顶部提示；未作答的题目不触发看不清提示。" +
            "提示在备注区写下正确答案后重新发送，AI 重新批改该题并重新输出完整结果，等待期间保留当前批改结果。" +
            "备注整批共用一份，写一次即可；多张图片还有待发时，按钮显示「发送给 AI（还有 N 张）」，点一次把所有待发图片一起上传到电脑、一起批改。"
    }
}
