// ZhouSys提醒您，本程序由AI生成

package com.zhousys.homeworkgrader

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.media.ExifInterface
import android.net.Uri
import android.os.Build
import android.provider.OpenableColumns
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.UUID

class PhoneStore(private val ctx: Context) {
    private val prefs = ctx.getSharedPreferences("hw_grader", Context.MODE_PRIVATE)
    private val stateFile = File(ctx.filesDir, "state.json")
    val imagesDir = File(ctx.filesDir, "images").apply { mkdirs() }
    val cameraDir = File(ctx.filesDir, "camera").apply { mkdirs() }
    val procCacheDir = File(ctx.cacheDir, "process").apply { mkdirs() }

    val phoneId: String
        get() {
            var v = prefs.getString("phone_id", null)
            if (v.isNullOrEmpty()) {
                v = UUID.randomUUID().toString().replace("-", "").take(16)
                prefs.edit().putString("phone_id", v).apply()
            }
            return v
        }

    val phoneName: String
        get() {
            val m = Build.MODEL?.trim().orEmpty()
            return if (m.isEmpty() || m.equals("unknown", ignoreCase = true)) "手机" else m
        }

    val paired: Boolean
        get() = pcToken.isNotEmpty() && pcIp.isNotEmpty()

    var pcIp: String
        get() = prefs.getString("pc_ip", "") ?: ""
        set(value) = prefs.edit().putString("pc_ip", value).apply()

    var pcPort: Int
        get() = prefs.getInt("pc_port", 33222)
        set(value) = prefs.edit().putInt("pc_port", value).apply()

    var pcId: String
        get() = prefs.getString("pc_id", "") ?: ""
        set(value) = prefs.edit().putString("pc_id", value).apply()

    var pcName: String
        get() = prefs.getString("pc_name", "") ?: ""
        set(value) = prefs.edit().putString("pc_name", value).apply()

    var pcToken: String
        get() = prefs.getString("pc_token", "") ?: ""
        set(value) = prefs.edit().putString("pc_token", value).apply()

    var pcPairedAt: String
        get() = prefs.getString("pc_paired_at", "") ?: ""
        set(value) = prefs.edit().putString("pc_paired_at", value).apply()

    var darkMode: Boolean
        get() = prefs.getBoolean("dark_mode", false)
        set(value) = prefs.edit().putBoolean("dark_mode", value).apply()

    fun clearPairing() {
        prefs.edit().remove("pc_ip").remove("pc_port").remove("pc_id")
            .remove("pc_name").remove("pc_token").remove("pc_paired_at").apply()
    }

    class SavedState(
        val items: MutableList<Item>,
        val current: Int,
        val note: String,
        val batch: String
    )

    fun loadState(): SavedState {
        val items = ArrayList<Item>()
        var current = 0
        var note = ""
        var batch = ""
        try {
            if (stateFile.exists()) {
                val o = JSONObject(stateFile.readText(Charsets.UTF_8))
                val arr = o.optJSONArray("items") ?: JSONArray()
                for (i in 0 until arr.length()) {
                    val it = arr.optJSONObject(i) ?: continue
                    val item = Item.fromJson(it)
                    if (item.path.isNotEmpty()) items.add(item)
                }
                current = o.optInt("current", 0)
                note = o.optString("note", "")
                batch = o.optString("batch", "")
            }
        } catch (_: Exception) {
        }
        if (items.isEmpty()) current = 0 else current = current.coerceIn(0, items.size - 1)
        return SavedState(items, current, note, batch)
    }

    fun saveState(items: List<Item>, current: Int, note: String, batch: String) {
        try {
            val o = JSONObject()
            val arr = JSONArray()
            for (it in items) arr.put(it.toJson())
            o.put("items", arr)
            o.put("current", current)
            o.put("note", note)
            o.put("batch", batch)
            val tmp = File(ctx.filesDir, "state.json.tmp")
            tmp.writeText(o.toString(), Charsets.UTF_8)
            if (stateFile.exists()) stateFile.delete()
            tmp.renameTo(stateFile)
        } catch (_: Exception) {
        }
    }

    fun newBatchId(): String {
        return "b" + System.currentTimeMillis().toString(36) + UUID.randomUUID().toString().take(4)
    }

    private fun stamp(): String = SimpleDateFormat("yyyyMMdd_HHmmss", Locale.US).format(Date())

    fun safeName(raw: String?): String {
        var n = (raw ?: "").replace('\\', '/').substringAfterLast('/').trim()
        n = n.replace(Regex("[<>:\"/\\\\|?*\\x00-\\x1f]"), "_").trim('.', ' ')
        if (n.isEmpty()) n = "IMG_" + stamp() + ".jpg"
        if (n.length > 80) {
            val dot = n.lastIndexOf('.')
            n = if (dot > 0 && n.length - dot <= 6) n.substring(0, 72) + n.substring(dot) else n.substring(0, 80)
        }
        return n
    }

