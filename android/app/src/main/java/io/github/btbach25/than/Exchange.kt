package io.github.btbach25.than

import android.content.Context
import io.github.btbach25.than.link.PcClient
import io.github.btbach25.than.link.Status

/** What to do with an answer of the PC, whoever asked. */
object Exchange {
    /** Remembers the answer and tells its news, once, if the user wants to hear it. */
    @Synchronized
    fun keep(context: Context, client: PcClient, status: Status?) {
        val memory = Memory(context)
        // The user may have unpaired while the question was on its way.
        if (status == null || !memory.pairing?.key.contentEquals(client.pairing.key)) return
        memory.moved(client.pairing)
        memory.status = status
        val heard = memory.heard
        if (heard != null && memory.listening) {
            status.news.filter { it.id > heard }.forEach { Notices.tell(context, it, status.level) }
        }
        memory.heard = maxOf(heard ?: 0, status.newest)
    }
}
