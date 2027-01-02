package io.github.btbach25.than.ui

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.appwidget.AppWidgetManager
import android.content.ActivityNotFoundException
import android.content.ClipboardManager
import android.content.ComponentName
import android.content.Intent
import android.graphics.Bitmap
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.provider.Settings
import android.text.format.DateFormat
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.view.WindowInsets
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Toast
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning
import io.github.btbach25.than.PetService
import io.github.btbach25.than.Exchange
import io.github.btbach25.than.Memory
import io.github.btbach25.than.Notices
import io.github.btbach25.than.Phone
import io.github.btbach25.than.core.PhoneStats
import io.github.btbach25.than.core.celsius
import io.github.btbach25.than.core.duration
import io.github.btbach25.than.core.percent
import io.github.btbach25.than.core.sceneOf
import io.github.btbach25.than.core.tokens
import io.github.btbach25.than.link.Pairing
import io.github.btbach25.than.link.PcClient
import io.github.btbach25.than.link.Status
import io.github.btbach25.than.now
import io.github.btbach25.than.widget.Design
import io.github.btbach25.than.widget.MediumWidget
import io.github.btbach25.than.widget.Painter
import io.github.btbach25.than.widget.Widgets
import java.util.Date
import kotlin.concurrent.thread
import kotlin.math.roundToInt

class MainActivity : Activity() {
    private val main = Handler(Looper.getMainLooper())
    private val blocks by lazy { Blocks(this) }
    private lateinit var memory: Memory

    private lateinit var than: SpriteView
    private val mood by lazy { blocks.text(20f, bold = true) }
    private val battery by lazy { blocks.Row("Battery") }
    private val heat by lazy { blocks.Row("Temperature") }
    private val ram by lazy { blocks.Row("Memory used") }
    private val disk by lazy { blocks.Row("Storage free") }

    private lateinit var unpaired: LinearLayout
    private lateinit var paired: LinearLayout
    private val pcName by lazy { blocks.text(18f, bold = true) }
    private val pcState by lazy { blocks.text(14f, color = io.github.btbach25.than.R.color.muted_ink) }
    private val pcRows by lazy { PC_ROWS.associateWith { blocks.Row(it) } }
    private val session by lazy { blocks.Row("Claude, 5 hours", hasBar = true) }
    private val week by lazy { blocks.Row("Claude, week", hasBar = true) }
    private val tokensToday by lazy { blocks.Row("Claude tokens today") }

    private val news by lazy { blocks.switch("Tell me about Claude") { setListening(it) } }
    private val walk by lazy { blocks.switch("Let Than out over other apps") { setWalking(it) } }

    private val looks by lazy { LinearLayout(this) }

    private val still by lazy {
        blocks.switch("Stay in one place") {
            memory.still = it
            PetService.update(this)
        }
    }

    private var client: PcClient? = null
    private var askedAt = 0L
    private var pettedUntil = 0L
    private var wantsToWalk = false // sent to the system settings for the permission

