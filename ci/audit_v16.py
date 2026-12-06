from pathlib import Path
root=Path("Projeto100")
engine=root/"engine/src/main/kotlin/br/projeto100/engine"
app=root/"app/src/main/java/br/projeto100/app"
def edit(path,fn):
    before=path.read_text()
    after=fn(before)
    assert before!=after,str(path)+" unchanged"
    path.write_text(after)
def rep(s,a,b):
    assert a in s,"Missing anchor: "+a[:120]
    return s.replace(a,b,1)

# The earlier 28 August row was an unverified automated import, not a second confirmed measurement.
# Keep the official original reference and archive the removed synthetic row; preserve user edits.
def model(s):
    return rep(s,'''    // Weight reported in conversation on 28 August; measurement conditions unknown.
    val reportDate:LocalDate = LocalDate.parse("2026-08-28")
    val weights = """2026-08-28 155.0
2026-08-30 155.0''','''    // Legacy import identifier, NOT a confirmed weighing.
    val reportDate:LocalDate = LocalDate.parse("2026-08-28")
    val weights = """2026-08-30 155.0''')
edit(engine/"Models.kt",model)

def storage(s):
    s=rep(s,'val marker="history_import_v13";val markerDate=Seed.reportDate.toString()','val marker="history_verified_v16";val markerDate=Official.origin.toString()')
    s=rep(s,'        val existing=dao.weights().map{LocalDate.parse(it.date)}.toSet()','        val rows=dao.weights()')
    s=rep(s,'        val additions=Seed.missingHistory(existing,edited,profile,today())','''        // Only remove the exact automatically imported row from the v13-v15 migration.
        // A manually changed or separately supplied measurement is retained.
        val legacy=rows.firstOrNull{it.date==Seed.reportDate.toString()}
        val synthetic=Weighing(Seed.reportDate,155.0,imported=true)
        val oldMarker=dao.auditCount("history_import_v13",Seed.reportDate.toString())>0
        val remove=legacy!=null && oldMarker && Seed.reportDate !in edited &&
            runCatching{Codec.weight(legacy)==synthetic}.getOrDefault(false)
        if(remove && legacy!=null){
            dao.append(AuditRow(date=today().toString(),kind="history_unverified_archived",payload=legacy.payload))
            dao.deleteWeight(legacy.date)
        }
        val existing=dao.weights().map{LocalDate.parse(it.date)}.toSet()
        val additions=Seed.missingHistory(existing,edited,profile,today())''')
    s=rep(s,'''        if(additions.isNotEmpty()){
            val cutoff=additions.first().date.toString()''','''        if(remove||additions.isNotEmpty()){
            val cutoff=(listOfNotNull(if(remove)Seed.reportDate else null,additions.firstOrNull()?.date).minOrNull()!!).toString()''')
    # Ignore malformed unrelated audit data during migration; backup validation already validates profile rows.
    s=rep(s,'''            val payload=JSONObject(row.payload)
            listOfNotNull(payload.optJSONObject("old"),payload.optJSONObject("new")).mapNotNull{value->runCatching{LocalDate.parse(value.optString("date"))}.getOrNull()}''','''            runCatching{
                val payload=JSONObject(row.payload)
                listOfNotNull(payload.optJSONObject("old"),payload.optJSONObject("new")).mapNotNull{value->runCatching{LocalDate.parse(value.optString("date"))}.getOrNull()}
            }.getOrDefault(emptyList())''')
    return s
edit(app/"Storage.kt",storage)

# Reminder slots: exact primary and independent inexact backup. Do not accidentally cancel a queued
# same-day broadcast while the evaluation observer refreshes. Recover missed monthly slot on day 1.
def plan(s):
    s=rep(s,'    fun preparation(date:LocalDate,done:Boolean)', '''    fun monthlyRecovery(p:Profile,instant:Instant,goalReached:Boolean=false):Boolean{
        val now=instant.atZone(zone)
        return p.reminders&&!goalReached&&now.dayOfMonth==1&&now.toLocalDate()<=Official.end.plusMonths(1)&&
            !now.toLocalTime().isBefore(LocalTime.of(p.monthlyHour,0))
    }
    fun preparation(date:LocalDate,done:Boolean)''')
    # A Monday evening slot before or equal to a late configured alarm should be moved,
    # not cause all daily reminders to skip Monday even when primary has already fired.
    return s
