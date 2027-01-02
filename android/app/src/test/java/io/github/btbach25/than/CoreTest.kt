package io.github.btbach25.than

import io.github.btbach25.than.core.Mood
import io.github.btbach25.than.core.PhoneStats
import io.github.btbach25.than.core.Stage
import io.github.btbach25.than.core.Walker
import io.github.btbach25.than.core.duration
import io.github.btbach25.than.core.moodOf
import io.github.btbach25.than.core.phoneLine
import io.github.btbach25.than.core.sceneOf
import io.github.btbach25.than.core.tokens
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.random.Random

class CoreTest {
    private val fine = PhoneStats(battery = 80, batteryTemp = 30.0, ramUsed = 70, diskFree = 40)

    @Test
    fun moodFollowsThePhone() {
        assertEquals(Mood.IDLE, moodOf(fine, 12))
        assertEquals(Mood.IDLE, moodOf(PhoneStats(), 12))
        assertEquals(Mood.SLEEPING, moodOf(fine, 23))
        assertEquals(Mood.CHARGING, moodOf(fine.copy(plugged = true), 2))
        assertEquals(Mood.IDLE, moodOf(fine.copy(plugged = true, battery = 100), 12))
        assertEquals(Mood.LOW_BATTERY, moodOf(fine.copy(battery = 15), 12))
        assertEquals(Mood.CHARGING, moodOf(fine.copy(battery = 5, plugged = true), 12))
        assertEquals(Mood.WARM, moodOf(fine.copy(batteryTemp = 41.0), 12))
        assertEquals(Mood.HOT, moodOf(fine.copy(batteryTemp = 46.0, battery = 5), 12))
        assertEquals(Mood.HOT, moodOf(fine.copy(thermal = 4), 12))
        assertEquals(Mood.RAM_FULL, moodOf(fine.copy(lowMemory = true), 12))
        assertEquals(Mood.DISK_FULL, moodOf(fine.copy(diskFree = 3), 12))
    }

    @Test
    fun claudeComesAfterTrouble() {
        assertEquals("claudeworking", sceneOf(Mood.IDLE, "working").anim)
        assertEquals("claudewaiting", sceneOf(Mood.WARM, "waiting").anim)
        assertEquals("hot", sceneOf(Mood.HOT, "working").anim)
        assertEquals("idle", sceneOf(Mood.IDLE, "idle").anim)
        assertEquals("idle", sceneOf(Mood.IDLE, null).anim)
    }

    @Test
    fun numbersReadWell() {
        assertEquals(listOf("950", "12.3k", "4M", "1.2B"), listOf(950.0, 12_345.0, 4e6, 1.24e9).map(::tokens))
        assertEquals(listOf("1 min", "12 min", "3 h 20 min", "5 d 2 h"), listOf(5.0, 720.0, 12_000.0, 439_200.0).map(::duration))
        assertEquals("80%, 30°C, RAM 70%", phoneLine(fine))
        assertEquals("80%, 30°C", phoneLine(fine, short = true))
        assertEquals("", phoneLine(PhoneStats()))
    }

    private object Pictures : Stage {
        override fun loop(anim: String) = if (anim in listOf("walk", "juggling")) 1.6f else 2.4f
        override fun hanging() = 300f
    }

    /** A screen of 360 by 800 dp, at 3 pixels per dp. */
    private fun walker(seed: Int = 7) =
        Walker(Random(seed), Pictures, listOf("yoyo", "juggling")).apply { setRoom(1080, 80, 2300, 90, 3f) }

    private fun Walker.run(seconds: Float, each: (Walker) -> Unit = {}) {
        repeat((seconds * 30).toInt()) {
            val rides = listOf("walk", "sneak", "chase", "catch", "miss").any(anim::startsWith)
            step(1 / 30f, if (rides) 160f else 0f)
            each(this)
        }
    }

    private fun Walker.runUntil(met: (Walker) -> Boolean) {
        repeat(200_000) {
            if (met(this)) return
            run(0.04f)
        }
        throw AssertionError("never happened")
    }

    @Test
    fun walksFliesAndStaysOnTheScreen() {
        val seen = mutableSetOf<String>()
        for (seed in 1..8) {
            walker(seed).run(1_800f) {
                seen += it.anim
                assertTrue("${it.x}", it.x in 90f..990f)
                assertTrue("${it.y}", it.y in 80f..2300f)
            }
        }
        for (name in listOf("idle", "walk", "yoyo", "takeoff", "cruise", "air_idle", "air_yoyo", "balloons", "glide", "touchdown", "bathang", "sneak_rabbit", "catch_duck", "miss_bat")) {
            assertTrue(name, name in seen)
        }
    }

