package io.github.btbach25.than.ui

import android.annotation.SuppressLint
import android.content.BroadcastReceiver
import android.content.ComponentCallbacks
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.res.Configuration
import android.graphics.PixelFormat
import android.graphics.Point
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import android.view.Choreographer
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.ViewConfiguration
import android.view.WindowInsets
import android.view.WindowManager
import io.github.btbach25.than.Phone
import io.github.btbach25.than.core.Stage
import io.github.btbach25.than.core.Walker
import io.github.btbach25.than.core.sceneOf
import io.github.btbach25.than.link.Status
import io.github.btbach25.than.now
import kotlin.math.abs
import kotlin.math.hypot
import kotlin.math.roundToInt
import kotlin.random.Random

/** Than in a small window of its own, over every other app. Touches beside it go through. */
class Overlay(private val context: Context) : Stage {
    private val windows = context.getSystemService(WindowManager::class.java)
    private val density = context.resources.displayMetrics.density
    private val times = (SIZE_DP * density / TYPICAL_HEIGHT).roundToInt().coerceAtLeast(1)
    private val view = SpriteView(context, times)
    private val walker = Walker(Random.Default, this, TRICKS)
    private val main = Handler(Looper.getMainLooper())
    private val params = WindowManager.LayoutParams(
        WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
        WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or
            WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS, // wide pictures may reach over the edge
        PixelFormat.TRANSLUCENT,
    )
    private var shown = false
    private var status: Status? = null
    private var level = 1
    private var lastStep = 0L
    private var lastFrame = 0L
    private var lastLook = 0L

