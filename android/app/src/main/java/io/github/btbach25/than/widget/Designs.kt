package io.github.btbach25.than.widget

import android.graphics.Color
import android.graphics.Rect
import kotlin.math.roundToInt

private const val BIG = 2f // Than next to the numbers
private const val LITTLE = 1f // Than inside a scene with more to see

/** Blue sky by day, moon and stars by night. */
object Meadow : Design("Meadow") {
    private val paper = rgb(0xFFF6DC)
    private val line = rgb(0x3A2942)

    override fun Pen.backdrop(w: Float, h: Float, board: Board, tab: Int) {
        scene(if (board.night) "meadow_night" else "meadow", w, h)
    }

    override fun Pen.caption(w: Float, h: Float, board: Board) =
        outlined(board.label, 14f, h - 15, 19f, paper, line, room = w - 28)

    override fun Pen.small(w: Float, h: Float, board: Board) = backdrop(w, h, board, 0)

    override fun than(pen: Pen, w: Float, h: Float) = Place(76f, h - pen.above(91, w, h), BIG)

    override fun list(w: Float, h: Float) = Area(150f, 8f, w - 158, h - 38)

    override fun items(w: Float, board: Board): List<Item> = pairs(board.phone, w, 62f) { stat, x, wide -> tile(stat, x, wide) } +
        board.limits.map { stat ->
            Item(58f) { pen ->
                pen.box(0f, 2f, w, 52f, paper, line)
                pen.icon(stat.icon, 6f, 6f)
                pen.text("Claude ${short(stat)}", 32f, 18f, 17f, INK, room = w - 76)
                pen.text(stat.value, w - 8, 18f, 20f, INK, Side.RIGHT)
                pen.bar(8f, 35f, w - 16, 10f, stat.share, INDIGO, rgb(0xD8CFB8))
            }
        } + pairs(board.pc, w, 62f) { stat, x, wide -> tile(stat, x, wide) } + notes(board, w)

    private fun Pen.tile(stat: Stat, x: Float, wide: Float) {
        box(x, 2f, wide, 56f, paper, line)
        icon(stat.icon, x + 6, 7f)
        text(stat.value, x + wide - 7, 19f, 24f, INK, Side.RIGHT, room = wide - 38)
        text(stat.label, x + 8, 43f, 17f, INK, room = wide - 14)
    }

    private fun notes(board: Board, w: Float) = listOfNotNull(board.tokens?.let { "$it tokens today" }, board.note).map { words ->
        val high = noteHeight(words, w - 18, 16f)
        Item(high + 22) { pen ->
            pen.box(0f, 2f, w, high + 16, paper, line)
            pen.words(words, 9f, 17f, w - 18, 16f, INK)
        }
    }
}

private fun short(stat: Stat) = if (stat.icon == "hour") "5 h" else "week"

/** Than lives in a handheld with a four-colour screen. */
object Pocket : Design("Handheld") {
    private val dark = rgb(0x0F380F)
    private val lit = rgb(0xA9C23A)
    private val dim = rgb(0x7C9A1C)
    private val middle = rgb(0x306230)

    override fun tint(color: Int): Int {
        if (Color.alpha(color) < 200) return 0
        val light = (Color.red(color) * 3 + Color.green(color) * 6 + Color.blue(color)) / 10
        return if (light < 60) dark else if (light < 125) middle else dim
    }

    private fun screen(w: Float, h: Float) = Area(14f, 14f, w - 98, h - 56)

