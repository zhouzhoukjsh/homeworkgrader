// ZhouSys提醒您，本程序由AI生成

package com.zhousys.homeworkgrader

import android.content.Context
import android.net.wifi.WifiManager
import android.util.Base64
import org.json.JSONObject
import java.io.DataInputStream
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.Socket
import java.net.SocketTimeoutException

object LanClient {
    const val PORT = 33222
    const val MAX_FRAME = 12 * 1024 * 1024
    private const val CONNECT_TIMEOUT = 4000

    data class PcDevice(val id: String, val name: String, val ver: String, val ip: String, val port: Int)

    data class PairResult(
        val ok: Boolean,
        val token: String = "",
        val pcId: String = "",
        val pcName: String = "",
        val ver: String = "",
        val pairedAt: String = "",
        val message: String = ""
    )

    data class UploadResult(val ok: Boolean, val taskId: String = "", val message: String = "")

    data class ProgressEntry(
        val time: String,
        val type: String,
        val text: String,
        val title: String,
        val image: String,
        val file: String
    )

    data class ResultsResp(
        val results: Map<String, ResultData?>,
        val total: Int,
        val progress: List<ProgressEntry>,
        val ok: Boolean = true,
        val message: String = ""
    )

    private fun writeFrame(sock: Socket, obj: JSONObject) {
        val body = obj.toString().toByteArray(Charsets.UTF_8)
        val len = body.size
        val head = byteArrayOf(
            ((len ushr 24) and 0xff).toByte(),
            ((len ushr 16) and 0xff).toByte(),
            ((len ushr 8) and 0xff).toByte(),
            (len and 0xff).toByte()
        )
        val out = sock.getOutputStream()
        out.write(head)
        out.write(body)
        out.flush()
    }

    private fun readFrame(sock: Socket): JSONObject? {
        return try {
            val din = DataInputStream(sock.getInputStream())
            val head = ByteArray(4)
            din.readFully(head)
            val size = ((head[0].toInt() and 0xff) shl 24) or
                ((head[1].toInt() and 0xff) shl 16) or
                ((head[2].toInt() and 0xff) shl 8) or
                (head[3].toInt() and 0xff)
            if (size <= 0 || size > MAX_FRAME) return null
            val body = ByteArray(size)
            din.readFully(body)
            JSONObject(String(body, Charsets.UTF_8))
        } catch (_: Exception) {
            null
        }
    }

    private fun request(ip: String, port: Int, req: JSONObject, readTimeoutMs: Int = 9000): JSONObject? {
        val sock = Socket()
        try {
            sock.connect(InetSocketAddress(ip, port), CONNECT_TIMEOUT)
            sock.soTimeout = readTimeoutMs
            writeFrame(sock, req)
            return readFrame(sock)
        } finally {
            try {
                sock.close()
            } catch (_: Exception) {
            }
        }
    }

    fun discover(ctx: Context, phoneId: String, phoneName: String, timeoutMs: Int = 2600): List<PcDevice> {
        val out = LinkedHashMap<String, PcDevice>()
        var sock: DatagramSocket? = null
        try {
            sock = DatagramSocket()
            sock.broadcast = true
            sock.soTimeout = 200
            val msg = JSONObject()
                .put("t", "discover")
                .put("id", phoneId)
                .put("name", phoneName)
                .put("ver", AppInfo.VERSION)
                .put("port", PORT)
                .put("role", "phone")
                .toString().toByteArray(Charsets.UTF_8)
            val targets = LinkedHashSet<String>()
            targets.add("255.255.255.255")
            try {
                val wm = ctx.applicationContext.getSystemService(Context.WIFI_SERVICE) as? WifiManager
                val dhcp = wm?.dhcpInfo
                if (dhcp != null && dhcp.ipAddress != 0 && dhcp.netmask != 0) {
                    val bc = (dhcp.ipAddress and dhcp.netmask) or dhcp.netmask.inv()
                    val b = byteArrayOf(
                        (bc and 0xff).toByte(),
                        ((bc ushr 8) and 0xff).toByte(),
                        ((bc ushr 16) and 0xff).toByte(),
                        ((bc ushr 24) and 0xff).toByte()
                    )
                    targets.add(InetAddress.getByAddress(b).hostAddress ?: "")
                }
            } catch (_: Exception) {
            }
            val deadline = System.currentTimeMillis() + timeoutMs
            var lastSend = 0L
            val buf = ByteArray(4096)
            while (System.currentTimeMillis() < deadline) {
                val now = System.currentTimeMillis()
                if (now - lastSend >= 700) {
                    for (t in targets) {
                        try {
                            sock.send(DatagramPacket(msg, msg.size, InetAddress.getByName(t), PORT))
                        } catch (_: Exception) {
                        }
                    }
                    lastSend = now
                }
                try {
                    val pkt = DatagramPacket(buf, buf.size)
                    sock.receive(pkt)
                    val obj = try {
                        JSONObject(String(pkt.data, 0, pkt.length, Charsets.UTF_8))
                    } catch (_: Exception) {
                        continue
                    }
                    val t = obj.optString("t", "")
                    val id = obj.optString("id", "")
                    if ((t.isEmpty() || t == "discover") && id.isNotEmpty() && id != phoneId && obj.optString("role", "") == "pc") {
                        val ip = pkt.address?.hostAddress ?: continue
                        out[id] = PcDevice(id, obj.optString("name", "电脑"), obj.optString("ver", ""), ip, obj.optInt("port", PORT))
                    }
                } catch (_: SocketTimeoutException) {
                } catch (_: Exception) {
                }
            }
        } catch (_: Exception) {
        } finally {
            try {
                sock?.close()
            } catch (_: Exception) {
            }
        }
        return out.values.toList()
    }

