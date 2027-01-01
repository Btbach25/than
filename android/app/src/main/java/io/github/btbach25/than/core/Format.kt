package io.github.btbach25.than.core

import java.util.Locale
import kotlin.math.ceil
import kotlin.math.roundToInt

fun percent(value: Double): String = "${value.roundToInt()}%"

fun celsius(value: Double): String = "${value.roundToInt()}°C"

/** 950, 12.3k, 4.1M or 1.2B. */
fun tokens(count: Double): String {
    for ((size, letter) in listOf(1e9 to "B", 1e6 to "M", 1e3 to "k")) {
        if (count >= size) return String.format(Locale.ROOT, "%.1f", count / size).removeSuffix(".0") + letter
    }
    return count.roundToInt().toString()
}

/** "5 d 2 h", "3 h 20 min" or "12 min". */
fun duration(seconds: Double): String {
    val minutes = ceil(seconds.coerceAtLeast(60.0) / 60).toLong()
    val hours = minutes / 60
    return when {
        hours >= 24 -> "${hours / 24} d ${hours % 24} h"
        hours > 0 -> "$hours h ${minutes % 60} min"
        else -> "$minutes min"
    }
}

/** The phone in one line: "82%, 31°C, RAM 71%". */
fun phoneLine(stats: PhoneStats, short: Boolean = false): String = listOfNotNull(
    stats.battery?.let { "$it%" },
    stats.batteryTemp?.let(::celsius),
    stats.ramUsed?.takeUnless { short }?.let { "RAM $it%" },
).joinToString(", ")
