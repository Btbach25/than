package io.github.btbach25.than.link

import org.json.JSONObject
import java.io.DataInputStream
import java.io.DataOutputStream
import java.io.IOException
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.NetworkInterface
import java.net.Socket

/** Asks the paired PC. Every call blocks, so use it from a background thread. */
class PcClient(pairing: Pairing) {

    /** Changes when the PC turns up at another address. */
    @Volatile
    var pairing = pairing
        private set

    @Volatile
    private var socket: Socket? = null

    @Volatile
    private var closed = false

    /**
     * The PC's answer, or null if it can't be reached.
     * With [waitS] the PC holds its answer until there is news after [after] or Claude's state isn't [seen].
     */
    fun ask(after: Long? = null, seen: String? = null, waitS: Int = 0): Status? {
        for (host in pairing.hosts) {
            ask(host, pairing.port, after, seen, waitS)?.let {
                if (host != pairing.hosts.first()) pairing = pairing.at(host, pairing.port)
                return it
            }
            if (closed) return null
        }
        val (host, port) = search() ?: return null
        val status = ask(host, port, after, seen, waitS) ?: return null
        pairing = pairing.at(host, port)
        return status
    }

    /** Ends a call in progress. */
    fun close() {
        closed = true
        try {
            socket?.close()
        } catch (_: IOException) {
        }
    }

    private fun ask(host: String, port: Int, after: Long?, seen: String?, waitS: Int): Status? {
        val address = address(host) ?: return null
        val nonce = Protocol.newNonce()
        val question = JSONObject().put("n", nonce).put("wait", waitS)
        after?.let { question.put("after", it) }
        seen?.let { question.put("seen", it) }
        val sealed = Protocol.seal(pairing.key, Protocol.ASK, question)
        val reply = try {
            Socket().use { link ->
                socket = link
                if (closed) return null
                link.connect(InetSocketAddress(address, port), CONNECT_MS)
                link.soTimeout = (waitS + GRACE_S) * 1000
                DataOutputStream(link.getOutputStream()).run {
                    write(frame(sealed))
                    flush()
                }
                DataInputStream(link.getInputStream()).run {
                    val size = readInt()
                    if (size !in 1..MAX_ANSWER) return null
                    ByteArray(size).also(::readFully)
                }
            }
        } catch (_: IOException) {
            return null
        } finally {
            socket = null
        }
        val answer = Protocol.unseal(pairing.key, Protocol.ANSWER, reply) ?: return null
        return Status(answer).takeIf { answer.optString("n") == nonce }
    }

    /** Calls out on the network. Only the PC that holds the key understands it. */
    private fun search(): Pair<String, Int>? = try {
        DatagramSocket().use { call ->
            call.broadcast = true
            call.soTimeout = SEARCH_MS
            val nonce = Protocol.newNonce()
            val sealed = Protocol.seal(pairing.key, Protocol.FIND, JSONObject().put("n", nonce))
            for (target in broadcastAddresses()) {
                try {
                    call.send(DatagramPacket(sealed, sealed.size, target, pairing.port))
                } catch (_: IOException) {
                }
            }
            val reply = DatagramPacket(ByteArray(MAX_FOUND), MAX_FOUND)
            call.receive(reply)
            val found = Protocol.unseal(pairing.key, Protocol.FOUND, reply.data.copyOf(reply.length))
            val host = reply.address.hostAddress
            val port = found?.optInt("p") ?: 0
            if (found?.optString("n") == nonce && host != null && address(host) != null && port in 1..65535) {
                host to port
            } else {
                null
            }
        }
    } catch (_: IOException) {
        null
    }

    private fun broadcastAddresses(): List<InetAddress> =
        NetworkInterface.getNetworkInterfaces()?.toList().orEmpty()
            .filter { it.isUp && !it.isLoopback }
            .flatMap { it.interfaceAddresses }
            .mapNotNull { it.broadcast }

    private fun frame(data: ByteArray): ByteArray =
        byteArrayOf((data.size shr 24).toByte(), (data.size shr 16).toByte(), (data.size shr 8).toByte(), data.size.toByte()) + data

    private companion object {
        const val CONNECT_MS = 2_000
        const val GRACE_S = 8
        const val SEARCH_MS = 2_000
        const val MAX_ANSWER = 64 * 1024
        const val MAX_FOUND = 1024
    }
}