    override fun Pen.backdrop(w: Float, h: Float, board: Board, tab: Int) {
        shell(w, h)
        val s = screen(w, h)
        glass(s)
        text(board.label, s.x + 12, s.y + 18, 18f, dark, room = s.w - 24)
        val x = s.x + 92
        val wide = s.w - 104
        val room = ((s.h - 30) / 34).toInt().coerceIn(1, 3) // fewer in a low widget
        val step = (s.h - 46) / 3
        val rows = group(board, tab).take(room)
        rows.forEachIndexed { i, stat ->
            val y = s.y + 40 + i * step
            text(stat.label, x, y, 17f, dark, room = wide - 44)
            text(stat.value, x + wide, y, 23f, dark, Side.RIGHT)
            bar(x, y + 12, wide, 9f, stat.share, dark, dim)
        }
        if (tab == 2 && board.tokens != null && rows.size == 2 && room == 3) {
            val y = s.y + 40 + 2 * step
            text("Tokens", x, y, 17f, dark)
            text(board.tokens, x + wide, y, 23f, dark, Side.RIGHT)
        }
        if (rows.isEmpty()) words(board.note ?: "Nothing yet", x, s.y + 50, wide, 17f, dark)
        for ((i, area) in tabs(w, h).withIndex()) {
            val down = i == tab
            rect(area.x, area.y + 4, area.w, area.h, rgb(0x3A1029))
            rect(area.x, area.y + if (down) 3 else 0, area.w, area.h, rgb(if (down) 0xE0487F else 0x5A2140))
            text(TABS[i], area.x + area.w / 2, area.y + area.h / 2 + if (down) 3 else 0, 17f, rgb(0xFFD9E6), Side.CENTER)
        }
        text("THAN POCKET", 24f, h - 20, 17f, rgb(0x2B2840))
        repeat(5) { rect(w - 72 + it * 10, h - 30, 4f, 18f, rgb(0x4C4666)) }
    }

    private fun Pen.shell(w: Float, h: Float) {
        rect(0f, 0f, w, h, rgb(0x8D86A8))
        rect(0f, 0f, w, 4f, rgb(0xAAA4C2))
        rect(0f, h - 6, w, 6f, rgb(0x6B6488))
    }

    private fun Pen.glass(s: Area) {
        rect(s.x, s.y, s.w, s.h, rgb(0x2B2840))
        rect(s.x + 6, s.y + 6, s.w - 12, s.h - 12, lit)
        var y = s.y + 6
        while (y < s.y + s.h - 6) {
            rect(s.x + 6, y, s.w - 12, 1f, 0x140F380F)
            y += 3
        }
    }

    override fun Pen.small(w: Float, h: Float, board: Board) {
        shell(w, h)
        glass(Area(12f, 12f, w - 24, h - 24))
    }

    override fun than(pen: Pen, w: Float, h: Float) = Place(56f, h - 56, LITTLE)

    override fun tabs(w: Float, h: Float): List<Area> {
        val step = (h - 56) / 3
        return List(3) { Area(w - 72, 18 + it * step, 58f, step - 12) }
    }
}

/** Battery is Than's health, and Claude's limits are the bug's. */
object Arena : Design("Arena") {
    private val paper = rgb(0xFFFAF0)
    private val line = rgb(0x2B2840)
    private val off = rgb(0xCFC8BA)

    override fun Pen.backdrop(w: Float, h: Float, board: Board, tab: Int) {
        scene("arena", w, h)
        val bug = Rect(px(w - 82), px(44f), px(w - 82) + px(4f) * 16, px(44f) + px(4f) * 12)
        picture(art.get("bug"), null, bug)
        box(100f, 10f, 122f, 66f, paper, line)
        if (board.limits.isEmpty()) words("No news from Claude", 109f, 27f, 104f, 17f, INK)
        board.limits.forEachIndexed { i, stat ->
            text(stat.label, 109f, 22f + i * 30, 17f, INK)
            text(stat.value, 213f, 22f + i * 30, 18f, INK, Side.RIGHT)
            bar(109f, 32f + i * 30, 104f, 9f, stat.share, if (i == 0) INDIGO else rgb(0x8A5AD0), off)
        }
        box(10f, h - 62, w - 20, 54f, paper, line)
        if (h < 190) return // no room for both boxes
        val y = h - 116
        box(w - 172, y, 162f, 52f, paper, line)
        text("THAN", w - 163, y + 14, 18f, INK)
        board.temp?.let { text("$it°C", w - 19, y + 14, 18f, INK, Side.RIGHT) }
        icon("heart", w - 164, y + 25)
        bar(w - 138, y + 31, 78f, 10f, board.battery, if (board.battery < 25) Board.RED else Board.GREEN, off)
        text("${board.battery}%", w - 19, y + 36, 18f, INK, Side.RIGHT)
    }

    override fun Pen.small(w: Float, h: Float, board: Board) = scene("arena", w, h)

    override fun than(pen: Pen, w: Float, h: Float) = Place(62f, h - pen.above(74, w, h), LITTLE)

    override fun list(w: Float, h: Float) = Area(20f, h - 58, w - 40, 46f)