    private fun queryDisplayName(uri: Uri): String? {
        try {
            ctx.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
                if (c.moveToFirst()) {
                    val v = c.getString(0)
                    if (!v.isNullOrBlank()) return v
                }
            }
        } catch (_: Exception) {
        }
        return null
    }

    private fun rotateByExif(bmp: Bitmap, orientation: Int): Bitmap {
        val deg = when (orientation) {
            ExifInterface.ORIENTATION_ROTATE_90 -> 90f
            ExifInterface.ORIENTATION_ROTATE_180 -> 180f
            ExifInterface.ORIENTATION_ROTATE_270 -> 270f
            else -> 0f
        }
        if (deg == 0f) return bmp
        return try {
            val m = Matrix()
            m.postRotate(deg)
            val out = Bitmap.createBitmap(bmp, 0, 0, bmp.width, bmp.height, m, true)
            if (out !== bmp) bmp.recycle()
            out
        } catch (_: Exception) {
            bmp
        }
    }

    private fun scaleDown(bmp: Bitmap, maxSide: Int): Bitmap {
        val w = bmp.width
        val h = bmp.height
        val m = maxOf(w, h)
        if (m <= maxSide) return bmp
        val s = maxSide.toFloat() / m
        return try {
            val out = Bitmap.createScaledBitmap(bmp, (w * s).toInt().coerceAtLeast(1), (h * s).toInt().coerceAtLeast(1), true)
            if (out !== bmp) bmp.recycle()
            out
        } catch (_: Exception) {
            bmp
        }
    }

    private fun decodeUri(uri: Uri): Bitmap? {
        return try {
            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            ctx.contentResolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, bounds) }
            val w = bounds.outWidth
            val h = bounds.outHeight
            if (w <= 0 || h <= 0) return null
            var sample = 1
            while (maxOf(w, h) / sample > 3200) sample *= 2
            val opts = BitmapFactory.Options().apply { inSampleSize = sample }
            var bmp = ctx.contentResolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, opts) } ?: return null
            var orientation = ExifInterface.ORIENTATION_NORMAL
            try {
                ctx.contentResolver.openInputStream(uri)?.use {
                    orientation = ExifInterface(it).getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL)
                }
            } catch (_: Exception) {
            }
            bmp = rotateByExif(bmp, orientation)
            scaleDown(bmp, 1600)
        } catch (_: Exception) {
            null
        }
    }

    fun decodeFileBitmap(file: File): Bitmap? {
        return try {
            if (!file.exists()) return null
            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            BitmapFactory.decodeFile(file.absolutePath, bounds)
            val w = bounds.outWidth
            val h = bounds.outHeight
            if (w <= 0 || h <= 0) return null
            var sample = 1
            while (maxOf(w, h) / sample > 3200) sample *= 2
            val opts = BitmapFactory.Options().apply { inSampleSize = sample }
            var bmp = BitmapFactory.decodeFile(file.absolutePath, opts) ?: return null
            var orientation = ExifInterface.ORIENTATION_NORMAL
            try {
                orientation = ExifInterface(file.absolutePath).getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL)
            } catch (_: Exception) {
            }
            bmp = rotateByExif(bmp, orientation)
            scaleDown(bmp, 1600)
        } catch (_: Exception) {
            null
        }
    }

    private fun saveBitmapJpeg(bmp: Bitmap, fileName: String): String? {
        return try {
            val out = File(imagesDir, fileName)
            FileOutputStream(out).use { fos ->
                bmp.compress(Bitmap.CompressFormat.JPEG, 85, fos)
            }
            out.absolutePath
        } catch (_: Exception) {
            null
        }
    }

    fun saveUriImage(uri: Uri): Pair<String, String>? {
        val name = safeName(queryDisplayName(uri))
        val bmp = decodeUri(uri) ?: return null
        val fileName = "p_" + System.currentTimeMillis() + "_" + UUID.randomUUID().toString().take(4) + ".jpg"
        val path = saveBitmapJpeg(bmp, fileName)
        if (bmp.isRecycled.not()) bmp.recycle()
        return if (path != null) path to name else null
    }

    fun saveCameraFile(file: File): Pair<String, String>? {
        val name = "IMG_" + stamp() + ".jpg"
        val bmp = decodeFileBitmap(file) ?: return null
        val fileName = "p_" + System.currentTimeMillis() + "_" + UUID.randomUUID().toString().take(4) + ".jpg"
        val path = saveBitmapJpeg(bmp, fileName)
        if (bmp.isRecycled.not()) bmp.recycle()
        return if (path != null) path to name else null
    }

    fun deleteLocalImage(path: String) {
        try {
            val f = File(path)
            if (f.exists() && f.absolutePath.startsWith(imagesDir.absolutePath)) f.delete()
        } catch (_: Exception) {
        }
    }
}
