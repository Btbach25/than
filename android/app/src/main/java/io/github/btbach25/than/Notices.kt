package io.github.btbach25.than

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.drawable.Icon
import android.os.Build
import io.github.btbach25.than.core.percent
import io.github.btbach25.than.link.Status
import io.github.btbach25.than.ui.MainActivity
import io.github.btbach25.than.ui.Sprites
import kotlin.math.roundToInt

/** Everything that goes into the notification shade. */
object Notices {
    const val ONGOING_ID = 1
    private const val NEWS_ID = 2
    private const val LIVE = "live"
    private const val NEWS = "news"
    private const val PICTURE_TIMES = 2

    /** Android 16 shows such a notification as a chip in the status bar, and Samsung in the Now Bar. */
    private const val EXTRA_PROMOTED = "android.requestPromotedOngoing"

    private val titles = mapOf(
        "claudedone" to "Claude is done",
        "claudewaiting" to "Claude needs you",
        "claudelimit" to "Claude's limit",
        "hot" to "Your PC is overheating",
        "lowbattery" to "Your PC's battery is low",
    )

    fun createChannels(context: Context) {
        manager(context).createNotificationChannels(
            listOf(
                NotificationChannel(LIVE, "Than at work", NotificationManager.IMPORTANCE_LOW).apply {
                    description = "Shown while Than walks on the screen or listens to your PC"
                    setShowBadge(false)
                },
                NotificationChannel(NEWS, "News from your PC", NotificationManager.IMPORTANCE_DEFAULT).apply {
                    description = "Claude is done or needs you, or the PC is in trouble"
                },
            ),
        )
    }

    fun allowed(context: Context): Boolean = Build.VERSION.SDK_INT < 33 ||
        context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED

    /** Each kind replaces its own older one, so the shade never fills up. */
    fun tell(context: Context, news: Status.News, level: Int) {
        if (!allowed(context)) return
        val picture = Sprites.of(context).get(news.kind, level).middle
        val notice = Notification.Builder(context, NEWS)
            .setSmallIcon(R.drawable.ic_than)
            .setLargeIcon(Sprites.enlarge(picture, PICTURE_TIMES))
            .setColor(context.getColor(R.color.indigo))
            .setContentTitle(titles[news.kind] ?: "News from your PC")
            .setContentText(news.text)
            .setStyle(Notification.BigTextStyle().bigText(news.text))
            .setWhen(news.id)
            .setShowWhen(true)
            .setAutoCancel(true)
            .setContentIntent(openApp(context))
            .build()
        manager(context).notify(news.kind, NEWS_ID, notice)
    }

    /** What keeps the service alive. While Claude works it becomes a live update. */
    fun ongoing(context: Context, status: Status?, walking: Boolean): Notification {
        val now = now()
        val claude = status?.claude
        val session = claude?.session(now)?.used
        val limits = listOfNotNull(
            session?.let { "5 hours ${percent(it)}" },
            claude?.week(now)?.let { "week ${percent(it.used)}" },
        ).joinToString(", ")
        val builder = Notification.Builder(context, LIVE)
            .setSmallIcon(R.drawable.ic_than)
            .setColor(context.getColor(R.color.indigo))
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setShowWhen(false)
            .setContentIntent(openApp(context))
        if (walking) builder.addAction(action(context, PetService.REST, "Stop walking"))
        when (status?.claudeState(now)) {
            "working" -> promote(builder.setContentTitle("Claude is working").setContentText(limits), session)
            "waiting" -> promote(builder.setContentTitle("Claude needs you").setContentText(limits), session)
            else -> builder.setContentTitle(if (walking) "Than is out for a walk" else "Than is listening")
                .setContentText(
                    when {
                        status == null -> null
                        status.isFresh(now) -> listOf(status.name, limits).filter(String::isNotEmpty).joinToString(": ")
                        else -> "${status.name} is out of reach"
                    },
                )
        }
        return builder.build()
    }

    fun show(context: Context, notice: Notification) {
        if (allowed(context)) manager(context).notify(ONGOING_ID, notice)
    }

    fun clearOngoing(context: Context) = manager(context).cancel(ONGOING_ID)

    private fun promote(builder: Notification.Builder, session: Double?) {
        if (Build.VERSION.SDK_INT < 36) return
        builder.extras.putBoolean(EXTRA_PROMOTED, true)
        builder.setShortCriticalText(session?.let(::percent) ?: "Claude")
        session?.let { builder.setStyle(Notification.ProgressStyle().setProgress(it.roundToInt())) }
    }

    private fun openApp(context: Context): PendingIntent = PendingIntent.getActivity(
        context, 0, Intent(context, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE,
    )

    private fun action(context: Context, name: String, label: String): Notification.Action {
        val intent = Intent(context, PetService::class.java).setAction(name)
        val pending = PendingIntent.getService(context, 0, intent, PendingIntent.FLAG_IMMUTABLE)
        return Notification.Action.Builder(Icon.createWithResource(context, R.drawable.ic_than), label, pending).build()
    }

    private fun manager(context: Context) = context.getSystemService(NotificationManager::class.java)
}