    override fun items(w: Float, board: Board): List<Item> = listOfNotNull(
        "${board.label}!".replace("!!", "!"),
        "Phone: RAM ${board.ram ?: "?"}%, ${board.diskFree ?: "?"}% free",
        board.pc.takeIf { it.isNotEmpty() }?.let { pc -> "PC: " + pc.take(3).joinToString(", ") { "${it.label.removePrefix("PC ")} ${it.value}" } },
        board.tokens?.let { "Claude: $it tokens today" },
        board.resets?.let { "5 hours: ${it.replaceFirstChar(Char::lowercase)}" },
        board.note,
    ).map { words -> Item(23f) { pen -> pen.text(words, 0f, 12f, 19f, INK, room = w) } }
}

/** Every building is a number: the more lights, the more is in use. */
object City : Design("Night city") {
    private val night = rgb(0x150F2B)
    private val wall = rgb(0x1B1338)
    private val line = rgb(0x5B3F86)
    private const val FLOORS = 10

    override fun Pen.backdrop(w: Float, h: Float, board: Board, tab: Int) {
        scene("city", w, h)
        val stats = group(board, tab)
        val from = 108f
        val step = (w - from - 4) / stats.size.coerceAtLeast(1)
        val base = h - above(92, w, h)
        val high = base - 66
        stats.forEachIndexed { i, stat ->
            val x = from + step * (i + 0.5f)
            rect(x - 18, base - high, 36f, high, line)
            rect(x - 16, base - high + 2, 32f, high - 2, wall)
            val floor = (high - 8) / FLOORS
            val lit = (stat.share / 100f * FLOORS * 3).roundToInt()
            repeat(FLOORS * 3) { n ->
                val top = base - (n / 3 + 1) * floor - 1
                rect(x - 11 + n % 3 * 8, top + 2, 6f, floor - 3, rgb(if (n < lit) 0xFFD257 else 0x3A2A62))
            }
            outlined(stat.value, x, base - high - 11, 20f, WHITE, night, Side.CENTER)
            outlined(stat.label, x, base + 12, 16f, WHITE, night, Side.CENTER, room = step - 4)
        }
        if (stats.isEmpty()) words(board.note ?: "Nothing yet", 124f, h / 2, w - 136, 19f, WHITE)
        for ((i, area) in tabs(w, h).withIndex()) {
            rect(area.x, area.y, area.w, area.h, if (i == tab) rgb(0xFFD257) else 0xCC1B1338.toInt())
            text(TABS[i], area.x + area.w / 2, area.y + area.h / 2, 17f, if (i == tab) night else WHITE, Side.CENTER)
        }
    }

    override fun Pen.small(w: Float, h: Float, board: Board) = scene("city", w, h)

    override fun than(pen: Pen, w: Float, h: Float) = Place(54f, h - pen.above(97, w, h), LITTLE)

    override fun tabs(w: Float, h: Float) = List(3) { Area(12f + it * 62, 10f, 58f, 30f) }
}

/** A chest with a slot for everything. */
object Chest : Design("Inventory") {
    private val cream = rgb(0xFFE9C4)

    override fun Pen.backdrop(w: Float, h: Float, board: Board, tab: Int) {
        scene("chest", w, h)
        box(14f, 14f, 98f, h - 28, rgb(0xD9B877), rgb(0x3A2316))
        text("Than", 63f, 28f, 19f, INK, Side.CENTER)
        repeat(4) { icon(if (board.battery > it * 25) "heart" else "heart0", 19f + it * 22, h - 62) }
        text(board.label, 63f, h - 27, 17f, INK, Side.CENTER, room = 88f)
    }

    override fun Pen.small(w: Float, h: Float, board: Board) = scene("chest", w, h)

    override fun than(pen: Pen, w: Float, h: Float) = Place(63f, h - 72, LITTLE)

    override fun list(w: Float, h: Float) = Area(122f, 10f, w - 132, h - 20)

