from pathlib import Path
import re, shutil
root=Path("Projeto100")
engine=root/"engine/src/main/kotlin/br/projeto100/engine"
app=root/"app/src/main/java/br/projeto100/app"
shutil.copyfile("ci/AdaptiveForecast.kt",engine/"AdaptiveForecast.kt")

def rep(a,b):
    global s
    assert a in s,"Missing v30 anchor: "+a[:180]
    s=s.replace(a,b,1)

p=engine/"WeeklyTracker.kt";s=p.read_text()
a=s.index("    data class Forecast(")
b=s.index("    data class Review(",a)
s=s[:a]+'''    data class Forecast(val rate:Double,val slow:Double,val fast:Double,val base:Weighing,val model:AdaptiveForecast.Model?=null){
        fun at(date:LocalDate,r:Double=rate):Double{
            val n=max(0.0,days(base.date,date))
            return max(Official.goal,model?.at(base.kg,n,r)?:base.kg*exp(-r*n))
        }
        fun arrival(r:Double=rate):LocalDate? {
            if(base.kg<=Official.goal)return base.date
            if(r<=0.0||at(base.date.plusDays(730),r)>Official.goal)return null
            var low=0L;var high=730L
            while(high-low>1){val mid=(low+high)/2;if(at(base.date.plusDays(mid),r)<=Official.goal)high=mid else low=mid}
            return base.date.plusDays(high)
        }
    }
'''+s[b:]
rep('val consecutive:Int=0)','val consecutive:Int=0,val deficitWeeks:Int=0,val feasibility:Boolean?=null,val forecastReason:String="")')
# Use one representative in all calculations, including historical replay: prefer Monday
# (the earliest day of each calendar week). Preserve all actual measurements in history.
rep('val points=(samples(all,now).filter{monday(it.date)!=monday(last.date)}+last).sortedBy{it.date}','val points=samples(all,now)')
# Correct for the case where a newer weighing in the same week changes the forecast origin.
rep('val short=fit(points,last.date,14)','val short=fit(points,last.date,14)')
rep('val rawWeek=recent.lastOrNull()?.takeIf{it.to.date==last.date&&it.span in 6.0..8.0}','val rawWeek=recent.lastOrNull()?.takeIf{monday(it.to.date)==monday(last.date)&&it.span in 6.0..8.0}')
rep('var end=last.date','var end=rawWeek?.to?.date?:last.date')
rep('    fun forecast(xs:List<Weighing>,now:LocalDate):Forecast?{','''    private fun estimate(xs:List<Weighing>,at:LocalDate):AdaptiveForecast.Estimate? =
        trend(xs,at)?.let{AdaptiveForecast.Estimate(it.weight,it.rate,it.shortRate,it.spread)}
    fun forecast(xs:List<Weighing>,now:LocalDate):Forecast?{''')
rep('''        val base=last.copy(kg=t.weight)
        return Forecast(t.rate,max(0.0,t.rate-t.spread),min(maxRate,t.rate+t.spread),base)''','''        val base=last.copy(kg=t.weight)
        val calibration=AdaptiveForecast.calibrate(samples(xs,now).takeLast(24),::estimate)
        val model=AdaptiveForecast.model(AdaptiveForecast.Estimate(t.weight,t.rate,t.shortRate,t.spread),calibration)
        if(model.rate<=0.0)return null
        val observedError=max((calibration.mae?:0.0)/7,(calibration.monthMae?:0.0)/28)/max(1.0,t.weight)
        val spread=maxOf(t.spread,observedError,abs(model.rate-t.rate))
        return Forecast(model.rate,max(0.0,model.rate-spread),min(maxRate,model.rate+spread),base,model)''')
# Do not treat a weekly comparison as proof of adherence or assume water retention.
rep('''        val required=remainingAverage(last.kg,now)
        val t=trend(all,now)''','''        val t=trend(all,now)
        val planningWeight=last.kg+((t?.weight?:last.kg)-last.kg).coerceIn(-1.5,1.5)*.5
        val required=remainingAverage(planningWeight,now)''')