edit(engine/"ReminderPlan.kt",plan)
def reminder(s):
    # Use date-specific PendingIntent identities so scheduling a new week cannot rewrite
    # the extras of a broadcast already queued by Android.
    s=rep(s,'Intent(c,ReminderReceiver::class.java).setAction("br.projeto100.app.REMINDER.$id").apply{if(date!=null)putExtra("scheduledDate",date.toString())}',
        'Intent(c,ReminderReceiver::class.java).setAction("br.projeto100.app.REMINDER.$id").apply{if(date!=null){data=android.net.Uri.parse("projeto100://reminder/$id/$date");putExtra("scheduledDate",date.toString())}}')
    s=rep(s,'''        val alarms=ReminderPlan.next(p,Instant.now(),goalReached)
        (1..5).filter{id->alarms.none{it.id==id}}.forEach{am.cancel(pending(c,it))}
        alarms.forEach{set(c,it.id,it.time)}''','''        val instant=Instant.now();val date=instant.atZone(ReminderPlan.zone).toLocalDate()
        val alarms=ReminderPlan.next(p,instant,goalReached)
        val prefs=c.getSharedPreferences("reminder_slots",Context.MODE_PRIVATE)
        val change=prefs.edit()
        for(id in 1..5){
            // Remove pre-v16 legacy alarms, whose identity lacked a date.
            am.cancel(pending(c,id))
            val old=prefs.getString("date_$id",null)?.let{runCatching{LocalDate.parse(it)}.getOrNull()}
            val next=alarms.firstOrNull{it.id==id}
            val nextDate=next?.time?.toLocalDate()
            val oldAt=prefs.getLong("at_$id",0L)
            if(old!=null&&old!=nextDate){
                val queuedToday=old==date&&oldAt<=instant.toEpochMilli()&&p.reminders&&!goalReached
                if(!queuedToday)am.cancel(pending(c,id,old))
            }
            if(next!=null){
                set(c,id,next.time)
                change.putString("date_$id",nextDate.toString()).putLong("at_$id",next.time.toInstant().toEpochMilli())
            }else change.remove("date_$id").remove("at_$id")
        }
        change.apply()''')
    # Recover the monthly report independently of a daily/weekly alarm, including after restart.
    a='''            when(slot){'''
    s=rep(s,a,'''            if(slot!=ReminderPlan.MONTHLY && ReminderPlan.monthlyRecovery(p,instant,reached)){
                val month=YearMonth.from(date).minusMonths(1)
                val ws=measurements.filter{YearMonth.from(it.date)==month}
                val body=if(ws.size>=2)"${ws.size} registros: ${fmt(ws.first().kg)} → ${fmt(ws.last().kg)} kg. Consulte sua evolução." else "Dados insuficientes para comparar o mês anterior."
                Reminder.deliver(c,repo,ReminderPlan.MONTHLY,date.withDayOfMonth(1),"Relatório mensal · $month",body)
            }
            when(slot){''')
    # If Android delivers an old alarm after a date change, reconcile today's due slot instead of silently discarding it.
    s=rep(s,'val slot=if(kind==null)ReminderPlan.recovery(p,instant,reached) else kind.takeIf{ReminderPlan.validDelivery(it,scheduled,date)}','val slot=kind?.takeIf{ReminderPlan.validDelivery(it,scheduled,date)}?:ReminderPlan.recovery(p,instant,reached)')
    # Validate scheduled time too: clock change or changed preferences must not send early instructions.
    s=rep(s,'val slot=kind?.takeIf{ReminderPlan.validDelivery(it,scheduled,date)}?:ReminderPlan.recovery(p,instant,reached)','''val due=when(kind){
                ReminderPlan.PRIMARY -> !now.isBefore(ReminderPlan.primaryTime(p,date))
                ReminderPlan.BACKUP -> !now.isBefore(ReminderPlan.backupTime(p,date))
                ReminderPlan.DAILY -> !now.toLocalTime().isBefore(LocalTime.of(p.pendingHour,0))
                ReminderPlan.MONTHLY -> !now.toLocalTime().isBefore(LocalTime.of(p.monthlyHour,0))
                else -> false
            }
            val slot=kind?.takeIf{due&&ReminderPlan.validDelivery(it,scheduled,date)}?:ReminderPlan.recovery(p,instant,reached)''')
    # Inexact alarm is deliberately independent of permission revocation for the exact alarm.
    # Fallback to a distinct everyday recovery path on app resume and observer completion.
    return s
