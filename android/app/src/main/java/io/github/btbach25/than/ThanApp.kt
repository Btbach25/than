package io.github.btbach25.than

import android.app.Application

class ThanApp : Application() {
    override fun onCreate() {
        super.onCreate()
        Notices.createChannels(this)
        RefreshJob.schedule(this)
    }
}