rep('val requiredRate=if(now<Official.end&&last.kg>Official.goal)ln(last.kg/Official.goal)/days(now,Official.end)else null','val requiredRate=if(now<Official.end&&planningWeight>Official.goal)ln(planningWeight/Official.goal)/days(now,Official.end)else null')
rep('val persistent=count>=3&&trendGap!=null&&trendGap>tolerance&&insufficient','''        // Three of the last four comparable intervals can establish persistent delay even
        // when one week is favorable. Require coverage, a meaningful gap and insufficient trend.
        val recentComparable=recent.filter{it.span in 6.0..8.0&&days(it.to.date,last.date) in 0.0..35.0&&it.status !in setOf(Status.WAIT,Status.CHECK)}.takeLast(4)
        val bad=recentComparable.count{it.status==Status.LOW}
        val covered=recentComparable.size>=3&&days(recentComparable.first().from.date,recentComparable.last().to.date)>=18
        val persistent=(count>=3||covered&&bad>=3)&&trendGap!=null&&trendGap>tolerance&&insufficient
        val feasible=requiredRate?.let{it<=AdaptiveForecast.MAX_RATE}
        val reason=when{
            stale->"Atualize a pesagem."
            check||urgent->"Confira a pesagem antes de projetar."
            last.kg<=Official.goal->"Acompanhe a confirmação da meta."
            now>=Official.end->"Prazo encerrado; revise o objetivo."
            t==null->"Histórico ainda insuficiente."
            t.rate<=0.0->"O ritmo atual não permite estimar uma chegada."
            f==null->"Ritmo muito variável ou acelerado; previsão em observação."
            else->""
        }''')
rep('last.kg<=Official.goal&&samples(all,now).dropLast(1).lastOrNull()?.kg?.let{it<=Official.goal}==true->Status.GOAL','last.kg<=Official.goal&&samples(all,now).lastOrNull{monday(it.date)<monday(last.date)}?.kg?.let{it<=Official.goal}==true->Status.GOAL')
rep('stale||gap==null->Status.WAIT\n            persistent->Status.LOW','stale||gap==null->Status.WAIT\n            now>=Official.end||feasible==false->Status.WATCH\n            persistent->Status.LOW')
rep('nextReference(last.kg,last.date,next).takeIf{!stale&&!check&&!urgent},required,f,status,stale,safety,t?.weight,t?.noise,count)','nextReference(planningWeight,last.date,next).takeIf{!stale&&!check&&!urgent&&last.kg>Official.goal},required,f,status,stale,safety,t?.weight,t?.noise,count,bad,feasible,reason)')
# Keep monthly periods aligned to observations, do not infer missing calendar boundaries.
rep('    fun assessedIntervals(xs:List<Weighing>,now:LocalDate):List<Interval>{','''    fun trendHistory(xs:List<Weighing>,now:LocalDate):List<Pair<LocalDate,Double>>{
        val all=valid(xs,now)
        return samples(all,now).mapNotNull{w->trend(all.filter{it.date<=w.date},w.date)?.let{w.date to it.weight}}
    }
    fun guidance(r:Review):String=when{
        r.safety!=null->r.safety
        r.status==Status.GOAL->"Objetivo confirmado em semanas diferentes."
        r.status==Status.CHECK->"Confirme a pesagem na próxima avaliação."
        r.stale->"Registre o peso desta semana."
        r.feasibility==false->"Prazo exige um ritmo elevado; revise o planejamento com orientação profissional."
        r.forecastReason.startsWith("Prazo encerrado")->r.forecastReason
        r.status==Status.LOW->"Atraso persistente. Revise a rotina com orientação profissional."
        r.status==Status.OSCILLATION->"Uma oscilação não confirma atraso. Aguarde a próxima pesagem."
        r.status==Status.WATCH->"Acompanhe as próximas avaliações."
        r.status==Status.HIGH||r.status==Status.NORMAL->"Evolução compatível com o plano; mantenha a rotina."
        else->"Aguardando histórico comparável."
    }
    fun assessedIntervals(xs:List<Weighing>,now:LocalDate):List<Interval>{''')
p.write_text(s)

p=app/"Ui.kt";s=p.read_text()
rep('if(week.status==WeeklyTracker.Status.OSCILLATION)Small("Uma semana desfavorável não confirma atraso. Aguarde a próxima pesagem.")\n                if(week.status==WeeklyTracker.Status.WATCH)Small("Acompanhe as próximas avaliações.")\n                if(week.status==WeeklyTracker.Status.LOW)Small("A tendência confirma atraso persistente; revise a rotina com orientação profissional.")','')
rep('r.gap?.takeIf{!r.stale&&r.status!=WeeklyTracker.Status.CHECK}?.let{Small(kg(abs(it)) + if(it>.05)" acima do peso planejado" else if(it<-.05)" abaixo do peso planejado" else " na referência")}','''r.gap?.takeIf{!r.stale&&r.status!=WeeklyTracker.Status.CHECK}?.let{Small("Último peso: "+kg(abs(it)) + if(it>.05)" acima da referência" else if(it<-.05)" abaixo da referência" else " na referência")}
            if(r.safety==null)Small(WeeklyTracker.guidance(r))''')
