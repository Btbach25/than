package io.github.btbach25.than.ui

import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Bitmap
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.view.Gravity
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.Switch
import android.widget.TextView
import io.github.btbach25.than.R
import kotlin.math.roundToInt

/** The few building blocks of the app's screen, in the same square style as on the PC. */
class Blocks(private val context: Context) {
    fun dp(value: Int): Int = (value * context.resources.displayMetrics.density).roundToInt()

    fun column() = LinearLayout(context).apply { orientation = LinearLayout.VERTICAL }

    fun card(title: String? = null): LinearLayout = column().apply {
        background = box(R.color.white)
        setPadding(dp(16), dp(14), dp(16), dp(14))
        layoutParams = LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { bottomMargin = dp(14) }
        title?.let { addView(text(18f, bold = true).apply { text = it }) }
    }

    fun text(size: Float = 15f, bold: Boolean = false, color: Int = R.color.ink) = TextView(context).apply {
        textSize = size
        setTextColor(context.getColor(color))
        if (bold) typeface = Typeface.DEFAULT_BOLD
    }

    fun note(words: String) = text(14f, color = R.color.muted_ink).apply {
        text = words
        layoutParams = spaced(6)
    }

    fun button(label: String, main: Boolean = false, onClick: () -> Unit) = Button(context).apply {
        text = label
        isAllCaps = false
        textSize = 15f
        stateListAnimator = null
        setTextColor(context.getColor(R.color.ink))
        val ripple = ColorStateList.valueOf(context.getColor(R.color.mint))
        background = RippleDrawable(ripple, box(if (main) R.color.yellow else R.color.white), null)
        setPadding(dp(16), dp(10), dp(16), dp(10))
        layoutParams = spaced(10)
        setOnClickListener { onClick() }
    }

    /** A picture to choose, with its name. The chosen one has a yellow name tag. */
    fun look(title: String, picture: Bitmap, chosen: Boolean, onClick: () -> Unit) = column().apply {
        val image = ImageView(context).apply {
            setImageBitmap(picture)
            contentDescription = title
        }
        addView(image, LinearLayout.LayoutParams(picture.width, picture.height))
        addView(text(14f, bold = chosen).apply {
            text = title
            gravity = Gravity.CENTER
            background = box(if (chosen) R.color.yellow else R.color.white)
            setPadding(dp(8), dp(6), dp(8), dp(6))
        }, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        layoutParams = LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply {
            topMargin = dp(10)
            marginEnd = dp(12)
        }
        isSelected = chosen
        setOnClickListener { onClick() }
    }

    fun switch(label: String, onChange: (Boolean) -> Unit) = Switch(context).apply {
        text = label
        textSize = 15f
        minHeight = dp(48)
        setTextColor(context.getColor(R.color.ink))
        layoutParams = spaced(4)
        setOnClickListener { onChange(isChecked) } // not when the app itself sets it
    }

    private fun spaced(top: Int) = LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(top) }

    private fun box(fill: Int) = GradientDrawable().apply {
        setColor(context.getColor(fill))
        setStroke(dp(2), context.getColor(R.color.ink))
    }

    /** A name and a value on one line, with an optional bar below. Hidden while the value is unknown. */
    inner class Row(name: String, private val hasBar: Boolean = false) : LinearLayout(context) {
        private val value = text(bold = true)
        private val bar = ProgressBar(context, null, android.R.attr.progressBarStyleHorizontal).apply {
            progressDrawable = context.getDrawable(R.drawable.meter)
            max = 100
        }

        init {
            orientation = VERTICAL
            layoutParams = spaced(8)
            val line = LinearLayout(context).apply {
                gravity = Gravity.CENTER_VERTICAL
                addView(text().apply { text = name }, LayoutParams(0, WRAP_CONTENT, 1f))
                addView(value)
            }
            addView(line)
            if (hasBar) addView(bar, LayoutParams(MATCH_PARENT, dp(10)).apply { topMargin = dp(4) })
        }

        fun set(words: String?, percent: Double? = null) {
            visibility = if (words != null) VISIBLE else GONE
            value.text = words
            bar.progress = percent?.roundToInt() ?: 0
        }
    }
}
