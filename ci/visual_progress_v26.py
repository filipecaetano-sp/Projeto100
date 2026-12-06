from pathlib import Path
import re
root=Path("Projeto100")
engine=root/"engine/src/main/kotlin/br/projeto100/engine"
app=root/"app/src/main/java/br/projeto100/app"
def edit(p,a,b):
    s=p.read_text()
    assert a in s,"Missing anchor: "+a[:140]
    p.write_text(s.replace(a,b,1))
(engine/"VisualProgress.kt").write_text('''package br.projeto100.engine

import java.time.LocalDate
import kotlin.math.*

/** Presentation-only progress model. A planning reference is not a physiological minimum. */
object VisualProgress {
    enum class Status(val title:String){
        NO_DATA("Aguardando dados"), BEFORE_PLAN("Histórico anterior ao plano"), ON_TRACK("No ritmo"),
        AHEAD("Adiantado"), UNCERTAIN("Em observação"), ATTENTION("Atenção"),
        BEHIND("Atraso sustentado"), REVIEW("Revisão de saúde"), REACHED("Objetivo registrado")
    }
    data class Week(val from:LocalDate,val to:LocalDate,val actual:Double,val expected:Double,
        val tolerance:Double,val status:Status)
    data class Review(val status:Status,val weeks:List<Week> = emptyList(),val pace:Double?=null,
        val required:Double?=null,val gap:Double?=null,val detail:String="",
        val health:String?=null,val urgent:Boolean=false)
    fun tolerance(noise:Double)=max(.35,noise.coerceIn(.35,1.5))
    fun reference(d:LocalDate)=if(d in Official.start..Official.end)Official.weight(d) else null
    fun compare(actual:Double,expected:Double,tolerance:Double):Status=when{
        actual<expected-tolerance->Status.ATTENTION
        actual+1e-9>=expected->Status.ON_TRACK
        else->Status.UNCERTAIN
    }
    fun weekly(input:List<Weighing>,now:LocalDate,outliers:Set<LocalDate>,noise:Double):List<Week>{
        val xs=MemoryCore.normalize(input.filter{it.date<=now&&it.date<=Official.end&&it.date>=Official.start})
        val result=mutableListOf<Week>()
        var limit:LocalDate?=null
        for(i in xs.indices.reversed()){
            val b=xs[i]
            if(limit?.let{b.date>it}==true||b.date in outliers||b.imported||b.fasting==null)continue
            val a=xs.take(i).asReversed().takeWhile{days(it.date,b.date)<=8}.filter{
                days(it.date,b.date)>=7 && it.date !in outliers && !it.imported && it.fasting==b.fasting &&
                    xs.none{r->r.date in it.date..b.date&&SafetyCore.hasAcuteRisk(r)}
            }.minByOrNull{abs(days(it.date,b.date)-7)}?:continue
            val span=days(a.date,b.date)
            val observed=(a.kg-b.kg)*7/span
            val expected=(Official.weight(a.date)-Official.weight(b.date))*7/span
            val t=tolerance(noise)
            val status=if(observed>a.kg*.01)Status.REVIEW else compare(observed,expected,t)
            result.add(Week(a.date,b.date,observed,expected,t,status))
            limit=a.date
            if(result.size>=12)break
        }
        return result.asReversed()
    }
    // Keep actual warnings, but not informational history/missing-field notes on the home screen.
    fun importantMessages(safety:SafetyCore.Result):List<String>{
        if(safety.level==SafetyCore.Level.URGENT)return listOf(SafetyCore.URGENT_MESSAGE)
        if(safety.level!=SafetyCore.Level.REVIEW)return emptyList()
        return safety.messages.filterNot{it.startsWith("Histórico informado")||it.startsWith("Sintomas não informados")||
            it.startsWith("Dados de recuperação incompletos")||it.startsWith("Pressão não informada")}
    }
    fun evaluate(p:Profile,input:List<Weighing>,now:LocalDate):Review{
        val xs=MemoryCore.normalize(input.filter{it.date<=now})
        val w=xs.lastOrNull()?:return Review(Status.NO_DATA,detail="Registre uma pesagem.")
        val t=StatisticalCore.trend(xs)
        val safety=SafetyCore.evaluate(p,xs,t)
        val weeks=weekly(xs,now,t.outliers,t.noise)
        val next=EvaluationPolicy.freshness(w.date,now,w.kg,false).nextEvaluation
        val required=if(next!=null&&w.date>=Official.start&&w.date<Official.end)
            (Official.weight(w.date)-Official.weight(next))*7/days(w.date,next) else null
        val pace=if(t.n>=4&&t.span>=14&&w.date !in t.outliers) -t.daily*7 else null
        val gap=reference(w.date)?.let{w.kg-it}
        val warning=importantMessages(safety).firstOrNull()
        fun result(status:Status,detail:String,health:String?=warning,urgent:Boolean=false)=Review(status,weeks,pace,required,gap,detail,health,urgent)
        if(safety.level==SafetyCore.Level.URGENT)return result(Status.REVIEW,"Segurança imediata",SafetyCore.URGENT_MESSAGE,true)
        if(safety.level==SafetyCore.Level.REVIEW)return result(Status.REVIEW,"A evolução precisa de revisão.",warning)
        if(input.any{it.date>now}||days(w.date,now)>7)return result(Status.NO_DATA,"Atualize a pesagem.")
        if(GoalPolicy.needsConfirmation(xs,t)||w.date in t.outliers)return result(Status.UNCERTAIN,"Confirme a última pesagem.")
        if(GoalPolicy.reached(xs,t))return result(Status.REACHED,"Objetivo registrado; acompanhe manutenção.")
        if(w.date<Official.start)return result(Status.BEFORE_PLAN,"O plano começa em "+Official.start+".")
        if(now>Official.end)return result(Status.UNCERTAIN,"Prazo encerrado; revise o planejamento.")
        val latest=weeks.lastOrNull()?.takeIf{it.to==w.date}
        if(latest==null||t.noise>1.5)return result(Status.UNCERTAIN,if(t.noise>1.5)"Oscilações elevadas; aguarde novas pesagens." else "Aguardando intervalo semanal comparável.")
        val prior=weeks.getOrNull(weeks.lastIndex-1)
        val tol=tolerance(t.noise)
        if(latest.status==Status.REVIEW)return result(Status.REVIEW,"Variação rápida a conferir.","Revise uma redução rápida com profissional antes de alterar a rotina.")
        if(latest.status==Status.ATTENTION){
            val sustained=prior?.let{it.status==Status.ATTENTION&&days(it.to,latest.from) in 0.0..2.0}==true &&
                gap!=null&&gap>tol&&pace!=null&&required!=null&&pace<required-tol
            return if(sustained)result(Status.BEHIND,"Dois intervalos abaixo da referência e atraso acumulado.")
                else result(Status.ATTENTION,"Último intervalo abaixo da referência; confira a rotina sem compensar.")
        }
        if(gap!=null&&gap>tol)return result(Status.UNCERTAIN,"Ritmo recente melhor, mas ainda há diferença acumulada.")
        if(latest.status==Status.ON_TRACK&&gap!=null&&gap < -tol)return result(Status.AHEAD,"Peso abaixo da referência planejada.")
        return if(latest.status==Status.ON_TRACK)result(Status.ON_TRACK,"Perda compatível com a referência semanal.")
            else result(Status.UNCERTAIN,"Diferença dentro da margem de oscilação.")
    }
    fun forecastStatus(f:PredictionCore.Forecast?,now:LocalDate,review:Review):Status{
        if(f==null||!ForecastFeedback.eligibleForecast(f)||now>Official.end||
            review.status in setOf(Status.REVIEW,Status.NO_DATA,Status.REACHED))return Status.UNCERTAIN
        return classifyForecastDates(f.centralDate,f.conservativeDate,f.optimisticDate,review.status)
    }
    fun classifyForecastDates(central:LocalDate?,conservative:LocalDate?,optimistic:LocalDate?,status:Status):Status {
        if(optimistic==null && (central!=null||conservative!=null))return Status.UNCERTAIN
        if(central!=null&&optimistic!=null&&optimistic>central)return Status.UNCERTAIN
        if(conservative!=null&&(central==null||conservative<central))return Status.UNCERTAIN
        if(central!=null&&central<=Official.end&&conservative!=null&&conservative<=Official.end)return Status.ON_TRACK
        if(status==Status.BEHIND&&(central==null||central>Official.end)&&(optimistic==null||optimistic>Official.end))return Status.BEHIND
        return Status.UNCERTAIN
    }
}
''')
p=app/"Ui.kt"
edit(p,'        InsightAction(s,now,details)','        CompactProgress(s,now,details)')
# The existing weekly freshness/confirmation banners remain; avoid duplicate lengthy recovery card.
s=p.read_text()
s=s.replace('        else if(review)Panel{StatusLine("Segurança e recuperação",e!!.safety.messages.firstOrNull()?:e.strategy.title,Amber)}\n','')
s=s.replace('        if(urgent)Panel{StatusLine("Atendimento urgente",SafetyCore.URGENT_MESSAGE,Red)}\n','')
home=s.index('@Composable private fun Home(')
at=s.index('    ScrollContent{',home)+len('    ScrollContent{')
s=s[:at]+'\n        HomeHealthAlert(s,now)'+s[at:]
# Keep the primary action at the top of the dashboard, below urgent notices.
# The full-size summary remains scrollable; no duplicate action is introduced.
button='        Primary("REGISTRAR PESAGEM",click=add)'
assert s.count(button)==1,"Expected one dashboard primary action"
s=s.replace(button+'\n','',1)
a=s.index('        Surface(shape=RoundedCornerShape(30.dp)',s.index('@Composable private fun Home('))
s=s[:a]+button+'\n'+s[a:]
s=s.replace('PremiumMetric("Última variação",signed(e?.actualLoss?.let{-it}),"down",Modifier.weight(1f),"Entre avaliações")','PremiumMetric("Desde a última pesagem",signed(s.weights.getOrNull(s.weights.lastIndex-1)?.let{w.kg-it.kg}),"down",Modifier.weight(1f),"Variação registrada")')
s=s.replace('Panel("Plano atual"){Two("Calorias / dia","'+chr(36)+'{s.profile.calories} kcal","Cardio / sessão","'+chr(36)+'{s.profile.cardioMinutes} min");Small("Previsão de chegada: "+(if(prediction!=null)dateText(prediction.centralDate) else "—"))}','Fold("Plano atual"){Two("Calorias / dia","'+chr(36)+'{s.profile.calories} kcal","Cardio / sessão","'+chr(36)+'{s.profile.cardioMinutes} min")}')
# Replace the old graph card, keeping the rest of Evolution and the existing month/history sections.
lines=s.splitlines(keepends=True)
indices=[i for i,l in enumerate(lines) if 'WeightChart(shown,' in l]
assert len(indices)==1,"Expected a single history chart"
i=indices[0]
lines[i]='''    ProgressCharts(s,shown,LocalCivilDate.current,showForecast){showForecast=it}
'''
s=''.join(lines)
a=s.index('@Composable private fun WeightChart(')
b=s.index('@Composable private fun Field(',a)
s=s[:a]+s[b:]
s=s.replace('Medições reais e tendências independentes.','Peso registrado, referência semanal e previsão.')
s=s.replace('Small("AÇÃO PRIORITÁRIA DA SEMANA",Lilac)','Small("ORIENTAÇÃO E DETALHES",Lilac)')
s=s.replace('PREMIUM • 0.20.1','PREMIUM • 0.21.0').replace('Interface 0.20.1 Premium','Interface 0.21.0 Premium')
p.write_text(s)
with p.open("a") as f:
    f.write('''
private fun progressColor(status:VisualProgress.Status):Color=when(status){
    VisualProgress.Status.ON_TRACK,VisualProgress.Status.AHEAD->Green
    VisualProgress.Status.BEHIND->Red
    VisualProgress.Status.ATTENTION,VisualProgress.Status.REVIEW->Amber
    else->MainText
}
private fun usableProgressForecast(s:UiState,now:LocalDate,r:VisualProgress.Review):PredictionCore.Forecast? {
    val latest=s.weights.filter{it.date<=now}.maxByOrNull{it.date}?:return null
    val e=s.evaluation?.takeIf{it.current==latest}?:return null
    if(s.weights.any{it.date>now}||days(latest.date,now)>7||r.status in setOf(VisualProgress.Status.REVIEW,VisualProgress.Status.REACHED,VisualProgress.Status.NO_DATA))return null
    if(e.planObservation?.pending==true||GoalPolicy.needsConfirmation(s.weights,e.trend)||latest.date in e.trend.outliers)return null
    return e.forecast.takeIf{ForecastFeedback.eligibleForecast(it)&&it.points.firstOrNull()?.date==latest.date&&ForecastFeedback.matchesOrigin(it,s.weights)&&it.points.all{p->p.optimistic.isFinite()&&p.central.isFinite()&&p.conservative.isFinite()&&p.optimistic<=p.central&&p.central<=p.conservative}}
}
@Composable private fun HomeHealthAlert(s:UiState,now:LocalDate){
    val r=remember(s.profile,s.weights,now){VisualProgress.evaluate(s.profile,s.weights,now)}
    val message=r.health?:return
    Panel{
        StatusLine(if(r.urgent)"Atendimento urgente" else "Alerta de saúde",message,if(r.urgent)Red else Amber)
    }
}
@Composable private fun CompactProgress(s:UiState,now:LocalDate,details:()->Unit){
    val r=remember(s.profile,s.weights,now){VisualProgress.evaluate(s.profile,s.weights,now)}
    val forecast=usableProgressForecast(s,now,r)
    Panel("Status da semana"){
        Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(10.dp)){
            Box(Modifier.size(10.dp).clip(RoundedCornerShape(10.dp)).background(progressColor(r.status)))
            Text(r.status.title,color=progressColor(r.status),fontWeight=FontWeight.Bold,fontSize=22.sp,modifier=Modifier.weight(1f))
            TextButton(onClick=details){Text("Detalhes")}
        }
        if(r.status in setOf(VisualProgress.Status.ATTENTION,VisualProgress.Status.BEHIND,VisualProgress.Status.NO_DATA,VisualProgress.Status.UNCERTAIN,VisualProgress.Status.BEFORE_PLAN))Small(r.detail,progressColor(r.status))
        if(r.status !in setOf(VisualProgress.Status.REVIEW,VisualProgress.Status.REACHED,VisualProgress.Status.NO_DATA)){
            Two("Perda estimada / sem",kg(r.pace),"Referência / sem",kg(r.required))
            Small("Previsão para 100 kg: "+(forecast?.let{dateText(it.centralDate)}?:"Ainda não disponível"))
            r.gap?.let{gap->Small("Diferença acumulada: "+kg(kotlin.math.abs(gap))+
                if(gap>0)" acima do peso planejado" else if(gap<0)" abaixo do peso planejado" else " na referência")}
            val last=s.weights.filter{it.date<=now}.maxByOrNull{it.date}
            if(last!=null&&now>=Official.start&&now<Official.end&&last.kg>Official.goal)
                Small("Média matemática restante: "+kg((last.kg-Official.goal)*7/days(now,Official.end))+"/sem · não é uma prescrição.")
        }
    }
}
@Composable private fun ProgressCharts(s:UiState,shown:List<Weighing>,now:LocalDate,showForecast:Boolean,onForecast:(Boolean)->Unit){
    val r=remember(s.profile,s.weights,now){VisualProgress.evaluate(s.profile,s.weights,now)}
    val forecast=usableProgressForecast(s,now,r)
    Panel("Evolução do peso"){
        HistoryProgressChart(s.weights,shown,now,r)
        Row(horizontalArrangement=Arrangement.spacedBy(12.dp)){Small("● Peso registrado",Purple);Small("— Tendência histórica",MainText)}
        Small("Cor da tendência: verde no ritmo · branco em observação · amarelo atenção · vermelho atraso.")
        Small("– – Meta planejada · faixa de comparação",Muted)
        Small("Tendência histórica suaviza oscilações. A referência começa em 01/12/2026. A faixa é uma margem de comparação, não um limite de saúde.")
    }
    Panel("Ritmo semanal"){
        if(r.weeks.isEmpty())Small("Ainda não há duas pesagens comparáveis com intervalo de 7–8 dias após o início do plano.")
        else WeeklyProgressBars(r.weeks.takeLast(6),r.status)
        Small("Valores em kg por semana · verde: no ritmo; branco: oscilação; amarelo: atenção; vermelho: atraso sustentado.")
        Small("A referência é matemática, não uma perda mínima obrigatória. Não compense atrasos.")
    }
    Panel("Previsão até 100 kg"){
        Row(verticalAlignment=Alignment.CenterVertically){Switch(checked=showForecast,onCheckedChange=onForecast,enabled=forecast!=null);Spacer(Modifier.width(8.dp));Text("Mostrar projeção")}
        if(forecast==null)Small("Projeção indisponível: atualize os registros ou confira alertas de saúde e medições antes de interpretá-la.")
        else{
            val status=VisualProgress.forecastStatus(forecast,now,r)
            val color=progressColor(status)
            Text(dateText(forecast.centralDate),color=color,fontSize=24.sp,fontWeight=FontWeight.Bold)
            Small(when(status){VisualProgress.Status.ON_TRACK->"Cenários compatíveis com o prazo";VisualProgress.Status.BEHIND->"Projeção indica atraso sustentado";else->if(forecast.centralDate?.let{it>Official.end}==true)"Cenário central após o prazo; ainda há incerteza" else "Previsão em observação: existe incerteza"},color)
            if(showForecast)ForecastProgressChart(forecast,status)
            Two("Cenário mais rápido",dateText(forecast.optimisticDate),"Cenário mais lento",dateText(forecast.conservativeDate))
            Small("Prazo planejado: "+Official.end.br()+" · cenários condicionais, não garantias ou metas adicionais.")
        }
    }
}
@Composable private fun HistoryProgressChart(all:List<Weighing>,shown:List<Weighing>,now:LocalDate,review:VisualProgress.Review){
    val ws=remember(shown,now){shown.filter{it.date<=now}.sortedBy{it.date}}
    if(ws.isEmpty()){Small("Sem pesagens no período.");return}
    val start=ws.first().date;val end=ws.last().date
    val span=days(start,end).coerceAtLeast(1.0)
    val trend=remember(all,start,end){StatisticalCore.smoothed(all.filter{it.date<=end}.sortedBy{it.date}).filter{it.first>=start}}
    val official=remember(start,end){(listOf(maxOf(start,Official.start),minOf(end,Official.end))+Official.weeks.filter{it in start..end}).filter{it in start..end&&it in Official.start..Official.end}.distinct().sorted().map{it to Official.weight(it)}}
    val margin=remember(all,end){VisualProgress.tolerance(StatisticalCore.trend(MemoryCore.normalize(all.filter{it.date<=end})).noise)}
    val values=ws.map{it.kg}+trend.map{it.second}+official.flatMap{listOf(it.second-margin,it.second+margin)}
    val low=(values.minOrNull()!!-2).coerceAtLeast(0.0);val high=values.maxOrNull()!!+2
    var selected by remember(ws){mutableStateOf<Weighing?>(null)}
    Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically){
        Column(Modifier.height(212.dp).width(49.dp),verticalArrangement=Arrangement.SpaceBetween){repeat(5){Small(fmt(high-(high-low)*it/4))}}
        Canvas(Modifier.weight(1f).height(212.dp).semantics{contentDescription="Evolução histórica do peso; toque para consultar uma pesagem."}.pointerInput(ws,span){detectTapGestures{off->
            val d=start.plusDays((off.x/size.width*span).roundToLong().coerceIn(0,span.toLong()))
            selected=ws.minByOrNull{abs(days(it.date,d))}
        }}){
            fun xy(d:LocalDate,k:Double)=Offset((days(start,d)/span*size.width).toFloat(),((high-k)/(high-low)*size.height).toFloat())
            repeat(5){i->val y=size.height*i/4;drawLine(Border,Offset(0f,y),Offset(size.width,y),strokeWidth=1.dp.toPx())}
            fun line(points:List<Pair<LocalDate,Double>>,color:Color,dash:Boolean=false){
                points.zipWithNext().forEach{(a,b)->drawLine(color,xy(a.first,a.second),xy(b.first,b.second),strokeWidth=2.4.dp.toPx(),cap=StrokeCap.Round,pathEffect=if(dash)PathEffect.dashPathEffect(floatArrayOf(8f,6f))else null)}
            }
            if(ws.size>1){
                val area=Path().apply{moveTo(xy(ws.first().date,ws.first().kg).x,size.height);ws.forEach{val pt=xy(it.date,it.kg);lineTo(pt.x,pt.y)};lineTo(xy(ws.last().date,ws.last().kg).x,size.height);close()}
                drawPath(area,Brush.verticalGradient(listOf(Purple.copy(alpha=.20f),Purple.copy(alpha=.02f))))
            }
            if(official.size>1){
                val band=Path().apply{official.forEachIndexed{i,p->val q=xy(p.first,p.second+margin);if(i==0)moveTo(q.x,q.y)else lineTo(q.x,q.y)};official.asReversed().forEach{val q=xy(it.first,it.second-margin);lineTo(q.x,q.y)};close()}
                drawPath(band,Muted.copy(alpha=.10f))
            }
            line(official,Muted,true)
            trend.zipWithNext().forEach{(a,b)->
                val week=review.weeks.firstOrNull{a.first>=it.from&&b.first<=it.to}
                val status=if(week!=null&&week==review.weeks.lastOrNull()&&review.status==VisualProgress.Status.BEHIND)review.status else week?.status
                drawLine(status?.let(::progressColor)?:MainText,xy(a.first,a.second),xy(b.first,b.second),strokeWidth=2.8.dp.toPx(),cap=StrokeCap.Round)
            }
            line(ws.map{it.date to it.kg},Purple)
            ws.forEach{drawCircle(Lilac,3.dp.toPx(),xy(it.date,it.kg))}
            selected?.let{drawCircle(MainText,6.dp.toPx(),xy(it.date,it.kg),style=Stroke(2.dp.toPx()))}
        }
    }
    Row(Modifier.fillMaxWidth().padding(start=49.dp),horizontalArrangement=Arrangement.SpaceBetween){Small(start.br());if(end!=start)Small(end.br())}
    selected?.let{w->Text(w.date.br()+" · "+kg(w.kg),color=Lilac);VisualProgress.reference(w.date)?.let{Small("Meta na data: "+kg(it)+" · diferença "+signed(w.kg-it))}}
        ?:Small("Toque em uma pesagem para ver os detalhes.")
}
@Composable private fun WeeklyProgressBars(weeks:List<VisualProgress.Week>,overall:VisualProgress.Status){
    val low=minOf(0.0,weeks.minOf{min(it.actual,it.expected)})-.1
    val high=maxOf(.5,weeks.maxOf{max(it.actual,it.expected)})+.1
    Canvas(Modifier.fillMaxWidth().height(130.dp).semantics{contentDescription=weeks.joinToString("; "){it.to.br()+": "+kg(it.actual)+" observada; referência "+kg(it.expected)}}){
        fun y(value:Double)=((high-value)/(high-low)*size.height).toFloat()
        val slot=size.width/weeks.size
        drawLine(Muted.copy(alpha=.5f),Offset(0f,y(0.0)),Offset(size.width,y(0.0)))
        weeks.forEachIndexed{i,w->
            val x=slot*i+slot*.5f
            val top=min(y(w.actual),y(0.0));val height=abs(y(w.actual)-y(0.0)).coerceAtLeast(2f)
            val barStatus=if(i==weeks.lastIndex&&overall==VisualProgress.Status.BEHIND)overall else w.status
            drawRoundRect(progressColor(barStatus).copy(alpha=.85f),Offset(x-slot*.24f,top),Size(slot*.48f,height),androidx.compose.ui.geometry.CornerRadius(4.dp.toPx()))
            drawLine(Lilac,Offset(x-slot*.36f,y(w.expected)),Offset(x+slot*.36f,y(w.expected)),strokeWidth=2.dp.toPx())
        }
    }
    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceEvenly){weeks.forEach{w->Small(w.to.format(DateTimeFormatter.ofPattern("dd/MM")))}}
    val last=weeks.last()
    Two("Último intervalo",kg(last.actual)+"/sem","Referência",kg(last.expected)+"/sem")
    Small("Traço lilás: referência de cada intervalo. Barras abaixo de zero: ganho de peso.")
}
@Composable private fun ForecastProgressChart(f:PredictionCore.Forecast,status:VisualProgress.Status){
    val points=remember(f){f.points.filter{it.date<=Official.end}.sortedBy{it.date}}
    if(points.size<2){Small("Sem horizonte futuro suficiente.");return}
    val start=points.first().date;val end=points.last().date
    val span=days(start,end).coerceAtLeast(1.0)
    val high=maxOf(points.maxOf{it.conservative},Official.weight(start))+2
    val low=minOf(points.minOf{it.optimistic},Official.goal)-2
    val color=progressColor(status)
    Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically){
        Column(Modifier.height(180.dp).width(49.dp),verticalArrangement=Arrangement.SpaceBetween){repeat(5){Small(fmt(high-(high-low)*it/4))}}
        Canvas(Modifier.weight(1f).height(180.dp).semantics{contentDescription="Projeção central e faixa de cenários até o prazo. "+status.title}){
            fun xy(d:LocalDate,k:Double)=Offset((days(start,d)/span*size.width).toFloat(),((high-k)/(high-low)*size.height).toFloat())
            repeat(5){i->val y=size.height*i/4;drawLine(Border,Offset(0f,y),Offset(size.width,y))}
            val band=Path().apply{points.forEachIndexed{i,p->val q=xy(p.date,p.optimistic);if(i==0)moveTo(q.x,q.y)else lineTo(q.x,q.y)};points.asReversed().forEach{val q=xy(it.date,it.conservative);lineTo(q.x,q.y)};close()}
            drawPath(band,color.copy(alpha=.12f))
            points.zipWithNext().forEach{(a,b)->
                drawLine(Muted,xy(a.date,Official.weight(a.date)),xy(b.date,Official.weight(b.date)),strokeWidth=1.5.dp.toPx(),pathEffect=PathEffect.dashPathEffect(floatArrayOf(7f,6f)))
                drawLine(color,xy(a.date,a.central),xy(b.date,b.central),strokeWidth=2.8.dp.toPx(),cap=StrokeCap.Round)
                drawLine(color.copy(alpha=.45f),xy(a.date,a.optimistic),xy(b.date,b.optimistic),strokeWidth=1.dp.toPx())
                drawLine(color.copy(alpha=.45f),xy(a.date,a.conservative),xy(b.date,b.conservative),strokeWidth=1.dp.toPx())
            }
        }
    }
    Row(Modifier.fillMaxWidth().padding(start=49.dp),horizontalArrangement=Arrangement.SpaceBetween){Small(start.br());Small(end.br())}
    Row(horizontalArrangement=Arrangement.spacedBy(12.dp)){Small("— Projeção central",color);Small("– – Meta planejada",Muted)}
    Small("Área colorida: faixa de cenários, não intervalo de confiança clínico.")
}
''')
# Preserve old tests and add model regressions; no health or weight data is mutated.
p=root/"engine/src/test/kotlin/br/projeto100/engine/SelfTest.kt"
s=p.read_text()
i=s.index('        test("Mifflin–St Jeor: 2372 kcal/dia")')
s=s[:i]+'''        test("Visual: ritmo comparável, referência e alertas compactos"){
            val start=Official.start
            val p=Profile()
            val xs=(0..5).map{val d=start.plusWeeks(it.toLong());Weighing(d,Official.weight(d),fasting=true,sleep=4,fatigue=1,strength=Strength.STABLE,symptoms=setOf(Symptom.NONE),systolic=120,diastolic=80)}
            val now=xs.last().date
            val weeks=VisualProgress.weekly(xs,now,emptySet(),.35)
            check(weeks.size==5&&weeks.all{it.status==VisualProgress.Status.ON_TRACK})
            check(VisualProgress.evaluate(p,xs,now).status==VisualProgress.Status.ON_TRACK)
            check(VisualProgress.weekly(xs.map{it.copy(fasting=null)},now,emptySet(),.35).isEmpty())
            check(VisualProgress.weekly(xs.map{it.copy(imported=true)},now,emptySet(),.35).isEmpty())
            check(VisualProgress.weekly(xs.take(1),now,emptySet(),.35).isEmpty())
            val plateau=xs.map{it.copy(kg=142.2)}
            check(VisualProgress.evaluate(p,plateau,now).status==VisualProgress.Status.BEHIND)
            check(VisualProgress.evaluate(p,plateau.take(2),plateau[1].date).status==VisualProgress.Status.ATTENTION)
            check(VisualProgress.evaluate(p,xs,now.plusDays(8)).status==VisualProgress.Status.NO_DATA)
            check(VisualProgress.evaluate(p,xs+xs.last().copy(date=now.plusDays(1)),now).status==VisualProgress.Status.NO_DATA)
            check(VisualProgress.evaluate(p,xs.dropLast(1)+xs.last().copy(symptoms=setOf(Symptom.CHEST_PAIN)),now).urgent)
            check(VisualProgress.reference(start.minusDays(1))==null)
            check(VisualProgress.importantMessages(SafetyCore.Result(SafetyCore.Level.NORMAL,listOf("Histórico informado"))).isEmpty())
            check(VisualProgress.compare(.8,1.0,.35)==VisualProgress.Status.UNCERTAIN)
            check(VisualProgress.compare(.4,1.0,.35)==VisualProgress.Status.ATTENTION)
            val end=Official.end
            check(VisualProgress.classifyForecastDates(end.minusWeeks(2),end,end.minusWeeks(4),VisualProgress.Status.ON_TRACK)==VisualProgress.Status.ON_TRACK)
            check(VisualProgress.classifyForecastDates(end.minusWeeks(2),end.plusWeeks(4),end.minusWeeks(4),VisualProgress.Status.ON_TRACK)==VisualProgress.Status.UNCERTAIN)
            check(VisualProgress.classifyForecastDates(end.plusWeeks(4),null,end.plusWeeks(1),VisualProgress.Status.BEHIND)==VisualProgress.Status.BEHIND)
            check(VisualProgress.classifyForecastDates(end.plusWeeks(4),null,end.plusWeeks(1),VisualProgress.Status.ON_TRACK)==VisualProgress.Status.UNCERTAIN)
            check(VisualProgress.forecastStatus(null,now,VisualProgress.evaluate(p,xs,now))==VisualProgress.Status.UNCERTAIN)
            check(VisualProgress.classifyForecastDates(end.minusWeeks(2),end,null,VisualProgress.Status.ON_TRACK)==VisualProgress.Status.UNCERTAIN)
            check(VisualProgress.classifyForecastDates(end.minusWeeks(2),end,end.plusWeeks(1),VisualProgress.Status.ON_TRACK)==VisualProgress.Status.UNCERTAIN)
            check(VisualProgress.classifyForecastDates(end,null,null,VisualProgress.Status.BEHIND)==VisualProgress.Status.UNCERTAIN)
            val later=xs+xs.last().copy(date=now.plusDays(1))
            check(VisualProgress.evaluate(p,later,now.plusDays(1)).status==VisualProgress.Status.UNCERTAIN)
            check(VisualProgress.compare(.9999999999,1.0,.35)==VisualProgress.Status.ON_TRACK)
        }
'''+s[i:]
p.write_text(s)
nav=root/"app/src/androidTest/java/br/projeto100/app/NavigationTest.kt"
edit(nav,"PREMIUM • 0.20.1","PREMIUM • 0.21.0")
edit(nav,'        compose.onNodeWithText("155,0 kg").assertExists()','''        compose.onNodeWithText("155,0 kg").assertExists()
        compose.onNodeWithText("Status da semana").assertExists()
        compose.onNodeWithText("AÇÃO PRIORITÁRIA DA SEMANA").assertDoesNotExist()''')