rep('}?:Small("Previsão: aguardando histórico suficiente.")','}?:Small(r.forecastReason.ifEmpty{"Previsão indisponível."})')
rep('            if(r.status==WeeklyTracker.Status.LOW&&!r.stale)Small("Acompanhe as próximas pesagens; não compense atrasos com restrições extremas.")','')
# One history/forecast chart, one weekly chart, one monthly chart.
rep('var period by rememberSaveable{mutableIntStateOf(0)}\n    val samples=remember(weights,now){WeeklyTracker.valid(weights,now)}','var period by rememberSaveable{mutableIntStateOf(0)}\n    val samples=remember(weights,now){WeeklyTracker.valid(weights,now)}\n    val trend=remember(weights,now){WeeklyTracker.trendHistory(weights,now)}')
rep('listOf("5 sem","3 meses","Tudo")','listOf("5 sem","3 meses","Até a meta")')
rep('TrackerChart(samples.filter{it.date>=start},null,now)\n            Small("Roxo: peso registrado · tracejado: meta planejada.")','''TrackerChart(samples.filter{it.date>=start},if(period==2)r.forecast else null,now,r.status,trend.filter{it.first>=start})
            Small("Roxo: pesagens · azul: tendência · cinza tracejado: meta.")
            if(period==2&&r.forecast!=null)Small("Projeção após a última pesagem, com faixa de cenários.")''')
rep('val rows=WeeklyTracker.assessedIntervals(weights,now).filter{it.to.date>=start}.takeLast(if(period==0)5 else 13).asReversed()','val rows=remember(weights,now,start){WeeklyTracker.assessedIntervals(weights,now).filter{it.to.date>=start}.asReversed()}')
rep('else TrackerBars(rows.filter{it.span in 6.0..8.0}.take(6).asReversed(),false)','else rows.filter{it.span in 6.0..8.0}.asReversed().chunked(6).forEach{TrackerBars(it,false)}')
rep('val monthly=remember(weights,now){WeeklyTracker.months(weights,now).takeLast(6).map{if(it.status==WeeklyTracker.Status.LOW)it.copy(status=WeeklyTracker.Status.WATCH)else it}}','val monthly=remember(weights,now,start){WeeklyTracker.months(weights,now).filter{it.to.date>=start}.map{if(it.status==WeeklyTracker.Status.LOW)it.copy(status=WeeklyTracker.Status.WATCH)else it}}')
rep('TrackerBars(monthly,true)','monthly.chunked(6).forEach{TrackerBars(it,true)}')
rep('if(f==null)Small("São necessárias pelo menos 4 pesagens em 3 semanas, com ritmo estável.")','if(f==null)Small(r.forecastReason.ifEmpty{"Previsão indisponível."})')
rep('                TrackerChart(listOf(f.base),f,now,r.status)','')
rep('Small("Ritmo recente estimado: "+kg(f.base.kg*(1-exp(-7*f.rate)))+"/sem")','Small("Ritmo recente estimado: "+kg(f.base.kg-f.at(f.base.date.plusDays(7)))+"/sem")')
rep('Small("Projeção no prazo: "+kg(f.at(Official.end))+" · faixa "+kg(f.at(Official.end,f.fast))+" a "+kg(f.at(Official.end,f.slow)))','Small("Projeção no prazo: "+kg(f.at(Official.end))+" · faixa "+kg(f.at(Official.end,f.fast))+" a "+kg(f.at(Official.end,f.slow)))')
rep('private fun TrackerChart(ws:List<Weighing>,f:WeeklyTracker.Forecast?,now:LocalDate,status:WeeklyTracker.Status=WeeklyTracker.Status.WAIT){','private fun TrackerChart(ws:List<Weighing>,f:WeeklyTracker.Forecast?,now:LocalDate,status:WeeklyTracker.Status=WeeklyTracker.Status.WAIT,trend:List<Pair<LocalDate,Double>> = emptyList()){')
rep('val future=if(f!=null)(0..32).map{first.plusDays((span*it/32).roundToLong())}.distinct() else emptyList()','val future=if(f!=null)(0..48).map{f.base.date.plusDays((days(f.base.date,last).coerceAtLeast(0.0)*it/48).roundToLong())}.distinct() else emptyList()')
rep('val values=ws.map{it.kg}+refs.map{it.second}+future.flatMap','val values=ws.map{it.kg}+refs.map{it.second}+trend.map{it.second}+future.flatMap')
rep('''            if(f!=null&&future.size>1){''','''            ws.zipWithNext().forEach{(a,b)->drawLine(Purple,point(a.date,a.kg),point(b.date,b.kg),strokeWidth=2.5.dp.toPx(),cap=StrokeCap.Round,
                pathEffect=if(days(a.date,b.date)>10)PathEffect.dashPathEffect(floatArrayOf(6f,5f))else null)}
            ws.forEach{drawCircle(Lilac,3.dp.toPx(),point(it.date,it.kg))}
            trend.zipWithNext().forEach{(a,b)->drawLine(Blue,point(a.first,a.second),point(b.first,b.second),strokeWidth=1.8.dp.toPx())}
            if(f!=null&&future.size>1){''')
