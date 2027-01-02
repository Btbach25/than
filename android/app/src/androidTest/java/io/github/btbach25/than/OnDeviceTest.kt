package io.github.btbach25.than

import android.app.NotificationManager
import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Context
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.os.SystemClock
import android.provider.Settings
import android.os.Debug
import android.widget.FrameLayout
import android.widget.RemoteViews
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.btbach25.than.core.Mood
import io.github.btbach25.than.core.PhoneStats
import io.github.btbach25.than.core.moodOf
import io.github.btbach25.than.link.Pairing
import io.github.btbach25.than.link.PcClient
import io.github.btbach25.than.link.Status
import io.github.btbach25.than.ui.SpriteView
import io.github.btbach25.than.ui.Sprites
import io.github.btbach25.than.widget.Board
import io.github.btbach25.than.widget.Design
import io.github.btbach25.than.widget.LockPainter
import io.github.btbach25.than.widget.LockTinyWidget
import io.github.btbach25.than.widget.LockWideWidget
import io.github.btbach25.than.widget.MediumWidget
import io.github.btbach25.than.widget.Painter
import io.github.btbach25.than.widget.SmallWidget
import io.github.btbach25.than.widget.Widgets
import java.io.File
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.xmlpull.v1.XmlPullParser

/** On a phone or emulator, against tools/phone_demo.py on the computer. See tools/android_check.sh. */
@RunWith(AndroidJUnit4::class)
class OnDeviceTest {
    private val context: Context = InstrumentationRegistry.getInstrumentation().targetContext
    private val link = InstrumentationRegistry.getArguments().getString("link").orEmpty()
    private val memory = Memory(context)

    @Before
    @After
    fun forget() {
        memory.pairing = null
        memory.listening = false
        memory.walking = false
        PetService.update(context)
    }

    private fun waitFor(what: String, seconds: Int = 20, met: () -> Boolean) {
        repeat(seconds * 10) {
            if (met()) return
            Thread.sleep(100)
        }
        throw AssertionError("Waited too long for: $what")
    }

    @Test
    fun readsThisPhone() {
        val stats = Phone.stats(context)
        assertTrue(stats.battery in 0..100)
        assertTrue(stats.ramUsed in 1..100)
        assertTrue(stats.diskFree in 0..100)
    }

    @Test
    fun everyAnimationOpens() {
        val sprites = Sprites.of(context)
        for (stage in 1..3) {
            val names = Mood.entries.map(Mood::anim) + listOf("walk", "held", "fall", "land", "petted", "claudeworking", "claudewaiting", "claudedone", "claudelimit",
                "takeoff", "cruise", "touchdown", "air_idle", "air_claudeworking", "bathang", "sneak_duck", "chase_bat", "catch_dragonfly")
            for (name in names) assertTrue("$stage/$name", sprites.get(name, stage).frames.size > 1)
        }
        assertTrue(sprites.get("walk", 1).speedAt(3) > 0)
        assertEquals(sprites.get("idle", 2), sprites.get("from the future", 2))
    }

    @Test
    fun asksThePc() {
        val pairing = Pairing.fromLink(link)!!
        val status = PcClient(pairing).ask()!!
        assertEquals("Demo PC", status.name)
        assertEquals(61.0, status.gpuTemp!!, 0.0)
        assertEquals(35.0, status.claude!!.session(now())!!.used, 0.0)
        val stranger = Pairing(ByteArray(32), pairing.hosts, pairing.port, "x")
        assertNull("a wrong key gets no answer", PcClient(stranger).ask())
    }

    @Test
    fun comesBackToAPcThatMoved() {
        val pairing = Pairing.fromLink(link)!!
        val client = PcClient(Pairing(pairing.key, listOf("10.0.2.99") + pairing.hosts, pairing.port, "x"))
        assertNotNull(client.ask())
        assertEquals(pairing.hosts.first(), client.pairing.hosts.first())
    }

