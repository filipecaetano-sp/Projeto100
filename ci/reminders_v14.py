from pathlib import Path
root=Path("Projeto100")
engine=root/"engine/src/main/kotlin/br/projeto100/engine"
app=root/"app/src/main/java/br/projeto100/app"
p=engine/"ReminderPlan.kt"
p.write_text('''package br.projeto100.engine

import java.time.*
import java.time.temporal.TemporalAdjusters

/** Civil-date policy; independent inexact backup survives loss of exact-alarm access. */
object ReminderPlan {
    val zone:ZoneId=ZoneId.of("America/Sao_Paulo")
    const val PRIMARY=1
    const val MONTHLY=3
    const val DAILY=4
    const val BACKUP=5
    data class Alarm(val id:Int,val time:ZonedDateTime)
    fun monday(date:LocalDate)=date.with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY))
    fun nextMonday(date:LocalDate)=date.with(TemporalAdjusters.next(DayOfWeek.MONDAY))
    fun primaryTime(p:Profile,date:LocalDate)=date.atTime(p.reminderHour,p.reminderMinute).atZone(zone)
    fun backupTime(p:Profile,date:LocalDate)=primaryTime(p,date).plusMinutes(15)
    fun next(p:Profile,instant:Instant,goalReached:Boolean=false):List<Alarm>{
        if(!p.reminders||goalReached)return emptyList()
        val now=instant.atZone(zone)
        val date=now.toLocalDate()
        val first=Official.weeks.first()
        val last=Official.end
        fun weekly(id:Int,at:(LocalDate)->ZonedDateTime):Alarm?{
            val start=maxOf(first,monday(date))
            val d=if(at(start).isAfter(now))start else start.plusWeeks(1)
            return if(d<=last && at(d).toLocalDate()==d)Alarm(id,at(d)) else null
        }
        var daily=maxOf(date,first.minusDays(1)).atTime(p.pendingHour,0).atZone(zone)
        if(!daily.isAfter(now))daily=daily.plusDays(1)
        // Never schedule an evening reminder before the Monday primary/retry.
        if(daily.dayOfWeek==DayOfWeek.MONDAY&& !daily.isAfter(backupTime(p,daily.toLocalDate())))daily=daily.plusDays(1)
        var month=date.withDayOfMonth(1).atTime(p.monthlyHour,0).atZone(zone)
        if(!month.isAfter(now))month=month.plusMonths(1)
        return buildList {
            weekly(PRIMARY){primaryTime(p,it)}?.let{add(it)}
            weekly(BACKUP){backupTime(p,it)}?.let{add(it)}
            if(daily.toLocalDate()<=last)add(Alarm(DAILY,daily))
            if(month.toLocalDate()<=last.plusMonths(1))add(Alarm(MONTHLY,month))
        }
    }
    fun validDelivery(id:Int?,scheduled:LocalDate?,date:LocalDate):Boolean {
        if(scheduled==null||scheduled>date)return false
        return when(id){
            PRIMARY,BACKUP -> scheduled==date && date in Official.weeks
            DAILY -> scheduled==date && date in Official.weeks.first().minusDays(1)..Official.end
            MONTHLY -> scheduled.dayOfMonth==1&&YearMonth.from(scheduled)==YearMonth.from(date)&&scheduled<=Official.end.plusMonths(1)
            else -> false
        }
    }
    /** Recover only current-day slots; do not deliver stale early-morning fasting instructions. */
    fun recovery(p:Profile,instant:Instant,goalReached:Boolean=false):Int?{
        if(!p.reminders||goalReached)return null
        val now=instant.atZone(zone);val date=now.toLocalDate()
        val daily=date.atTime(p.pendingHour,0).atZone(zone)
        if(validDelivery(DAILY,date,date)&&!now.isBefore(daily)&&
            (date.dayOfWeek!=DayOfWeek.MONDAY||daily.isAfter(backupTime(p,date))))return DAILY
        if(date in Official.weeks){
            val retry=backupTime(p,date)
            if(retry.toLocalDate()==date&&!now.isBefore(retry))return BACKUP
            if(!now.isBefore(primaryTime(p,date)))return PRIMARY
        }
        return null
    }
    fun preparation(date:LocalDate,done:Boolean)=date.dayOfWeek==DayOfWeek.SUNDAY||done||monday(date)<Official.weeks.first()
}
''')
p=app/"Reminder.kt"
s=p.read_text()
s=s.replace('private const val CHANNEL="weekly"','''private const val CHANNEL="weekly"
    const val WEIGH_CHANNEL="weigh_in_alarm_v14"
    private const val TEST_ID=90
    private fun channel(id:Int)=if(id==ReminderPlan.PRIMARY||id==ReminderPlan.BACKUP||id==TEST_ID)WEIGH_CHANNEL else CHANNEL
    private fun channels(c:Context){
        val nm=checkNotNull(c.getSystemService(NotificationManager::class.java))
        nm.createNotificationChannel(NotificationChannel(CHANNEL,"Avaliações do Projeto 100",NotificationManager.IMPORTANCE_DEFAULT))
        nm.createNotificationChannel(NotificationChannel(WEIGH_CHANNEL,"Pesagem de segunda-feira",NotificationManager.IMPORTANCE_HIGH).apply{
            description="Lembrete principal e reforço da pesagem"
            enableVibration(true)
            setSound(android.media.RingtoneManager.getDefaultUri(android.media.RingtoneManager.TYPE_NOTIFICATION),android.media.AudioAttributes.Builder().setUsage(android.media.AudioAttributes.USAGE_NOTIFICATION).build())
            lockscreenVisibility=Notification.VISIBILITY_PRIVATE
        })
    }''')
