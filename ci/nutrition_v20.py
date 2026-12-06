from pathlib import Path
root=Path("Projeto100")
engine=root/"engine/src/main/kotlin/br/projeto100/engine"
app=root/"app/src/main/java/br/projeto100/app"
def edit(p,a,b):
    s=p.read_text()
    assert a in s,"Missing anchor: "+a[:120]
    p.write_text(s.replace(a,b,1))

(engine/"NutritionReview.kt").write_text('''package br.projeto100.engine

import java.time.LocalDate

/** Descriptive review of actual weekly reports; does not prescribe intake or fasting. */
object NutritionReview {
    enum class Status { SAFETY, STALE, INSUFFICIENT, REVIEW, OBSERVE }
    data class Result(val status:Status,val title:String,val detail:String,val reports:Int,
        val medianCalories:Double?,val medianProtein:Double?,val proteinReports:Int,val plan:Int)
    private const val WINDOW_DAYS=42
    private const val MIN_REPORTS=3
    private const val RECORD_TOLERANCE=100.0

    fun evaluate(profile:Profile,input:List<Weighing>,now:LocalDate,changedOn:LocalDate?=null,latestHunger:Int?=null):Result {
        val xs=MemoryCore.normalize(input.filter{it.date<=now})
        val latest=xs.lastOrNull()
        val plan=profile.calories
        fun empty(status:Status,title:String,detail:String)=Result(status,title,detail,0,null,null,0,plan)
        if(latest==null)return empty(Status.INSUFFICIENT,"Sem registros","Informe dados reais na avaliação semanal.")
        val safety=SafetyCore.evaluate(profile,xs,StatisticalCore.trend(xs))
        if(safety.level!=SafetyCore.Level.NORMAL || (latestHunger?:0)>=4)
            return empty(Status.SAFETY,"Priorize a recuperação",if(safety.level==SafetyCore.Level.URGENT)SafetyCore.URGENT_MESSAGE else "Revise tolerância, sintomas e adequação alimentar com profissional.")
        if(input.any{it.date>now} || days(latest.date,now)>7)
            return empty(Status.STALE,"Atualize a avaliação","Dados desatualizados ou datas futuras impedem comparação confiável.")
        // Seven-day reports, non-overlapping, entirely within the current plan and observation period.
        val eligible=xs.filter{w->!w.imported && days(w.date,now)<=WINDOW_DAYS-7 &&
            (changedOn==null || !w.date.minusDays(6).isBefore(changedOn)) &&
            w.calories?.let{it.isFinite()&&it>0}==true &&
            (w.protein==null||w.protein.isFinite()&&w.protein>=0&&w.protein*4<=w.calories) &&
            EvaluationPolicy.safetyDataKnown(profile,w) && !SafetyCore.hasAcuteRisk(w)}
        val reports=mutableListOf<Weighing>()
        for(w in eligible.asReversed()){
            if(reports.isEmpty()||days(w.date,reports.last().date)>=7)reports.add(w)
        }
        val proteins=reports.mapNotNull{it.protein}
        val count=reports.size
        val pMedian=proteins.takeIf{it.size>=MIN_REPORTS}?.median()
        val cMedian=reports.takeIf{it.size>=MIN_REPORTS}?.map{it.calories!!}?.median()
        if(count<MIN_REPORTS || reports.firstOrNull()?.let{days(it.date,latest.date)>7}!=false)
            return Result(Status.INSUFFICIENT,"Amostra insuficiente","Reúna três relatos semanais independentes e recentes, sem preencher dados ausentes com metas.",count,null,null,proteins.size,plan)
        val differences=reports.map{it.calories!!-plan}
        val consistent=differences.count{it>RECORD_TOLERANCE}>=MIN_REPORTS||differences.count{it < -RECORD_TOLERANCE}>=MIN_REPORTS
        val status=if(consistent)Status.REVIEW else Status.OBSERVE
        val title=if(consistent)"Conferir plano e registros" else "Acompanhar alimentação"
        val detail=if(consistent)"Relatos mostram diferença recorrente em relação ao plano registrado. Confira a precisão, a saciedade e a adequação com profissional; não compense." else "Sem diferença recorrente demonstrada. Os relatos não medem gasto energético nem provam a causa da variação de peso."
        return Result(status,title,detail,count,cMedian,pMedian,proteins.size,plan)
    }
}
''')

p=app/"Ui.kt"
a='    Fold("Biblioteca de estratégias"){'
b='''    NutritionReviewCard(s,now)
    Fold("Biblioteca de estratégias"){'''
