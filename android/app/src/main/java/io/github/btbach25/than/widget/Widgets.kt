package io.github.btbach25.than.widget

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.res.Configuration
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.text.format.DateFormat
import android.view.View
import android.widget.RemoteViews
import android.widget.RemoteViewsService
import io.github.btbach25.than.Memory
import io.github.btbach25.than.Phone
import io.github.btbach25.than.R
import io.github.btbach25.than.RefreshJob
import io.github.btbach25.than.now
import io.github.btbach25.than.ui.MainActivity
import java.util.Calendar
import java.util.Date
import java.util.concurrent.Executors

class SmallWidget : ThanWidget()

class MediumWidget : ThanWidget()

/** For Samsung's lock screen only. Other phones don't know its category and never offer it. */
sealed class LockWidget : ThanWidget() {
    /** Other apps can call it, so it takes nothing but the system's own messages. */
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action?.startsWith("android.appwidget.") == true) super.onReceive(context, intent)
    }
}

class LockTinyWidget : LockWidget()

class LockWideWidget : LockWidget()

abstract class ThanWidget : AppWidgetProvider() {
    override fun onUpdate(context: Context, manager: AppWidgetManager, ids: IntArray) {
        refresh(context)
        RefreshJob.soon(context)
    }

    /** Keeps the app alive until the widgets are drawn. */
    private fun refresh(context: Context) {
        val later = goAsync()
        Widgets.refresh(context) { later?.finish() }
    }

    override fun onAppWidgetOptionsChanged(context: Context, manager: AppWidgetManager, id: Int, options: Bundle) =
        refresh(context)

    override fun onDeleted(context: Context, ids: IntArray) = ids.forEach { Memory(context).forgetWidget(it) }

    override fun onReceive(context: Context, intent: Intent) {
        val id = intent.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, 0)
        val memory = Memory(context)
        when (intent.action) {
            NEXT -> memory.setDesign(id, (memory.design(id) + 1) % Design.ALL.size)
            TAB -> memory.setTab(id, intent.getIntExtra(TAB, 0))
            else -> return super.onReceive(context, intent)
        }
        refresh(context)
    }

    companion object {
        const val NEXT = "io.github.btbach25.than.NEXT"
        const val TAB = "io.github.btbach25.than.TAB"
    }
}

object Widgets {
    private const val LOCK_TINY = 62f // when One UI doesn't say
    private const val LOCK_WIDE = 150f
    private const val LOCK_H = 62f
    private val FRAMES = intArrayOf(R.id.than_0, R.id.than_1, R.id.than_2, R.id.than_3)
    private val TABS = listOf(R.id.tab_0 to R.id.tab_0_box, R.id.tab_1 to R.id.tab_1_box, R.id.tab_2 to R.id.tab_2_box)

    private fun ids(context: Context, manager: AppWidgetManager) = listOf(SmallWidget::class.java, MediumWidget::class.java)
        .flatMap { kind -> manager.getAppWidgetIds(ComponentName(context, kind)).map { it to kind } }

    private val painting = Executors.newSingleThreadExecutor()

    /** Redraw every widget from what is known now, in the background. Cheap if there are none. */
    fun refresh(context: Context, then: () -> Unit = {}) = painting.execute {
        try {
            draw(context.applicationContext)
        } finally {
            then()
        }
    }

    private fun draw(context: Context) {
        val manager = AppWidgetManager.getInstance(context) ?: return
        val widgets = ids(context, manager)
        val locks = listOf(LockTinyWidget::class.java to LOCK_TINY, LockWideWidget::class.java to LOCK_WIDE)
            .flatMap { (kind, width) -> manager.getAppWidgetIds(ComponentName(context, kind)).map { it to width } }
        if (widgets.isEmpty() && locks.isEmpty()) return
        val board = board(context)
        for ((id, width) in locks) manager.updateAppWidget(id, lockViews(context, lockPainter(context, id, board, width)))
        for ((id, kind) in widgets) {
            manager.updateAppWidget(id, views(context, painter(context, id, board), id, kind))
            @Suppress("DEPRECATION") // its successor needs Android 12
            manager.notifyAppWidgetViewDataChanged(id, R.id.list)
        }
    }

    fun board(context: Context): Board {
        val stats = Phone.stats(context)
        return Board(stats, Memory(context).status, Phone.mood(stats), now(), Calendar.getInstance().get(Calendar.HOUR_OF_DAY)) {
            DateFormat.getTimeFormat(context).format(Date((it.ts * 1000).toLong()))
        }
    }

    /** The space for a widget in dp, as the phone is held now. 0 when nobody said. */
    private fun size(context: Context, id: Int): Pair<Int, Int> {
        val options = AppWidgetManager.getInstance(context).getAppWidgetOptions(id)
        val upright = context.resources.configuration.orientation != Configuration.ORIENTATION_LANDSCAPE
        val w = options.getInt(if (upright) AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH else AppWidgetManager.OPTION_APPWIDGET_MAX_WIDTH)
        val h = options.getInt(if (upright) AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT else AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT)
        return w to h
    }

    private fun lockPainter(context: Context, id: Int, board: Board, width: Float): LockPainter {
        val (w, h) = size(context, id)
        return LockPainter(context, board, if (w > 0) w.coerceIn(40, 400).toFloat() else width, if (h > 0) h.coerceIn(40, 200).toFloat() else LOCK_H)
    }

