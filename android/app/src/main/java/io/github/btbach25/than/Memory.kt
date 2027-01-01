package io.github.btbach25.than

import android.content.Context
import android.content.SharedPreferences
import io.github.btbach25.than.link.Pairing
import io.github.btbach25.than.link.Status
import org.json.JSONException
import org.json.JSONObject

/** What the app remembers, in its private storage. Left out of backups, because it holds the key. */
class Memory(context: Context) {
    private val prefs: SharedPreferences = context.applicationContext.getSharedPreferences("than", Context.MODE_PRIVATE)

    /** Another PC starts with a clean slate. */
    var pairing: Pairing?
        get() = json("pairing")?.let(Pairing::fromJson)
        set(value) = prefs.edit().run {
            remove("status")
            remove("heard")
            putString("pairing", value?.toJson()?.toString())
            apply()
        }

    /** The same PC at a new address. Ignored if the user has paired with another one in the meantime. */
    fun moved(to: Pairing) {
        if (pairing?.key.contentEquals(to.key)) prefs.edit().putString("pairing", to.toJson().toString()).apply()
    }

    /** The latest answer of the PC, however old. */
    var status: Status?
        get() = json("status")?.let(::Status)
        set(value) = prefs.edit().putString("status", value?.json?.toString()).apply()

    /** The id of the last news. Null before the first answer, so old news isn't told. */
    var heard: Long?
        get() = prefs.getLong("heard", -1).takeIf { it >= 0 }
        set(value) = prefs.edit().putLong("heard", value ?: -1).apply()

    /** Keep the link open and tell the user about Claude. */
    var listening: Boolean
        get() = prefs.getBoolean("listening", false)
        set(value) = prefs.edit().putBoolean("listening", value).apply()

    /** Let Than walk over other apps. */
    var walking: Boolean
        get() = prefs.getBoolean("walking", false)
        set(value) = prefs.edit().putBoolean("walking", value).apply()

    /** Than stays where it was put. */
    var still: Boolean
        get() = prefs.getBoolean("still", false)
        set(value) = prefs.edit().putBoolean("still", value).apply()

    /** Which of Design.ALL a widget shows. New widgets start with the one chosen in the app. */
    fun design(widget: Int): Int = prefs.getInt("design $widget", prefs.getInt("design", 0))

    fun setDesign(widget: Int, design: Int) = prefs.edit().putInt("design $widget", design).apply()

    /** The same design for every widget, now and later. */
    var design: Int
        get() = prefs.getInt("design", 0)
        set(value) = prefs.edit().run {
            prefs.all.keys.filter { it.startsWith("design ") }.forEach(::remove)
            putInt("design", value)
            apply()
        }

    fun tab(widget: Int): Int = prefs.getInt("tab $widget", 0)

    fun setTab(widget: Int, tab: Int) = prefs.edit().putInt("tab $widget", tab).apply()

    fun forgetWidget(widget: Int) = prefs.edit().remove("design $widget").remove("tab $widget").apply()

    private fun json(name: String): JSONObject? = try {
        prefs.getString(name, null)?.let(::JSONObject)
    } catch (_: JSONException) {
        null
    }
}
