package io.github.btbach25.than.widget

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.text.format.DateFormat
import android.view.View
import android.widget.RemoteViews
import io.github.btbach25.than.Memory
import io.github.btbach25.than.Phone
import io.github.btbach25.than.R
import io.github.btbach25.than.RefreshJob
import io.github.btbach25.than.core.PhoneStats
import io.github.btbach25.than.core.celsius
import io.github.btbach25.than.core.percent
import io.github.btbach25.than.core.phoneLine
import io.github.btbach25.than.core.sceneOf
import io.github.btbach25.than.link.Status
import io.github.btbach25.than.now
import io.github.btbach25.than.ui.MainActivity
import io.github.btbach25.than.ui.Sprites
import java.util.Date
import kotlin.math.roundToInt

class SmallWidget : ThanWidget()

class MediumWidget : ThanWidget()

abstract class ThanWidget : AppWidgetProvider() {
    override fun onUpdate(context: Context, manager: AppWidgetManager, ids: IntArray) {
        Widgets.refresh(context)
        RefreshJob.soon(context)
    }
}

object Widgets {
    private const val PICTURE_TIMES = 3

    /** Redraw every widget from what is known now. Cheap if there are none. */
    fun refresh(context: Context) {
        val manager = AppWidgetManager.getInstance(context) ?: return
        val small = manager.getAppWidgetIds(ComponentName(context, SmallWidget::class.java))
        val medium = manager.getAppWidgetIds(ComponentName(context, MediumWidget::class.java))
        if (small.isEmpty() && medium.isEmpty()) return
        val stats = Phone.stats(context)
        val status = Memory(context).status
        if (small.isNotEmpty()) manager.updateAppWidget(small, small(context, stats, status))
        if (medium.isNotEmpty()) manager.updateAppWidget(medium, medium(context, stats, status))
    }

    fun small(context: Context, stats: PhoneStats, status: Status?): RemoteViews =
        card(context, R.layout.widget_small, stats, status).apply {
            setTextViewText(R.id.phone, phoneLine(stats, short = true))
        }

    fun medium(context: Context, stats: PhoneStats, status: Status?): RemoteViews =
        card(context, R.layout.widget_medium, stats, status).apply {
            setTextViewText(R.id.phone, "Phone ${phoneLine(stats)}")
            val now = now()
            val pc = status?.let { pcLine(context, it, now) }
            setViewVisibility(R.id.pc, if (pc != null) View.VISIBLE else View.GONE)
            setTextViewText(R.id.pc, pc)
            val session = status?.claude?.session(now)?.used
            val week = status?.claude?.week(now)?.used
            meter(R.id.session_row, R.id.session_name, R.id.session_meter, R.id.session_used, "Claude 5 h", session)
            meter(R.id.week_row, R.id.week_name, R.id.week_meter, R.id.week_used, "Week", week)
        }

    private fun card(context: Context, layout: Int, stats: PhoneStats, status: Status?): RemoteViews {
        val scene = sceneOf(Phone.mood(stats), status?.claudeState(now()))
        val picture = Sprites.of(context).get(scene.anim, status?.level ?: 1).middle
        val open = Intent(context, MainActivity::class.java)
        return RemoteViews(context.packageName, layout).apply {
            setImageViewBitmap(R.id.than, Sprites.enlarge(picture, PICTURE_TIMES))
            setTextViewText(R.id.mood, scene.label)
            setOnClickPendingIntent(R.id.widget, PendingIntent.getActivity(context, 0, open, PendingIntent.FLAG_IMMUTABLE))
        }
    }

    /** A widget can sit unchanged for a while, so old numbers carry their time. */
    private fun pcLine(context: Context, status: Status, now: Double): String {
        val numbers = listOfNotNull(
            status.gpuTemp?.let(::celsius),
            status.battery?.let(::percent),
            status.ram?.let { "RAM ${percent(it)}" },
        ).joinToString(", ")
        val time = DateFormat.getTimeFormat(context).format(Date((status.ts * 1000).toLong()))
        return if (status.isFresh(now)) "PC $numbers" else "PC $time, $numbers"
    }

    private fun RemoteViews.meter(row: Int, name: Int, bar: Int, number: Int, label: String, used: Double?) {
        setViewVisibility(row, if (used != null) View.VISIBLE else View.GONE)
        setTextViewText(name, label)
        setProgressBar(bar, 100, used?.roundToInt() ?: 0, false)
        setTextViewText(number, used?.let(::percent))
    }
}