edit(app/"Reminder.kt",reminder)
def activity(s):
    s=rep(s,'runCatching{Reminder.schedule(app,profile,GoalPolicy.reached(weights,e.trend))}','runCatching{withContext(Dispatchers.IO){reconcileReminders(app)}}')
    s=rep(s,'runCatching{Reminder.schedule(getApplication(),p,GoalPolicy.reached(repo.dao.weights().map(Codec::weight)))}','runCatching{withContext(Dispatchers.IO){reconcileReminders(app)}}')
    # Hide old notices after a confirmed weighing only, not after a suspicious target crossing.
    s=rep(s,'if(w.date>=ReminderPlan.monday(today()))','if(w.date>=ReminderPlan.monday(today())&&!GoalPolicy.needsConfirmation(repo.dao.weights().map(Codec::weight)))')
    return s
edit(app/"MainActivity.kt",activity)

# Analytical corrections: use local interval trend, not historical model selection for report;
# three weekly points over 14 days are sufficient for a descriptive rate, never a diagnosis.
def insights(s):
    s=rep(s,'if(!unusual&&support(ws,14))rate(ws) else null','if(!unusual&&support(ws,14,3))rate(ws) else null')
    s=rep(s,'val t=if(ws.size>=4&&span>=14)StatisticalCore.trend(ws) else null','val t=if(ws.size>=3&&span>=14)StatisticalCore.trend(ws) else null')
    # Check safety before stale-data classification. Never use an uncertain crossing for progress.
    s=rep(s,'''        if(days(last.date,now)>7)return result(Signal.INSUFFICIENT,"Dados desatualizados","Atualize a pesagem antes de interpretar a tendência.")''','''        if(SafetyCore.hasAcuteRisk(last))return result(Signal.UNUSUAL,"Registro de saúde a conferir","Priorize segurança antes de interpretar a tendência.")
        if(days(last.date,now)>7)return result(Signal.INSUFFICIENT,"Dados desatualizados","Atualize a pesagem antes de interpretar a tendência.")''')
    s=rep(s,'''        if(SafetyCore.hasAcuteRisk(w)||valid?.safety?.level==SafetyCore.Level.REVIEW)
            return Action("Cuide da recuperação",valid?.safety?.messages?.firstOrNull()?:"Confira a leitura e procure avaliação profissional antes de intensificar.",attention=true)''','''        // Preserve previous unresolved safety alerts even while an evaluation is being recalculated.
        val previousUrgent=xs.lastOrNull{SafetyCore.hasUrgentSymptoms(it.symptoms)}
        val unresolved=previousUrgent!=null&&xs.none{it.date>previousUrgent.date&&it.medicalReviewConfirmed&&it.symptoms==setOf(Symptom.NONE)}
        val previousSevere=xs.lastOrNull{(it.systolic?:0)>=180||(it.diastolic?:0)>=120}
        val unresolvedPressure=previousSevere!=null&&xs.none{it.date>previousSevere.date&&it.medicalReviewConfirmed&&it.symptoms==setOf(Symptom.NONE)&&it.systolic in 90..159&&it.diastolic in 60..99}
        if(SafetyCore.hasAcuteRisk(w)||unresolved||unresolvedPressure||valid?.safety?.level==SafetyCore.Level.REVIEW)
            return Action("Cuide da recuperação",valid?.safety?.messages?.firstOrNull()?:"Há um registro de saúde que exige atenção. Procure avaliação profissional antes de intensificar.",attention=true)''')
    # Nullable pressure checks must not depend on implicit nullable membership.
    s=s.replace('it.systolic in 90..159&&it.diastolic in 60..99','(it.systolic?:0) in 90..159&&(it.diastolic?:0) in 60..99')
    s=rep(s,'if(signal.signal==Signal.PLATEAU||signal.signal==Signal.SLOWING)','if(signal.signal==Signal.PLATEAU||signal.signal==Signal.SLOWING||signal.signal==Signal.GAIN)')
    return s
