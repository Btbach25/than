package io.github.btbach25.than.ui

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import org.json.JSONArray
import org.json.JSONObject

/** Than's animations, the same files as on the PC. Keeps the few latest in memory. */
class Sprites private constructor(private val context: Context) {
    class Anim(val frames: List<Bitmap>, private val speeds: List<Float>) {
        /** How fast the feet move in this frame, in sprite pixels per second. */
        fun speedAt(frame: Int): Float = speeds[frame % speeds.size]
        val middle: Bitmap get() = frames[frames.size / 2]
    }

    private val manifest = JSONObject(context.assets.open("manifest.json").bufferedReader().use { it.readText() })
    private val stages = manifest.getJSONObject("stages")
    private val unit = manifest.getJSONObject("view").getDouble("unit").toFloat()

    /** Empty pixels under the feet. */
    val ground: Int = manifest.getInt("ground")

    private val cache = object : LinkedHashMap<String, Anim>(KEEP, 0.75f, true) {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, Anim>) = size > KEEP
    }

    /** An unknown name gives "idle", since the PC may be newer than the phone. */
    @Synchronized
    fun get(name: String, stage: Int): Anim {
        val anims = stages.getJSONObject(stage.coerceIn(1, STAGES).toString())
        val known = if (anims.has(name)) name else "idle"
        return cache.getOrPut("$stage/$known") { load(known, stage.coerceIn(1, STAGES), anims.getJSONObject(known)) }
    }

    private fun load(name: String, stage: Int, info: JSONObject): Anim {
        val sheet = context.assets.open("$stage/$name.png").use { BitmapFactory.decodeStream(it) }
        val width = info.getInt("w")
        val height = info.getInt("h")
        val frames = List(info.getInt("frames")) { Bitmap.createBitmap(sheet, it * width, 0, width, height) }
        val speeds = when (val raw = info.get("speed")) {
            is JSONArray -> List(raw.length()) { raw.getDouble(it).toFloat() * unit }
            else -> listOf((raw as Number).toFloat() * unit)
        }
        return Anim(frames, speeds)
    }

    companion object {
        const val FRAME_MS = 100L
        private const val STAGES = 3
        private const val KEEP = 5

        @Volatile
        private var shared: Sprites? = null

        fun of(context: Context): Sprites = shared ?: synchronized(this) {
            shared ?: Sprites(context.applicationContext).also { shared = it }
        }

        /** Bigger without blurring the pixels. */
        fun enlarge(picture: Bitmap, times: Int): Bitmap =
            Bitmap.createScaledBitmap(picture, picture.width * times, picture.height * times, false)
    }
}
