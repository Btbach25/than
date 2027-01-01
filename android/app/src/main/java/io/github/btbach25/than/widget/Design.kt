package io.github.btbach25.than.widget

/** A part of the widget, in dp. */
class Area(val x: Float, val y: Float, val w: Float, val h: Float)

/** Where Than stands: the middle of its feet, and how many dp each of its pixels takes. */
class Place(val x: Float, val feet: Float, val times: Float)

/** One line of the scrolling part, [height] dp high. */
class Item(val height: Float, val draw: (Pen) -> Unit)

/**
 * One look for the widgets. Sizes differ between phones and can be changed by the user, so everything is placed
 * from the edges. Nothing here knows about widgets: it only draws.
 */
abstract class Design(val title: String) {
    /** The background, and whatever doesn't scroll. [tab] is the chosen one of [tabs]. */
    abstract fun Pen.backdrop(w: Float, h: Float, board: Board, tab: Int)

    abstract fun than(pen: Pen, w: Float, h: Float): Place

    /** Words at the lower edge that Than mustn't cover, in a strip of [CAPTION] dp. */
    open fun Pen.caption(w: Float, h: Float, board: Board) = Unit

    /** The part that scrolls, if any. */
    open fun list(w: Float, h: Float): Area? = null

    open fun items(w: Float, board: Board): List<Item> = emptyList()

    /** Buttons for phone, PC and Claude, if any. */
    open fun tabs(w: Float, h: Float): List<Area> = emptyList()

    /** Than itself in the colours of this design. */
    open fun tint(color: Int): Int = color

    /** The small widget: only the scene. Its words are drawn by [Painter]. */
    abstract fun Pen.small(w: Float, h: Float, board: Board)

    protected fun group(board: Board, tab: Int): List<Stat> = when (tab) {
        0 -> board.phone
        1 -> board.pc
        else -> board.limits
    }

    companion object {
        const val CAPTION = 34f
        val TABS = listOf("Phone", "PC", "Claude")
        val ALL: List<Design> = listOf(Meadow, Pocket, Arena, City, Chest, Sea, Desk, Forge, Spaceship, Glass)
    }
}

internal fun rgb(hex: Long): Int = (0xFF000000 or hex).toInt()

internal val INK = rgb(0x141A33)
internal val WHITE = rgb(0xFFFFFF)
internal val INDIGO = rgb(0x34468F)

/** Two things next to each other on each line. */
internal fun pairs(stats: List<Stat>, w: Float, height: Float, draw: Pen.(Stat, Float, Float) -> Unit): List<Item> {
    val half = (w - 8) / 2
    return stats.chunked(2).map { row -> Item(height) { pen -> row.forEachIndexed { i, stat -> pen.draw(stat, i * (half + 8), half) } } }
}

/** A few words that may need more than one line. */
internal fun Pen.words(words: String, x: Float, y: Float, w: Float, size: Float, color: Int) {
    val lines = wrap(words, (w / (size * 0.36f)).toInt().coerceAtLeast(8))
    lines.forEachIndexed { i, line -> text(line, x, y + i * size * 0.9f, size, color, room = w) }
}

internal fun wrap(words: String, letters: Int): List<String> = words.split(" ").fold(mutableListOf("")) { lines, word ->
    val longer = "${lines.last()} $word".trim()
    if (longer.length <= letters || lines.last().isEmpty()) lines[lines.lastIndex] = longer else lines += word
    lines
}

internal fun noteHeight(words: String, w: Float, size: Float) = wrap(words, (w / (size * 0.36f)).toInt().coerceAtLeast(8)).size * size * 0.9f