    override fun items(w: Float, board: Board): List<Item> {
        val small = (board.phone + board.pc).map { it.icon to it.value } +
            listOfNotNull(board.tokens?.let { "coin" to it }, "hammer" to if (board.claudeWorks) "Busy" else "Idle")
        val step = w / 3
        return small.chunked(3).map { row ->
            Item(64f) { pen ->
                row.forEachIndexed { i, (icon, value) ->
                    pen.slot(i * step + 1, step - 5, 59f)
                    pen.icon(icon, i * step + (step - 5) / 2 - 10, 9f)
                    pen.text(value, i * step + (step - 5) / 2 + 1, 46f, 19f, cream, Side.CENTER, room = step - 12)
                }
            }
        } + board.limits.map { stat ->
            Item(58f) { pen ->
                pen.slot(1f, w - 5, 53f)
                pen.icon(stat.icon, 8f, 7f)
                pen.text("Claude ${short(stat)}", 36f, 19f, 18f, cream, room = w - 92)
                pen.text(stat.value, w - 13, 19f, 20f, cream, Side.RIGHT)
                pen.bar(9f, 36f, w - 22, 9f, stat.share, rgb(0xFFD257), rgb(0x6B4A2E))
            }
        } + listOfNotNull(board.note).map { words ->
            val high = noteHeight(words, w - 24, 17f)
            Item(high + 20) { pen ->
                pen.slot(1f, w - 5, high + 15)
                pen.words(words, 11f, 16f, w - 24, 17f, cream)
            }
        }
    }

    private fun Pen.slot(x: Float, w: Float, h: Float) {
        rect(x, 0f, w, h, rgb(0xA9784A))
        rect(x, 0f, w - 2, h - 2, rgb(0x1F120A))
        rect(x + 2, 2f, w - 4, h - 4, rgb(0x3F2817))
    }
}

/** The water stands as high as the battery. */
object Sea : Design("Sea") {
    override fun Pen.backdrop(w: Float, h: Float, board: Board, tab: Int) {
        scene("sea", w, h)
        val sky = h * 0.9f * (100 - board.battery) / 100
        rect(0f, 0f, w, sky, rgb(0xFFCF9E))
        rect(0f, sky, w, 4f, rgb(0xE9FBFF))
    }

    override fun Pen.small(w: Float, h: Float, board: Board) = backdrop(w, h, board, 0)

    override fun than(pen: Pen, w: Float, h: Float) = Place(76f, h - pen.above(97, w, h), BIG)

    override fun list(w: Float, h: Float) = Area(152f, 4f, w - 158, h - 8)

    override fun items(w: Float, board: Board): List<Item> {
        val size = ((w - 8) / 2).coerceAtMost(72f)
        return (board.phone + board.limits + board.pc).chunked(2).map { row ->
            Item(size + 12) { pen ->
                row.forEachIndexed { i, stat ->
                    val x = i * (size + 8)
                    val y = i * 10f
                    pen.picture(pen.art.get("bubble"), null, Rect(pen.px(x), pen.px(y), pen.px(x + size), pen.px(y + size)))
                    pen.text(stat.value, x + size / 2, y + size * 0.4f, 23f, WHITE, Side.CENTER)
                    pen.text(stat.label, x + size / 2, y + size * 0.66f, 15f, WHITE, Side.CENTER, room = size - 18)
                }
            }
        } + listOfNotNull(board.tokens?.let { "Claude: $it tokens today" }, board.note).map { words ->
            val high = noteHeight(words, w - 18, 17f)
            Item(high + 22) { pen ->
                pen.box(0f, 3f, w, high + 15, rgb(0x0D3260), rgb(0x96E1F5))
                pen.words(words, 9f, 18f, w - 18, 17f, WHITE)
            }
        }
    }
}

/** An old computer that prints everything like a terminal. */
object Desk : Design("Desk") {
    private val glow = rgb(0x7DF0A0)

    private fun monitor(w: Float, h: Float) = Area(132f, 12f, w - 142, h - 72)

    override fun Pen.backdrop(w: Float, h: Float, board: Board, tab: Int) {
        scene("desk", w, h)
        val m = monitor(w, h)
        val middle = m.x + m.w / 2
        rect(middle - 22, m.y + m.h, 44f, 8f, rgb(0xAba48F))
        rect(middle - 40, m.y + m.h + 6, 80f, 6f, rgb(0xD9D3C0))
        box(m.x, m.y, m.w, m.h, rgb(0xD9D3C0), rgb(0x1C2038))
        rect(m.x + 2, m.y + m.h - 8, m.w - 4, 6f, rgb(0xABA48F))
        rect(m.x + 10, m.y + 10, m.w - 20, m.h - 24, rgb(0x1C2038))
        rect(m.x + 12, m.y + 12, m.w - 24, m.h - 28, rgb(0x0F2420))
        rect(m.x + m.w - 18, m.y + m.h - 10, 6f, 3f, rgb(0x5BE07A))
        val colors = listOf(0xFFE58A, 0xFFB7A8, 0xA9E0C8)
        board.phone.take(3).forEachIndexed { i, stat ->
            val x = m.x + 6 + i * (m.w - 4) / 3
            rect(x + 2, h - 46, 50f, 40f, rgb(0x5A3423))
            rect(x, h - 48, 50f, 40f, rgb(colors[i].toLong()))
            text(stat.label, x + 25, h - 37, 15f, INK, Side.CENTER, room = 46f)
            text(stat.value, x + 25, h - 20, 20f, INK, Side.CENTER)
        }
    }

