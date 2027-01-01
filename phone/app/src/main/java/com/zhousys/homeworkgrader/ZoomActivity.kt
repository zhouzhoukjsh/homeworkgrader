// ZhouSys提醒您，本程序由AI生成

package com.zhousys.homeworkgrader

import android.graphics.BitmapFactory
import android.os.Bundle
import android.widget.FrameLayout
import androidx.appcompat.app.AppCompatActivity
import com.zhousys.homeworkgrader.databinding.ActivityZoomBinding
import kotlin.math.roundToInt

class ZoomActivity : AppCompatActivity() {
    private lateinit var b: ActivityZoomBinding

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        b = ActivityZoomBinding.inflate(layoutInflater)
        setContentView(b.root)
        applySystemBarsPadding(b.root)
        b.btnZoomBack.setOnClickListener { finish() }
        val dot = infoDot(this, "双指缩放，单指拖动，双击还原视图", 18)
        b.zoomInfoHost.addView(dot, FrameLayout.LayoutParams(dp(18), dp(18)))
        b.zoomLbl.text = "缩放 100%"
        b.zoomView.onZoomChanged = { z ->
            b.zoomLbl.text = "缩放 ${(z * 100).roundToInt()}%"
        }
        val path = intent.getStringExtra("image_path") ?: ""
        val name = intent.getStringExtra("image_name") ?: ""
        val marksJson = intent.getStringExtra("marks_json") ?: ""
        if (name.isNotEmpty()) b.zoomTitle.text = "照片放大 - $name"
        val bmp = if (path.isNotEmpty()) BitmapFactory.decodeFile(path) else null
        b.zoomView.setContent(bmp, marksFromJson(marksJson))
    }
}
