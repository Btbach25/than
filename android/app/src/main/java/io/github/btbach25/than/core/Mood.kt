package io.github.btbach25.than.core

/** One look at the phone. Null means unknown. */
data class PhoneStats(
    val battery: Int? = null,
    val plugged: Boolean = false,
    val batteryTemp: Double? = null,
    /** 0 none to 6 shutting down, as in PowerManager.THERMAL_STATUS_*. */
    val thermal: Int = 0,
    val ramUsed: Int? = null,
    val lowMemory: Boolean = false,
    val diskFree: Int? = null,
)

/** How Than feels about the phone. [anim] is the name of its animation in than/assets/sprites. */
enum class Mood(val anim: String, val label: String) {
    HOT("hot", "Overheating!"),
    LOW_BATTERY("lowbattery", "Battery is low"),
    WARM("warm", "Getting warm"),
    RAM_FULL("ram", "Memory is full"),
    DISK_FULL("disk", "Storage is full"),
    CHARGING("charging", "Charging"),
    SLEEPING("sleep", "Sleeping"),
    IDLE("idle", "Feeling great");

    val urgent get() = this == HOT || this == LOW_BATTERY
}

private const val HOT_C = 45.0 // batteries age fast above this
private const val WARM_C = 40.0
private const val THERMAL_MODERATE = 2
private const val THERMAL_SEVERE = 3
private const val LOW_BATTERY = 15
private const val RAM_FULL = 93 // Android keeps memory fairly full on purpose
private const val DISK_LOW = 5
private val NIGHT = setOf(23, 0, 1, 2, 3, 4, 5)

/** The first thing that applies, most pressing first. */
fun moodOf(stats: PhoneStats, hour: Int): Mood {
    val temp = stats.batteryTemp ?: 0.0
    return when {
        temp >= HOT_C || stats.thermal >= THERMAL_SEVERE -> Mood.HOT
        !stats.plugged && (stats.battery ?: 100) <= LOW_BATTERY -> Mood.LOW_BATTERY
        temp >= WARM_C || stats.thermal == THERMAL_MODERATE -> Mood.WARM
        stats.lowMemory || (stats.ramUsed ?: 0) >= RAM_FULL -> Mood.RAM_FULL
        (stats.diskFree ?: 100) < DISK_LOW -> Mood.DISK_FULL
        stats.plugged && (stats.battery ?: 100) < 100 -> Mood.CHARGING
        hour in NIGHT -> Mood.SLEEPING
        else -> Mood.IDLE
    }
}

/** What Than does and says: trouble with the phone first, then Claude, then how the phone is. */
class Scene(val anim: String, val label: String)

fun sceneOf(mood: Mood, claudeState: String?): Scene = when {
    mood.urgent -> Scene(mood.anim, mood.label)
    claudeState == "working" -> Scene("claudeworking", "Claude is working")
    claudeState == "waiting" -> Scene("claudewaiting", "Claude needs you")
    else -> Scene(mood.anim, mood.label)
}