    override fun Pen.small(w: Float, h: Float, board: Board) = scene("desk", w, h)

    override fun than(pen: Pen, w: Float, h: Float) = Place(66f, h - pen.above(95, w, h), LITTLE)

    override fun list(w: Float, h: Float) = monitor(w, h).let { Area(it.x + 18, it.y + 16, it.w - 36, it.h - 36) }

    override fun items(w: Float, board: Board): List<Item> {
        val line = { words: String -> Item(19f) { pen: Pen -> pen.text(words, 0f, 10f, 17f, glow, room = w) } }
        val value = { stat: Stat ->
            Item(19f) { pen: Pen ->
                pen.text(stat.label.lowercase(), 0f, 10f, 17f, glow)
                pen.text(stat.value, w - 2, 10f, 17f, glow, Side.RIGHT)
            }
        }
        val out = mutableListOf(line(if (board.claudeWorks) "> claude: working..." else "> claude: idle"))
        for (stat in board.limits) {
            out += value(stat)
            out += Item(15f) { pen -> pen.bar(0f, 2f, w - 2, 9f, stat.share, glow, rgb(0x1D4A3A)) }
        }
        board.tokens?.let { out += line("today $it tokens") }
        board.note?.let { note -> wrap(note, (w / 6.2f).toInt()).forEach { out += line(it) } }
        if (board.pc.isNotEmpty()) out += line("> pc")
        board.pc.forEach { out += value(it) }
        out += line("> phone")
        board.phone.forEach { out += value(it) }
        out += line(board.label.lowercase())
        return out
    }
}

/** For Claude first: the fire grows with the 5 hours. */
object Forge : Design("Forge") {
    private val warm = rgb(0xFFE9D0)
    private val off = rgb(0x5A3A34)

    override fun Pen.backdrop(w: Float, h: Float, board: Board, tab: Int) {
        scene("forge", w, h)
        val fire = art.get("fire")
        val side = fire.height
        val share = board.limits.firstOrNull()?.share ?: 0
        val high = (110 + share) * 1f
        val base = h - above(90, w, h) + 2
        picture(fire, Rect(0, 0, side, side), Rect(px(-20f), px(base - high), px(172f), px(base)))
    }

    override fun Pen.small(w: Float, h: Float, board: Board) = scene("forge", w, h)

    override fun than(pen: Pen, w: Float, h: Float) = Place(76f, h - pen.above(95, w, h), BIG)

    override fun list(w: Float, h: Float) = Area(154f, 6f, w - 164, h - 12)

    override fun items(w: Float, board: Board): List<Item> {
        val out = mutableListOf<Item>()
        for ((i, stat) in board.limits.withIndex()) {
            if (i == 0) {
                out += Item(if (board.resets != null) 96f else 76f) { pen ->
                    pen.text("Claude 5 hours", 0f, 14f, 18f, warm, room = w)
                    pen.text(stat.value, 0f, 41f, 46f, rgb(0xFFD257))
                    pen.bar(0f, 62f, w, 10f, stat.share, rgb(0xFFB02E), off)
                    board.resets?.let { pen.text(it, 0f, 84f, 16f, warm, room = w) }
                }
            } else {
                out += Item(40f) { pen ->
                    pen.text("Week", 0f, 12f, 18f, warm)
                    pen.text(stat.value, w, 12f, 20f, warm, Side.RIGHT)
                    pen.bar(0f, 23f, w, 9f, stat.share, Board.ORANGE, off)
                }
            }
        }
        board.tokens?.let {
            out += Item(26f) { pen ->
                pen.text("Tokens today", 0f, 11f, 17f, warm)
                pen.text(it, w, 11f, 19f, warm, Side.RIGHT)
            }
        }
        board.note?.let { note -> out += Item(noteHeight(note, w, 18f) + 16) { pen -> pen.words(note, 0f, 16f, w, 18f, warm) } }
        return out + pairs(board.phone + board.pc, w, 58f) { stat, x, wide ->
            box(x, 2f, wide, 52f, rgb(0x171017), off)
            icon(stat.icon, x + 5, 6f)
            text(stat.value, x + wide - 7, 17f, 21f, warm, Side.RIGHT, room = wide - 36)
            text(stat.label, x + 7, 40f, 16f, warm, room = wide - 12)
        }
    }
}

