package io.github.btbach25.than

import io.github.btbach25.than.link.Pairing
import io.github.btbach25.than.link.Protocol
import io.github.btbach25.than.link.Status
import io.github.btbach25.than.link.address
import org.json.JSONObject
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.Base64

class ProtocolTest {
    /** Written by the Python side, and checked there by test_shared_example_with_the_android_app. */
    private val example = JSONObject(javaClass.getResource("/phone.json")!!.readText())
    private val key = Base64.getDecoder().decode(example.getString("key"))

    @Test
    fun readsWhatThePcWrote() {
        val sealed = Base64.getDecoder().decode(example.getString("sealed"))
        val message = Protocol.unseal(key, Protocol.ANSWER, sealed)!!
        assertEquals(example.getJSONObject("message").toString(), message.toString())
        assertNull(Protocol.unseal(key, Protocol.ASK, sealed))
        assertNull(Protocol.unseal(key.reversedArray(), Protocol.ANSWER, sealed))
        assertNull(Protocol.unseal(key, Protocol.ANSWER, sealed.copyOf(5)))
        sealed[20] = (sealed[20] + 1).toByte()
        assertNull(Protocol.unseal(key, Protocol.ANSWER, sealed))
    }

    @Test
    fun sealsSoThatItCanBeReadAgain() {
        val sealed = Protocol.seal(key, Protocol.ASK, JSONObject().put("n", "ế"))
        assertEquals("ế", Protocol.unseal(key, Protocol.ASK, sealed)!!.getString("n"))
    }

    @Test
    fun readsThePairingLink() {
        val pairing = Pairing.fromLink(example.getString("link"))!!
        assertArrayEquals(key, pairing.key)
        assertEquals(listOf("192.168.1.5", "10.0.0.2"), pairing.hosts)
        assertEquals(47821, pairing.port)
        assertEquals("Bàn làm việc", pairing.name)
        val kept = Pairing.fromJson(JSONObject(pairing.at("192.168.1.9", 5000).toJson().toString()))!!
        assertEquals(listOf("192.168.1.9", "192.168.1.5", "10.0.0.2"), kept.hosts)
        assertEquals(5000, kept.port)
    }

    @Test
    fun refusesOtherLinks() {
        val good = example.getString("link")
        for (bad in listOf("", "hello", "https://example.com/?k=1", "than://pair", "than://pair?k=abc&p=1", "than:pair", "than://pair?k=%zz")) {
            assertNull(bad, Pairing.fromLink(bad))
        }
        assertNull(Pairing.fromLink(good.replace("p=47821", "p=0")))
        assertNull(Pairing.fromLink(good.replace("than://", "http://")))
        assertEquals(emptyList<String>(), Pairing.fromLink(good.replace(Regex("h=[^&]*"), "h=8.8.8.8,evil.example"))!!.hosts)
    }

    @Test
    fun staysOnPrivateNetworks() {
        for (near in listOf("192.168.0.1", "10.0.2.2", "172.16.5.5", "127.0.0.1", "169.254.1.1")) assertNotNull(near, address(near))
        for (far in listOf("8.8.8.8", "172.32.0.1", "pc.local", "1.2.3", "999.1.1.1", "")) assertNull(far, address(far))
    }

    @Test
    fun understandsTheStatus() {
        val status = Status(example.getJSONObject("message"))
        val now = status.ts
        assertEquals("Bàn làm việc", status.name)
        assertEquals(61.2, status.gpuTemp!!, 0.0)
        assertNull(status.battery)
        assertEquals(true, status.plugged)
        assertEquals("working", status.claudeState(now + 60))
        assertNull(status.claudeState(now + 3600))
        assertEquals(35.0, status.claude!!.session(now)!!.used, 0.0)
        assertEquals(6600.0, status.claude!!.session(now)!!.secondsLeft(now)!!, 0.0)
        assertNull("a window that is over", status.claude!!.session(now + 7000))
        assertEquals(39.0, status.claude!!.week(now + 7000)!!.used, 0.0)
        assertEquals("claudedone", status.news.single().kind)
        assertNull(status.codex)
    }

    @Test
    fun survivesAnEmptyStatus() {
        val status = Status(JSONObject())
        assertNull(status.ram)
        assertNull(status.claude)
        assertTrue(status.news.isEmpty())
        assertEquals(1, status.level)
    }
}
