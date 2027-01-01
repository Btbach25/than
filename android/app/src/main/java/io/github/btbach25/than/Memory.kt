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

    private fun json(name: String): JSONObject? = try {
        prefs.getString(name, null)?.let(::JSONObject)
    } catch (_: JSONException) {
        null
    }
}
