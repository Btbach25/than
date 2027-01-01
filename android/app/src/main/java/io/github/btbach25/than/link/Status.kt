package io.github.btbach25.than.link

import org.json.JSONObject

/** One answer of the PC. Whatever is missing is unknown. */
class Status(val json: JSONObject) {
    val ts: Double = json.optDouble("ts", 0.0)
    val name: String = json.optString("name", "PC")
    val mood: String = json.optString("mood", "idle")
    val label: String = json.optString("label", "")
    val level: Int = json.optInt("level", 1).coerceIn(1, 3)
    val newest: Long = json.optLong("newest", 0)

    private val pc = json.optJSONObject("pc")
    val gpuTemp = pc.number("gpu_temp")
    val gpu = pc.number("gpu")
    val cpu = pc.number("cpu")
    val ram = pc.number("ram")
    val battery = pc.number("battery")
    val plugged = pc?.opt("plugged") as? Boolean
    val diskFree = pc.number("disk_free")

    val claude: Tool? = json.optJSONObject("claude")?.let(::Tool)
    val codex: Tool? = json.optJSONObject("codex")?.let(::Tool)

    val news: List<News> = json.optJSONArray("news")?.let { list ->
        (0 until list.length()).mapNotNull(list::optJSONObject).map {
            News(it.optLong("id"), it.optString("kind"), it.optString("text").take(MAX_TEXT))
        }
    }.orEmpty()

    /** What Claude is doing, or null once the PC has been silent for too long to tell. */
    fun claudeState(now: Double): String? = claude?.state?.takeIf { isFresh(now) }

    /** Clocks of the phone and the PC may differ a little. */
    fun isFresh(now: Double): Boolean = now - ts in -FRESH_S..FRESH_S

    class News(val id: Long, val kind: String, val text: String)

    class Window(val used: Double, private val resetsAt: Double?) {
        fun isOver(now: Double) = resetsAt != null && resetsAt <= now
        fun secondsLeft(now: Double) = resetsAt?.let { it - now }
    }

    class Tool(private val json: JSONObject) {
        val state: String = json.optString("state", "idle")
        private val session = window("session")
        private val week = window("week")
        private val tokens = json.optJSONObject("tokens")
        val tokensSession = tokens.number("session")
        val tokensToday = tokens.number("today")
        val tokensWeek = tokens.number("week")

        /** A window that has ended since the PC looked says nothing about the new one. */
        fun session(now: Double) = session?.takeUnless { it.isOver(now) }
        fun week(now: Double) = week?.takeUnless { it.isOver(now) }

        private fun window(name: String): Window? = json.optJSONObject(name)?.let { raw ->
            raw.number("used")?.let { Window(it.coerceIn(0.0, 100.0), raw.number("resets_at")) }
        }
    }

    companion object {
        const val FRESH_S = 180.0
        private const val MAX_TEXT = 200
    }
}

private fun JSONObject?.number(name: String): Double? = this?.optDouble(name)?.takeIf(Double::isFinite)
