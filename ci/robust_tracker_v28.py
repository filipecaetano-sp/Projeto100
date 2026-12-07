from pathlib import Path
import re
root=Path("Projeto100")
engine=root/"engine/src/main/kotlin/br/projeto100/engine"
app=root/"app/src/main/java/br/projeto100/app"
p=engine/"WeeklyTracker.kt"
s=p.read_text()
def rep(a,b):
    global s
    assert a in s,"Missing 0.22 anchor: "+a[:120]
    s=s.replace(a,b,1)
rep('WAIT("Aguardando"),LOW("Abaixo do esperado"),NORMAL("No ritmo")','WAIT("Aguardando"),LOW("Atraso consistente"),OSCILLATION("Oscilação em observação"),WATCH("Em observação"),NORMAL("No ritmo")')
rep('val stale:Boolean,val safety:String?)','val stale:Boolean,val safety:String?,val trendWeight:Double?=null,val noise:Double?=null,val consecutive:Int=0)')
rep('fun reference(d:LocalDate):Double?=if(d<Official.start)null else Official.weight(d)','fun reference(d:LocalDate):Double?=if(d<Official.start)null else Official.weight(minOf(d,Official.end))')
rep('''        val status=when{
            n<=0->Status.WAIT
            abs(loss)/a.kg*7/n>.02->Status.CHECK
            loss/a.kg*7/n>.01->Status.CHECK
            target==null->Status.WAIT
            else->classify(loss,target,.2*sqrt(n/7))
        }''','''        val status=when{
            n<=0||target==null->Status.WAIT
            rapid(a,b)->Status.CHECK
            else->classify(loss,target,.2*sqrt(n/7))
        }''')
rep('    fun intervals(xs:List<Weighing>,now:LocalDate)=','''    private fun rapid(a:Weighing,b:Weighing):Boolean{
        val n=days(a.date,b.date)
        if(n<=0)return false
        val fraction=(a.kg-b.kg)/a.kg
        return if(n<3)abs(fraction)>.03 else abs(fraction)*7/n>.02||fraction*7/n>.01
    }
    fun intervals(xs:List<Weighing>,now:LocalDate)=''')