edit(nav,'        compose.onNodeWithText("AÇÃO PRIORITÁRIA DA SEMANA").assertExists()','        compose.onNodeWithText("ORIENTAÇÃO E DETALHES").assertExists()')
edit(nav,'        compose.onNodeWithText("Primeiro registro").assertExists()','''        compose.onNodeWithText("Primeiro registro").assertExists()
        compose.onNodeWithText("Evolução do peso").assertExists()
        compose.onNodeWithText("Ritmo semanal").assertExists()
        compose.onNodeWithText("Previsão até 100 kg").assertExists()''')
# The compact health notice can push the primary button below the fold.
# Scroll to the real interactive node before invoking it, and await the destination.
edit(nav,'''        compose.onNodeWithText("REGISTRAR PESAGEM").performClick()
        compose.onNodeWithText("Peso em kg").assertExists()''','''        compose.onNodeWithText("REGISTRAR PESAGEM").performScrollTo().assertIsDisplayed().performClick()
        compose.waitUntil(15000){compose.onAllNodesWithText("Peso em kg").fetchSemanticsNodes().isNotEmpty()}
        compose.onNodeWithText("Peso em kg").assertExists()''')
edit(root/"app/build.gradle.kts",'versionCode = 25; versionName = "0.20.1"','versionCode = 26; versionName = "0.21.0"')
for p in (root/"scripts/build.sh",root/"scripts/build-windows.ps1"):
    s,n=re.subn(r'Projeto100-\d+\.\d+\.\d+-debug\.apk',"Projeto100-0.21.0-debug.apk",p.read_text())
    assert n>=2,"Missing output/checksum names"
    p.write_text(s)
print("0.21.0: compact status, history, weekly reference and conditional forecast charts")