    fun pair(ip: String, port: Int, phoneId: String, phoneName: String): PairResult {
        val req = JSONObject()
            .put("t", "pair")
            .put("id", phoneId)
            .put("name", phoneName)
            .put("ver", AppInfo.VERSION)
        val resp = try {

            request(ip, port, req, 65000)
        } catch (_: Exception) {
            null
        }
        if (resp == null) return PairResult(false, message = "连接电脑失败，请确认电脑版已打开且在同一局域网")
        if (resp.optString("t") == "pair_ok") {
            return PairResult(
                ok = true,
                token = resp.optString("token", ""),
                pcId = resp.optString("id", ""),
                pcName = resp.optString("name", "电脑"),
                ver = resp.optString("ver", ""),
                pairedAt = resp.optString("paired_at", "")
            )
        }
        return PairResult(false, message = "电脑拒绝了配对或 60 秒内未确认")
    }

    fun upload(
        ip: String, port: Int, phoneId: String, token: String, reqId: String,
        batch: String, name: String, note: String, recheck: Boolean, data: ByteArray
    ): UploadResult {
        val b64 = Base64.encodeToString(data, Base64.NO_WRAP)
        val req = JSONObject()
            .put("t", "upload")
            .put("id", phoneId)
            .put("token", token)
            .put("req", reqId)
            .put("batch", batch)
            .put("name", name)
            .put("note", note)
            .put("recheck", recheck)
            .put("data", b64)
        val resp = try {
            request(ip, port, req, 30000)
        } catch (_: Exception) {
            null
        } ?: return UploadResult(false, message = "上传失败：连不上电脑")
        return if (resp.optString("t") == "upload_ok") {
            UploadResult(true, taskId = resp.optString("task_id", ""))
        } else {
            UploadResult(false, message = resp.optString("msg", "上传失败"))
        }
    }

    fun pollResults(
        ip: String, port: Int, phoneId: String, token: String,
        tasks: List<String>, since: Int?
    ): ResultsResp {
        val arr = org.json.JSONArray()
        for (t in tasks) arr.put(t)
        val req = JSONObject()
            .put("t", "results")
            .put("id", phoneId)
            .put("token", token)
            .put("tasks", arr)
        if (since != null) req.put("since", since)
        val resp = try {
            request(ip, port, req, 12000)
        } catch (_: Exception) {
            null
        } ?: return ResultsResp(emptyMap(), 0, emptyList(), ok = false, message = "连不上电脑")
        if (resp.optString("t") != "results_ok") {
            return ResultsResp(emptyMap(), 0, emptyList(), ok = false, message = resp.optString("msg", "查询失败"))
        }
        val out = HashMap<String, ResultData?>()
        val ro = resp.optJSONObject("results")
        if (ro != null && tasks.isNotEmpty()) {
            for (tid in tasks) {
                if (ro.has(tid) && !ro.isNull(tid)) {
                    out[tid] = ResultData.fromJson(ro.optJSONObject(tid))
                } else {
                    out[tid] = null
                }
            }
        }
        val entries = ArrayList<ProgressEntry>()
        val pa = resp.optJSONArray("progress")
        if (pa != null) {
            for (i in 0 until pa.length()) {
                val e = pa.optJSONObject(i) ?: continue
                entries.add(
                    ProgressEntry(
                        time = e.optString("time", ""),
                        type = e.optString("type", "").trim().lowercase(),
                        text = e.optString("text", "").trim(),
                        title = e.optString("title", "").trim(),
                        image = e.optString("image", "").trim(),
                        file = e.optString("file", "").trim()
                    )
                )
            }
        }
        return ResultsResp(out, resp.optInt("total", 0), entries, ok = true)
    }

    fun fetchImage(ip: String, port: Int, phoneId: String, token: String, name: String): ByteArray? {
        val req = JSONObject()
            .put("t", "image")
            .put("id", phoneId)
            .put("token", token)
            .put("name", name)
        val resp = try {
            request(ip, port, req, 20000)
        } catch (_: Exception) {
            null
        } ?: return null
        if (resp.optString("t") != "image_ok") return null
        val b64 = resp.optString("data", "")
        if (b64.isEmpty()) return null
        return try {
            Base64.decode(b64, Base64.DEFAULT)
        } catch (_: Exception) {
            null
        }
    }
}