edit(engine/"ProgressInsights.kt",insights)
def ui(s):
    s=rep(s,'val earlier=s.weights.firstOrNull{it.date==Seed.reportDate}','val earlier=s.weights.firstOrNull{it.date==Official.origin}')
    s=rep(s,'Small(if(earlier!=null)"Peso informado • ${earlier.date.br()}" else "Referência de início • ${Official.origin.br()}",Lilac)','Small(if(earlier!=null)"Peso inicial • ${earlier.date.br()}" else "Referência de início • ${Official.origin.br()}",Lilac)')
    s=rep(s,'''                if(original!=null)Small("Registro de 30/08: ${kg(original.kg)}")
                else Small("Referência de 30/08: 155,0 kg • registro ausente",Amber)''','''                if(original==null)Small("Referência de 30/08: 155,0 kg • registro ausente",Amber)
                else if(original.kg!=Official.original)Small("Registro editado • referência oficial: 155,0 kg.")''')
    s=rep(s,'if(w.imported&&w.date==Seed.reportDate)"Peso informado em conversa · condições desconhecidas" else if(w.imported)','if(w.imported&&w.date==Seed.reportDate)"Registro antigo · origem não confirmada" else if(w.imported)')
    s=rep(s,'} else Small("Todos os marcos foram registrados; acompanhe a manutenção.")','''} else Small(if(GoalPolicy.reached(s.weights.filter{it.date<=now}))"Todos os marcos registrados. Acompanhe a manutenção." else "Marcos históricos concluídos; peso atual acima da meta. Acompanhe a estratégia.")''')
    # Avoid two competing recommendations; the technical strategy panel is still available.
    s=rep(s,'Panel("Resumo"){Two("Ritmo / semana"','Fold("Resumo técnico"){Two("Ritmo / semana"')
    s=s.replace('PREMIUM • 0.15.0','PREMIUM • 0.16.0').replace('Interface 0.15.0 Premium','Interface 0.16.0 Premium')
    return s
edit(app/"Ui.kt",ui)

