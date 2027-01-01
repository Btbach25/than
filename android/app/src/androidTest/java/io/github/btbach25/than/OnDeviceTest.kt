package io.github.btbach25.than

import android.app.NotificationManager
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.provider.Settings
import android.view.View
import android.widget.FrameLayout
import android.widget.RemoteViews
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.btbach25.than.core.Mood
import io.github.btbach25.than.core.PhoneStats
import io.github.btbach25.than.link.Pairing
import io.github.btbach25.than.link.PcClient
import io.github.btbach25.than.link.Status
import io.github.btbach25.than.ui.Sprites
import io.github.btbach25.than.widget.Widgets
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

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
            val names = Mood.entries.map(Mood::anim) + listOf("walk", "held", "fall", "land", "petted", "claudeworking", "claudewaiting", "claudedone", "claudelimit")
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

    @Test
    fun widgetsDraw() {
        val time = now()
        val status = Status(
            JSONObject(
                """{"ts": $time, "name": "Demo PC", "level": 2, "pc": {"gpu_temp": 61, "ram": 70},
                "claude": {"state": "working", "session": {"used": 35, "resets_at": ${time + 6600}},
                "week": {"used": 39, "resets_at": ${time + 90000}}}}""",
            ),
        )
        val fine = PhoneStats(battery = 82, batteryTemp = 31.0, ramUsed = 71, diskFree = 40)
        val hot = fine.copy(batteryTemp = 46.0)
        draw("widget-small", Widgets.small(context, fine, status), 160, 160)
        draw("widget-small-hot", Widgets.small(context, hot, null), 160, 160)
        draw("widget-medium", Widgets.medium(context, fine, status), 340, 160)
        draw("widget-medium-alone", Widgets.medium(context, fine, null), 340, 160)
    }

    private fun draw(name: String, views: RemoteViews, widthDp: Int, heightDp: Int) {
        InstrumentationRegistry.getInstrumentation().runOnMainSync {
            val density = context.resources.displayMetrics.density
            val width = (widthDp * density).toInt()
            val height = (heightDp * density).toInt()
            val view = views.apply(context, FrameLayout(context))
            view.measure(
                View.MeasureSpec.makeMeasureSpec(width, View.MeasureSpec.EXACTLY),
                View.MeasureSpec.makeMeasureSpec(height, View.MeasureSpec.EXACTLY),
            )
            view.layout(0, 0, width, height)
            val picture = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
            view.draw(Canvas(picture))
            val folder = File(context.filesDir, "shots").apply { mkdirs() }
            File(folder, "$name.png").outputStream().use { picture.compress(Bitmap.CompressFormat.PNG, 100, it) }
        }
    }
}
