package io.github.btbach25.than.link

import org.json.JSONException
import org.json.JSONObject
import java.net.InetAddress
import java.net.URI
import java.net.URISyntaxException
import java.net.URLDecoder
import java.security.GeneralSecurityException
import java.security.SecureRandom
import java.util.Base64
import javax.crypto.Cipher
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.SecretKeySpec

/** How the phone and the PC talk. The same as than/phone/protocol.py, where it is described. */
object Protocol {
    const val ASK = "than1 ask"
    const val ANSWER = "than1 answer"
    const val FIND = "than1 find"
    const val FOUND = "than1 found"
    const val KEY_BYTES = 32
    private const val NONCE_BYTES = 12
    private const val TAG_BITS = 128
    private val random = SecureRandom()

    fun seal(key: ByteArray, purpose: String, message: JSONObject): ByteArray {
        val nonce = ByteArray(NONCE_BYTES).also(random::nextBytes)
        return nonce + cipher(Cipher.ENCRYPT_MODE, key, nonce, purpose).doFinal(message.toString().toByteArray())
    }

    /** Null for anything not sealed with this key for this purpose. */
    fun unseal(key: ByteArray, purpose: String, data: ByteArray): JSONObject? {
        if (data.size <= NONCE_BYTES) return null
        return try {
            val cipher = cipher(Cipher.DECRYPT_MODE, key, data.copyOf(NONCE_BYTES), purpose)
            JSONObject(String(cipher.doFinal(data, NONCE_BYTES, data.size - NONCE_BYTES)))
        } catch (_: GeneralSecurityException) {
            null
        } catch (_: JSONException) {
            null
        }
    }

    fun newNonce(): String = Base64.getEncoder().encodeToString(ByteArray(NONCE_BYTES).also(random::nextBytes))

    private fun cipher(mode: Int, key: ByteArray, nonce: ByteArray, purpose: String): Cipher =
        Cipher.getInstance("AES/GCM/NoPadding").apply {
            init(mode, SecretKeySpec(key, "AES"), GCMParameterSpec(TAG_BITS, nonce))
            updateAAD(purpose.toByteArray())
        }
}

/** A PC this phone may ask, as read from its QR code. */
class Pairing(val key: ByteArray, val hosts: List<String>, val port: Int, val name: String) {

    fun at(host: String, port: Int) = Pairing(key, (listOf(host) + hosts).distinct().take(MAX_HOSTS), port, name)

    fun toJson(): JSONObject = JSONObject()
        .put("key", Base64.getEncoder().encodeToString(key))
        .put("hosts", hosts.joinToString(","))
        .put("port", port)
        .put("name", name)

    companion object {
        private const val MAX_HOSTS = 6
        private const val MAX_NAME = 40

        fun fromJson(json: JSONObject): Pairing? = try {
            make(
                Base64.getDecoder().decode(json.getString("key")),
                json.getString("hosts"),
                json.getInt("port"),
                json.getString("name"),
            )
        } catch (_: JSONException) {
            null
        } catch (_: IllegalArgumentException) {
            null
        }

        /** Null unless the text is a complete than://pair link to a computer on a private network. */
        fun fromLink(link: String): Pairing? = try {
            val uri = URI(link.trim())
            val values = uri.rawQuery.orEmpty().split("&").associate {
                it.substringBefore("=") to URLDecoder.decode(it.substringAfter("=", ""), "UTF-8")
            }
            if (uri.scheme != "than" || uri.host != "pair") {
                null
            } else {
                make(
                    Base64.getUrlDecoder().decode(values["k"].orEmpty()),
                    values["h"].orEmpty(),
                    values["p"]?.toIntOrNull() ?: 0,
                    values["n"].orEmpty(),
                )
            }
        } catch (_: URISyntaxException) {
            null
        } catch (_: IllegalArgumentException) {
            null
        }

        private fun make(key: ByteArray, hosts: String, port: Int, name: String): Pairing? {
            val near = hosts.split(",").filter { address(it) != null }.take(MAX_HOSTS)
            if (key.size != Protocol.KEY_BYTES || port !in 1..65535) return null
            return Pairing(key, near, port, name.filterNot(Char::isISOControl).trim().take(MAX_NAME).ifEmpty { "PC" })
        }
    }
}

private val IPV4 = Regex("""(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})""")

/** An IPv4 address on a private network. Null for names and for anything on the internet. */
fun address(host: String): InetAddress? {
    val parts = IPV4.matchEntire(host)?.groupValues?.drop(1)?.map(String::toInt) ?: return null
    if (parts.any { it > 255 }) return null
    val address = InetAddress.getByAddress(ByteArray(4) { parts[it].toByte() })
    return address.takeIf { it.isSiteLocalAddress || it.isLinkLocalAddress || it.isLoopbackAddress }
}
