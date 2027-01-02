package io.github.btbach25.than.widget

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Typeface
import kotlin.math.ceil
import kotlin.math.roundToInt

/** The pictures and the lettering of the widgets, from than/assets/looks. */
class Art private constructor(private val context: Context) {
    val letters: Typeface = Typeface.createFromAsset(context.assets, "widget/jersey10.ttf")
    private val pictures = HashMap<String, Bitmap>()

    @Synchronized
    fun get(name: String): Bitmap = pictures.getOrPut(name) {
        context.assets.open("widget/$name.png").use { BitmapFactory.decodeStream(it) }
    }

    companion object {
        @Volatile
        private var shared: Art? = null

        fun of(context: Context): Art = shared ?: Art(context.applicationContext).also { shared = it }
    }
}

enum class Side { LEFT, CENTER, RIGHT }

/** Draws in dp, with edges on whole pixels so that the blocks stay sharp. */
class Pen(val canvas: Canvas, private val density: Float, val art: Art) {
    private val fill = Paint()
    private val picture = Paint().apply { isFilterBitmap = false }
    private val ink = Paint(Paint.ANTI_ALIAS_FLAG).apply { typeface = art.letters }

    fun px(dp: Float): Int = (dp * density).roundToInt()

    fun rect(x: Float, y: Float, w: Float, h: Float, color: Int) {
        fill.color = color
        canvas.drawRect(Rect(px(x), px(y), px(x + w), px(y + h)), fill)
    }

    /** A box whose border has its corners bitten off, as in old games. */
    fun box(x: Float, y: Float, w: Float, h: Float, color: Int, line: Int) {
        rect(x + 2, y, w - 4, h, line)
        rect(x, y + 2, w, h - 4, line)
        rect(x + 2, y + 2, w - 4, h - 4, color)
    }

    /** [y] is the middle of the line. Shrinks the words if they don't fit into [room]. Returns their width. */
    fun text(words: String, x: Float, y: Float, size: Float, color: Int, side: Side = Side.LEFT, room: Float = 0f): Float {
        ink.textSize = size * density
        var wide = ink.measureText(words)
        if (room > 0 && wide > room * density) {
            ink.textSize *= room * density / wide
            wide = ink.measureText(words)
        }
        ink.color = color
        val left = when (side) {
            Side.LEFT -> x * density
            Side.CENTER -> x * density - wide / 2
            Side.RIGHT -> x * density - wide
        }
        canvas.drawText(words, left, y * density + ink.textSize * CAP / 2, ink)
        return wide / density
    }

    /** Text with a dark edge, readable on any background. */
    fun outlined(words: String, x: Float, y: Float, size: Float, color: Int, edge: Int, side: Side = Side.LEFT, room: Float = 0f) {
        for ((dx, dy) in EDGES) text(words, x + dx, y + dy, size, edge, side, room)
        text(words, x, y, size, color, side, room)
    }

    /** A bar of blocks. */
    fun bar(x: Float, y: Float, w: Float, h: Float, share: Int, on: Int, off: Int, blocks: Int = 10) {
        val step = (w + 2) / blocks
        val lit = (share / 100f * blocks).roundToInt().coerceIn(if (share > 0) 1 else 0, blocks)
        for (i in 0 until blocks) rect(x + i * step, y, step - 2, h, if (i < lit) on else off)
    }

    fun icon(name: String, x: Float, y: Float, size: Float = ICON) {
        val side = px(size) / PIXELS * PIXELS // a whole number of screen pixels for each of its own
        val gap = (px(size) - side) / 2
        val left = px(x) + gap
        val top = px(y) + gap
        canvas.drawBitmap(art.get("i_$name"), null, Rect(left, top, left + side, top + side), picture)
    }

    fun picture(source: Bitmap, from: Rect?, to: Rect) = canvas.drawBitmap(source, from, to, picture)

    /** Fills [w] by [h] with a scene. The ground stays at the bottom, and what doesn't fit is cut off the sky and sides. */
    fun scene(name: String, w: Float, h: Float) {
        val source = art.get(name)
        val pixel = scenePixel(w, h)
        val wide = source.width * pixel
        val high = source.height * pixel
        val left = (px(w) - wide) / 2
        picture(source, null, Rect(left, px(h) - high, left + wide, px(h)))
    }

    private fun scenePixel(w: Float, h: Float): Int =
        ceil(maxOf(w * density / SCENE_W, h * density / SCENE_H) - 0.02f).toInt().coerceAtLeast(1)

    /** How high above the lower edge a row of the scene ends up, in dp. */
    fun above(row: Int, w: Float, h: Float): Float = (SCENE_H - row) * scenePixel(w, h) / density

    fun clip(x: Float, y: Float, w: Float, h: Float, draw: () -> Unit) {
        canvas.save()
        canvas.clipRect(RectF(x * density, y * density, (x + w) * density, (y + h) * density))
        draw()
        canvas.restore()
    }

    companion object {
        const val ICON = 22f
        private const val PIXELS = 11
        private const val SCENE_W = 156
        private const val SCENE_H = 108
        private const val CAP = 0.6f // how high capitals are, compared to the text size
        private val EDGES = listOf(-1.5f to 0f, 1.5f to 0f, 0f to -1.5f, 0f to 1.5f)
    }
}
