package io.github.btbach25.than.core

import kotlin.math.abs
import kotlin.math.min
import kotlin.random.Random

/**
 * Than on the phone's screen: walks along the bottom, rests, does tricks, hangs from a finger and falls.
 * Knows nothing about Android. [x] and [y] are the top left corner of a [width] by [height] picture.
 */
class Walker(private val random: Random, private val tricks: List<String>) {
    enum class Doing { RESTING, TRICK, WALKING, HELD, FALLING, LANDING, PETTED }

    var doing = Doing.RESTING
        private set
    var x = 0f
        private set
    var y = 0f
        private set

    /** 1 to the right, -1 to the left. */
    var direction = 1
        private set

    /** What Than does between walks. Anything but "idle" keeps it on the spot. */
    var base = "idle"
        set(value) {
            if (field == value) return
            field = value
            if (value != IDLE && (doing == Doing.TRICK || doing == Doing.WALKING)) rest()
        }

    val anim: String
        get() = when (doing) {
            Doing.RESTING -> base
            Doing.TRICK -> trick
            Doing.WALKING -> "walk"
            Doing.HELD -> "held"
            Doing.FALLING -> "fall"
            Doing.LANDING -> "land"
            Doing.PETTED -> "petted"
        }

    private var trick = IDLE
    private var left = REST_S.start
    private var toWalk = 0f
    private var speed = 0f
    private var right = 0f
    private var floor = 0f

    /** The space to live in, after a start or a rotation. Than keeps its place as far as it can. */
    fun setRoom(screenWidth: Int, screenFloor: Int, width: Int, height: Int) {
        val first = right == 0f
        right = (screenWidth - width).coerceAtLeast(1).toFloat()
        floor = (screenFloor - height).coerceAtLeast(0).toFloat()
        x = if (first) right * START else x.coerceIn(0f, right)
        if (doing != Doing.HELD && doing != Doing.FALLING) y = floor
    }

    /** [walkSpeed] is in pixels per second, from the sprite's own stride. */
    fun step(seconds: Float, walkSpeed: Float) {
        left -= seconds
        when (doing) {
            Doing.WALKING -> walk(seconds, walkSpeed)
            Doing.FALLING -> fall(seconds)
            Doing.RESTING -> if (left <= 0) if (base == IDLE) next() else rest()
            Doing.TRICK, Doing.LANDING, Doing.PETTED -> if (left <= 0) rest()
            Doing.HELD -> Unit
        }
    }

    fun pet() {
        if (doing == Doing.HELD || doing == Doing.FALLING) return
        doing = Doing.PETTED
        left = PET_S
    }

    fun hold() {
        doing = Doing.HELD
    }

    fun carry(dx: Float, dy: Float) {
        if (doing != Doing.HELD) return
        x = (x + dx).coerceIn(0f, right)
        y = (y + dy).coerceIn(0f, floor)
    }

    fun drop() {
        if (doing != Doing.HELD) return
        speed = 0f
        doing = Doing.FALLING
    }

    private fun next() {
        if (tricks.isNotEmpty() && random.nextFloat() < TRICK_CHANCE) {
            trick = tricks.random(random)
            doing = Doing.TRICK
            left = TRICK_S
            return
        }
        toWalk = right * between(WALK)
        direction = if (random.nextBoolean()) 1 else -1
        val room = if (direction > 0) right - x else x
        if (room < toWalk / 2) direction = -direction
        doing = Doing.WALKING
    }

    private fun walk(seconds: Float, walkSpeed: Float) {
        val step = min(abs(walkSpeed) * seconds, toWalk)
        val target = x + step * direction
        x = target.coerceIn(0f, right)
        toWalk -= step
        if (toWalk <= 0f || x != target) rest()
    }

    private fun fall(seconds: Float) {
        speed = min(speed + GRAVITY * seconds, MAX_FALL)
        y += speed * seconds
        if (y >= floor) {
            y = floor
            doing = Doing.LANDING
            left = LAND_S
        }
    }

    private fun rest() {
        doing = Doing.RESTING
        left = between(REST_S)
    }

    private fun between(range: ClosedFloatingPointRange<Float>) =
        range.start + random.nextFloat() * (range.endInclusive - range.start)

    private companion object {
        const val IDLE = "idle"
        const val START = 0.15f // dialogs have their buttons on the right
        const val TRICK_CHANCE = 0.5f
        const val TRICK_S = 9.6f // no trick is shorter than 8 seconds
        const val PET_S = 1.6f
        const val LAND_S = 1.6f
        const val GRAVITY = 5_200f
        const val MAX_FALL = 4_000f
        val REST_S = 8f..20f
        val WALK = 0.2f..0.6f // of the screen's width
    }
}
