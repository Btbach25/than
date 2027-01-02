package io.github.btbach25.than.core

import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.hypot
import kotlin.math.min
import kotlin.random.Random

/** What the animations look like, as far as [Walker] needs to know. */
interface Stage {
    /** How long one loop takes, in seconds. */
    fun loop(anim: String): Float

    /** How far down the screen Than's point is while it hangs from the top edge. */
    fun hanging(): Float
}

/**
 * Than on the phone's screen. At the bottom it stands, walks and hunts. It can take off, and then mostly stays
 * where it is: hovering, doing tricks, hunting things with wings or hanging from the top edge, now and then
 * moving to another spot. Knows nothing about Android.
 *
 * [x] and [y] are the point between Than's feet, in pixels.
 */
class Walker(private val random: Random, private val stage: Stage, private val tricks: List<String>) {
    private sealed interface Act {
        val anim: String
    }

    /** On the spot for a while. */
    private class Stay(override val anim: String, var left: Float) : Act

    /** Sideways at the speed of the animation, for some pixels or some time. */
    private class Ride(override val anim: String, var pixels: Float, var left: Float = Float.MAX_VALUE) : Act

    /** Through the air to a place. */
    private class Fly(override val anim: String, val x: Float, val y: Float, val speed: Float) : Act

    private class Held(override val anim: String) : Act

    private class Fall(var speed: Float = 0f) : Act {
        override val anim = "fall"
    }

    private var act: Act = Stay(IDLE, REST_S.start)
    private val plan = ArrayDeque<Act>()

    var x = 0f
        private set
    var y = 0f
        private set

    /** 1 to the right, -1 to the left. */
    var direction = 1
        private set

    private var left = 0f
    private var right = 0f
    private var ceiling = 0f
    private var floor = 0f
    private var size = 1f // pixels per dp

    val anim get() = act.anim
    val airborne get() = y < floor && act !is Fall
    val isMoving get() = act is Ride || act is Fly || act is Fall || act is Held

    /** Whether the picture should be mirrored: the art always moves right. */
    val facesLeft get() = direction < 0 && (act is Ride || act is Fly)

    /** What Than does between everything else. Anything but "idle" keeps it on the spot. */
    var base = IDLE
        set(value) {
            if (field == value) return
            field = value
            plan.clear()
            if (act is Stay || (value != IDLE && act !is Held && act !is Fall)) rest()
        }

    /** Stay where it is, on the floor or in the air. Tricks on the spot go on. */
    var still = false
        set(value) {
            if (value && !field && (act is Ride || act is Fly || plan.isNotEmpty())) {
                plan.clear()
                rest()
            }
            field = value
        }

    /** The space to live in, after a start or a rotation. [margin] is half of Than's width. */
    fun setRoom(width: Int, top: Int, bottom: Int, margin: Int, density: Float) {
        val first = right == 0f
        val stood = y >= floor
        size = density
        left = margin.toFloat()
        right = (width - margin).toFloat().coerceAtLeast(left + 1)
        ceiling = top.toFloat()
        floor = bottom.toFloat()
        x = if (first) left + (right - left) * START else x.coerceIn(left, right)
        y = if (first || stood) floor else y.coerceIn(ceiling, floor)
    }

    /**
     * [speed] is how fast the picture on screen walks, in pixels per second.
     * [ready] is false while Than is still getting into the animation. Time stands still until then.
     */
    fun step(seconds: Float, speed: Float, ready: Boolean = true) {
        when (val now = act) {
            is Held -> Unit
            is Fall -> fall(now, seconds)
            else -> if (ready) go(now, seconds, speed)
        }
    }

    private fun go(now: Act, seconds: Float, speed: Float) {
        when (now) {
            is Stay -> {
                now.left -= seconds
                if (now.left <= 0) next()
            }
            is Ride -> {
                val step = min(speed * seconds, now.pixels)
                val target = x + step * direction
                x = target.coerceIn(left, right)
                now.pixels -= step
                now.left -= seconds
                if (now.pixels <= 0 || now.left <= 0 || (x != target && now.left == Float.MAX_VALUE)) next()
            }
            is Fly -> {
                val dx = now.x - x
                val dy = now.y - y
                val far = hypot(dx, dy)
                val step = now.speed * size * seconds * min(1f, 0.3f + far / (80 * size)) // slows down at the end
                if (far <= step + 1) {
                    x = now.x
                    y = now.y
                    next()
                } else {
                    x += dx / far * step
                    y += dy / far * step
                }
            }
            else -> Unit
        }
    }

    fun pet() {
        if (act is Held || act is Fall) return
        plan.clear()
        start(stay("petted", PET_S))
    }

    fun hold() {
        plan.clear()
        act = Held(here("held"))
    }

    fun carry(dx: Float, dy: Float) {
        if (act !is Held) return
        x = (x + dx).coerceIn(left, right)
        y = (y + dy).coerceIn(ceiling, floor)
    }

    /** Close to the floor Than falls and lands. Higher up it spreads its wings. */
    fun drop() {
        if (act !is Held) return
        if (floor - y < NEAR_FLOOR_DP * size) act = Fall() else rest()
    }

