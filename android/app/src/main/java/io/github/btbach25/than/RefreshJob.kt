package io.github.btbach25.than

import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.ComponentName
import android.content.Context
import io.github.btbach25.than.link.PcClient
import io.github.btbach25.than.widget.Widgets
import kotlin.concurrent.thread

/** Refreshes the widgets every 15 minutes, the shortest Android allows, even with the app closed. */
class RefreshJob : JobService() {
    @Volatile
    private var client: PcClient? = null

    override fun onStartJob(params: JobParameters): Boolean {
        val memory = Memory(this)
        val pairing = memory.pairing
        if (pairing == null || PetService.isListening) {
            Widgets.refresh(this) { jobFinished(params, false) }
            return true
        }
        Widgets.refresh(this) // the phone's own numbers don't wait for the PC
        thread(name = "than-refresh") {
            val client = PcClient(pairing).also { client = it }
            Exchange.keep(this, client, client.ask(after = memory.heard))
            Widgets.refresh(this) { jobFinished(params, false) }
        }
        return true
    }

    override fun onStopJob(params: JobParameters): Boolean {
        client?.close()
        return false
    }

    companion object {
        private const val REGULAR = 1
        private const val SOON = 2
        private const val QUARTER_MS = 15 * 60_000L

        fun schedule(context: Context) {
            val scheduler = context.getSystemService(JobScheduler::class.java)
            if (scheduler.getPendingJob(REGULAR) == null) {
                scheduler.schedule(job(context, REGULAR).setPeriodic(QUARTER_MS).setPersisted(true).build())
            }
        }

        fun soon(context: Context) {
            context.getSystemService(JobScheduler::class.java)
                .schedule(job(context, SOON).setOverrideDeadline(0).build())
        }

        private fun job(context: Context, id: Int) = JobInfo.Builder(id, ComponentName(context, RefreshJob::class.java))
    }
}