    private val tick = object : Runnable {
        override fun run() {
            refresh()
            main.postDelayed(this, REFRESH_MS)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        memory = Memory(this)
        setContentView(build())
        if (savedInstanceState == null) offerPairing(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        offerPairing(intent)
    }

    override fun onResume() {
        super.onResume()
        if (wantsToWalk && Settings.canDrawOverlays(this)) memory.walking = true
        if (memory.walking && !Settings.canDrawOverlays(this)) memory.walking = false // taken back in the settings
        wantsToWalk = false
        PetService.update(this)
        than.playing = true
        askedAt = 0
        main.post(tick)
        drawLooks()
    }

    override fun onPause() {
        super.onPause()
        main.removeCallbacks(tick)
        than.playing = false
        client?.close()
        client = null
        Widgets.refresh(this)
    }

    // --- the screen ---

    private fun build(): View {
        val density = resources.displayMetrics.density
        than = SpriteView(this, (density * THAN_DP / SPRITE_HEIGHT).roundToInt().coerceAtLeast(1)).apply {
            contentDescription = "Than. Tap to pet"
            layoutParams = LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { gravity = Gravity.CENTER_HORIZONTAL }
            setOnClickListener {
                pettedUntil = SystemClock.uptimeMillis() + PET_MS
                refresh()
            }
        }
        val page = blocks.column().apply {
            val side = blocks.dp(16)
            setPadding(side, side, side, side)
            addView(blocks.card().apply {
                addView(than)
                addView(mood.apply { gravity = Gravity.CENTER })
            })
            addView(pcCard())
            addView(blocks.card("This phone").apply { listOf(battery, heat, ram, disk).forEach(::addView) })
            addView(blocks.card("Than on this phone").apply {
                addView(walk)
                addView(still)
                addView(blocks.note("It walks along the bottom and flies up now and then. Tap to pet it, drag it anywhere, hold it to open this app. It hides in landscape. In one place it still does tricks, also in the air."))
            })
            addView(blocks.card("Widget").apply {
                addView(blocks.note("Tap a look to use it. On the home screen, tap Than for the next one."))
                addView(HorizontalScrollView(this@MainActivity).apply {
                    isHorizontalScrollBarEnabled = false
                    addView(looks)
                })
                addView(blocks.button("Add the widget to the home screen") { addWidget() })
            })
            if (Build.MANUFACTURER.equals("samsung", ignoreCase = true)) {
                addView(blocks.card("On the lock screen").apply {
                    addView(blocks.note("Hold the lock screen, tap the row of widgets under the clock, and choose Than. There is a one-cell and a two-cell size. If Than isn't in the list, restart the phone once. Good Lock's LockStar can add it too, under App Widgets."))
                })
            }
        }
        return ScrollView(this).apply {
            isFillViewport = true
            addView(page)
            setOnApplyWindowInsetsListener { view, insets ->
                if (Build.VERSION.SDK_INT >= 30) {
                    val bars = insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout())
                    view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
                } else {
                    @Suppress("DEPRECATION")
                    view.setPadding(0, insets.systemWindowInsetTop, 0, insets.systemWindowInsetBottom)
                }
                insets
            }
        }
    }

    /** Every design with the numbers of this moment. Takes a moment itself, so it's drawn in the background. */
    private fun drawLooks() {
        val density = resources.displayMetrics.density * LOOK_SIZE
        thread(name = "than-looks") {
            val board = Widgets.board(applicationContext)
            val pictures = Design.ALL.map { Painter(applicationContext, it, board, Painter.DESIGN_W, Painter.DESIGN_H, density = density).still() }
            main.post { if (!isDestroyed) showLooks(pictures) }
        }
    }

    private fun showLooks(pictures: List<Bitmap>) {
        looks.removeAllViews()
        val chosen = memory.design
        pictures.forEachIndexed { i, picture ->
            looks.addView(blocks.look(Design.ALL[i].title, picture, i == chosen) {
                memory.design = i
                Widgets.refresh(this)
                showLooks(pictures)
            })
        }
    }

    private fun pcCard(): View {
        unpaired = blocks.column().apply {
            addView(blocks.text(18f, bold = true).apply { text = "Your PC and Claude" })
            addView(blocks.note("On the PC, right-click Than, choose Phone and turn sharing on. Then scan the code it shows."))
            addView(blocks.button("Pair with a PC", main = true) { scan() })
            addView(blocks.button("Paste a link instead") { paste() })
        }
        paired = blocks.column().apply {
            addView(pcName)
            addView(pcState)
            pcRows.values.forEach(::addView)
            addView(session)
            addView(week)
            addView(tokensToday)
            addView(news)
            addView(blocks.note("News late or missing? Set Than's battery use to Unrestricted."))
            addView(blocks.button("Open Than's settings") { openAppSettings() })
            addView(blocks.button("Unpair") { askToUnpair() })
        }
        return blocks.card().apply {
            addView(unpaired)
            addView(paired)
        }
    }

    private fun refresh() {
        val status = memory.status
        val now = now()
        val stats = Phone.stats(this)
        val scene = sceneOf(Phone.mood(stats), status?.claudeState(now))
        val petted = SystemClock.uptimeMillis() < pettedUntil
        than.show(if (petted) "petted" else scene.anim, status?.level ?: 1)
        mood.text = if (petted) "Purr..." else scene.label
        showPhone(stats)
        showPc(status, now)
        walk.isChecked = memory.walking
        still.isChecked = memory.still
        news.isChecked = memory.listening
        askPc()
    }

    private fun showPhone(stats: PhoneStats) {
        battery.set(stats.battery?.let { if (stats.plugged) "$it%, plugged in" else "$it%" })
        heat.set(stats.batteryTemp?.let(::celsius))
        ram.set(stats.ramUsed?.let { "$it%" })
        disk.set(stats.diskFree?.let { "$it%" })
    }

    private fun showPc(status: Status?, now: Double) {
        val pairing = memory.pairing
        unpaired.visibility = if (pairing == null) View.VISIBLE else View.GONE
        paired.visibility = if (pairing == null) View.GONE else View.VISIBLE
        pcName.text = status?.name ?: pairing?.name
        pcState.text = when {
            status == null -> "Looking for it on this Wi-Fi"
            status.isFresh(now) -> "Connected"
            else -> "Out of reach. Last seen ${lastSeen(status)}"
        }
        val values = listOf(
            status?.gpuTemp?.let(::celsius),
            status?.gpu?.let(::percent),
            status?.cpu?.let(::percent),
            status?.ram?.let(::percent),
            status?.battery?.let(::percent),
            status?.diskFree?.let(::percent),
        )
        pcRows.values.zip(values).forEach { (row, value) -> row.set(value) }
        val claude = status?.claude
        show(session, claude?.session(now), now)
        show(week, claude?.week(now), now)
        tokensToday.set(claude?.tokensToday?.let(::tokens))
    }

    private fun show(row: Blocks.Row, window: Status.Window?, now: Double) {
        val left = window?.secondsLeft(now)?.let { ", resets in ${duration(it)}" }.orEmpty()
        row.set(window?.let { percent(it.used) + left }, window?.used)
    }

    private fun lastSeen(status: Status): String {
        val then = Date((status.ts * 1000).toLong())
        return "${DateFormat.getDateFormat(this).format(then)} ${DateFormat.getTimeFormat(this).format(then)}"
    }

    // --- the PC ---

    /** While this screen is open, ask every few seconds unless the service already listens. */
    private fun askPc() {
        val pairing = memory.pairing ?: return
        val time = SystemClock.uptimeMillis()
        if (PetService.isListening || client != null || (askedAt != 0L && time - askedAt < ASK_EVERY_MS)) return
        askedAt = time
        val asking = PcClient(pairing).also { client = it }
        thread(name = "than-ask") {
            Exchange.keep(applicationContext, asking, asking.ask(after = memory.heard))
            main.post { if (client === asking) client = null }
        }
    }

    private fun scan() {
        val options = GmsBarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).build()
        GmsBarcodeScanning.getClient(this, options).startScan()
            .addOnSuccessListener { pair(it.rawValue.orEmpty()) }
            .addOnFailureListener { say("The scanner didn't open. Scan with the camera app, or paste the link") }
    }

