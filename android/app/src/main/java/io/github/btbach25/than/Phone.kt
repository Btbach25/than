package io.github.btbach25.than

import android.app.ActivityManager
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.BatteryManager
import android.os.Build
import android.os.PowerManager
import android.os.StatFs
import io.github.btbach25.than.core.Mood
import io.github.btbach25.than.core.PhoneStats
import io.github.btbach25.than.core.moodOf
import java.util.Calendar
import kotlin.math.roundToInt

/** Reads this phone. Needs no permission. */
object Phone {
    fun stats(context: Context): PhoneStats {
        val battery = context.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        val level = battery?.getIntExtra(BatteryManager.EXTRA_LEVEL, -1) ?: -1
        val scale = battery?.getIntExtra(BatteryManager.EXTRA_SCALE, -1) ?: -1
        val temp = battery?.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, 0) ?: 0 // tenths of a degree
        val memory = ActivityManager.MemoryInfo()
        context.getSystemService(ActivityManager::class.java).getMemoryInfo(memory)
        val disk = StatFs(context.filesDir.path)
        return PhoneStats(
            battery = if (level >= 0 && scale > 0) level * 100 / scale else null,
            plugged = (battery?.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) ?: 0) != 0,
            batteryTemp = (temp / 10.0).takeIf { temp > 0 },
            thermal = thermal(context),
            ramUsed = share(memory.totalMem - memory.availMem, memory.totalMem),
            lowMemory = memory.lowMemory,
            diskFree = share(disk.availableBytes, disk.totalBytes),
        )
    }

    fun mood(stats: PhoneStats): Mood = moodOf(stats, Calendar.getInstance().get(Calendar.HOUR_OF_DAY))

    private fun thermal(context: Context): Int =
        if (Build.VERSION.SDK_INT >= 29) context.getSystemService(PowerManager::class.java).currentThermalStatus else 0

    private fun share(part: Long, whole: Long): Int? =
        if (whole > 0) (100.0 * part / whole).roundToInt().coerceIn(0, 100) else null
}

/** Seconds since 1970, as the PC counts. */
fun now(): Double = System.currentTimeMillis() / 1000.0
