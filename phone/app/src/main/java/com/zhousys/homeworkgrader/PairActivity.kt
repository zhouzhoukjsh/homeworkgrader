// ZhouSys提醒您，本程序由AI生成

package com.zhousys.homeworkgrader

import android.content.res.ColorStateList
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import com.google.android.material.button.MaterialButton
import com.google.android.material.card.MaterialCardView
import com.zhousys.homeworkgrader.databinding.ActivityPairBinding

class PairActivity : AppCompatActivity() {
    private lateinit var b: ActivityPairBinding
    private lateinit var store: PhoneStore
    private var scanning = false
    private var pairing = false
    private val found = LinkedHashMap<String, LanClient.PcDevice>()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        b = ActivityPairBinding.inflate(layoutInflater)
        setContentView(b.root)
        applySystemBarsPadding(b.root)
        store = PhoneStore(this)
        b.btnBack.setOnClickListener { finish() }
        val dot = infoDot(this, "手机与电脑要在同一个局域网。点「重新搜索」找到电脑后点「配对」，在电脑上点「允许」即可上传照片。", 18)
        b.pairInfoHost.addView(dot, LinearLayout.LayoutParams(dp(18), dp(18)))
        b.btnScan.setOnClickListener { scan() }
        refreshCurrent()
        scan()
    }

    override fun onResume() {
        super.onResume()
        refreshCurrent()
    }

    private fun refreshCurrent() {
        b.currentPair.text = if (store.paired) {
            "已配对电脑：${store.pcName}（${store.pcIp}）"
        } else {
            "当前未配对"
        }
    }

    private fun scan() {
        if (scanning || pairing) return
        scanning = true
        found.clear()
        b.devicesBox.removeAllViews()
        b.scanStatus.text = "正在搜索局域网中的电脑…"
        Thread {
            val list = LanClient.discover(this, store.phoneId, store.phoneName, 2600)
            runOnUiThread {
                scanning = false
                found.clear()
                for (d in list) found[d.id] = d
                b.scanStatus.text = if (list.isEmpty()) {
                    "没有发现电脑，请确认电脑版已打开且在同一 Wi-Fi"
                } else {
                    "发现 ${list.size} 台电脑，点「配对」"
                }
                renderDevices()
            }
        }.start()
    }

    private fun renderDevices() {
        b.devicesBox.removeAllViews()
        for (d in found.values) {
            val card = MaterialCardView(this).apply {
                radius = dpF(12f)
                setCardBackgroundColor(color(R.color.card))
                strokeColor = color(R.color.line)
                strokeWidth = dp(1)
                cardElevation = 0f
                layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                    bottomMargin = dp(10)
                }
            }
            val row = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                setPadding(dp(14), dp(10), dp(10), dp(10))
            }
            val col = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
            }
            col.addView(TextView(this).apply {
                text = d.name
                textSize = 15f
                setTypeface(typeface, android.graphics.Typeface.BOLD)
                setTextColor(color(R.color.ink))
            })
            val sub = if (d.ver.isEmpty()) d.ip else "${d.ip}　v${d.ver}"
            col.addView(TextView(this).apply {
                text = sub
                textSize = 12f
                setTextColor(color(R.color.muted))
            })
            row.addView(col)
            val same = store.paired && store.pcId == d.id
            val btn = MaterialButton(this, null, com.google.android.material.R.attr.materialButtonOutlinedStyle).apply {
                text = if (same) "重新配对" else "配对"
                textSize = 13f
                isAllCaps = false
                cornerRadius = dp(10)
                strokeColor = ColorStateList.valueOf(color(R.color.line))
                backgroundTintList = ColorStateList.valueOf(color(R.color.card))
                setTextColor(color(R.color.ink))
                minHeight = dp(38)
                minimumWidth = 0
                setPadding(dp(12), 0, dp(12), 0)
                setOnClickListener { startPair(d) }
            }
            row.addView(btn)
            card.addView(row)
            b.devicesBox.addView(card)
        }
    }

    private fun startPair(d: LanClient.PcDevice) {
        if (pairing) return
        pairing = true
        b.scanStatus.text = "已向「${d.name}」发起配对，请在电脑上点「允许」"
        Thread {
            val r = LanClient.pair(d.ip, d.port, store.phoneId, store.phoneName)
            runOnUiThread {
                pairing = false
                if (r.ok) {
                    store.pcIp = d.ip
                    store.pcPort = d.port
                    store.pcId = d.id
                    store.pcName = if (r.pcName.isNotEmpty()) r.pcName else d.name
                    store.pcToken = r.token
                    store.pcPairedAt = r.pairedAt
                    refreshCurrent()
                    Toast.makeText(this, "配对成功：${store.pcName}", Toast.LENGTH_SHORT).show()
                    finish()
                } else {
                    b.scanStatus.text = r.message
                    Toast.makeText(this, r.message, Toast.LENGTH_SHORT).show()
                }
            }
        }.start()
    }
}