a=s.index('    fun forecastStatus(f:Forecast)')
b=s.index('\n}',a)
s=s[:a]+'''    data class Fit(val rate:Double,val weight:Double,val noise:Double,val rateSpread:Double)
    data class Trend(val rate:Double,val weight:Double,val noise:Double,val spread:Double,val shortRate:Double?,val longRate:Double?)
    // Robust log-weight fit (Theil–Sen). Fit the intercept independently of the last measurement.
    private fun fit(points:List<Weighing>,at:LocalDate,window:Long):Fit?{
        val xs=points.filter{days(it.date,at) in 0.0..window.toDouble()}
        if(xs.size<3||days(xs.first().date,xs.last().date)<14)return null
        val pairs=xs.indices.flatMap{i->(i+1 until xs.size).mapNotNull{j->
            val n=days(xs[i].date,xs[j].date)
            if(n<7)null else ln(xs[i].kg/xs[j].kg)/n
        }}
        if(pairs.size<3)return null
        val rate=pairs.median()
        val intercept=xs.map{ln(it.kg)-rate*days(it.date,at)}.median()
        val weight=exp(intercept)
        val noise=max(.25,xs.map{abs(it.kg-exp(intercept+rate*days(it.date,at)))}.median()*1.4826)
        val spread=pairs.map{abs(it-rate)}.median()*1.4826
        return Fit(rate,weight,noise,spread)
    }
    fun trend(xs:List<Weighing>,now:LocalDate):Trend?{
        val all=valid(xs,now)
        val last=all.lastOrNull()?:return null
        // Historical daily records must not dominate the weekly model. Include the latest actual
        // record instead of the old representative of its week, never as an extra sample.
        val points=(samples(all,now).filter{monday(it.date)!=monday(last.date)}+last).sortedBy{it.date}
        val short=fit(points,last.date,14)
        val medium=fit(points,last.date,28)
        val long=fit(points,last.date,56)
        val extended=fit(points,last.date,84)
        val models=listOfNotNull(medium?.let{it to .50},long?.let{it to .30},extended?.let{it to .20})
        if(models.isEmpty()||points.size<4||days(points.first().date,last.date)<21)return null
        val weightSum=models.sumOf{it.second}
        val rate=models.sumOf{it.first.rate*it.second}/weightSum
        val weight=models.sumOf{it.first.weight*it.second}/weightSum
        val noise=max(.25,models.sumOf{it.first.noise*it.second}/weightSum)
        val spread=maxOf(.00015,abs(rate)*.20,models.maxOf{max(it.first.rateSpread,abs(it.first.rate-rate))},noise/max(1.0,weight)/28)
        return if(rate.isFinite()&&weight.isFinite()&&noise.isFinite()&&spread.isFinite())Trend(rate,weight,noise,spread,short?.rate,long?.rate)else null
    }
    fun forecastStatus(f:Forecast):Status{
        val fast=f.arrival(f.fast);val slow=f.arrival(f.slow)
        return when{slow!=null&&slow<=Official.end->Status.HIGH;fast==null||fast>Official.end->Status.LOW;else->Status.NORMAL}
    }
    fun forecast(xs:List<Weighing>,now:LocalDate):Forecast?{
        val last=valid(xs,now).lastOrNull()?:return null
        if(days(last.date,now)>8||last.kg<=Official.goal||now>=Official.end)return null
        val t=trend(xs,now)?:return null
        val maxRate=ln(1.0/.99)/7
        if(t.rate<=0.0||t.rate>maxRate||t.weight<=Official.goal)return null
        val base=last.copy(kg=t.weight)
        return Forecast(t.rate,max(0.0,t.rate-t.spread),min(maxRate,t.rate+t.spread),base)
    }
    // Remaining average is a mathematical planning reference, not a prescribed loss or calorie target.
    fun remainingAverage(weight:Double,date:LocalDate):Double?=
        if(date<Official.end&&weight>Official.goal)(weight-Official.goal)*7/days(date,Official.end)else null
    fun nextReference(weight:Double,date:LocalDate,next:LocalDate?):Double?{
        if(next==null||next<=date||next>Official.end||weight<=Official.goal||date>=Official.end)return null
        val rate=ln(weight/Official.goal)/days(date,Official.end)
        // Do not display a catch-up reference that exceeds the existing safety review threshold.
        if(rate>ln(1.0/.99)/7)return null
        return max(Official.goal,weight*exp(-rate*days(date,next)))
    }
    fun review(xs:List<Weighing>,now:LocalDate):Review{
        val all=valid(xs,now);val last=all.lastOrNull()
        if(last==null)return Review(null,null,null,null,null,null,null,null,Status.WAIT,true,null)
        val recent=intervals(all,now)
        val rawWeek=recent.lastOrNull()?.takeIf{it.to.date==last.date&&it.span in 6.0..8.0}
        val month=months(all,now).lastOrNull()?.takeIf{YearMonth.from(it.to.date)==YearMonth.from(last.date)}
        val next=if(now<=Official.end)Official.weeks.firstOrNull{it>=now&&it>last.date}else null
        val stale=days(last.date,now)>8||monday(last.date)<monday(now)
        val gap=reference(last.date)?.let{last.kg-it}
        val required=remainingAverage(last.kg,now)
        val t=trend(all,now)
        val tolerance=(t?.noise?.times(1.5)?:.45).coerceIn(.45,1.5)
        val trendGap=reference(last.date)?.let{(t?.weight?:last.kg)-it}
        // Independent, consecutive comparable intervals only. A missed week breaks the streak.
        var count=0
        var end=last.date
        for(w in recent.asReversed()){
            if(w.to.date!=end||w.span !in 6.0..8.0||w.status!=Status.LOW)break
            count++;end=w.from.date
        }
        val latestInterval=all.takeLast(2).takeIf{it.size==2}
        val urgent=SafetyCore.hasUrgentSymptoms(last.symptoms)
        val check=latestInterval?.let{rapid(it[0],it[1])}==true||rawWeek?.status==Status.CHECK
        val safety=when{urgent->SafetyCore.URGENT_MESSAGE;check->"Variação rápida: confira a balança. Se confirmada, procure avaliação profissional.";else->null}
        val f=if(stale||check||urgent)null else forecast(all,now)
        val requiredRate=if(now<Official.end&&last.kg>Official.goal)ln(last.kg/Official.goal)/days(now,Official.end)else null
        val insufficient=t!=null&&requiredRate!=null&&t.rate<requiredRate*.85&&
            (t.longRate==null||t.longRate<requiredRate)
        val persistent=count>=3&&trendGap!=null&&trendGap>tolerance&&insufficient
        val status=when{
            check||urgent->Status.CHECK
            last.kg<=Official.goal&&samples(all,now).dropLast(1).lastOrNull()?.kg?.let{it<=Official.goal}==true->Status.GOAL
            last.kg<=Official.goal->Status.CHECK
            stale||gap==null->Status.WAIT
            persistent->Status.LOW
            count>=2->Status.WATCH
            rawWeek?.status==Status.LOW->Status.OSCILLATION
            trendGap!=null&&trendGap>tolerance->Status.WATCH
            trendGap!=null&&trendGap < -tolerance->Status.HIGH
            else->Status.NORMAL
        }
        val weekly=rawWeek?.let{w->if(w.status==Status.LOW)w.copy(status=when(status){Status.LOW->Status.LOW;Status.WATCH->Status.WATCH;else->Status.OSCILLATION})else w}
        return Review(last,next,weekly,month,gap,nextReference(last.kg,last.date,next).takeIf{!stale&&!check&&!urgent},required,f,status,stale,safety,t?.weight,t?.noise,count)
    }
    fun assessedIntervals(xs:List<Weighing>,now:LocalDate):List<Interval>{
        val all=valid(xs,now)
        return intervals(all,now).map{w->
            if(w.status!=Status.LOW||w.span !in 6.0..8.0)w
            else review(all.filter{it.date<=w.to.date},w.to.date).weekly?:w.copy(status=Status.OSCILLATION)
        }
    }
    // This differential follows the 10 kcal/kg term of Mifflin–St Jeor with other
    // variables held fixed. It is NOT total expenditure, adaptation, or measured deficit.
    fun restingDifference(from:Double,to:Double):Double=10.0*(to-from)
'''+s[b:]
p.write_text(s)

