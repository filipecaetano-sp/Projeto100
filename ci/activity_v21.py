from pathlib import Path
root=Path("Projeto100")
engine=root/"engine/src/main/kotlin/br/projeto100/engine"
app=root/"app/src/main/java/br/projeto100/app"
def edit(p,a,b):
    s=p.read_text()
    assert a in s,"Missing anchor: "+a[:120]
    p.write_text(s.replace(a,b,1))
(engine/"ActivityReview.kt").write_text('''package br.projeto100.engine

import java.time.LocalDate

/** Review of independent weekly activity reports; never a prescription. */
object ActivityReview {
    enum class Status { SAFETY, STALE, INSUFFICIENT, REVIEW, OBSERVE }
    data class Volume(val plan:Int,val count:Int,val median:Double?,val below:Int,val above:Int)
    data class Result(val status:Status,val detail:String,val cardio:Volume,val strength:Volume,val activity:Int?)
    private fun volume(d:Int?,m:Int?):Double?=when{
        d==null||d !in 0..7->null
        d==0&&(m==null||m==0)->0.0
        d>0&&m!=null&&m in 1..360->(d*m).toDouble()
        else->null
    }
    fun evaluate(p:Profile,input:List<Weighing>,now:LocalDate,changedOn:LocalDate?=null):Result{
        val cp=p.cardioDays*p.cardioMinutes;val sp=p.strengthDays*p.strengthMinutes
        val xs=MemoryCore.normalize(input.filter{it.date<=now})
        fun empty(status:Status,detail:String)=Result(status,detail,Volume(cp,0,null,0,0),Volume(sp,0,null,0,0),null)
        val w=xs.lastOrNull()?:return empty(Status.INSUFFICIENT,"Sem registros de atividade.")
        val safety=SafetyCore.evaluate(p,xs,StatisticalCore.trend(xs))
        if(safety.level!=SafetyCore.Level.NORMAL)return empty(Status.SAFETY,if(safety.level==SafetyCore.Level.URGENT)SafetyCore.URGENT_MESSAGE else "Priorize recuperação e avaliação individual antes de mudar a carga.")
        if(input.any{it.date>now}||days(w.date,now)>7)return empty(Status.STALE,"Atualize os registros antes de comparar a rotina.")
        val eligible=xs.filter{!it.imported&&days(it.date,now)<=35&&(changedOn==null||!it.date.minusDays(6).isBefore(changedOn))&&EvaluationPolicy.safetyDataKnown(p,it)&&SafetyCore.evaluate(p,it,StatisticalCore.trend(listOf(it))).level==SafetyCore.Level.NORMAL}
        fun independent(rows:List<Weighing>):List<Weighing>{
            val selected=mutableListOf<Weighing>()
            for(r in rows.asReversed())if(selected.isEmpty()||days(r.date,selected.last().date)>=7)selected.add(r)
            return selected
        }
        fun summarize(plan:Int,read:(Weighing)->Double?):Volume{
            val rows=independent(eligible.filter{read(it)!=null});val v=rows.mapNotNull(read)
            if(v.size<3||days(rows.first().date,w.date)>7)return Volume(plan,v.size,null,0,0)
            return Volume(plan,v.size,v.median(),v.count{it<plan-30},v.count{it>plan+30})
        }
        val c=summarize(cp){volume(it.cardioDays,it.cardioMinutes)};val s=summarize(sp){volume(it.strengthDays,it.strengthMinutes)}
        val a=eligible.lastOrNull{it.dailyActivity!=null&&days(it.date,w.date)<=7}?.dailyActivity
        val status=when{listOf(c,s).any{it.below>=3||it.above>=3}->Status.REVIEW;c.median==null||s.median==null->Status.INSUFFICIENT;else->Status.OBSERVE}
        val detail=when(status){
            Status.REVIEW->"Diferença recorrente entre plano e relatos. Revise a rotina e recuperação, sem compensar minutos perdidos."
            Status.INSUFFICIENT->"São necessários três relatos independentes e recentes por modalidade. Dados ausentes não significam zero treino."
            else->"Sem diferença recorrente demonstrada. Minutos registrados não medem intensidade nem gasto energético."
        }
        return Result(status,detail,c,s,a)
    }
}
''')
p=app/"Ui.kt"
edit(p,'    NutritionReviewCard(s,now)\n','    NutritionReviewCard(s,now)\n    ActivityReviewCard(s,now)\n')
with p.open("a") as f:
    f.write('''
@Composable private fun ActivityReviewCard(s:UiState,now:LocalDate){
    val latest=s.weights.filter{it.date<=now}.maxByOrNull{it.date}
    val evaluation=s.evaluation?.takeIf{it.current==latest}
    val r=remember(s.profile,s.weights,now,evaluation){
        if(evaluation==null)null else ActivityReview.evaluate(s.profile,s.weights,now,evaluation.planObservation?.changedOn)
    }
    Fold("Diagnóstico de atividade física"){
        if(r==null)Small("Aguardando avaliação atualizada.")
        else {
            val color=if(r.status==ActivityReview.Status.SAFETY||r.status==ActivityReview.Status.REVIEW)Amber else Lilac
            Small(r.detail,color)
            Text("Cardio · min/sem",fontWeight=FontWeight.SemiBold)
            Two("Planejado",r.cardio.plan.toString(),"Mediana observada",r.cardio.median?.let{fmt(it,0)}?:"—")
            Small("Relatos independentes: "+r.cardio.count)
            Text("Musculação · min/sem",fontWeight=FontWeight.SemiBold)
            Two("Planejado",r.strength.plan.toString(),"Mediana observada",r.strength.median?.let{fmt(it,0)}?:"—")
            Small("Relatos independentes: "+r.strength.count)
            Small("Atividade cotidiana recente: "+when(r.activity){1->"Principalmente sentado";2->"Leve";3->"Em movimento";else->"Não informada"})
            Small("Não há recomendação de minutos adicionais, velocidade ou intensidade.")
        }
    }
}
''')
p=root/"engine/src/test/kotlin/br/projeto100/engine/SelfTest.kt"
s=p.read_text()
i=s.index('        test("Mifflin–St Jeor: 2372 kcal/dia")')
s=s[:i]+'''        test("Atividade: 14 regressões de volume, independência e segurança"){
            val start=Official.weeks.first();val now=start.plusWeeks(4)
            val rows=(0..4).map{Weighing(start.plusWeeks(it.toLong()),142.0,strengthDays=5,strengthMinutes=40,cardioDays=5,cardioMinutes=60,calories=2000.0,sleep=4,fatigue=1,strength=Strength.STABLE,symptoms=setOf(Symptom.NONE),systolic=120,diastolic=80,dailyActivity=2)}
            fun r(xs:List<Weighing>,today:LocalDate=now,changed:LocalDate?=null)=ActivityReview.evaluate(p,xs,today,changed)
            val a=r(rows);check(a.status==ActivityReview.Status.OBSERVE&&a.cardio.median==300.0&&a.strength.median==200.0&&a.activity==2)
            check(r(emptyList()).status==ActivityReview.Status.INSUFFICIENT)
            check(r(rows.map{it.copy(cardioDays=0,cardioMinutes=null)}).cardio.median==0.0);check(r(rows.map{it.copy(cardioDays=null,cardioMinutes=null)}).cardio.median==null)
            for(m in listOf(40,80))check(r(rows.map{it.copy(cardioMinutes=m)}).status==ActivityReview.Status.REVIEW)
            val partial=r(rows.map{it.copy(strengthDays=null,strengthMinutes=null)});check(partial.cardio.median==300.0&&partial.strength.median==null)
            check(r(rows.dropLast(1)+rows.last().copy(cardioMinutes=30)).status==ActivityReview.Status.OBSERVE)
            check(r(rows+rows.last().copy(date=now.plusDays(1))).status==ActivityReview.Status.STALE)
            check(r(rows,now.plusDays(8)).status==ActivityReview.Status.STALE)
            check(r(rows.map{it.copy(imported=true)}).cardio.count==0)
            check(r((0..20).map{rows.last().copy(date=now.minusDays(it.toLong()))}).cardio.count==3)
            check(r(rows,changed=rows[2].date).cardio.count==2)
            check(r(rows.dropLast(1)+rows.last().copy(symptoms=setOf(Symptom.CHEST_PAIN))).status==ActivityReview.Status.SAFETY)
            check(r(rows.dropLast(1)+rows.last().copy(fatigue=5)).status==ActivityReview.Status.SAFETY)
            check(r(rows.map{it.copy(systolic=null,diastolic=null)}).cardio.count==0)
        }
'''+s[i:]
p.write_text(s)
p=app/"Ui.kt"
edit(p,"PREMIUM • 0.18.0","PREMIUM • 0.18.1")
p.write_text(p.read_text().replace("Interface 0.18.0 Premium","Interface 0.18.1 Premium"))
p=root/"app/src/androidTest/java/br/projeto100/app/NavigationTest.kt"
edit(p,"PREMIUM • 0.18.0","PREMIUM • 0.18.1")
edit(root/"app/build.gradle.kts",'versionCode = 20; versionName = "0.18.0"','versionCode = 21; versionName = "0.18.1"')
# Normalize every versioned APK reference, including SHA256 commands, on both build platforms.
import re
for p in (root/"scripts/build.sh",root/"scripts/build-windows.ps1"):
    s=p.read_text()
    s,n=re.subn(r'Projeto100-\d+\.\d+\.\d+-debug\.apk',"Projeto100-0.18.1-debug.apk",s)
    assert n>=2, "Expected output and checksum names in "+str(p)
    p.write_text(s)
# Ensure the instrumented test APK exists for the same-runner validation.
p=root/"scripts/build.sh"
s=p.read_text()
if ":app:assembleDebugAndroidTest" not in s:
    assert ":app:assembleDebug" in s
    p.write_text(s.replace(":app:assembleDebug",":app:assembleDebug :app:assembleDebugAndroidTest",1))
print("0.18.1: activity review and 14 locally verified regression scenarios")