    @Test
    fun listensAndWalksInTheBackground() {
        assertTrue("grant SYSTEM_ALERT_WINDOW first", Settings.canDrawOverlays(context))
        val shade = context.getSystemService(NotificationManager::class.java)
        memory.pairing = Pairing.fromLink(link)
        repeat(5) {
            memory.status = null
            memory.listening = true
            memory.walking = true
            PetService.update(context)
            waitFor("an answer") { memory.status?.name == "Demo PC" }
            waitFor("the notification") { shade.activeNotifications.any { it.id == Notices.ONGOING_ID } }
            assertNotNull(memory.heard)

            memory.listening = false
            memory.walking = false
            PetService.update(context)
            waitFor("the listening to stop") { !PetService.isListening }
            waitFor("the notification to go") { shade.activeNotifications.none { it.id == Notices.ONGOING_ID } }
        }
    }

    @Test
    fun aNewPcStartsWithACleanSlate() {
        memory.pairing = Pairing.fromLink(link)
        memory.status = Status(JSONObject("""{"ts": 1, "name": "Old"}"""))
        memory.heard = 5
        memory.pairing = Pairing(ByteArray(32), listOf("10.0.2.2"), 1, "New")
        assertNull(memory.status)
        assertNull(memory.heard)
    }

    /** Loading pictures takes longer than a frame, so it must never happen where the screen is drawn. */
    @Test
    fun changingAnimationsNeverHoldsUpTheScreen() {
        val main = InstrumentationRegistry.getInstrumentation()
        lateinit var view: SpriteView
        main.runOnMainSync { view = SpriteView(context, 2) }
        for (name in listOf("air_guitar", "air_idle", "snowman", "air_held", "cruise", "fishing")) {
            var took = 0L
            main.runOnMainSync {
                // Its own work only: a busy emulator may pause it at any moment.
                val began = Debug.threadCpuTimeNanos()
                view.show(name, 3)
                took = (Debug.threadCpuTimeNanos() - began) / 1_000_000
            }
            assertTrue("$name took $took ms", took < 8)
            waitFor(name) { view.ready && view.shown == name }
        }
    }

    private fun board(stats: PhoneStats, status: Status?, hour: Int = 12) =
        Board(stats, status, moodOf(stats, hour), now(), hour) { "14:05" }

    private fun busy(time: Double = now()) = Status(
        JSONObject(
            """{"ts": $time, "name": "Demo PC", "level": 1, "pc": {"gpu_temp": 61, "cpu": 18, "ram": 70},
            "claude": {"state": "working", "session": {"used": 35, "resets_at": ${time + 6600}},
            "week": {"used": 39, "resets_at": ${time + 90000}}, "tokens": {"today": 27500000}}}""",
        ),
    )

    @Test
    fun everyDesignDrawsInEverySize() {
        val fine = PhoneStats(battery = 82, batteryTemp = 31.0, ramUsed = 71, diskFree = 40)
        val charging = fine.copy(battery = 22, plugged = true, batteryTemp = 39.0)
        Design.ALL.forEachIndexed { i, design ->
            val name = "look-$i"
            save("$name-a", Painter(context, design, board(charging, null), 312f, 216f).still())
            save("$name-b", Painter(context, design, board(fine, busy()), 312f, 216f, tab = 2).still(scroll = 70f))
            save("$name-c", Painter(context, design, board(fine.copy(batteryTemp = 46.0), busy()), 340f, 130f, tab = 1).still())
            save("$name-d", Painter(context, design, board(fine, busy(now() - 9000), hour = 23), 150f, 160f).still())
            Painter(context, design, board(PhoneStats(), Status(JSONObject())), 600f, 500f).still()
        }
    }