    private fun fall(now: Fall, seconds: Float) {
        now.speed = min(now.speed + GRAVITY * size * seconds, MAX_FALL * size)
        y += now.speed * seconds
        if (y >= floor) {
            y = floor
            start(Stay("land", stage.loop("land")))
        }
    }

    // --- what to do next ---

    private fun next() {
        val planned = plan.removeFirstOrNull()
        when {
            planned != null -> start(planned)
            base != IDLE || act.anim != here(IDLE) -> rest() // every act ends in the resting pose
            airborne -> inTheAir()
            else -> onTheFloor()
        }
    }

    private fun start(next: Act) {
        act = next
        if (next is Fly && next.x != x) direction = if (next.x > x) 1 else -1
    }

    private fun rest() = start(Stay(here(base), between(if (airborne) HOVER_S else REST_S)))

    private fun onTheFloor() {
        val chance = random.nextFloat()
        when {
            still -> start(trick(tricks.random(random)))
            chance < 0.45f && tricks.isNotEmpty() -> start(trick(tricks.random(random)))
            chance < 0.70f -> walk()
            chance < 0.78f && hunt(PREY) -> Unit
            else -> follow(Stay("takeoff", stage.loop("takeoff")), flyTo(spot()))
        }
    }

    /** Mostly stays where it is, so that it's easy to ignore. */
    private fun inTheAir() {
        val chance = random.nextFloat()
        when {
            still || chance < 0.58f -> start(trick((tricks + SKY_TRICKS).random(random)))
            chance < 0.68f -> start(flyTo(spot()))
            chance < 0.78f && hunt(WINGED_PREY) -> Unit
            chance < 0.84f -> follow(Fly("cruise", x, stage.hanging(), CRUISE), trick("bathang"), flyTo(x to spot().second))
            else -> land()
        }
    }

    private fun land() = follow(
        Fly("glide", left + (right - left) * random.nextFloat(), floor, GLIDE),
        Stay("touchdown", stage.loop("touchdown")),
    )

    private fun walk() {
        turnTo(random.nextBoolean())
        val far = (right - left) * between(WALK)
        if (room() < far / 2) direction = -direction
        start(Ride("walk", far))
    }

    /** Stalks, chases and pounces. False if there's no room to run. */
    private fun hunt(prey: List<String>): Boolean {
        turnTo(right - x > x - left)
        if (room() < HUNT_ROOM_DP * size) return false
        val name = prey.random(random)
        val end = if (random.nextFloat() < CATCH_CHANCE) "catch" else "miss"
        follow(
            Ride("sneak_$name", Float.MAX_VALUE, stage.loop("sneak_$name")),
            Ride("chase_$name", room() - POUNCE_DP * size),
            Ride("${end}_$name", Float.MAX_VALUE, stage.loop("${end}_$name")),
        )
        return true
    }

    private fun turnTo(toRight: Boolean) {
        direction = if (toRight) 1 else -1
    }

    private fun room() = if (direction > 0) right - x else x - left

    private fun flyTo(place: Pair<Float, Float>) = Fly("cruise", place.first, place.second, CRUISE)

    private fun spot(): Pair<Float, Float> {
        val high = ceiling + (floor - ceiling) * between(SKY)
        return left + (right - left) * random.nextFloat() to high
    }

    private fun follow(first: Act, vararg then: Act) {
        plan.clear()
        plan.addAll(then)
        start(first)
    }

    private fun trick(name: String) = stay(name, TRICK_S)

    /** Whole loops, so that nothing stops halfway. */
    private fun stay(name: String, atLeast: Float): Stay {
        val anim = here(name)
        val loop = stage.loop(anim)
        return Stay(anim, ceil(atLeast / loop - 0.01f) * loop)
    }

    /** The flying version of an animation while in the air. */
    private fun here(name: String) = if (airborne && name !in SKY_ONLY) "air_$name" else name

    private fun between(range: ClosedFloatingPointRange<Float>) =
        range.start + random.nextFloat() * (range.endInclusive - range.start)

    companion object {
        private const val IDLE = "idle"
        private const val START = 0.15f // dialogs have their buttons on the right
        private const val TRICK_S = 8f
        private const val PET_S = 1.6f
        private const val CATCH_CHANCE = 0.6f
        private const val NEAR_FLOOR_DP = 110
        private const val HUNT_ROOM_DP = 190
        private const val POUNCE_DP = 75 // covered by the last jump
        private const val GRAVITY = 1_900f
        private const val MAX_FALL = 1_500f
        private const val CRUISE = 130f // dp per second
        private const val GLIDE = 95f
        private val REST_S = 8f..20f
        private val HOVER_S = 6f..14f
        private val WALK = 0.2f..0.6f // of the screen's width
        private val SKY = 0.3f..0.85f // of its height, clear of the address bar and tabs at the top
        private val PREY = listOf("chicken", "rabbit", "crab")
        private val WINGED_PREY = listOf("duck", "dragonfly", "bat")
        val SKY_TRICKS = listOf(
            "glide", "loop", "barrel", "cloudbounce", "balloons", "starcatch", "raincloud", "birdfriend", "smokering",
        )
        private val SKY_ONLY = SKY_TRICKS.toSet() + "bathang"
    }
}
