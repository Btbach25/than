package io.github.btbach25.than.widget

import io.github.btbach25.than.core.Mood
import io.github.btbach25.than.core.PhoneStats
import io.github.btbach25.than.core.duration
import io.github.btbach25.than.core.percent
import io.github.btbach25.than.core.sceneOf
import io.github.btbach25.than.core.tokens
import io.github.btbach25.than.link.Status
import kotlin.math.roundToInt

/** One number on a widget. [share] fills its bar, 0 to 100. */
class Stat(val icon: String, val value: String, val label: String, val share: Int, val color: Int)

/** Everything a widget shows, worked out once and the same for every design. */
class Board(stats: PhoneStats, status: Status?, mood: Mood, now: Double, hour: Int, private val seenAt: (Status) -> String) {
    private val scene = sceneOf(mood, status?.claudeState(now))

    val anim = scene.anim
    val label = scene.label
    val level = status?.level ?: 1
    val night = hour !in 6..17

    val battery = stats.battery ?: 0
    val temp = stats.batteryTemp?.roundToInt()
    val ram = stats.ramUsed
    val diskFree = stats.diskFree

    val phone: List<Stat> = listOfNotNull(
        stats.battery?.let { Stat("bat", "$it%", "Battery", it, if (it < LOW_BATTERY) RED else GREEN) },
        temp?.let { heat("Temp", it.toDouble(), 15.0, 50.0) },
        ram?.let { Stat("ram", "$it%", "RAM", it, load(it)) },
        diskFree?.let { Stat("disk", "$it%", "Free", it, if (it < LOW_DISK) RED else BLUE) },
    )

    val pc: List<Stat> = listOfNotNull(
        status?.gpuTemp?.let { heat("GPU", it, 30.0, 95.0, "gpu") },
        status?.cpu?.let { Stat("cpu", percent(it), "CPU", it.roundToInt(), load(it.roundToInt())) },
        status?.ram?.let { Stat("ram", percent(it), "PC RAM", it.roundToInt(), load(it.roundToInt())) },
        status?.battery?.let { Stat("bat", percent(it), "PC battery", it.roundToInt(), GREEN) },
    )

    private val session = status?.claude?.session(now)
    private val week = status?.claude?.week(now)

    /** Claude's limits: the 5 hours, then the week. */
    val limits: List<Stat> = listOfNotNull(
        session?.let { Stat("hour", percent(it.used), "5 hours", it.used.roundToInt(), BLUE) },
        week?.let { Stat("week", percent(it.used), "Week", it.used.roundToInt(), BLUE) },
    )
    val resets: String? = session?.secondsLeft(now)?.let { "Resets in ${duration(it)}" }
    val tokens: String? = status?.claude?.tokensToday?.let(::tokens)
    val claudeWorks = status?.claudeState(now) == "working"

    /** Why there is nothing from the PC, or how old it is. A widget can sit unchanged for a while. */
    val note: String? = when {
        status == null -> "Pair with your PC in the app to see Claude"
        !status.isFresh(now) -> "PC seen ${seenAt(status)}"
        else -> null
    }

    companion object {
        val RED = 0xFFF0564A.toInt()
        val ORANGE = 0xFFF2903C.toInt()
        val GREEN = 0xFF4FCE6A.toInt()
        val BLUE = 0xFF58B4F0.toInt()
        private const val LOW_BATTERY = 25
        private const val LOW_DISK = 10

        private fun load(share: Int) = if (share > 85) RED else if (share > 65) ORANGE else GREEN

        private fun heat(label: String, degrees: Double, cool: Double, hot: Double, icon: String = "temp"): Stat {
            val share = ((degrees - cool) / (hot - cool) * 100).roundToInt().coerceIn(0, 100)
            return Stat(icon, "${degrees.roundToInt()}°", label, share, load(share))
        }
    }
}
