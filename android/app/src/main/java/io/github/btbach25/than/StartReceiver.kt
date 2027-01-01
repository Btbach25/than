package io.github.btbach25.than

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/** After a restart or an update, carry on with what was turned on. */
class StartReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED || intent.action == Intent.ACTION_MY_PACKAGE_REPLACED) {
            PetService.update(context)
        }
    }
}