p=app/"Ui.kt";s=p.read_text()
rep('WeeklyTracker.Status.CHECK->Amber','WeeklyTracker.Status.CHECK,WeeklyTracker.Status.WATCH->Amber')
rep('Text(week.status.title,color=trackerColor(week.status),fontSize=23.sp,fontWeight=FontWeight.Bold)','Text(week.status.title,color=trackerColor(week.status),fontSize=23.sp,fontWeight=FontWeight.Bold)')
rep('Two("Perda registrada",lossText(week.loss),"Perda prevista",kg(week.target))','Two("Variação registrada",lossText(week.loss),"Perda planejada",kg(week.target))')
rep('Small(week.from.date.br()+" a "+week.to.date.br())','''Small(week.from.date.br()+" a "+week.to.date.br())
                if(week.status==WeeklyTracker.Status.OSCILLATION)Small("Uma semana desfavorável não confirma atraso. Aguarde a próxima pesagem.")
                if(week.status==WeeklyTracker.Status.WATCH)Small("Acompanhe as próximas avaliações.")
                if(week.status==WeeklyTracker.Status.LOW)Small("A tendência confirma atraso persistente; revise a rotina com orientação profissional.")''')
rep('WeeklyTracker.Status.LOW->"Atrás do plano";WeeklyTracker.Status.HIGH->"À frente do plano"','WeeklyTracker.Status.LOW->"Atraso consistente";WeeklyTracker.Status.HIGH->"À frente do plano"')
rep('Two("Próxima referência",kg(r.target),"Data",r.next?.br()?:"—")','''Two("Próxima referência",kg(r.target),"Data",r.next?.br()?:"—")
            if(r.target!=null)Small("Referência gradual, sem recuperar todo o desvio em uma semana.")''')
rep('Small("Previsão: "+(f.arrival()?.br()?:"Sem data confiável"),trackerColor(WeeklyTracker.forecastStatus(f)))','Small("Previsão: "+(f.arrival()?.br()?:"Sem data confiável"),trackerColor(if(r.status==WeeklyTracker.Status.LOW)WeeklyTracker.forecastStatus(f) else if(WeeklyTracker.forecastStatus(f)==WeeklyTracker.Status.HIGH)WeeklyTracker.Status.HIGH else WeeklyTracker.Status.NORMAL))')
rep('Small(when(WeeklyTracker.forecastStatus(f)){WeeklyTracker.Status.HIGH->"Cenários dentro do prazo";WeeklyTracker.Status.LOW->"Previsão depois do prazo";else->"Prazo ainda incerto"})','Small(when(WeeklyTracker.forecastStatus(f)){WeeklyTracker.Status.HIGH->"Cenários dentro do prazo";WeeklyTracker.Status.LOW->if(r.status==WeeklyTracker.Status.LOW)"Previsão depois do prazo" else "Estimativa ainda em observação";else->"Prazo ainda incerto"})')
rep('val rows=WeeklyTracker.intervals(weights,now).filter','val rows=WeeklyTracker.assessedIntervals(weights,now).filter')
rep('val monthly=remember(weights,now){WeeklyTracker.months(weights,now).takeLast(6)}','val monthly=remember(weights,now){WeeklyTracker.months(weights,now).takeLast(6).map{if(it.status==WeeklyTracker.Status.LOW)it.copy(status=WeeklyTracker.Status.WATCH)else it}}')
rep('val refs=(listOf(first,last)+Official.weeks.filter{it in first..last})','val refs=(listOf(first,last,Official.start.coerceIn(first,last))+Official.weeks.filter{it in first..last})')
rep('TrackerChart(listOf(f.base),f,now)','TrackerChart(listOf(f.base),f,now,r.status)')
rep('private fun TrackerChart(ws:List<Weighing>,f:WeeklyTracker.Forecast?,now:LocalDate){','private fun TrackerChart(ws:List<Weighing>,f:WeeklyTracker.Forecast?,now:LocalDate,status:WeeklyTracker.Status=WeeklyTracker.Status.WAIT){')
rep('val color=if(f!=null)trackerColor(WeeklyTracker.forecastStatus(f)) else Purple','val color=if(f!=null)trackerColor(if(WeeklyTracker.forecastStatus(f)==WeeklyTracker.Status.LOW&&status!=WeeklyTracker.Status.LOW)WeeklyTracker.Status.NORMAL else WeeklyTracker.forecastStatus(f)) else Purple')
rep('color=trackerColor(WeeklyTracker.forecastStatus(f)))','color=trackerColor(if(WeeklyTracker.forecastStatus(f)==WeeklyTracker.Status.LOW&&r.status!=WeeklyTracker.Status.LOW)WeeklyTracker.Status.NORMAL else WeeklyTracker.forecastStatus(f)))')
rep('Small("Estimativa condicional; pode mudar a cada semana.")','Small("Estimativa pela tendência suavizada; pode mudar a cada semana.")')
rep('Small("Projeto 100 · 0.22.0 · offline")','Small("Projeto 100 · 0.23.0 · offline")')
p.write_text(s)

