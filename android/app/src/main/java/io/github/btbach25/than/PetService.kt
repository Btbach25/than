package io.github.btbach25.than

import android.app.ForegroundServiceStartNotAllowedException
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.net.ConnectivityManager
import android.net.Network
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.provider.Settings
import android.util.Log
import io.github.btbach25.than.link.PcClient
import io.github.btbach25.than.link.Status
import io.github.btbach25.than.ui.Overlay
import io.github.btbach25.than.widget.Widgets
import java.util.concurrent.Semaphore
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread
import kotlin.math.min

/** Runs only while the user has turned on walking or news, and does both. */
class PetService : Service() {
    private val main = Handler(Looper.getMainLooper())
    private lateinit var memory: Memory
    private var overlay: Overlay? = null
    private var listener: Listener? = null

    private var noticed = false
    private var lastStart = 0

    /** Android 11 brings a notification back if it is removed right after an update, so let the last one settle. */
    private val leave = Runnable {
        stopForeground(STOP_FOREGROUND_REMOVE)
        noticed = false
        stopSelf(lastStart) // unless it has been turned on again just now
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        memory = Memory(this)
        isRunning = true
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            REST -> memory.walking = false
            STAY -> memory.still = !memory.still
        }
        main.removeCallbacks(leave)
        lastStart = startId
        // Android wants the notification first, whatever comes next.
        if (!noticed || wanted(memory)) showNotice(memory.walking)
        setWalking(memory.walking && Settings.canDrawOverlays(this))
        setListening(memory.listening)
        if (overlay == null && listener == null) {
            main.postDelayed(leave, SETTLE_MS)
            return START_NOT_STICKY
        }
        refresh()
        return START_STICKY
    }

    override fun onDestroy() {
        setWalking(false)
        setListening(false)
        main.removeCallbacks(leave)
        isRunning = false
        super.onDestroy()
    }

    private fun setWalking(on: Boolean) {
        if (on && overlay == null) {
            overlay = Overlay(this).also(Overlay::show)
        } else if (!on) {
            overlay?.hide()
            overlay = null
        }
    }

    /** Starts over if the phone has been paired with another PC. */
    private fun setListening(on: Boolean) {
        val pairing = memory.pairing.takeIf { on }
        if (pairing != null && listener?.key.contentEquals(pairing.key)) return
        listener?.stop()
        listener = pairing?.let { Listener(PcClient(it)).also(Listener::start) }
        isListening = listener != null
    }

    private fun refresh() {
        showNotice(overlay != null)
        overlay?.show(memory.status, memory.still)
        Widgets.refresh(this)
    }

    /** Always through the service. A notification sent on its own could arrive after the service has stopped, and stay. */
    private fun showNotice(walking: Boolean) {
        noticed = true
        val notice = Notices.ongoing(this, memory.status, walking, memory.still)
        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(Notices.ONGOING_ID, notice, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        } else {
            startForeground(Notices.ONGOING_ID, notice)
        }
    }

    /** Asks again and again. The PC holds each answer until something happens, so this is mostly waiting. */
    private inner class Listener(private val client: PcClient) {
        val key: ByteArray = client.pairing.key
        private val wake = Semaphore(0)

        @Volatile
        private var running = true

        private val network = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) = wake.release()
        }

        fun start() {
            getSystemService(ConnectivityManager::class.java).registerDefaultNetworkCallback(network)
            thread(name = "than-listen") { listen() }
        }

        fun stop() {
            running = false
            getSystemService(ConnectivityManager::class.java).unregisterNetworkCallback(network)
            client.close()
            wake.release()
        }

        private fun listen() {
            var failures = 0
            var known: Status? = null // the first question is answered at once
            while (running) {
                val answer = client.ask(memory.heard, known?.claude?.state, if (known == null) 0 else WAIT_S)
                if (!running) return
                Exchange.keep(this@PetService, client, answer)
                main.post { if (running) refresh() }
                known = answer
                failures = if (answer == null) failures + 1 else 0
                val pause = if (answer == null) min(FIRST_PAUSE_S shl min(failures, 5), LONGEST_PAUSE_S) else 1L
                wake.drainPermits()
                wake.tryAcquire(pause, TimeUnit.SECONDS) // a new network ends the pause
            }
        }
    }

    companion object {
        const val STAY = "io.github.btbach25.than.STAY"
        const val REST = "io.github.btbach25.than.REST"
        private const val WAIT_S = 45
        private const val FIRST_PAUSE_S = 5L
        private const val LONGEST_PAUSE_S = 120L

        private const val SETTLE_MS = 1_000L

        @Volatile
        private var isRunning = false

        @Volatile
        var isListening = false
            private set

        private fun wanted(memory: Memory) = memory.walking || (memory.listening && memory.pairing != null)

        /** Start, change or stop the service to match what is turned on. */
        fun update(context: Context) {
            val intent = Intent(context, PetService::class.java)
            try {
                if (wanted(Memory(context))) context.startForegroundService(intent)
                else if (isRunning) context.startService(intent) // it stops by itself
            } catch (error: IllegalStateException) {
                // Only from the background, where newer Androids may say no. Opening the app starts it.
                if (Build.VERSION.SDK_INT >= 31 && error is ForegroundServiceStartNotAllowedException) {
                    Log.w("Than", "Android didn't let Than start in the background")
                } else {
                    throw error
                }
            }
        }
    }
}