a=s.index('    private fun set(');b=s.index('    /** A failed post',a)
s=s[:a]+'''    private fun open(c:Context)=PendingIntent.getActivity(c,0,Intent(c,MainActivity::class.java),PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
    private fun set(c:Context,id:Int,time:ZonedDateTime){
        val am=checkNotNull(c.getSystemService(AlarmManager::class.java));val at=time.toInstant().toEpochMilli();val pi=pending(c,id,time.toLocalDate())
        try{
            if(id==ReminderPlan.PRIMARY&&exact(c))am.setAlarmClock(AlarmManager.AlarmClockInfo(at,open(c)),pi)
            else am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP,at,pi)
        }catch(e:SecurityException){am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP,at,pi)}
    }
    @Synchronized fun schedule(c:Context,p:Profile,goalReached:Boolean=false){
        channels(c)
        val am=checkNotNull(c.getSystemService(AlarmManager::class.java))
        val alarms=ReminderPlan.next(p,Instant.now(),goalReached)
        (1..5).filter{id->alarms.none{it.id==id}}.forEach{am.cancel(pending(c,it))}
        alarms.forEach{set(c,it.id,it.time)}
    }
    fun canNotify(c:Context,id:Int=ReminderPlan.PRIMARY):Boolean{
        channels(c)
        return (Build.VERSION.SDK_INT<33||c.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)==PackageManager.PERMISSION_GRANTED)&&NotificationManagerCompat.from(c).areNotificationsEnabled()&&c.getSystemService(NotificationManager::class.java)?.getNotificationChannel(channel(id))?.importance!=NotificationManager.IMPORTANCE_NONE
    }
    fun batteryRestricted(c:Context)=c.getSystemService(ActivityManager::class.java)?.isBackgroundRestricted==true
    fun testAlert(c:Context)=notify(c,TEST_ID,"Projeto 100 · Teste de pesagem","Se recebeu este alerta, o canal de pesagem está habilitado. O teste não confirma entrega futura em repouso.")
    @android.annotation.SuppressLint("MissingPermission")
    private fun notify(c:Context,id:Int,title:String,body:String):Boolean{
        if(!canNotify(c,id))return false
        val important=channel(id)==WEIGH_CHANNEL
        val builder=NotificationCompat.Builder(c,channel(id)).setSmallIcon(R.drawable.ic_notification).setContentTitle(title).setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body)).setContentIntent(open(c)).setAutoCancel(true)
            .setCategory(NotificationCompat.CATEGORY_REMINDER).setPriority(if(important)NotificationCompat.PRIORITY_HIGH else NotificationCompat.PRIORITY_DEFAULT)
            .setVisibility(NotificationCompat.VISIBILITY_PRIVATE)
            .setPublicVersion(NotificationCompat.Builder(c,channel(id)).setSmallIcon(R.drawable.ic_notification).setContentTitle("Projeto 100").setContentText("Você tem um lembrete no aplicativo.").setContentIntent(open(c)).setVisibility(NotificationCompat.VISIBILITY_PUBLIC).build())
        NotificationManagerCompat.from(c).notify(id,builder.build());return true
    }
'''+s[b:]
s=s.replace('if(!canNotify(c) || !repo.claimNotification(id,date))','if(!canNotify(c,id) || !repo.claimNotification(id,date))')
a=s.index('class ReminderReceiver:')
s=s[:a]+'''class ReminderReceiver:BroadcastReceiver(){
    override fun onReceive(context:Context,intent:Intent){
        val result=goAsync()
        CoroutineScope(Dispatchers.IO).launch{
            try{
                val kind=intent.action?.takeIf{it.startsWith("br.projeto100.app.REMINDER.")}?.substringAfterLast('.')?.toIntOrNull()
                val scheduled=intent.getStringExtra("scheduledDate")?.let{runCatching{LocalDate.parse(it)}.getOrNull()}
                reconcileReminders(context,kind,scheduled)
            }catch(e:Exception){android.util.Log.w("Projeto100","Não foi possível processar o lembrete local")}
            finally{result.finish()}
        }
    }
}
private val reminderMutex=kotlinx.coroutines.sync.Mutex()
suspend fun reconcileReminders(c:Context,kind:Int?=null,scheduled:LocalDate?=null)=reminderMutex.withLock{
    val repo=Repository(Store.get(c));repo.initialize()
    val snapshot=repo.routineSnapshot()
    val p=Codec.profile(org.json.JSONObject(snapshot.profile.payload))
    val instant=Instant.now();val now=instant.atZone(ReminderPlan.zone);val date=now.toLocalDate()
    val measurements=snapshot.weights.map(Codec::weight).filter{it.date<=date}
    val monday=ReminderPlan.monday(date)
    val confirm=GoalPolicy.needsConfirmation(measurements)
    val done=measurements.any{it.date>=monday}&&!confirm
    val reached=GoalPolicy.reached(measurements)
    try{
        if(p.reminders&&!reached){
            val slot=if(kind==null)ReminderPlan.recovery(p,instant,reached) else kind.takeIf{ReminderPlan.validDelivery(it,scheduled,date)}
            when(slot){
                ReminderPlan.PRIMARY,ReminderPlan.BACKUP -> if(!done){
                    val early=now.toLocalTime().isBefore(LocalTime.of(p.gymHour,p.gymMinute))
                    val body=if(confirm)"Confira a leitura registrada." else if(early)"Pese-se em jejum, após ir ao banheiro e antes do treino. Referência: "+fmt(Official.weight(monday))+" kg." else "Sua avaliação de segunda ainda está pendente. Registre quando puder; não faça jejum compensatório."
                    Reminder.deliver(c,repo,slot,date,if(slot==ReminderPlan.PRIMARY)"Hora da pesagem semanal" else "Reforço · pesagem pendente",body)
                }
                ReminderPlan.DAILY -> {
                    val prep=ReminderPlan.preparation(date,done)
                    val target=ReminderPlan.nextMonday(date)
                    if(prep&&target in Official.weeks){
                        val time="%02d:%02d".format(p.reminderHour,p.reminderMinute)
                        Reminder.deliver(c,repo,slot,date,"Prepare sua pesagem de segunda","Próxima avaliação: "+target.format(java.time.format.DateTimeFormatter.ofPattern("dd/MM"))+" às "+time+". Deixe a balança preparada.")
                    }else if(!done&&monday in Official.weeks){
                        Reminder.deliver(c,repo,slot,date,"Avaliação semanal pendente","Registre quando puder. Não compense com jejum, restrição ou exercício extra.")
                    }
                }
                ReminderPlan.MONTHLY -> {
                    val month=YearMonth.from(date).minusMonths(1);val ws=measurements.filter{YearMonth.from(it.date)==month}
                    val body=if(ws.size>=2)"${ws.size} registros: ${fmt(ws.first().kg)} → ${fmt(ws.last().kg)} kg. Consulte sua evolução." else "Dados insuficientes para comparar o mês anterior."
                    Reminder.deliver(c,repo,slot,date.withDayOfMonth(1),"Relatório mensal · $month",body)
                }
            }
        }
    }finally{Reminder.schedule(c,p,reached)}
    Unit
}
'''
s=s.replace('import kotlinx.coroutines.*','import kotlinx.coroutines.*\nimport kotlinx.coroutines.sync.withLock')
s=s.replace('fun batteryRestricted(c:Context)=c.getSystemService(ActivityManager::class.java)?.isBackgroundRestricted==true','fun batteryRestricted(c:Context)=Build.VERSION.SDK_INT>=28 && c.getSystemService(ActivityManager::class.java)?.isBackgroundRestricted==true')
p.write_text(s)
p=app/"MainActivity.kt"
s=p.read_text()
a=s.index('    override fun onResume()');b=s.index('\n}',a)
s=s[:a]+'''    override fun onResume(){super.onResume();lifecycleScope.launch(Dispatchers.IO){runCatching{reconcileReminders(applicationContext)}}}
'''+s[b:]
# On confirmed save/restore, remove outstanding primary/retry notices (do not cancel future alarms).
s=s.replace('repo.save(w,old);pendingNotice=w','repo.save(w,old);if(w.date>=ReminderPlan.monday(today())){app.getSystemService(android.app.NotificationManager::class.java)?.apply{cancel(ReminderPlan.PRIMARY);cancel(ReminderPlan.BACKUP);cancel(ReminderPlan.DAILY)}};pendingNotice=w')
p.write_text(s)
p=app/"Ui.kt"
s=p.read_text()
a='Fold("Lembretes"){Row'
assert a in s
s=s.replace(a,'''Fold("Lembretes"){Small("Segunda: alarme principal + reforço após 15 min. Nos demais dias, aviso de preparação ou avaliação pendente.");Row''',1)
s=s.replace('Field("Hora do lembrete pendente",pendingHour','Field("Hora do aviso diário (0–23)",pendingHour')
a='Text("Permitir alarme exato")}}'
assert a in s
s=s.replace(a,'''Text("Permitir alarme exato")};Small(if(Reminder.batteryRestricted(c))"Execução em segundo plano restrita. Revise a bateria nos ajustes." else "Sem restrição de segundo plano detectada.");OutlinedButton(onClick={runCatching{notificationSettings.launch(Intent(Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE,c.packageName).putExtra(Settings.EXTRA_CHANNEL_ID,Reminder.WEIGH_CHANNEL))}.onFailure{error="Abra o canal Pesagem nos ajustes."}}){Text("Som e vibração da pesagem")};OutlinedButton(onClick={runCatching{notificationSettings.launch(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,Uri.parse("package:${c.packageName}")))}.onFailure{error="Abra os ajustes do aplicativo."}}){Text("Ajustes de bateria")};OutlinedButton(onClick={runCatching{Reminder.testAlert(c)}.onSuccess{ok->error=if(ok)"Alerta de teste enviado. Confira o som e a vibração." else "Ative as notificações e o canal de pesagem."}.onFailure{error="Não foi possível publicar o teste."}}){Text("Testar alerta agora")}}''',1)
s=s.replace('PREMIUM • 0.13.0','PREMIUM • 0.14.0').replace('Interface 0.13.0 Premium','Interface 0.14.0 Premium')
p.write_text(s)
p=root/"app/src/main/AndroidManifest.xml"
s=p.read_text().replace('<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />','<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />\n    <uses-permission android:name="android.permission.VIBRATE" />')
p.write_text(s)
p=root/"engine/src/test/kotlin/br/projeto100/engine/SelfTest.kt"
s=p.read_text()
a=s.index('        test("Alarmes usam fuso')
b=s.index('\n',s.index('        test("Alarmes atrasados',a))
s=s[:a]+'''        test("Alarmes usam fuso de São Paulo e horários do perfil"){val instant=java.time.Instant.parse("2026-12-06T20:00:00Z");val alarms=ReminderPlan.next(p,instant);check(alarms.first{it.id==1}.time.toInstant()==java.time.Instant.parse("2026-12-07T07:30:00Z"));check(alarms.first{it.id==5}.time.toInstant()==java.time.Instant.parse("2026-12-07T07:45:00Z"));check(alarms.first{it.id==4}.time.toLocalDate()==date.plusDays(5));val changed=ReminderPlan.next(p.copy(reminderHour=6,reminderMinute=15),instant);check(changed.first{it.id==1}.time.hour==6&&changed.first{it.id==1}.time.minute==15)}
        test("Após horário, principal da semana seguinte e reforço ainda hoje"){val alarms=ReminderPlan.next(p,java.time.Instant.parse("2026-12-07T07:31:00Z"));check(alarms.first{it.id==1}.time.toLocalDate()==date.plusDays(13));check(alarms.first{it.id==5}.time.toLocalDate()==date.plusDays(6));check(alarms.first{it.id==4}.time.toLocalDate()==date.plusDays(6))}
        test("Lembretes desativados ou objetivo alcançado não criam alarmes"){val at=java.time.Instant.parse("2026-12-06T22:00:00Z");check(ReminderPlan.next(p.copy(reminders=false),at).isEmpty());check(ReminderPlan.next(p,at,true).isEmpty());check(ReminderPlan.next(p,java.time.Instant.parse("2028-01-01T00:00:00Z")).isEmpty())}
        test("Alarmes atrasados não geram alertas de data incorreta"){val monday=Official.weeks.first();check(ReminderPlan.validDelivery(1,monday,monday));check(!ReminderPlan.validDelivery(1,monday,monday.plusDays(2)));check(!ReminderPlan.validDelivery(5,monday,monday.plusWeeks(1)));check(!ReminderPlan.validDelivery(4,monday,monday.plusDays(1)));check(!ReminderPlan.validDelivery(3,date,date.plusMonths(1)));check(!ReminderPlan.validDelivery(1,null,monday));check(!ReminderPlan.validDelivery(4,Official.end.plusDays(1),Official.end.plusDays(1)))}
        test("Recuperação de alerta após reinício no mesmo dia"){check(ReminderPlan.recovery(p,java.time.Instant.parse("2026-12-07T07:20:00Z"))==null);check(ReminderPlan.recovery(p,java.time.Instant.parse("2026-12-07T07:35:00Z"))==1);check(ReminderPlan.recovery(p,java.time.Instant.parse("2026-12-07T08:00:00Z"))==5);check(ReminderPlan.recovery(p,java.time.Instant.parse("2026-12-07T21:00:00Z"))==4)}
        test("Preparação diária distingue pendência e próxima segunda"){val monday=Official.weeks.first();check(ReminderPlan.preparation(monday.minusDays(1),false));check(!ReminderPlan.preparation(monday.plusDays(1),false));check(ReminderPlan.preparation(monday.plusDays(1),true));check(ReminderPlan.preparation(monday.plusDays(6),false))}
        test("Horário excepcional não agenda reforço no dia errado"){val alarms=ReminderPlan.next(p.copy(reminderHour=23,reminderMinute=55),java.time.Instant.parse("2026-12-06T22:00:00Z"));check(alarms.none{it.id==5});check(alarms.first{it.id==4}.time.dayOfWeek==java.time.DayOfWeek.TUESDAY)}
'''+s[b:]
p.write_text(s)
p=root/"app/src/androidTest/java/br/projeto100/app/NavigationTest.kt"
p.write_text(p.read_text().replace("PREMIUM • 0.13.0","PREMIUM • 0.14.0"))
p=root/"app/build.gradle.kts"
s=p.read_text()
assert 'versionCode = 13; versionName = "0.13.0"' in s
p.write_text(s.replace('versionCode = 13; versionName = "0.13.0"','versionCode = 14; versionName = "0.14.0"'))
p=root/"scripts/build.sh"
p.write_text(p.read_text().replace("Projeto100-0.13.0-debug.apk","Projeto100-0.14.0-debug.apk"))
print("0.14: primary, independent backup, daily slot, recovery, channel and tests")