    fun lockViews(context: Context, painter: LockPainter) = RemoteViews(context.packageName, R.layout.widget_lock).apply {
        setImageViewBitmap(R.id.lock, painter.picture())
        setContentDescription(R.id.lock, painter.words)
        val open = Intent(context, MainActivity::class.java)
        setOnClickPendingIntent(R.id.lock, PendingIntent.getActivity(context, 0, open, PendingIntent.FLAG_IMMUTABLE))
    }

    fun painter(context: Context, id: Int, board: Board): Painter {
        val memory = Memory(context)
        val (w, h) = size(context, id)
        val small = AppWidgetManager.getInstance(context).getAppWidgetInfo(id)?.provider?.className == SmallWidget::class.java.name
        return Painter(
            context, Design.ALL[memory.design(id)], board,
            if (w > 0) w.coerceIn(80, 600).toFloat() else if (small) 150f else Painter.DESIGN_W,
            if (h > 0) h.coerceIn(80, 500).toFloat() else if (small) 150f else Painter.DESIGN_H,
            memory.tab(id),
        )
    }

    fun views(context: Context, painter: Painter, id: Int, kind: Class<out ThanWidget>): RemoteViews {
        val density = context.resources.displayMetrics.density
        val background = painter.background()
        val px = { dp: Float -> (dp * density).toInt() }
        return RemoteViews(context.packageName, R.layout.widget).apply {
            setImageViewBitmap(R.id.scene, background)
            setContentDescription(R.id.scene, board(context).let { b -> (b.phone + b.limits).joinToString { "${it.label} ${it.value}" } })
            val open = Intent(context, MainActivity::class.java)
            setOnClickPendingIntent(R.id.scene, PendingIntent.getActivity(context, 0, open, PendingIntent.FLAG_IMMUTABLE))

            val than = painter.than()
            val area = than.area
            setViewPadding(R.id.than_box, area.left, area.top, background.width - area.right, background.height - area.bottom)
            than.frames.forEachIndexed { i, frame -> setImageViewBitmap(FRAMES[i], frame) }
            val caption = painter.caption()
            setImageViewBitmap(R.id.caption, caption)
            setViewPadding(R.id.caption, 0, background.height - caption.height, 0, 0)
            setOnClickPendingIntent(R.id.than, tell(context, kind, ThanWidget.NEXT, id, 0))

            val list = painter.list
            setViewVisibility(R.id.list_box, if (list != null) View.VISIBLE else View.GONE)
            if (list != null) {
                setViewPadding(R.id.list_box, px(list.x), px(list.y), background.width - px(list.x + list.w), background.height - px(list.y + list.h))
                // A different address for each widget, or they would share one list.
                val source = Intent(context, ItemService::class.java).setData(Uri.parse("than://widget/$id"))
                @Suppress("DEPRECATION")
                setRemoteAdapter(R.id.list, source.putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, id))
                val mutable = if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0
                setPendingIntentTemplate(R.id.list, PendingIntent.getActivity(context, 1, open, mutable))
            }
            val tabs = painter.tabs
            TABS.forEachIndexed { i, (button, box) ->
                setViewVisibility(box, if (i < tabs.size) View.VISIBLE else View.GONE)
                val tab = tabs.getOrNull(i) ?: return@forEachIndexed
                setViewPadding(box, px(tab.x), px(tab.y), background.width - px(tab.x + tab.w), background.height - px(tab.y + tab.h))
                setContentDescription(button, Design.TABS[i])
                setOnClickPendingIntent(button, tell(context, kind, ThanWidget.TAB, id, i))
            }
        }
    }

    private fun tell(context: Context, kind: Class<*>, action: String, id: Int, tab: Int): PendingIntent {
        val intent = Intent(context, kind).setAction(action)
            .putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, id).putExtra(ThanWidget.TAB, tab)
        val flags = PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        return PendingIntent.getBroadcast(context, id * 10 + tab, intent, flags)
    }
}

/** Hands the lines of the scrolling part to the home screen, as pictures. */
class ItemService : RemoteViewsService() {
    override fun onGetViewFactory(intent: Intent): RemoteViewsFactory =
        Items(applicationContext, intent.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, 0))

    private class Items(private val context: Context, private val id: Int) : RemoteViewsFactory {
        private var painter: Painter? = null
        private var items: List<Item> = emptyList()

        override fun onCreate() = Unit

        override fun onDataSetChanged() {
            painter = Widgets.painter(context, id, Widgets.board(context))
            items = painter!!.items()
        }

        override fun getCount() = items.size

        override fun getViewAt(position: Int) = RemoteViews(context.packageName, R.layout.widget_item).apply {
            val item = items.getOrNull(position) ?: return@apply
            setImageViewBitmap(R.id.item, painter!!.item(item))
            setOnClickFillInIntent(R.id.item, Intent())
        }

        override fun getLoadingView() = RemoteViews(context.packageName, R.layout.widget_item)
        override fun getViewTypeCount() = 1
        override fun getItemId(position: Int) = position.toLong()
        override fun hasStableIds() = true
        override fun onDestroy() = Unit
    }
}
