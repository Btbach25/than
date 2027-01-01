package io.github.btbach25.than.ui

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Rect
import android.view.View

/** Draws one animation at a whole multiple of its size, so the pixels stay square. */
@SuppressLint("ViewConstructor") // only made in code
class SpriteView(context: Context, private val times: Int) : View(context) {
    private val sprites = Sprites.of(context)
    private val paint = Paint().apply { isFilterBitmap = false }
    private val place = Rect()
    private var stage = 1

    /** One animation in memory. Held here, so that it can't be dropped while it's on screen. */
    private class Clip(val name: String, val anim: Sprites.Anim)

    private class Still(val clip: Clip, val picture: Bitmap)

    private var clip = Clip("idle", sprites.get("idle", 1))

    /** The frames between what was on screen and [clip]: out of the one, then into the other. */
    private val bridge = ArrayDeque<Still>()

    /** What is being played, or about to be. */
    var anim = "idle"
        private set
    var frame = 0
        private set

    /** False while Than is still getting into [anim]. */
    val ready: Boolean get() = bridge.isEmpty() && clip.name == anim

    private val onScreen: Clip get() = bridge.firstOrNull()?.clip ?: clip

    /** The animation whose picture is on screen, and the size of that picture. */
    val shown: String get() = onScreen.name
    val pictureWidth: Int get() = onScreen.anim.width
    val pictureHeight: Int get() = onScreen.anim.height

    /** Mirrors the picture. Sprites walk to the right. */
    var toLeft = false
        set(value) {
            if (field != value) invalidate()
            field = value
        }

    /** Play by itself while on screen. Off when someone else calls [advance]. */
    var playing = false
        set(value) {
            field = value
            removeCallbacks(tick)
            if (value) post(tick)
        }

    private val tick = object : Runnable {
        override fun run() {
            advance()
            if (playing && isAttachedToWindow) postDelayed(this, Sprites.FRAME_MS)
        }
    }

    /** Keeps playing what it plays until the new animation is loaded. */
    fun show(name: String, stage: Int) {
        if (name == anim && stage == this.stage) return
        val grown = stage != this.stage
        anim = name
        this.stage = stage
        val loaded = sprites.find(name, stage)
        if (loaded != null) {
            start(Clip(name, loaded), grown)
        } else {
            sprites.fetch(name, stage) { if (name == anim && stage == this.stage) start(Clip(name, it), grown) }
        }
    }

    private fun start(next: Clip, grown: Boolean) {
        val sudden = next.name in SUDDEN || clip.name in SUDDEN || next.name.startsWith("chase_") || !next.anim.enters
        if (grown || sudden || !isAttachedToWindow) {
            bridge.clear() // a hunt goes on at once, and so does whatever happens to Than
        } else if (next.name != clip.name) {
            val halfway = bridge.firstOrNull()
            val out = if (halfway != null) {
                val lead = halfway.clip.anim.lead // turn back from here
                lead.take(lead.indexOf(halfway.picture) + 1).map { Still(halfway.clip, it) }
            } else {
                clip.anim.lead.map { Still(clip, it) }
            }
            bridge.clear()
            bridge.addAll(out.asReversed())
            bridge.addAll(next.anim.lead.map { Still(next, it) })
        }
        clip = next
        frame = 0
        invalidate()
    }

    fun advance() {
        if (bridge.removeFirstOrNull() == null) frame = (frame + 1) % clip.anim.frames.size
        invalidate()
    }

    private fun picture(): Bitmap = bridge.firstOrNull()?.picture ?: clip.anim.frames[frame]

    /** Pixels per second on screen. */
    fun speed(): Float = if (ready) clip.anim.speedAt(frame) * times else 0f

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        setMeasuredDimension(
            resolveSize(clip.anim.width * times, widthMeasureSpec),
            resolveSize(clip.anim.height * times, heightMeasureSpec),
        )
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        if (playing) playing = true
    }

    override fun onDraw(canvas: Canvas) {
        val picture = picture()
        val w = picture.width * times
        val h = picture.height * times
        // Some tricks are wider than the dragon: keep the middle and the feet in place.
        val left = (width - w) / 2
        place.set(left, height - h, left + w, height)
        if (toLeft) canvas.scale(-1f, 1f, width / 2f, 0f)
        canvas.drawBitmap(picture, null, place, paint)
    }

    private companion object {
        val SUDDEN = setOf("held", "fall", "land")
    }
}