edit(p,a,b)
with p.open("a") as out:
    out.write('''
@Composable private fun NutritionReviewCard(s:UiState,now:LocalDate){
    val latest=s.weights.filter{it.date<=now}.maxByOrNull{it.date}
    val evaluation=s.evaluation?.takeIf{it.current==latest}
    val review=remember(s.profile,s.weights,now,evaluation){
        if(evaluation==null)null else NutritionReview.evaluate(s.profile,s.weights,now,evaluation.planObservation?.changedOn,latest?.hunger)
    }
    Fold("Diagnóstico nutricional"){
        if(review==null)Small("Aguardando avaliação atualizada.")
        else{
            StatusLine(review.title,review.detail,if(review.status==NutritionReview.Status.SAFETY||review.status==NutritionReview.Status.REVIEW)Amber else Lilac)
            if(review.medianCalories!=null){
                Two("Plano registrado",""+review.plan+" kcal/dia","Mediana dos relatos",fmt(review.medianCalories,0)+" kcal/dia")
            }
            Two("Relatos independentes",review.reports.toString(),"Proteína observada",review.medianProtein?.let{fmt(it,0)+" g/dia"}?:"—")
            Small("Proteína: "+review.proteinReports+" relatos válidos. Mediana de médias semanais informadas, não uma medição de gasto ou massa muscular.")
        }
    }
}
''')
# Ensure this is a real build regression suite, rather than a textual checklist.
p=root/"engine/src/test/kotlin/br/projeto100/engine/SelfTest.kt"
s=p.read_text()
i=s.index('        test("Mifflin–St Jeor: 2372 kcal/dia")')
s=s[:i]+'''        test("Nutrição: relatos independentes, dados ausentes e segurança"){
            val start=Official.weeks.first();val now=start.plusWeeks(4)
            val rows=(0..4).map{Weighing(start.plusWeeks(it.toLong()),142.0,calories=2000.0,protein=130.0,sleep=4,fatigue=1,strength=Strength.STABLE,symptoms=setOf(Symptom.NONE),systolic=120,diastolic=80)}
            fun review(xs:List<Weighing>,today:LocalDate=now,changed:LocalDate?=null,hunger:Int?=null)=NutritionReview.evaluate(p,xs,today,changed,hunger)
            val r=review(rows);check(r.status==NutritionReview.Status.OBSERVE&&r.reports==5&&r.medianCalories==2000.0&&r.medianProtein==130.0)
            check(review(emptyList()).status==NutritionReview.Status.INSUFFICIENT)
            check(review(rows.takeLast(1)).medianCalories==null)
            check(review(rows+rows.last().copy(date=now.plusDays(1))).status==NutritionReview.Status.STALE)
            check(review(rows,now.plusDays(8)).status==NutritionReview.Status.STALE)
            check(review(rows.map{it.copy(imported=true)}).reports==0)
            for(c in listOf(1800.0,2200.0))check(review(rows.map{it.copy(calories=c)}).status==NutritionReview.Status.REVIEW)
            val missing=review(rows.map{it.copy(protein=null)});check(missing.proteinReports==0&&missing.medianProtein==null&&missing.medianCalories==2000.0)
            check(review(rows.dropLast(1).map{it.copy(calories=0.0)}+rows.last().copy(calories=null)).reports==0)
            val daily=(0..20).map{rows.last().copy(date=now.minusDays(it.toLong()))};check(review(daily).reports==3)
            check(review(rows,changed=rows[2].date).reports==2)
            check(review(rows.dropLast(1)+rows.last().copy(symptoms=setOf(Symptom.CHEST_PAIN))).status==NutritionReview.Status.SAFETY)
            check(review(rows,hunger=5).status==NutritionReview.Status.SAFETY)
            check(review(rows.dropLast(2)+rows.last().copy(calories=null)).status==NutritionReview.Status.INSUFFICIENT)
        }
'''+s[i:]
p.write_text(s)
p=app/"Ui.kt"
edit(p,"PREMIUM • 0.17.1","PREMIUM • 0.18.0")
p.write_text(p.read_text().replace("Interface 0.17.1 Premium","Interface 0.18.0 Premium"))
p=root/"app/src/androidTest/java/br/projeto100/app/NavigationTest.kt"
edit(p,"PREMIUM • 0.17.1","PREMIUM • 0.18.0")
edit(root/"app/build.gradle.kts",'versionCode = 19; versionName = "0.17.1"','versionCode = 20; versionName = "0.18.0"')
edit(root/"scripts/build.sh","Projeto100-0.17.1-debug.apk","Projeto100-0.18.0-debug.apk")
print("0.18: nutrition review, independent reports and tested safety gates")
