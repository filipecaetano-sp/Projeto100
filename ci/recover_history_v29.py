from pathlib import Path
import re
root=Path("Projeto100")
app=root/"app/src/main/java/br/projeto100/app"
tests=root/"app/src/androidTest/java/br/projeto100/app"

def replace(s,a,b):
    assert a in s, "Missing anchor: "+a[:140]
    return s.replace(a,b,1)

# A separate, versioned migration keeps the original historical baseline and
# old forecast fixtures intact. It also repairs an older restored backup.
p=app/"Storage.kt"
s=p.read_text()
s=replace(s,"class Repository(private val db:Store){",
    "class Repository(private val db:Store,private val recoveryToday:()->LocalDate=::today){")
assert s.count("importMissingHistory()")==3, "Unexpected history import call sites"
s=replace(s,";importMissingHistory()}}",";importMissingHistory();recoverDecember07()}}")
s=replace(s,"        importMissingHistory();Unit}}","        importMissingHistory();recoverDecember07();Unit}}")
anchor="    suspend fun save(w:Weighing,old:LocalDate?)"
s=replace(s,anchor,'''    // Confirmed by the user; dates of other measurements and user corrections are never changed.
    private suspend fun recoverDecember07(){
        val date=LocalDate.parse("2026-12-07")
        val key=date.toString()
        val marker="history_recovery_v29"
        if(date>recoveryToday()||dao.auditCount(marker,key)>0)return
        val profile=Codec.profile(JSONObject(requireNotNull(dao.profile()).payload))
        if(profile.age(date)<18)return
        val exists=dao.weights().any{it.date==key}
        val edited=dao.audit().filter{it.kind=="weight"}.any{row->
            runCatching{
                val payload=JSONObject(row.payload)
                listOfNotNull(payload.optJSONObject("old"),payload.optJSONObject("new")).any{it.optString("date")==key}
            }.getOrDefault(false)
        }
        val added=!exists&&!edited
        if(added){
            val w=Weighing(date,143.1,imported=true)
            dao.evaluations().filter{it.date>=key&&!JSONObject(it.payload).optBoolean("reconstructed")}.forEach{archive(it)}
            dao.seed(listOf(Codec.row(w)))
            dao.invalidate(key)
        }
        dao.append(AuditRow(date=key,kind=marker,payload=JSONObject().put("added",added).toString()))
    }
'''+anchor)
p.write_text(s)

# Keep the old fixture-dependent tests tied to the original cutoff.
# The additional tests below deliberately exercise the new migration with an explicit clock.
for p in tests.glob("*.kt"):
    if p.name in ("RepositoryTest.kt","ReplayTest.kt"):
        s=p.read_text()
        s=s.replace("Repository(db)",'Repository(db){java.time.LocalDate.parse("2026-12-01")}')
        p.write_text(s)
p=tests/"RepositoryTest.kt"
s=p.read_text()
anchor="    @Test fun codecPreservesNulls()"
s=replace(s,anchor,'''    @Test fun december07RecoveryIsIdempotentAndBackupSafe()=runBlocking{
        val db=Room.inMemoryDatabaseBuilder(InstrumentationRegistry.getInstrumentation().targetContext,Store::class.java).build()
        try{
            val date=LocalDate.parse("2026-12-07")
            val key=date.toString()
            val original=Repository(db){date.minusDays(1)}
            original.initialize()
            assertFalse(original.dao.weights().any{it.date==key})
            val oldBackup=original.backup()
            val before=original.dao.weights()
            val upgraded=Repository(db){date.plusDays(2)}
            upgraded.initialize();upgraded.initialize()
            val recovered=upgraded.dao.weights()
            assertEquals(before,recovered.filter{it.date!=key})
            assertEquals(1,recovered.count{it.date==key})
            assertEquals(143.1,recovered.single{it.date==key}.kg,0.001)
            assertTrue(Codec.weight(recovered.single{it.date==key}).imported)
            assertEquals(1,upgraded.dao.auditCount("history_recovery_v29",key))
            // An older backup without the migration marker is repaired too.
            upgraded.restore(oldBackup);upgraded.initialize()
            assertEquals(143.1,upgraded.dao.weights().single{it.date==key}.kg,0.001)
            // A manually corrected weight must win, even if restoring a backup without marker.
            val corrected=Weighing(date,143.2)
            upgraded.save(corrected,date)
            val backup=org.json.JSONObject(upgraded.backup())
            val audit=backup.getJSONArray("audit")
            backup.put("audit",org.json.JSONArray((0 until audit.length()).map{audit.getJSONObject(it)}.filter{it.getString("kind")!="history_recovery_v29"}))
            upgraded.restore(backup.toString());upgraded.initialize()
            assertEquals(corrected,Codec.weight(upgraded.dao.weights().single{it.date==key}))
            // A deliberately moved record must not reappear on its old date.
            upgraded.save(corrected.copy(date=date.minusDays(1)),date)
            val moved=org.json.JSONObject(upgraded.backup())
            val movedAudit=moved.getJSONArray("audit")
            moved.put("audit",org.json.JSONArray((0 until movedAudit.length()).map{movedAudit.getJSONObject(it)}.filter{it.getString("kind")!="history_recovery_v29"}))
            upgraded.restore(moved.toString());upgraded.initialize()
            assertFalse(upgraded.dao.weights().any{it.date==key})
            assertEquals(143.2,upgraded.dao.weights().single{it.date==date.minusDays(1).toString()}.kg,0.001)
        }finally{db.close()}
    }
'''+anchor)
p.write_text(s)
p=app/"Ui.kt"
s=p.read_text()
s=replace(s,'Small("Projeto 100 · 0.23.0 · offline")','Small("Projeto 100 · 0.23.1 · offline")')
p.write_text(s)
p=root/"app/build.gradle.kts"
p.write_text(replace(p.read_text(),'versionCode = 28; versionName = "0.23.0"','versionCode = 29; versionName = "0.23.1"'))
for p in (root/"scripts/build.sh",root/"scripts/build-windows.ps1"):
    s,n=re.subn(r'Projeto100-0\.23\.0-debug\.apk',"Projeto100-0.23.1-debug.apk",p.read_text())
    assert n>0
    p.write_text(s)
print("0.23.1: confirmed historical weighing recovered once; existing edits preserved")