rep('''            }else{
                ws.zipWithNext().forEach{(a,b)->drawLine(Purple,point(a.date,a.kg),point(b.date,b.kg),strokeWidth=2.5.dp.toPx(),cap=StrokeCap.Round)}
                ws.forEach{drawCircle(Lilac,3.dp.toPx(),point(it.date,it.kg))}
            }''','''            }''')
rep('Small("Projeto 100 · 0.23.1 · offline")','Small("Projeto 100 · 0.24.0 · offline")')
p.write_text(s)

# Deterministic tests of model behavior and a baseline with chronological fitting.
p=root/"engine/src/test/kotlin/br/projeto100/engine/SelfTest.kt";s=p.read_text()
i=s.index('        test("WeeklyTracker: tendência robusta e atraso persistente")')
s=s[:i]+'''        test("AdaptiveForecast: validação temporal sem dados futuros e cenários"){
            val d=Official.weeks.first()
            val xs=(0..20).map{Weighing(d.plusWeeks(it.toLong()),150.0*kotlin.math.exp(-.0009*it*7))}
            fun fit(rows:List<Weighing>,at:LocalDate):AdaptiveForecast.Estimate?{
                check(rows.last().date==at&&rows.none{it.date>at})
                if(rows.size<4)return null
                val rate=kotlin.math.ln(rows.first().kg/rows.last().kg)/days(rows.first().date,rows.last().date)
                return AdaptiveForecast.Estimate(rows.last().kg,rate,rate,.0002)
            }
            val c=AdaptiveForecast.calibrate(xs,::fit)
            check(c.count>=8&&c.monthCount>=4)
            check(kotlin.math.abs(c.weights.sum()-1)<1e-9)
            check(c.mae!!<c.baselineMae!!)
            val replay=AdaptiveForecast.replay(xs,::fit)
            check(replay.count>=8&&replay.adaptiveMae!!<replay.baselineMae!!)
            check(replay.exponentialMae!=null)
            check(AdaptiveForecast.calibrate(xs.take(3),::fit).count==0)
            val m=AdaptiveForecast.model(requireNotNull(fit(xs,xs.last().date)),c)
            check(m.at(140.0,28.0)<m.at(140.0,7.0))
            check(m.at(140.0,28.0,m.rate/2)>m.at(140.0,28.0))
            check(m.at(140.0,7.0)-m.at(140.0,14.0)<140.0-m.at(140.0,7.0))
            val f=requireNotNull(WeeklyTracker.forecast(xs,xs.last().date))
            check(f.at(f.base.date.plusDays(730))>=Official.goal)
            check(f.arrival()?.let{f.at(it)==Official.goal}?:true)
            check(f.model!=null)
        }
        test("WeeklyTracker: atraso intermitente e previsão sem ritmo"){
            val d=Official.weeks.first()
            val xs=(0..8).map{Weighing(d.plusWeeks(it.toLong()),Official.initial)}
            val now=xs.last().date
            val intermittent=xs.dropLast(1)+xs.last().copy(kg=Official.initial-1.1)
            val r=WeeklyTracker.review(intermittent,now)
            check(r.status==WeeklyTracker.Status.LOW&&r.deficitWeeks>=3)
            val flat=WeeklyTracker.review(xs,now)
            check(flat.forecast==null&&flat.forecastReason.contains("ritmo atual"))
            check(WeeklyTracker.trendHistory(xs,now).all{it.first<=now})
        }
'''+s[i:]
p.write_text(s)
p=root/"app/build.gradle.kts";s=p.read_text();rep('versionCode = 29; versionName = "0.23.1"','versionCode = 30; versionName = "0.24.0"')
rep("android {",'''android {
    // The same protected key signs the app and its instrumentation APK.
    System.getenv("P100_KEYSTORE_PATH")?.takeIf{it.isNotBlank()}?.let{keyPath->
        signingConfigs.getByName("debug").apply {
            storeFile=file(keyPath)
            storePassword=requireNotNull(System.getenv("P100_KEYSTORE_PASSWORD"))
            keyAlias=requireNotNull(System.getenv("P100_KEY_ALIAS"))
            keyPassword=requireNotNull(System.getenv("P100_KEY_PASSWORD"))
        }
    }''')
p.write_text(s)
for p in (root/"scripts/build.sh",root/"scripts/build-windows.ps1"):
    s,n=re.subn(r'Projeto100-0\.23\.1-debug\.apk',"Projeto100-0.24.0-debug.apk",p.read_text());assert n>0;p.write_text(s)
print("0.24.0: calibrated ensemble, intermittent delays, trend history and consolidated charts")
