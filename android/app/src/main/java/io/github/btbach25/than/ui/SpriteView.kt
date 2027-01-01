package io.github.btbach25.than.ui

import android.annotation.SuppressLint
import android.content.Context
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

    var anim = "idle"
        private set
    var frame = 0
        private set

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

    fun show(name: String, stage: Int) {
        if (name == anim && stage == this.stage) return
        anim = name
        this.stage = stage
        frame = 0
        invalidate()
    }

    fun advance() {
        frame = (frame + 1) % current().frames.size
        invalidate()
    }

    fun current(): Sprites.Anim = sprites.get(anim, stage)

    /** Pixels per second on screen. */
    fun speed(): Float = current().speedAt(frame) * times

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val picture = sprites.get("idle", stage).frames[0]
        setMeasuredDimension(
            resolveSize(picture.width * times, widthMeasureSpec),
            resolveSize(picture.height * times, heightMeasureSpec),
        )
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        if (playing) playing = true
    }

    override fun onDraw(canvas: Canvas) {
        val picture = current().frames.let { it[frame % it.size] }
        val w = picture.width * times
        val h = picture.height * times
        // Some tricks are wider than the dragon: keep the middle and the feet in place.
        val left = (width - w) / 2
        place.set(left, height - h, left + w, height)
        if (toLeft) canvas.scale(-1f, 1f, width / 2f, 0f)
        canvas.drawBitmap(picture, null, place, paint)
    }
}