/** Than flies past planets, with the numbers on glowing screens. */
object Spaceship : Design("Spaceship") {
    private val glow = rgb(0x8FF5E0)
    private val glass = rgb(0x071A2B)

    override fun Pen.backdrop(w: Float, h: Float, board: Board, tab: Int) {
        scene("space", w, h)
    }

    override fun Pen.caption(w: Float, h: Float, board: Board) {
        val wide = 16 + board.label.length * 7.5f
        rect(14f, h - 30, wide, 24f, glass)
        text(board.label, 14 + wide / 2, h - 18, 18f, glow, Side.CENTER, room = wide - 10)
    }

    override fun Pen.small(w: Float, h: Float, board: Board) = scene("space", w, h)

    override fun than(pen: Pen, w: Float, h: Float) = Place(76f, h - pen.above(89, w, h), BIG)

    override fun list(w: Float, h: Float) = Area(150f, 8f, w - 158, h - 46)

    override fun items(w: Float, board: Board): List<Item> = listOfNotNull(
        screen("Phone", board.phone, w),
        screen("Claude", board.limits, w, bars = true),
        screen("PC", board.pc, w),
        board.note?.let { note ->
            val high = noteHeight(note, w - 20, 17f)
            Item(high + 24) { pen ->
                pen.box(0f, 2f, w, high + 16, glass, rgb(0xA9B6D3))
                pen.words(note, 10f, 18f, w - 20, 17f, glow)
            }
        },
    )

    private fun screen(name: String, stats: List<Stat>, w: Float, bars: Boolean = false): Item? {
        if (stats.isEmpty()) return null
        val row = if (bars) 34f else 22f
        val high = 26 + stats.size * row + 4
        return Item(high + 8) { pen ->
            pen.box(0f, 2f, w, high, glass, rgb(0xA9B6D3))
            pen.text(name, 9f, 15f, 15f, rgb(0xF6C95A))
            stats.forEachIndexed { i, stat ->
                val y = 36 + i * row
                pen.text(stat.label, 9f, y, 17f, glow, room = w - 62)
                pen.text(stat.value, w - 9, y, 20f, glow, Side.RIGHT)
                if (bars) pen.bar(9f, y + 11, w - 18, 8f, stat.share, glow, rgb(0x1B3A50))
            }
        }
    }
}

/** Dark and quiet, with the plainest numbers. */
object Glass : Design("Dark glass") {
    private val pale = rgb(0xEEF2FF)

    override fun Pen.backdrop(w: Float, h: Float, board: Board, tab: Int) {
        scene("glass", w, h)
    }

    override fun Pen.caption(w: Float, h: Float, board: Board) {
        text(board.label, 64f, h - 17, 18f, pale, Side.CENTER, room = 120f)
    }

    override fun Pen.small(w: Float, h: Float, board: Board) = scene("glass", w, h)

    override fun than(pen: Pen, w: Float, h: Float) = Place(64f, h - 36, BIG)

    override fun list(w: Float, h: Float) = Area(138f, 6f, w - 152, h - 12)

    override fun items(w: Float, board: Board): List<Item> {
        val claude = board.limits.map { Stat(it.icon, it.value, "Claude ${short(it)}", it.share, it.color) }
        val first = board.phone.take(3)
        return (first + claude + board.phone.drop(3) + board.pc).map { stat ->
            Item(47f) { pen ->
                pen.icon(stat.icon, 0f, 8f)
                pen.text(stat.label, 30f, 17f, 18f, pale, room = w - 76)
                pen.text(stat.value, w, 17f, 23f, pale, Side.RIGHT)
                pen.bar(30f, 31f, w - 30, 6f, stat.share, stat.color, rgb(0x2A3150), 16)
                pen.rect(0f, 44f, w, 2f, rgb(0x262D47))
            }
        } + listOfNotNull(board.tokens?.let { "$it tokens today" }, board.note).map { words ->
            Item(noteHeight(words, w, 17f) + 18) { pen -> pen.words(words, 0f, 16f, w, 17f, pale) }
        }
    }
}