    /** Samsung colours it itself, so anything but white would come out wrong. */
    @Test
    fun theLockScreenWidgetIsWhiteInBothSizes() {
        val fine = PhoneStats(battery = 82, batteryTemp = 31.0, ramUsed = 71, diskFree = 40)
        val boards = listOf(board(fine, busy()), board(fine, null), board(fine, busy(now() - 9000)), board(PhoneStats(), Status(JSONObject())))
        boards.forEachIndexed { i, board ->
            for ((w, h) in listOf(68f to 62f, 150f to 62f, 180f to 84f, 45f to 45f)) {
                val picture = LockPainter(context, board, w, h).picture()
                save("lock-$i-${w.toInt()}", picture)
                val pixels = IntArray(picture.width * picture.height)
                picture.getPixels(pixels, 0, picture.width, 0, 0, picture.width, picture.height)
                assertTrue(pixels.all { it ushr 24 == 0 || it and 0xFFFFFF == 0xFFFFFF })
                assertTrue("$i at $w", pixels.count { it ushr 24 > 200 } > 100)
            }
        }
        assertEquals("Claude is working, 5 hours 35%, Week 39%", LockPainter(context, boards[0], 150f, 62f).words)
        assertEquals("Battery 82%, RAM 71%", LockPainter(context, boards[1], 150f, 62f).words.substringAfter(", "))
    }

    /** The home screens of other phones must not offer it, where white on white can't be read. */
    @Test
    fun onlySamsungsLockScreenIsOfferedTheLockWidget() {
        val offered = AppWidgetManager.getInstance(context).installedProviders.map { it.provider }.filter { it.packageName == context.packageName }
        assertEquals(setOf(SmallWidget::class.java.name, MediumWidget::class.java.name), offered.map { it.className }.toSet())

        // One UI 9 calls two cells "small" (2), One UI 8 "medium" (8). Each only lists its own.
        val sizes = mapOf(LockTinyWidget::class.java to 1, LockWideWidget::class.java to (2 or 8))
        for ((kind, size) in sizes) {
            val lock = context.packageManager.getReceiverInfo(ComponentName(context, kind), PackageManager.GET_META_DATA)
            val about = attributes(lock.metaData.getInt(AppWidgetManager.META_DATA_APPWIDGET_PROVIDER))
            val samsung = attributes(lock.metaData.getInt("samsung.appwidget.monotone.info"))
            assertEquals(0x2000, about.getAttributeIntValue("http://schemas.android.com/apk/res/android", "widgetCategory", 0))
            for (xml in listOf(about, samsung)) {
                assertEquals(size, xml.getAttributeIntValue("http://schemas.android.com/apk/res-auto", "widgetSize", 0))
                assertEquals(6, xml.getAttributeIntValue("http://schemas.android.com/apk/res-auto", "targetHost", 0))
            }
        }

        val views = Widgets.lockViews(context, LockPainter(context, board(PhoneStats(battery = 50), null), 150f, 62f))
        InstrumentationRegistry.getInstrumentation().runOnMainSync {
            assertNotNull(views.apply(context, FrameLayout(context)))
            for (layout in listOf(R.layout.preview_lock, R.layout.preview_lock_tiny)) {
                assertNotNull(RemoteViews(context.packageName, layout).apply(context, FrameLayout(context)))
            }
        }
    }

    private fun attributes(file: Int) = context.resources.getXml(file).apply { while (next() != XmlPullParser.START_TAG) Unit }

    /** The home screen refuses widgets with too many pictures: one and a half screens' worth. */
    @Test
    fun widgetsAreNotTooHeavy() {
        val metrics = context.resources.displayMetrics
        for (design in Design.ALL) {
            val painter = Painter(context, design, board(PhoneStats(battery = 50, plugged = true), busy()), 380f, 240f)
            val size = painter.background().byteCount + painter.than().frames.sumOf { it.byteCount }
            assertTrue("${design.title}: $size", size < metrics.widthPixels * metrics.heightPixels * 4)
            assertEquals(Painter.FRAMES, painter.than().frames.size)
            if (painter.list != null) assertTrue(design.title, painter.items().sumOf { it.height.toDouble() } > painter.list!!.h)
        }
    }

    @Test
    fun widgetsRememberTheirOwnLook() {
        memory.design = 3
        memory.setDesign(7, 5)
        assertEquals(listOf(5, 3), listOf(memory.design(7), memory.design(8)))
        memory.design = 1
        assertEquals(1, memory.design(7))
        memory.design = 0
    }

    private fun save(name: String, picture: Bitmap) {
        val folder = File(context.filesDir, "shots").apply { mkdirs() }
        File(folder, "$name.png").outputStream().use { picture.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }
}
