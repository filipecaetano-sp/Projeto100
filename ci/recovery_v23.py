from pathlib import Path
import re
root=Path("Projeto100")
engine=root/"engine/src/main/kotlin/br/projeto100/engine"
app=root/"app/src/main/java/br/projeto100/app"
def edit(p,a,b):
    s=p.read_text()
    assert a in s,"Missing anchor: "+a[:120]
    p.write_text(s.replace(a,b,1))
(engine/"RecoveryReview.kt").write_text('''package br.projeto100.engine
import java.time.LocalDate
object RecoveryReview {
    enum class Status { URGENT, REVIEW, STALE, INSUFFICIENT, OBSERVE }
    data class Result(val status:Status,val detail:String,val reports:Int=0,val sleep:Double?=null,val fatigue:Double?=null,val worse:Int=0)
    fun evaluate(p:Profile,input:List<Weighing>,now:LocalDate,changedOn:LocalDate?=null):Result {
        val xs=MemoryCore.normalize(input.filter{it.date<=now})
        val w=xs.lastOrNull()?:return Result(Status.INSUFFICIENT,"Sem registros de recuperação.")
        val safety=SafetyCore.evaluate(p,xs,StatisticalCore.trend(xs))
        if(safety.level==SafetyCore.Level.URGENT)return Result(Status.URGENT,SafetyCore.URGENT_MESSAGE)
        if(safety.level==SafetyCore.Level.REVIEW)return Result(Status.REVIEW,safety.messages.joinToString(" "))
        if(input.any{it.date>now}||days(w.date,now)>7)return Result(Status.STALE,"Atualize a avaliação antes de interpretar a recuperação.")
        if(!EvaluationPolicy.safetyDataKnown(p,w))return Result(Status.INSUFFICIENT,"Recuperação ou pressão não informada; não presuma tolerância ao plano.")
        val rows=mutableListOf<Weighing>()
        for(r in xs.asReversed()){
            if(r.imported||days(r.date,now)>35||(changedOn!=null&&r.date.minusDays(6)<changedOn)||!EvaluationPolicy.safetyDataKnown(p,r))continue
            if(rows.isEmpty()||days(r.date,rows.last().date)>=7)rows.add(r)
        }
        if(rows.size<3||rows.first().date!=w.date)return Result(Status.INSUFFICIENT,"São necessários três relatos independentes e atuais.",rows.size)
        val sleep=rows.map{it.sleep!!.toDouble()}.median()
        val fatigue=rows.map{it.fatigue!!.toDouble()}.median()
        val worse=rows.count{it.strength==Strength.WORSE}
        val attention=rows.count{it.sleep!!<=2||it.fatigue!!>=4||it.strength==Strength.WORSE}>=2
        return Result(if(attention)Status.REVIEW else Status.OBSERVE,if(attention)"Sinais recorrentes de recuperação insuficiente; revise descanso e tolerância com profissional." else "Relatos disponíveis para acompanhar recuperação; não constituem liberação para aumentar esforço.",rows.size,sleep,fatigue,worse)
    }
}
''')
p=app/"Ui.kt"
edit(p,'    MetabolicReviewCard(s,now)\n','    MetabolicReviewCard(s,now)\n    RecoveryReviewCard(s,now)\n')
with p.open("a") as f:
    f.write('''
@Composable private fun RecoveryReviewCard(s:UiState,now:LocalDate){
    val latest=s.weights.filter{it.date<=now}.maxByOrNull{it.date}
    val e=s.evaluation?.takeIf{it.current==latest}
    val r=remember(s.profile,s.weights,now,e){RecoveryReview.evaluate(s.profile,s.weights,now,e?.planObservation?.changedOn)}
    Fold("Diagnóstico de recuperação"){
        Small(r.detail,when(r.status){RecoveryReview.Status.URGENT->Red;RecoveryReview.Status.REVIEW->Amber;else->Lilac})
        if(r.status==RecoveryReview.Status.OBSERVE||r.sleep!=null){
            Two("Qualidade do sono (1–5)",r.sleep?.let{fmt(it,1)}?:"—","Fadiga (1–5)",r.fatigue?.let{fmt(it,1)}?:"—")
            Two("Relatos independentes",r.reports.toString(),"Queda de força percebida",r.worse.toString())
        }
        Small("Qualidade do sono não representa horas dormidas. Força percebida não mede massa muscular.")
    }
}
''')
p=root/"engine/src/test/kotlin/br/projeto100/engine/SelfTest.kt"
s=p.read_text()
i=s.index('        test("Mifflin–St Jeor: 2372 kcal/dia")')
s=s[:i]+'''        test("Recuperação: 13 regressões de segurança e qualidade dos relatos"){
            val p=Profile();val start=Official.weeks.first();val now=start.plusWeeks(4)
            val rows=(0..4).map{Weighing(start.plusWeeks(it.toLong()),142.0,sleep=4,fatigue=1,strength=Strength.STABLE,symptoms=setOf(Symptom.NONE),systolic=120,diastolic=80)}
            fun r(xs:List<Weighing>,today:LocalDate=now,changed:LocalDate?=null)=RecoveryReview.evaluate(p,xs,today,changed)
            check(r(rows).let{it.status==RecoveryReview.Status.OBSERVE&&it.reports==5&&it.sleep==4.0&&it.fatigue==1.0})
            check(r(emptyList()).status==RecoveryReview.Status.INSUFFICIENT)
            check(r(rows.takeLast(2)).status==RecoveryReview.Status.INSUFFICIENT)
            check(r(rows+rows.last().copy(date=now.plusDays(1))).status==RecoveryReview.Status.STALE)
            check(r(rows,now.plusDays(8)).status==RecoveryReview.Status.STALE)
            check(r(rows.dropLast(1)+rows.last().copy(sleep=null)).status==RecoveryReview.Status.INSUFFICIENT)
            check(r(rows.map{it.copy(imported=true)}).reports==0)
            check(r(rows,changed=rows[2].date).reports==2)
            check(r((0..20).map{rows.last().copy(date=now.minusDays(it.toLong()))}).reports==3)
            check(r(rows.dropLast(1)+rows.last().copy(symptoms=setOf(Symptom.CHEST_PAIN))).status==RecoveryReview.Status.URGENT)
            check(r(rows.dropLast(1)+rows.last().copy(fatigue=5)).status==RecoveryReview.Status.REVIEW)
            check(r(rows.dropLast(1)+rows.last().copy(strength=Strength.WORSE)).status==RecoveryReview.Status.REVIEW)
            check(r(rows.dropLast(1)+rows.last().copy(systolic=null,diastolic=null)).status==RecoveryReview.Status.INSUFFICIENT)
        }
'''+s[i:]
p.write_text(s)
p=app/"Ui.kt"
edit(p,"PREMIUM • 0.19.0","PREMIUM • 0.19.1")
p.write_text(p.read_text().replace("Interface 0.19.0 Premium","Interface 0.19.1 Premium"))
edit(root/"app/src/androidTest/java/br/projeto100/app/NavigationTest.kt","PREMIUM • 0.19.0","PREMIUM • 0.19.1")
edit(root/"app/build.gradle.kts",'versionCode = 22; versionName = "0.19.0"','versionCode = 23; versionName = "0.19.1"')
for p in (root/"scripts/build.sh",root/"scripts/build-windows.ps1"):
    s,n=re.subn(r'Projeto100-\d+\.\d+\.\d+-debug\.apk',"Projeto100-0.19.1-debug.apk",p.read_text())
    assert n>=2,"Missing output/checksum names"
    p.write_text(s)
print("0.19.1: recovery review and regression suite")