# Existing regression suite remains, new deterministic cases cover isolated fluctuations,
# multiple missed weeks, stable/declining weights and recalculation without altering the official target.
p=root/"engine/src/test/kotlin/br/projeto100/engine/SelfTest.kt";s=p.read_text()
i=s.index('        test("WeeklyTracker: peso sem dados complementares, prazo e desaceleração")')
s=s[:i]+'''        test("WeeklyTracker: tendência robusta e atraso persistente"){
            val start=Official.weeks.first()
            val xs=(0..8).map{val d=start.plusWeeks(it.toLong());Weighing(d,Official.weight(d))}
            val now=xs.last().date
            val isolated=xs.dropLast(1)+xs.last().copy(kg=xs[xs.lastIndex-1].kg+.9)
            val ri=WeeklyTracker.review(isolated,now)
            check(ri.status==WeeklyTracker.Status.OSCILLATION)
            check(ri.weekly?.status==WeeklyTracker.Status.OSCILLATION)
            check(ri.consecutive==1)
            check(ri.forecast!=null)
            check(ri.trendWeight!!<isolated.last().kg)
            check(ri.target!!>Official.weight(ri.next!!))
            val twice=xs.dropLast(2)+xs.takeLast(2).map{it.copy(kg=xs[xs.lastIndex-2].kg+.1)}
            check(WeeklyTracker.review(twice,now).status==WeeklyTracker.Status.WATCH)
            val flat=xs.map{it.copy(kg=Official.initial)}
            val rf=WeeklyTracker.review(flat,now)
            check(rf.status==WeeklyTracker.Status.LOW&&rf.consecutive>=3)
            check(rf.forecast==null)
            check(WeeklyTracker.review(flat.filterIndexed{j,_->j!=flat.lastIndex-1},now).consecutive==0)
            check(WeeklyTracker.assessedIntervals(isolated,now).last().status==WeeklyTracker.Status.OSCILLATION)
            check(WeeklyTracker.review(xs,now.plusWeeks(1)).status==WeeklyTracker.Status.WAIT)
            check(WeeklyTracker.nextReference(140.0,Official.end.minusDays(7),Official.end)==null)
            check(WeeklyTracker.restingDifference(150.0,140.0)==-100.0)
            check(WeeklyTracker.review(xs.dropLast(1)+xs.last().copy(kg=110.0),now).status==WeeklyTracker.Status.CHECK)
            check(WeeklyTracker.forecast(xs,now)!=null)
        }
'''+s[i:]
p.write_text(s)
p=root/"app/build.gradle.kts";s=p.read_text();rep('versionCode = 27; versionName = "0.22.0"','versionCode = 28; versionName = "0.23.0"');p.write_text(s)
for p in (root/"scripts/build.sh",root/"scripts/build-windows.ps1"):
    s,n=re.subn(r'Projeto100-0\.22\.0-debug\.apk',"Projeto100-0.23.0-debug.apk",p.read_text());assert n>0;p.write_text(s)
print("0.23.0: robust weekly trend, independent streak, gradual reference and adaptive forecast")