    @Test
    fun theRightKindOfAnimationInTheRightPlace() {
        val sky = Walker.SKY_TRICKS.toSet() + listOf("cruise", "bathang")
        walker().run(7_200f) {
            val name = it.anim
            val flying = name.startsWith("air_") || name in sky || listOf("duck", "dragonfly", "bat").any { p -> name.endsWith("_$p") }
            if (name != "glide" && name != "cruise") assertEquals(name, it.airborne, flying)
            if (name in listOf("walk", "idle", "yoyo", "touchdown")) assertEquals(name, 2300f, it.y)
        }
    }

    @Test
    fun hardlyMovesWhileFlying() {
        var flying = 0
        var moving = 0
        for (seed in 1..8) walker(seed).run(3_600f) {
            if (it.airborne) flying++
            if (it.airborne && it.isMoving) moving++
        }
        assertTrue("flies at all", flying > 30 * 600)
        assertTrue("$moving of $flying", moving < flying / 6)
        assertTrue("but does move", moving > 0)
    }

    @Test
    fun tricksLastWholeLoopsOfAtLeastEightSeconds() {
        val than = walker()
        than.runUntil { it.anim == "juggling" }
        var steps = 0
        while (than.anim == "juggling") than.run(0.04f).also { steps++ }
        assertEquals(8f, steps / 30f, 0.1f) // five loops of 1.6 seconds
    }

    @Test
    fun waitsUntilThePictureIsReady() {
        val than = walker()
        than.runUntil { it.anim == "walk" }
        val x = than.x
        repeat(100) { than.step(0.1f, 160f, ready = false) }
        assertEquals("walk", than.anim)
        assertEquals(x, than.x)
    }

    @Test
    fun staysPutWhileClaudeWorks() {
        val than = walker()
        than.base = "claudeworking"
        val x = than.x
        than.run(120f) { assertEquals("claudeworking", it.anim) }
        assertEquals(x, than.x)
        than.base = "idle"
        than.runUntil { it.anim == "air_idle" }
        val y = than.y
        than.base = "claudeworking"
        than.run(120f) { assertEquals("air_claudeworking", it.anim) }
        assertEquals(y, than.y)
    }

    @Test
    fun canBeCarriedAndFallsDown() {
        val than = walker()
        than.carry(-50f, -50f)
        assertEquals("only while held", 2300f, than.y)
        than.hold()
        than.carry(-9999f, -200f)
        assertEquals(90f, than.x)
        than.run(5f) { assertEquals("held", it.anim) }
        than.drop()
        assertEquals("fall", than.anim)
        than.run(1f)
        assertEquals("land", than.anim)
        assertEquals(2300f, than.y)
        than.run(3f)
        assertEquals("idle", than.anim)
        than.pet()
        assertEquals("petted", than.anim)
    }

    @Test
    fun spreadsItsWingsWhenLetGoHighUp() {
        val than = walker()
        than.hold()
        than.carry(300f, -1200f)
        than.drop()
        assertEquals("air_idle", than.anim)
        assertEquals(1100f, than.y)
        than.hold()
        assertEquals("picked up in flight, wings still beating", "air_held", than.anim)
        assertTrue("follows the finger with every frame", than.isMoving)
        than.drop()
        than.pet()
        assertEquals("air_petted", than.anim)
    }

    @Test
    fun staysInOnePlace() {
        val than = walker()
        than.runUntil { it.anim == "cruise" && it.y < 2000f }
        than.still = true
        for (high in listOf(true, false)) {
            val (x, y) = than.x to than.y
            val seen = mutableSetOf<String>()
            than.run(1_200f) {
                seen += it.anim
                assertEquals(x, it.x)
                assertEquals(y, it.y)
            }
            assertTrue("still does tricks: $seen", (if (high) "air_yoyo" else "yoyo") in seen)
            than.hold()
            than.carry(0f, 9_999f)
            than.drop()
            than.run(3f)
        }
        than.still = false
        than.runUntil { it.isMoving }
    }

    @Test
    fun fitsAfterARotation() {
        val than = walker()
        than.setRoom(500, 20, 900, 90, 3f)
        assertTrue(than.x <= 410f)
        assertEquals(900f, than.y)
    }
}
