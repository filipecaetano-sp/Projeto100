from pathlib import Path
root=Path("Projeto100")
app=root/"app/src/main/java/br/projeto100/app"
p=root/"app/src/androidTest/java/br/projeto100/app/ReminderTest.kt"
p.write_text('''package br.projeto100.app

import android.app.NotificationManager
import android.os.SystemClock
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.*
import org.junit.Test

class ReminderTest {
    @Test fun highPriorityChannelAndTestNotification(){
        val c=InstrumentationRegistry.getInstrumentation().targetContext
        val nm=requireNotNull(c.getSystemService(NotificationManager::class.java))
        assertTrue("Notification permission or channel disabled",Reminder.canNotify(c))
        val channel=nm.getNotificationChannel(Reminder.WEIGH_CHANNEL)
        assertEquals(NotificationManager.IMPORTANCE_HIGH,channel.importance)
        assertTrue("Vibration disabled on weigh-in channel",channel.shouldVibrate())
        nm.cancel(90)
        try{
            assertTrue("Notification submission rejected",Reminder.testAlert(c))
            // NotificationManager enqueues delivery asynchronously through system_server.
            // Wait for actual posting; do not weaken the assertion or fake a successful post.
            val deadline=SystemClock.elapsedRealtime()+10000
            var posted=false
            while(SystemClock.elapsedRealtime()<deadline){
                if(nm.activeNotifications.any{it.id==90&&it.notification.channelId==Reminder.WEIGH_CHANNEL}){
                    posted=true;break
                }
                SystemClock.sleep(100)
            }
            assertTrue("Test alert was not posted within ten seconds",posted)
        } finally { nm.cancel(90) }
    }
}
''')
# The old test failure alone does not prove a production delivery bug. Preserve the real
# notification policy and channel; verify actual posting independently.
p=app/"Storage.kt"
s=p.read_text().replace("if(remove && legacy!=null){","if(remove){")
# Kotlin's data-flow analysis already proves legacy non-null when remove is true.
p.write_text(s)
p=app/"Ui.kt"
s=p.read_text().replace("PREMIUM • 0.16.0","PREMIUM • 0.16.1").replace("Interface 0.16.0 Premium","Interface 0.16.1 Premium")
p.write_text(s)
p=root/"app/src/androidTest/java/br/projeto100/app/NavigationTest.kt"
p.write_text(p.read_text().replace("PREMIUM • 0.16.0","PREMIUM • 0.16.1"))
p=root/"app/build.gradle.kts"
s=p.read_text();assert 'versionCode = 16; versionName = "0.16.0"' in s
p.write_text(s.replace('versionCode = 16; versionName = "0.16.0"','versionCode = 17; versionName = "0.16.1"'))
p=root/"scripts/build.sh"
p.write_text(p.read_text().replace("Projeto100-0.16.0-debug.apk","Projeto100-0.16.1-debug.apk"))
print("0.16.1: bounded asynchronous notification posting verification")
