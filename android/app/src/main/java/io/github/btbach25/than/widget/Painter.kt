package io.github.btbach25.than.widget

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Path
import android.graphics.Rect
import io.github.btbach25.than.ui.Sprites
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/** Than's frames for a widget, all cut to the same [area] in pixels. */
class Flipbook(val area: Rect, val frames: List<Bitmap>)

/** Turns a [Design] and a [Board] into pictures, for a widget of [w] by [h] dp. */
class Painter(
    private val context: Context,
    private val design: Design,
    private val board: Board,
    private val w: Float,
    private val h: Float,
    private val tab: Int = 0,
    private val density: Float = context.resources.displayMetrics.density,
) {
    private val art = Art.of(context)
    val isSmall = w < SMALL_DP

    private fun paint(w: Float, h: Float, draw: Pen.() -> Unit): Bitmap {
        val picture = Bitmap.createBitmap(
            max(1, (w * density).roundToInt()), max(1, (h * density).roundToInt()), Bitmap.Config.ARGB_8888,
        )
        Pen(Canvas(picture), density, art).draw()
        return picture
    }

    fun background(): Bitmap = paint(w, h) {
        val round = Path().apply {
            addRoundRect(0f, 0f, w * density, h * density, CORNER * density, CORNER * density, Path.Direction.CW)
        }
        canvas.clipPath(round)
        with(design) { if (isSmall) small(w, h, board) else backdrop(w, h, board, tab) }
        if (isSmall) rect(0f, h - CHIP, w, CHIP, 0xCC141A33.toInt())
    }

    /** The lowest strip of the widget, [Design.CAPTION] dp high, which goes over Than. */
    fun caption(): Bitmap = paint(w, Design.CAPTION) {
        canvas.translate(0f, (Design.CAPTION - h) * density)
        drawCaption()
    }

    private fun Pen.drawCaption() {
        if (!isSmall) return with(design) { caption(w, h, board) }
        val words = listOfNotNull("${board.battery}%", board.temp?.let { "$it°" }).joinToString("   ")
        outlined(words, w / 2, h - CHIP / 2, 20f, WHITE, INK, Side.CENTER, room = w - 20)
    }

    /** A few frames of what Than is doing. Widgets can't play more than that. */
    fun than(count: Int = FRAMES): Flipbook {
        val sprites = Sprites.of(context)
        val anim = sprites.get(board.anim, board.level)
        val pen = Pen(Canvas(), density, art)
        val place = if (isSmall) Place(w / 2, h - CHIP - 8, 2f) else design.than(pen, w, h)
        val fit = min(1f, h / DESIGN_H) * min(1f, STAGE_1_H / anim.height) // grown-up Than is bigger
        val times = max(1, (place.times * density * fit).roundToInt())
        val left = (place.x * density).roundToInt() - anim.width * times / 2
        val top = (place.feet * density).roundToInt() - (anim.height - sprites.ground) * times
        val stills = List(count) { anim.frames[it * anim.frames.size / count] }
        val used = Rect()
        stills.forEach { used.union(filled(it)) }
        val area = Rect(
            left + used.left * times, top + used.top * times, left + used.right * times, top + used.bottom * times,
        )
        if (!area.intersect(0, 0, (w * density).roundToInt(), (h * density).roundToInt())) return Flipbook(Rect(0, 0, 1, 1), emptyList())
        val frames = stills.map { still ->
            val source = if (design === Pocket) tinted(still) else still
            Bitmap.createBitmap(area.width(), area.height(), Bitmap.Config.ARGB_8888).also {
                val x = left - area.left
                val y = top - area.top
                Pen(Canvas(it), density, art).picture(source, null, Rect(x, y, x + still.width * times, y + still.height * times))
            }
        }
        return Flipbook(area, frames)
    }

    private fun tinted(picture: Bitmap): Bitmap {
        val pixels = IntArray(picture.width * picture.height)
        picture.getPixels(pixels, 0, picture.width, 0, 0, picture.width, picture.height)
        for (i in pixels.indices) pixels[i] = design.tint(pixels[i])
        return Bitmap.createBitmap(pixels, picture.width, picture.height, Bitmap.Config.ARGB_8888)
    }

    val list: Area? get() = if (isSmall) null else design.list(w, h)
    val tabs: List<Area> get() = if (isSmall) emptyList() else design.tabs(w, h)

    fun items(): List<Item> = list?.let { design.items(it.w, board) }.orEmpty()

    fun item(item: Item): Bitmap = paint(list!!.w, item.height) { item.draw(this) }

    /** The whole widget as one picture, scrolled down by [scroll] dp. For choosing a design, and for tests. */
    fun still(scroll: Float = 0f): Bitmap {
        val picture = background()
        val pen = Pen(Canvas(picture), density, art)
        val than = than(1)
        than.frames.forEach { pen.canvas.drawBitmap(it, than.area.left.toFloat(), than.area.top.toFloat(), null) }
        pen.drawCaption()
        val area = list ?: return picture
        pen.clip(area.x, area.y, area.w, area.h) {
            pen.canvas.translate(area.x * density, (area.y - scroll) * density)
            for (item in items()) {
                item.draw(pen)
                pen.canvas.translate(0f, item.height * density)
            }
        }
        return picture
    }

    companion object {
        const val FRAMES = 4
        const val DESIGN_W = 312f
        const val DESIGN_H = 216f
        private const val SMALL_DP = 230
        private const val CORNER = 26
        private const val CHIP = 30f
        private const val STAGE_1_H = 112f
    }
}

/** The smallest box around the pixels that [counts]. Empty if there are none. */
internal fun filled(picture: Bitmap, counts: (Int) -> Boolean = { Color.alpha(it) != 0 }): Rect {
    val pixels = IntArray(picture.width * picture.height)
    picture.getPixels(pixels, 0, picture.width, 0, 0, picture.width, picture.height)
    val used = Rect(picture.width, picture.height, 0, 0)
    pixels.forEachIndexed { i, color ->
        if (!counts(color)) return@forEachIndexed
        val x = i % picture.width
        val y = i / picture.width
        used.set(min(used.left, x), min(used.top, y), max(used.right, x + 1), max(used.bottom, y + 1))
    }
    return used
}
