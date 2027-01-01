package io.github.btbach25.than

import io.github.btbach25.than.core.Mood
import io.github.btbach25.than.core.PhoneStats
import io.github.btbach25.than.core.Walker
import io.github.btbach25.than.core.Walker.Doing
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

    private fun walker(tricks: List<String> = listOf("yoyo")) =
        Walker(Random(7), tricks).apply { setRoom(1080, 2200, 200, 200) }

    private fun Walker.run(seconds: Float, each: (Walker) -> Unit = {}) {
        repeat((seconds * 30).toInt()) {
            step(1 / 30f, 90f)
            each(this)
        }
    }

    @Test
    fun walksAndStaysOnTheFloor() {
        val than = walker()
        val seen = mutableSetOf<Doing>()
        val places = mutableSetOf<Int>()
        than.run(600f) {
            seen += it.doing
            places += it.x.toInt()
            assertTrue(it.x in 0f..880f)
            assertEquals(2000f, it.y)
        }
        assertEquals(setOf(Doing.RESTING, Doing.TRICK, Doing.WALKING), seen)
        assertTrue(places.size > 300)
    }

    @Test
    fun staysPutWhileClaudeWorks() {
        val than = walker()
        than.run(60f)
        than.base = "claudeworking"
        val x = than.x
        than.run(120f) { assertEquals("claudeworking", it.anim) }
        assertEquals(x, than.x)
    }

    @Test
    fun canBeCarriedAndFallsDown() {
        val than = walker()
        than.carry(-50f, -50f)
        assertEquals("only while held", 2000f, than.y)
        than.hold()
        than.carry(-9999f, -900f)
        assertEquals(0f, than.x)
        assertEquals(1100f, than.y)
        than.run(5f) { assertEquals("held", it.anim) }
        than.drop()
        assertEquals("fall", than.anim)
        than.run(1f)
        assertEquals("land", than.anim)
        assertEquals(2000f, than.y)
        than.run(3f)
        assertEquals("idle", than.anim)
        than.pet()
        assertEquals("petted", than.anim)
    }

    @Test
    fun fitsAfterARotation() {
        val than = walker()
        than.setRoom(500, 900, 200, 200)
        assertTrue(than.x <= 300f)
        assertEquals(700f, than.y)
    }
}
