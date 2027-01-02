package io.github.btbach25.than.ui

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.os.Handler
import android.os.Looper
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.Executors

/** Than's animations: the same files as on the PC, and the flying ones. Keeps the few latest in memory. */
class Sprites private constructor(private val context: Context) {
    /**
     * [frames] is the loop. [lead] goes from Than's resting pose into it, and backwards out of it.
     * Without [enters] the lead is for the way out only, as after a hunt.
     */
    class Anim(val frames: List<Bitmap>, val lead: List<Bitmap>, val enters: Boolean, private val speeds: List<Float>) {
        /** How fast the feet move in this frame, in sprite pixels per second. */
        fun speedAt(frame: Int): Float = speeds[frame % speeds.size]
        val middle: Bitmap get() = frames[frames.size / 2]
        val width: Int get() = frames[0].width
        val height: Int get() = frames[0].height
        val seconds: Float get() = frames.size * FRAME_MS / 1000f
    }

    private class Book(private val context: Context, private val folder: String) {
        val manifest = JSONObject(context.assets.open("${folder}manifest.json").bufferedReader().use { it.readText() })
        private val unit = manifest.getJSONObject("view").getDouble("unit").toFloat()

        fun find(name: String, stage: Int): JSONObject? =
            manifest.getJSONObject("stages").getJSONObject("$stage").optJSONObject(name)

        fun load(name: String, stage: Int): Anim {
            val info = find(name, stage)!!
            val sheet = context.assets.open("$folder$stage/$name.png").use { BitmapFactory.decodeStream(it) }
            val width = info.getInt("w")
            val loop = info.getInt("frames")
            val all = List(loop + info.optInt("lead")) { Bitmap.createBitmap(sheet, it * width, 0, width, info.getInt("h")) }
            sheet.recycle()
            val speeds = when (val raw = info.get("speed")) {
                is JSONArray -> List(raw.length()) { raw.getDouble(it).toFloat() * unit }
                else -> listOf((raw as Number).toFloat() * unit)
            }
            return Anim(all.take(loop), all.drop(loop), !info.optBoolean("leaves"), speeds)
        }
    }

    private val books = listOf(Book(context, ""), Book(context, "air/"))

    /** Empty pixels under the feet. */
    val ground: Int = books[0].manifest.getInt("ground")

    private val cache = object : LinkedHashMap<String, Anim>(KEEP, 0.75f, true) {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, Anim>) = size > KEEP
    }

    /** Started right away, or the first new animation would have to wait for the thread. */
    private val loader = Executors.newSingleThreadExecutor().apply { execute {} }
    private val main = Handler(Looper.getMainLooper())

    /** Opens the file if needed, which takes too long for a thread that draws. See [fetch]. */
    fun get(name: String, stage: Int): Anim {
        val form = stage.coerceIn(1, STAGES)
        // An unknown name gives "idle", since the PC may be newer than the phone.
        val book = books.firstOrNull { it.find(name, form) != null }
        val known = if (book != null) name else "idle"
        find(known, form)?.let { return it }
        val anim = (book ?: books[0]).load(known, form)
        synchronized(cache) { cache["$form/$known"] = anim }
        return anim
    }

    /** The animation if it's in memory already. */
    fun find(name: String, stage: Int): Anim? = synchronized(cache) { cache["${stage.coerceIn(1, STAGES)}/$name"] }

    /** Loads in the background, then calls [then] on the main thread. */
    fun fetch(name: String, stage: Int, then: (Anim) -> Unit = {}) = loader.execute {
        val anim = get(name, stage)
        main.post { then(anim) }
    }

    /** How long one loop takes, without loading any pictures. */
    fun seconds(name: String, stage: Int): Float {
        val form = stage.coerceIn(1, STAGES)
        val info = books.firstNotNullOfOrNull { it.find(name, form) } ?: books[0].find("idle", form)!!
        return info.getInt("frames") * FRAME_MS / 1000f
    }

    companion object {
        const val FRAME_MS = 50L
        private const val STAGES = 3
        private const val KEEP = 3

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