    private fun paste() {
        val clip = getSystemService(ClipboardManager::class.java).primaryClip
        pair(clip?.takeIf { it.itemCount > 0 }?.getItemAt(0)?.coerceToText(this)?.toString().orEmpty())
    }

    private fun pair(link: String) {
        val pairing = Pairing.fromLink(link)
        if (pairing == null) say("That isn't a code from Than on the PC") else accept(pairing)
    }

    /** Any page or app can open a than:// link, so ask first. */
    private fun offerPairing(intent: Intent?) {
        val link = intent?.takeIf { it.action == Intent.ACTION_VIEW }?.dataString ?: return
        intent.action = null
        val pairing = Pairing.fromLink(link) ?: return say("That isn't a code from Than on the PC")
        AlertDialog.Builder(this)
            .setTitle("Pair with ${pairing.name}?")
            .setMessage("Only if you have just scanned the code on your own PC.")
            .setPositiveButton("Pair") { _, _ -> accept(pairing) }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun accept(pairing: Pairing) {
        client?.close()
        client = null
        askedAt = 0
        memory.pairing = pairing
        PetService.update(this)
        refresh()
    }

    private fun askToUnpair() {
        AlertDialog.Builder(this)
            .setTitle("Unpair from ${memory.pairing?.name}?")
            .setMessage("This phone forgets the key and the numbers. To pair again, scan the code on the PC.")
            .setPositiveButton("Unpair") { _, _ ->
                client?.close()
                memory.pairing = null
                memory.listening = false
                PetService.update(this)
                refresh()
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    // --- switches ---

    private fun setListening(on: Boolean) {
        memory.listening = on
        if (on && !Notices.allowed(this) && Build.VERSION.SDK_INT >= 33) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 0)
        }
        PetService.update(this)
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        if (Notices.allowed(this)) {
            PetService.update(this)
        } else {
            memory.listening = false
            PetService.update(this)
            say("Allow notifications in Than's settings to hear from Claude")
        }
        refresh()
    }

    private fun setWalking(on: Boolean) {
        if (on && !Settings.canDrawOverlays(this)) {
            walk.isChecked = false
            wantsToWalk = true
            say("Allow Than to appear on top, then come back")
            open(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, packageUri()))
            return
        }
        memory.walking = on
        PetService.update(this)
    }

    private fun addWidget() {
        val manager = getSystemService(AppWidgetManager::class.java)
        if (!manager.isRequestPinAppWidgetSupported ||
            !manager.requestPinAppWidget(ComponentName(this, MediumWidget::class.java), null, null)
        ) {
            say("Hold an empty spot on the home screen, then choose Widgets and Than")
        }
    }

    private fun openAppSettings() = open(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, packageUri()))

    private fun packageUri(): Uri = Uri.fromParts("package", packageName, null)

    private fun open(intent: Intent) {
        try {
            startActivity(intent)
        } catch (_: ActivityNotFoundException) {
            say("This phone has no such settings page")
        }
    }

    private fun say(words: String) = Toast.makeText(this, words, Toast.LENGTH_LONG).show()

    private companion object {
        const val THAN_DP = 176
        const val LOOK_SIZE = 0.62f // compared to the real widget
        const val SPRITE_HEIGHT = 132
        const val REFRESH_MS = 2_000L
        const val ASK_EVERY_MS = 10_000L
        const val PET_MS = 2_000L
        val PC_ROWS = listOf("Graphics card", "Graphics load", "CPU load", "Memory used", "Battery", "Disk free")
    }
}