p=root/"app/src/androidTest/java/br/projeto100/app/ReminderTest.kt"
p.write_text('''package br.projeto100.app

import android.app.NotificationManager
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.*
import org.junit.Test

class ReminderTest {
    @Test fun highPriorityChannelAndTestNotification(){
        val c=InstrumentationRegistry.getInstrumentation().targetContext
        val nm=requireNotNull(c.getSystemService(NotificationManager::class.java))
        assertTrue(Reminder.canNotify(c))
        assertEquals(NotificationManager.IMPORTANCE_HIGH,nm.getNotificationChannel(Reminder.WEIGH_CHANNEL).importance)
        assertTrue(Reminder.testAlert(c))
        assertTrue(nm.activeNotifications.any{it.id==90&&it.notification.channelId==Reminder.WEIGH_CHANNEL})
        nm.cancel(90)
    }
}
''')
p=Path("ci/smoke_v13.sh")
s=p.read_text().replace("PREMIUM • 0.13.0","PREMIUM • 0.14.0")
s=s.replace('adb shell pm clear br.projeto100.app','adb shell pm clear br.projeto100.app\nadb shell pm grant br.projeto100.app android.permission.POST_NOTIFICATIONS')
s=s.replace('br.projeto100.app.NavigationTest,br.projeto100.app.RepositoryTest','br.projeto100.app.NavigationTest,br.projeto100.app.RepositoryTest,br.projeto100.app.ReminderTest')
p.write_text(s)