# Replace tests that relied on the unverified imported record; exercise both clean and legacy histories.
p=root/"engine/src/test/kotlin/br/projeto100/engine/SelfTest.kt"
s=p.read_text().replace("Histórico real: 21 registros","Histórico real: 20 registros").replace("seed.size==21","seed.size==20").replace("seed.map{it.date}.distinct().size==21","seed.map{it.date}.distinct().size==20").replace("3.0*7/32","3.0*7/30")
a=s.index('        test("Recuperação de histórico é idempotente')
b=s.index('\n',a)
s=s[:a]+'''        test("Histórico verificado preserva referência e não reinventa 28/08"){check(seed.first().date==Official.origin);check(seed.first().kg==155.0);check(seed.none{it.date==Seed.reportDate});val existing=seed.drop(1).map{it.date}.toSet();check(Seed.missingHistory(existing,emptySet(),p,date).single().date==Official.origin);check(Seed.missingHistory(existing+Official.origin,emptySet(),p,date).isEmpty());check(Seed.missingHistory(existing,setOf(Official.origin),p,date).isEmpty())}
        test("Relatório mensal aceita três pesagens semanais distribuídas"){val start=LocalDate.parse("2026-11-01");val xs=(0..2).map{Weighing(start.plusWeeks(it.toLong()),145.0-it)};val m=ProgressInsights.months(xs,start.plusWeeks(2)).single();close(m.weeklyLoss!!,1.0)}
        test("Recupera relatório mensal independentemente do alerta diário"){check(ReminderPlan.monthlyRecovery(p,java.time.Instant.parse("2027-02-01T22:00:00Z")));check(!ReminderPlan.monthlyRecovery(p,java.time.Instant.parse("2027-02-02T22:00:00Z")));check(!ReminderPlan.monthlyRecovery(p.copy(reminders=false),java.time.Instant.parse("2027-02-01T22:00:00Z")))}
        test("Segurança não desaparece enquanto o motor recalcula"){val xs=listOf(Weighing(date.minusDays(7),143.0,symptoms=setOf(Symptom.CHEST_PAIN)),Weighing(date,142.2));check(ProgressInsights.action(xs,date,null,ProgressInsights.signal(xs,date)).attention)}
'''+s[b:]
p.write_text(s)
p=root/"app/src/androidTest/java/br/projeto100/app/RepositoryTest.kt"
s=p.read_text().replace("assertEquals(21,repo.dao.weights().size)","assertEquals(20,repo.dao.weights().size)")
a=s.index('    @Test fun recoveredHistoryMergesOnOldBackupWithoutOverwrite()')
b=s.index('    @Test fun codecPreservesNulls()',a)
s=s[:a]+'''    @Test fun verifiedHistoryRepairsOldBackupWithoutOverwrite()=runBlocking{
        val db=Room.inMemoryDatabaseBuilder(InstrumentationRegistry.getInstrumentation().targetContext,Store::class.java).build()
        try{
            val repo=Repository(db);repo.initialize()
            val old=org.json.JSONObject(repo.backup())
            val weights=old.getJSONArray("weights");val audit=old.getJSONArray("audit")
            weights.put(Codec.weight(Weighing(Seed.reportDate,155.0,imported=true)))
            old.put("audit",org.json.JSONArray((0 until audit.length()).map{audit.getJSONObject(it)}.filter{it.getString("kind")!="history_verified_v16"}).put(org.json.JSONObject().put("date",Seed.reportDate.toString()).put("kind","history_import_v13").put("payload","{}")))
            repo.restore(old.toString());repo.initialize()
            assertEquals(20,repo.dao.weights().size)
            assertEquals(Official.origin.toString(),repo.dao.weights().first().date)
            assertEquals(155.0,repo.dao.weights().first().kg,0.001)
            assertTrue(repo.dao.audit().any{it.kind=="history_unverified_archived"})
            val userBackup=org.json.JSONObject(old.toString())
            val userWeights=userBackup.getJSONArray("weights")
            for(i in 0 until userWeights.length()){
                val item=userWeights.getJSONObject(i)
                if(item.getString("date")==Seed.reportDate.toString())item.put("kg",154.8).put("imported",false)
            }
            repo.restore(userBackup.toString())
            assertEquals(21,repo.dao.weights().size)
            assertEquals(154.8,repo.dao.weights().first().kg,0.001)
            repo.restore(old.toString())
            val edited=Codec.weight(repo.dao.weights().first()).copy(kg=154.9)
            repo.save(edited,edited.date);repo.initialize();assertEquals(154.9,repo.dao.weights().first().kg,0.001)
        }finally{db.close()}
    }
'''+s[b:]
p.write_text(s)
p=root/"app/src/androidTest/java/br/projeto100/app/NavigationTest.kt"
s=p.read_text().replace("PREMIUM • 0.15.0","PREMIUM • 0.16.0").replace("Peso informado • 28/08/2026","Peso inicial • 30/08/2026").replace('        compose.onNodeWithText("Registro de 30/08: 155,0 kg").assertExists()\n','')
p.write_text(s)
edit(root/"app/build.gradle.kts",lambda s:rep(s,'versionCode = 15; versionName = "0.15.0"','versionCode = 16; versionName = "0.16.0"'))
edit(root/"scripts/build.sh",lambda s:s.replace("Projeto100-0.15.0-debug.apk","Projeto100-0.16.0-debug.apk"))
edit(Path("ci/smoke_v13.sh"),lambda s:s.replace("PREMIUM • 0.15.0","PREMIUM • 0.16.0").replace("br.projeto100.app.ReminderTest br.projeto100.app.test/","br.projeto100.app.ReminderTest,br.projeto100.app.ReplayTest br.projeto100.app.test/"))
print("0.16: verified history migration, independent notification recovery, weekly rate and safety regressions")