    private val screen = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) = settle()
    }

    private val turned = object : ComponentCallbacks {
        override fun onConfigurationChanged(newConfig: Configuration) = settle()

        @Deprecated("Deprecated in Java")
        override fun onLowMemory() = Unit
    }

    private val choreographer = Choreographer.getInstance()
    private val frame = Choreographer.FrameCallback { beat() }
    private val tick = Runnable { beat() }

    private fun beat() {
        live()
        next()
    }

    /** While Than moves, once for every frame of the screen. Otherwise only when its picture changes. */
    private fun next() {
        pause()
        if (walker.isMoving) choreographer.postFrameCallback(frame) else main.postDelayed(tick, Sprites.FRAME_MS)
    }

    private fun pause() {
        main.removeCallbacks(tick)
        choreographer.removeFrameCallback(frame)
    }

    /** What is needed the moment a finger picks Than up. The view would otherwise have to wait for them. */
    private var handy = emptyList<Sprites.Anim>()
    private var hangingBlank = 0

    private fun prepare() {
        val sprites = Sprites.of(context)
        handy = emptyList()
        for (name in listOf("held", "air_held")) sprites.fetch(name, level) { handy = handy + it }
        sprites.fetch("bathang", level) { anim ->
            val picture = anim.middle
            hangingBlank = (0 until picture.height).first { y -> (0 until picture.width step 2).any { picture.getPixel(it, y) != 0 } }
            hangingHeight = picture.height
        }
    }

    private var hangingHeight = 0

    fun show() {
        params.gravity = Gravity.TOP or Gravity.START
        params.title = "Than"
        if (Build.VERSION.SDK_INT >= 30) params.fitInsetsTypes = 0
        view.contentDescription = "Than"
        view.setOnTouchListener(Touch())
        context.registerReceiver(screen, IntentFilter(Intent.ACTION_SCREEN_ON).apply { addAction(Intent.ACTION_SCREEN_OFF) })
        context.registerComponentCallbacks(turned)
        measure()
        place()
        windows.addView(view, params)
        shown = true
        prepare()
        settle()
    }

    fun hide() {
        if (!shown) return
        shown = false
        pause()
        context.unregisterReceiver(screen)
        context.unregisterComponentCallbacks(turned)
        windows.removeView(view)
    }

    fun show(status: Status?, still: Boolean) {
        this.status = status
        walker.still = still
        if (level != (status?.level ?: 1)) {
            level = status?.level ?: 1
            prepare()
            settle()
        }
        look()
    }

    /** Out of the way in landscape, where games and films live, and asleep while the screen is off. */
    private fun settle() {
        if (!shown) return
        pause()
        val landscape = context.resources.configuration.orientation == Configuration.ORIENTATION_LANDSCAPE
        view.visibility = if (landscape) View.GONE else View.VISIBLE
        if (landscape || !context.getSystemService(PowerManager::class.java).isInteractive) return
        measure()
        place()
        windows.updateViewLayout(view, params)
        lastStep = SystemClock.uptimeMillis()
        next()
    }

    private fun measure() {
        val sprites = Sprites.of(context)
        val (width, top, floor) = room()
        // Half of the shadow may lie over the navigation bar.
        val stand = floor - sprites.ground * times / 2
        walker.setRoom(width, top, stand, (BODY * times).toInt() / 2, density)
    }

    override fun loop(anim: String) = Sprites.of(context).seconds(anim, level)

    override fun hanging(): Float =
        (room().second + (hangingHeight - Sprites.of(context).ground - hangingBlank).coerceAtLeast(0) * times).toFloat()

    /** The screen's width, the lower edge of the status bar and the upper edge of the navigation bar. */
    private fun room(): Triple<Int, Int, Int> {
        if (Build.VERSION.SDK_INT >= 30) {
            val metrics = windows.maximumWindowMetrics
            val bars = metrics.windowInsets.getInsetsIgnoringVisibility(WindowInsets.Type.systemBars())
            return Triple(metrics.bounds.width(), bars.top, metrics.bounds.height() - bars.bottom)
        }
        val size = Point()
        @Suppress("DEPRECATION")
        windows.defaultDisplay.getSize(size)
        return Triple(size.x, (STATUS_BAR_DP * density).toInt(), size.y)
    }

    /** The window is just as big as the picture, and moves with the point between the feet. */
    private fun place(): Boolean {
        val before = intArrayOf(params.x, params.y, params.width, params.height)
        params.width = view.pictureWidth * times
        params.height = view.pictureHeight * times
        params.x = walker.x.roundToInt() - params.width / 2
        params.y = walker.y.roundToInt() - (view.pictureHeight - Sprites.of(context).ground) * times
        return !before.contentEquals(intArrayOf(params.x, params.y, params.width, params.height))
    }

    private fun live() {
        val time = SystemClock.uptimeMillis()
        if (time - lastLook > LOOK_MS) look()
        walker.step((time - lastStep).coerceAtMost(LONGEST_STEP_MS) / 1000f, view.speed(), view.ready)
        lastStep = time
        view.show(walker.anim, level)
        if (time - lastFrame >= Sprites.FRAME_MS - EARLY_MS) {
            view.advance()
            lastFrame = time
        }
        if (view.shown == walker.anim) view.toLeft = walker.facesLeft
        if (place()) windows.updateViewLayout(view, params)
    }

    private fun look() {
        lastLook = SystemClock.uptimeMillis()
        walker.base = sceneOf(Phone.mood(Phone.stats(context)), status?.claudeState(now())).anim
    }

    /** A tap pets Than, a drag carries it, and holding still opens the app. */
    private inner class Touch : View.OnTouchListener {
        private val slop = ViewConfiguration.get(context).scaledTouchSlop
        private var startX = 0f
        private var startY = 0f
        private var lastX = 0f
        private var lastY = 0f
        private var dragging = false
        private var opened = false
        private val open = Runnable {
            opened = true
            val intent = Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            context.startActivity(intent)
        }

        @SuppressLint("ClickableViewAccessibility") // the tap is answered below, and Than does nothing vital
        override fun onTouch(view: View, event: MotionEvent): Boolean {
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    startX = event.rawX
                    startY = event.rawY
                    dragging = false
                    opened = false
                    // Than may be let go in a moment, so have these ready.
                    for (name in listOf("air_idle", "fall", "land")) Sprites.of(context).fetch(name, level)
                    main.postDelayed(open, ViewConfiguration.getLongPressTimeout().toLong())
                }
                MotionEvent.ACTION_MOVE -> {
                    if (!dragging && hypot(abs(event.rawX - startX), abs(event.rawY - startY)) > slop && !opened) {
                        dragging = true
                        main.removeCallbacks(open)
                        walker.hold()
                        next()
                    }
                    if (dragging) walker.carry(event.rawX - lastX, event.rawY - lastY) // shown with the next frame
                }
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                    main.removeCallbacks(open)
                    if (dragging) walker.drop() else if (!opened && event.actionMasked == MotionEvent.ACTION_UP) walker.pet()
                }
            }
            lastX = event.rawX
            lastY = event.rawY
            return true
        }
    }

    private companion object {
        const val SIZE_DP = 88
        const val TYPICAL_HEIGHT = 132
        const val LOOK_MS = 20_000L
        const val LONGEST_STEP_MS = 200L

        const val EARLY_MS = 4L
        const val BODY = 90 // Than's width in the smallest pictures
        const val STATUS_BAR_DP = 28

        val TRICKS = listOf(
            "lookaround", "stretch", "scratch", "swinglegs", "nodoff", "sneeze", "dance", "bubblegum", "headphones",
            "read", "marshmallow", "coffee", "hulahoop", "yoyo", "guitar", "umbrella", "icecream", "juggling",
            "cupcake", "noodles", "balloon", "tailchase", "lift", "typing", "ball", "butterfly", "gardening",
            "jumprope", "painting", "fishing", "kite", "paperplane", "drums", "cooking", "sweeping", "stargazing",
            "snowman", "punchingbag", "soapbubbles", "basketball", "sandcastle",
        )
    }
}
