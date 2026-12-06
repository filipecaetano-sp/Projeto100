from pathlib import Path
import re
root=Path("Projeto100")
engine=root/"engine/src/main/kotlin/br/projeto100/engine"
app=root/"app/src/main/java/br/projeto100/app"
def edit(p,a,b):
    s=p.read_text()
    assert a in s,"Missing anchor: "+a[:120]
    p.write_text(s.replace(a,b,1))
(engine/"MetabolicReview.kt").write_text('''package br.projeto100.engine

import java.time.LocalDate

/** Descriptive estimates only. No inferred deficit, prescription or new weight target. */
object MetabolicReview {
    enum class Status { SAFETY, STALE, INSUFFICIENT, ESTIMATED }
    data class Result(val status:Status,val detail:String,val resting:Double?=null,
        val restingChange:Double?=null,val expenditure:Double?=null,val low:Double?=null,
        val high:Double?=null,val reports:Int=0)
    fun evaluate(p:Profile,input:List<Weighing>,now:LocalDate,changedOn:LocalDate?=null):Result {
        val xs=MemoryCore.normalize(input.filter{it.date<=now})
        val w=xs.lastOrNull()?:return Result(Status.INSUFFICIENT,"Sem pesagem disponível.")
        val trend=StatisticalCore.trend(xs)
        val safety=SafetyCore.evaluate(p,xs,trend)
        if(safety.level!=SafetyCore.Level.NORMAL)return Result(Status.SAFETY,if(safety.level==SafetyCore.Level.URGENT)SafetyCore.URGENT_MESSAGE else "Priorize recuperação e avaliação profissional.")
        if(input.any{it.date>now}||days(w.date,now)>7)return Result(Status.STALE,"Atualize a pesagem antes de interpretar estimativas.")
        if(w.date in trend.outliers||GoalPolicy.needsConfirmation(xs,trend))return Result(Status.INSUFFICIENT,"Confirme a pesagem antes de interpretar estimativas.")
        val resting=MetabolicCore.resting(p,w.kg,w.date)
        // Same age/profile on both sides: isolates the formula's mass term, not measured adaptation.
        val change=resting-MetabolicCore.resting(p,Official.original,w.date)
        val eligible=xs.filter{!it.imported&&it.date>=Official.start&&days(it.date,now)<=35&&
            (changedOn==null||!it.date.minusDays(6).isBefore(changedOn))&&it.date !in trend.outliers&&
            DynamicEnergy.complete(it)&&it.dailyActivity!=null&&EvaluationPolicy.safetyDataKnown(p,it)&&
            SafetyCore.evaluate(p,it,StatisticalCore.trend(listOf(it))).level==SafetyCore.Level.NORMAL}
        val reports=mutableListOf<Weighing>()
        for(r in eligible.asReversed())if(reports.isEmpty()||days(r.date,reports.last().date)>=7)reports.add(r)
        if(reports.size<3||reports.firstOrNull()?.date!=w.date)return Result(Status.INSUFFICIENT,"Repouso estimado pela fórmula; gasto total requer três relatos recentes e independentes com atividade informada.",resting,change,reports=reports.size)
        val m=MetabolicCore.estimate(p,w)
        return Result(Status.ESTIMATED,"Faixa de sensibilidade do modelo, não intervalo clínico nem medição. A mudança de repouso representa apenas a diferença de massa na fórmula; não comprova adaptação metabólica.",resting,change,m.expenditure,m.low,m.high,reports.size)
    }
}
''')
p=app/"Ui.kt"
edit(p,'    ActivityReviewCard(s,now)\n','    ActivityReviewCard(s,now)\n    MetabolicReviewCard(s,now)\n')
with p.open("a") as f:
    f.write('''
@Composable private fun MetabolicReviewCard(s:UiState,now:LocalDate){
    val latest=s.weights.filter{it.date<=now}.maxByOrNull{it.date}
    val evaluation=s.evaluation?.takeIf{it.current==latest}
    val r=remember(s.profile,s.weights,now,evaluation){
        if(evaluation==null)null else MetabolicReview.evaluate(s.profile,s.weights,now,evaluation.planObservation?.changedOn)
    }
    Fold("Diagnóstico metabólico"){
        if(r==null)Small("Aguardando avaliação atualizada.")
        else {
            Small(r.detail,if(r.status==MetabolicReview.Status.SAFETY)Amber else Lilac)
            r.resting?.let{resting->
                Two("Repouso estimado",fmt(resting,0)+" kcal/dia","Diferença estimada desde 155 kg",r.restingChange?.let{fmt(it,0)+" kcal/dia"}?:"—")
                Small("A diferença usa a mesma idade e perfil, isolando somente o efeito do peso na fórmula.")
            }
            r.expenditure?.let{expenditure->
                Two("Gasto diário estimado",fmt(expenditure,0)+" kcal/dia","Faixa de sensibilidade",(r.low?.let{fmt(it,0)}?:"—")+" a "+(r.high?.let{fmt(it,0)}?:"—"))
            }
            Small("Relatos independentes: "+r.reports)
            Small("Estimativas não são metas de ingestão nem comprovam redução do metabolismo.")
        }
    }
}
''')
p=root/"engine/src/test/kotlin/br/projeto100/engine/SelfTest.kt"
s=p.read_text()
i=s.index('        test("Mifflin–St Jeor: 2372 kcal/dia")')
s=s[:i]+'''        test("Metabolismo: 12 regressões de estimativa e evidência"){
            val p=Profile();val start=Official.weeks.first();val now=start.plusWeeks(4)
            val rows=(0..4).map{Weighing(start.plusWeeks(it.toLong()),142.0,fasting=true,calories=2000.0,strengthDays=5,strengthMinutes=40,cardioDays=5,cardioMinutes=60,sleep=4,fatigue=1,strength=Strength.STABLE,symptoms=setOf(Symptom.NONE),systolic=120,diastolic=80,dailyActivity=2)}
            fun r(xs:List<Weighing>,today:LocalDate=now,changed:LocalDate?=null)=MetabolicReview.evaluate(p,xs,today,changed)
            val a=r(rows);check(a.status==MetabolicReview.Status.ESTIMATED&&a.reports==5&&a.restingChange==-130.0&&a.low!!<a.expenditure!!&&a.expenditure<a.high!!)
            check(r(emptyList()).status==MetabolicReview.Status.INSUFFICIENT)
            check(r(rows.takeLast(1)).expenditure==null)
            check(r(rows.map{it.copy(dailyActivity=null)}).expenditure==null)
            check(r(rows.map{it.copy(imported=true)}).reports==0)
            check(r(rows+rows.last().copy(date=now.plusDays(1))).status==MetabolicReview.Status.STALE)
            check(r(rows,now.plusDays(8)).status==MetabolicReview.Status.STALE)
            check(r(rows,changed=rows[2].date).reports==2)
            check(r(rows.dropLast(1)+rows.last().copy(calories=null)).expenditure==null)
            check(r(rows.dropLast(1)+rows.last().copy(symptoms=setOf(Symptom.CHEST_PAIN))).status==MetabolicReview.Status.SAFETY)
            check(r((0..20).map{rows.last().copy(date=now.minusDays(it.toLong()))}).reports==3)
            check(r(rows.map{it.copy(protein=600.0)}).status!=MetabolicReview.Status.ESTIMATED)
        }
'''+s[i:]
p.write_text(s)
p=app/"Ui.kt"
edit(p,"PREMIUM • 0.18.1","PREMIUM • 0.19.0")
p.write_text(p.read_text().replace("Interface 0.18.1 Premium","Interface 0.19.0 Premium"))
edit(root/"app/src/androidTest/java/br/projeto100/app/NavigationTest.kt","PREMIUM • 0.18.1","PREMIUM • 0.19.0")
edit(root/"app/build.gradle.kts",'versionCode = 21; versionName = "0.18.1"','versionCode = 22; versionName = "0.19.0"')
for p in (root/"scripts/build.sh",root/"scripts/build-windows.ps1"):
    s,n=re.subn(r'Projeto100-\d+\.\d+\.\d+-debug\.apk',"Projeto100-0.19.0-debug.apk",p.read_text())
    assert n>=2,"Missing output/checksum names"
    p.write_text(s)
print("0.19.0: metabolic review; 12 engine-level regression scenarios exercised locally")
