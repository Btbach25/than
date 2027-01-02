package io.github.btbach25.than.widget

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Rect
import io.github.btbach25.than.ui.Sprites
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/**
 * The widget for Samsung's lock screen, [w] by [h] dp: one cell with Than and a number, or two cells with words and bars.
 * All white on nothing, because One UI gives it the colour of the clock.
 */
class LockPainter(
    private val context: Context,
    private val board: Board,
    private val w: Float,
    private val h: Float,
    private val density: Float = context.resources.displayMetrics.density,
) {
    val isTiny = w < TINY_DP

    /** Claude's limits if they're known, or else the phone. */
    private val stats = board.limits.ifEmpty { board.phone.filter { it.icon == "bat" || it.icon == "ram" } }

    /** The same in words, for TalkBack. */
    val words: String = (listOf(board.label) + stats.map { "${it.label} ${it.value}" }).joinToString()

    fun picture(): Bitmap {
        val picture = Bitmap.createBitmap(
            max(1, (w * density).roundToInt()), max(1, (h * density).roundToInt()), Bitmap.Config.ARGB_8888,
        )
        val pen = Pen(Canvas(picture), density, Art.of(context))
        if (isTiny) pen.tiny() else pen.small()
        return picture
    }

    private fun Pen.tiny() {
        val line = min(h * 0.34f, 22f)
        than(0f, 0f, w, h - line)
        val first = stats.firstOrNull() ?: return
        text(first.value, w / 2, h - line / 2, line, WHITE, Side.CENTER, room = w)
    }

    private fun Pen.small() {
        val unit = min(h / HEIGHT, w / WIDTH)
        val side = THAN * unit
        than(0f, 0f, side, h)
        val left = side + 6 * unit
        val room = w - left - 2 * unit
        val rows = stats.take(2)
        val step = 18 * unit
        var y = (h - step * rows.size) / 2
        // Old numbers from the PC say how old they are.
        val title = if (board.limits.isNotEmpty() && board.note != null) board.note else board.label
        text(title, left, y, 16 * unit, WHITE, room = room)
        for (stat in rows) {
            y += step
            val names = NAMES[stat.icon] ?: stat.label
            text(names, left, y, 14 * unit, SOFT)
            text(stat.value, left + room, y, 16 * unit, WHITE, Side.RIGHT)
            val bar = left + 27 * unit
            bar(bar, y - 3 * unit, room - 63 * unit, 6 * unit, stat.share, WHITE, FAINT, blocks = 8)
        }
    }

    /** Than as large as it fits. In the small widget it stands on the number. */
    private fun Pen.than(x: Float, y: Float, w: Float, h: Float) {
        val sprite = Sprites.of(context).get(board.anim, board.level).middle
        val used = filled(sprite) { solid(it) }
        if (used.isEmpty) return
        // Whole pixels would leave it tiny here. In quarter steps the blocks still look even.
        val fit = min(px(w) / used.width().toFloat(), px(h) / used.height().toFloat())
        val times = if (fit < 1) fit else floor(fit * 4) / 4
        val wide = (used.width() * times).roundToInt()
        val high = (used.height() * times).roundToInt()
        val left = px(x) + (px(w) - wide) / 2
        val top = px(y) + (px(h) - high) / if (isTiny) 1 else 2
        picture(white(sprite), used, Rect(left, top, left + wide, top + high))
    }

    /** What was bright covers the wallpaper, and what was dark lets it through. */
    private fun white(sprite: Bitmap): Bitmap {
        val pixels = IntArray(sprite.width * sprite.height)
        sprite.getPixels(pixels, 0, sprite.width, 0, 0, sprite.width, sprite.height)
        for (i in pixels.indices) pixels[i] = if (solid(pixels[i])) Color.argb(cover(pixels[i]), 255, 255, 255) else 0
        return Bitmap.createBitmap(pixels, sprite.width, sprite.height, Bitmap.Config.ARGB_8888)
    }

    private fun cover(color: Int): Int {
        val light = (Color.red(color) * 3 + Color.green(color) * 6 + Color.blue(color)) / 10
        return if (light < 60) 40 else min(255, 70 + (light - 60) * 3 / 2)
    }

    /** Not the shadow, which would become a bright spot. */
    private fun solid(color: Int) = Color.alpha(color) > 200

    private companion object {
        const val TINY_DP = 100
        const val WIDTH = 150f // the size the numbers above were made for
        const val HEIGHT = 62f
        const val THAN = 52f
        const val WHITE = -1
        const val SOFT = 0xD9FFFFFF.toInt()
        const val FAINT = 0x4DFFFFFF
        val NAMES = mapOf("hour" to "5h", "week" to "wk", "bat" to "bat", "ram" to "ram")
    }
}
