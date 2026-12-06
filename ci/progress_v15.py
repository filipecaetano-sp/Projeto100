from pathlib import Path
root=Path("Projeto100")
engine=root/"engine/src/main/kotlin/br/projeto100/engine"
app=root/"app/src/main/java/br/projeto100/app"
(engine/"ProgressInsights.kt").write_text('''package br.projeto100.engine

import java.time.LocalDate
import java.time.YearMonth
import kotlin.math.*

/** Read-only summaries. Never modify plans, forecasts or historical measurements. */
object ProgressInsights {
    enum class Signal { INSUFFICIENT, UNUSUAL, OSCILLATION, PROGRESS, OBSERVE, PLATEAU, SLOWING, GAIN }
    data class TrendSignal(val signal:Signal,val title:String,val detail:String,val recentLoss:Double?,val priorLoss:Double?)
    data class Month(val month:YearMonth,val first:Weighing?,val last:Weighing?,val count:Int,val span:Long,
        val change:Double?,val weeklyLoss:Double?,val remaining:Double?,val partial:Boolean,val unusual:Boolean)
    data class Milestone(val target:Int?,val previous:Int,val achieved:Int,val total:Int,val remaining:Double?,val fraction:Double,val confirmation:Boolean)
    data class Action(val title:String,val message:String,val urgent:Boolean=false,val attention:Boolean=false)

    private fun observations(input:List<Weighing>,now:LocalDate)=MemoryCore.normalize(input.filter{it.date<=now})
    private fun support(xs:List<Weighing>,span:Long,minRecords:Int=4):Boolean =
        xs.size>=minRecords && days(xs.first().date,xs.last().date)>=span &&
        xs.zipWithNext().none{(a,b)->days(a.date,b.date)>14}
    private fun rate(xs:List<Weighing>):Double? =
        if(support(xs,14,3)) -7*StatisticalCore.trend(xs).daily else null

    fun signal(input:List<Weighing>,now:LocalDate):TrendSignal {
        val xs=observations(input,now)
        fun result(s:Signal,t:String,d:String,r:Double?=null,p:Double?=null)=TrendSignal(s,t,d,r,p)
        val last=xs.lastOrNull()?:return result(Signal.INSUFFICIENT,"Aguardando pesagens","Registre seu peso para iniciar a análise.")
        if(days(last.date,now)>7)return result(Signal.INSUFFICIENT,"Dados desatualizados","Atualize a pesagem antes de interpretar a tendência.")
        val recent=xs.filter{days(it.date,last.date)<=42}
        val t=StatisticalCore.trend(recent)
        if(last.date in t.outliers||GoalPolicy.needsConfirmation(xs,t)||SafetyCore.hasAcuteRisk(last))
            return result(Signal.UNUSUAL,"Leitura a conferir","Confirme a pesagem; não altere o plano a partir deste resultado.")
        val clean=recent.filter{it.date !in t.outliers}
        if(!support(clean,14)||clean.any{SafetyCore.hasAcuteRisk(it)})
            return result(Signal.INSUFFICIENT,"Ainda sem evidência suficiente","Precisamos de registros distribuídos ao longo de pelo menos duas semanas.")
        val r=-7*StatisticalCore.trend(clean).daily
        // Two non-overlapping intervals; a single spike or many same-week records cannot establish persistence.
        val early=clean.filter{days(it.date,last.date)>21}
        val late=clean.filter{days(it.date,last.date)<=21}
        val a=rate(early);val b=rate(late)
        val noiseThreshold=max(.15,2*t.noise*7/days(clean.first().date,clean.last().date).coerceAtLeast(14.0))
        if(t.noise>1.5)return result(Signal.OBSERVE,"Pesagens muito variáveis","A dispersão é alta; ainda não há evidência suficiente para classificar estagnação.",r,a)
        val previous=clean.getOrNull(clean.lastIndex-1)
        val briefRise=previous!=null&&last.kg>previous.kg&&r>noiseThreshold
        return when {
            a!=null&&b!=null&&abs(a)<=noiseThreshold&&abs(b)<=noiseThreshold&&abs(r)<=noiseThreshold ->
                result(Signal.PLATEAU,"Possível estagnação persistente","Dois períodos independentes com pouca variação estimada. Revise a qualidade dos registros antes de mudar a estratégia.",b,a)
            a!=null&&b!=null&&a-b>max(.35,noiseThreshold)&&a>noiseThreshold&&b<a*.65 ->
                result(Signal.SLOWING,"Desaceleração em observação","O ritmo recente diminuiu em relação ao período anterior. A tendência não identifica a causa.",b,a)
            briefRise -> result(Signal.OSCILLATION,"Oscilação pontual provável","A última leitura subiu, mas a tendência ainda aponta perda. Não compense uma pesagem isolada.",r,a)
            a!=null&&b!=null&&a < -noiseThreshold&&b < -noiseThreshold ->
                result(Signal.GAIN,"Aumento sustentado estimado","Os dois períodos indicam aumento. Confira a rotina e os registros, sem compensação automática.",b,a)
            abs(r)<=noiseThreshold -> result(Signal.OBSERVE,"Tendência em observação","Pouca mudança até aqui, mas sem evidência independente suficiente de platô.",r,a)
            r>noiseThreshold -> result(Signal.PROGRESS,"Tendência de redução","Os registros apontam redução de peso ao longo do tempo.",r,a)
            else -> result(Signal.OBSERVE,"Tendência em observação","Aguarde novas pesagens para distinguir variação de curto prazo.",r,a)
        }
    }

    fun months(input:List<Weighing>,now:LocalDate):List<Month>{
        val xs=observations(input,now)
        val first=xs.firstOrNull()?:return emptyList()
        val end=YearMonth.from(now);val start=maxOf(YearMonth.from(first.date),end.minusMonths(59))
        val groups=xs.groupBy{YearMonth.from(it.date)}
        val result=mutableListOf<Month>();var m=end
        while(m>=start){
            val ws=groups[m].orEmpty()
            val a=ws.firstOrNull();val b=ws.lastOrNull()
            val span=if(a!=null&&b!=null)days(a.date,b.date).toLong() else 0
            val t=if(ws.size>=4&&span>=14)StatisticalCore.trend(ws) else null
            val unusual=ws.any{SafetyCore.hasAcuteRisk(it)}||t?.outliers?.isNotEmpty()==true
            result+=Month(m,a,b,ws.size,span,if(span>0)b!!.kg-a!!.kg else null,
                if(!unusual&&support(ws,14))rate(ws) else null,b?.let{max(0.0,it.kg-Official.goal)},m==end,unusual)
            m=m.minusMonths(1)
        }
        return result
    }

    fun milestone(input:List<Weighing>,now:LocalDate):Milestone{
        val xs=observations(input,now);val steps=(150 downTo 100 step 5).toList()
        val attained=GoalPolicy.milestones(xs)
        val last=xs.lastOrNull()
        val target=steps.firstOrNull{it !in attained}
        val previous=if(target==null)100 else target+5
        val confirm=last!=null&&(GoalPolicy.needsConfirmation(xs)||last.kg<=(target?:100)&&target!=null)
        val remaining=if(target!=null&&last!=null&&!confirm)max(0.0,last.kg-target) else null
        val fraction=if(target==null)1.0 else if(remaining!=null)(1-remaining/5).coerceIn(0.0,1.0) else 0.0
        return Milestone(target,previous,attained.size,steps.size,remaining,fraction,confirm)
    }

    fun action(input:List<Weighing>,now:LocalDate,e:Evaluation?,signal:TrendSignal):Action {
        val xs=observations(input,now)
        val w=xs.lastOrNull()?:return Action("Comece com uma pesagem","Registre seu peso atual.")
        val valid=e?.takeIf{it.current==w}
        if(SafetyCore.hasUrgentSymptoms(w.symptoms)||valid?.safety?.level==SafetyCore.Level.URGENT)
            return Action("Priorize sua segurança",SafetyCore.URGENT_MESSAGE,true,true)
        if(SafetyCore.hasAcuteRisk(w)||valid?.safety?.level==SafetyCore.Level.REVIEW)
            return Action("Cuide da recuperação",valid?.safety?.messages?.firstOrNull()?:"Confira a leitura e procure avaliação profissional antes de intensificar.",attention=true)
        val fresh=EvaluationPolicy.freshness(w.date,now,w.kg,GoalPolicy.reached(xs,valid?.trend))
        if(GoalPolicy.needsConfirmation(xs,valid?.trend)||signal.signal==Signal.UNUSUAL)return Action("Confirme a pesagem","Confira o registro antes de revisar a estratégia.",attention=true)
        if(GoalPolicy.reached(xs,valid?.trend))return Action("Objetivo registrado","Converse com profissional sobre manutenção e recuperação.")
        if(fresh.stale||fresh.pending||input.any{it.date>now})return Action("Registre a avaliação semanal","Atualize o peso para que a análise use dados recentes.",attention=true)
        if(now>=Official.end)return Action("Revise o prazo","Converse com profissional; não compense atrasos.",attention=true)
        if(valid==null)return Action("Aguarde a análise","A avaliação do registro atual ainda não está disponível.")
        if(valid.planObservation?.pending==true)return Action("Observe a resposta ao plano",valid.strategy.actions.firstOrNull()?:"Acompanhe os próximos registros antes de mudar o plano.")
        if(signal.signal==Signal.PLATEAU||signal.signal==Signal.SLOWING)
            return Action("Revise os registros da semana","Confira a regularidade das pesagens e os dados de rotina antes de discutir qualquer ajuste.",attention=true)
        if(signal.signal==Signal.OSCILLATION)return Action("Mantenha a observação","Não compense uma leitura isolada; acompanhe as próximas pesagens.")
        return Action(valid.strategy.title,valid.strategy.actions.firstOrNull()?:"Continue registrando a evolução.")
    }
}
''')
# Use a single view-model derived summary in the UI; no modification to storage.
p=app/"Ui.kt"
s=p.read_text()
def replace(a,b):
    global s
    assert a in s, "UI baseline mismatch: "+a[:140]
    s=s.replace(a,b,1)
replace('PREMIUM • 0.14.0','PREMIUM • 0.15.0')
s=s.replace('Interface 0.14.0 Premium','Interface 0.15.0 Premium')
# Home: replace previous strategy preview with one decision; add near-term milestone and signal.
a=s.index('        Panel{\n            StatusLine(if(urgent)"Atendimento urgente"')
b=s.index('        Panel("Plano atual")',a)
s=s[:a]+'''        InsightAction(s,now,details)
        MilestoneCard(s,now)
'''+s[b:]
# Evolution: replace existing plain monthly list with a visual month selector.
a=s.index('    Fold("Progresso mensal")')
b=s.index('    Fold("Histórico completo',a)
s=s[:a]+'''    MonthlyProgress(s,LocalCivilDate.current)
'''+s[b:]
# Strategy: put the same priority and diagnostic at the top while retaining existing engine details.
replace('Heading("Estratégia","Seu próximo passo");','Heading("Estratégia","Seu próximo passo");InsightAction(s,LocalCivilDate.current);TrendCard(s,LocalCivilDate.current);')
# Goals: show the same milestone view above existing official calendar.
replace('item{Fold("Marcos de 5 kg",true)','item{MilestoneCard(s,now)}\n    item{Fold("Marcos de 5 kg",false)')
# Native UI components in the same source file, sharing the existing palette and assets.
s+='''
@Composable private fun InsightAction(s:UiState,now:LocalDate,details:(()->Unit)?=null){
    val signal=remember(s.weights,now){ProgressInsights.signal(s.weights,now)}
    val action=remember(s.weights,now,s.evaluation,signal){ProgressInsights.action(s.weights,now,s.evaluation,signal)}
    Panel{
        Small("AÇÃO PRIORITÁRIA DA SEMANA",Lilac)
        StatusLine(action.title,action.message,if(action.urgent)Red else if(action.attention)Amber else Lilac,if(action.attention)"alert" else "strategy")
        details?.let{OutlinedButton(onClick=it,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),shape=RoundedCornerShape(15.dp),border=BorderStroke(1.dp,Lilac.copy(alpha=.5f))){Text("Ver estratégia",Modifier.weight(1f));Glyph("arrow",Lilac,18)}}
    }
}
@Composable private fun TrendCard(s:UiState,now:LocalDate){
    val insight=remember(s.weights,now){ProgressInsights.signal(s.weights,now)}
    val color=when(insight.signal){
        ProgressInsights.Signal.PROGRESS->Green
        ProgressInsights.Signal.PLATEAU,ProgressInsights.Signal.SLOWING,ProgressInsights.Signal.GAIN,ProgressInsights.Signal.UNUSUAL->Amber
        else->Lilac
    }
    Panel{
        Small("LEITURA DA TENDÊNCIA",Lilac)
        StatusLine(insight.title,insight.detail,color,"chart")
        if(insight.priorLoss!=null&&insight.recentLoss!=null)
            Two("Ritmo anterior / sem",signed(insight.priorLoss),"Ritmo recente / sem",signed(insight.recentLoss))
        else if(insight.recentLoss!=null)Two("Perda estimada / sem",signed(insight.recentLoss),"Natureza","Tendência")
    }
}
@Composable private fun MilestoneCard(s:UiState,now:LocalDate){
    val milestone=remember(s.weights,now){ProgressInsights.milestone(s.weights,now)}
    val animated by animateFloatAsState(milestone.fraction.toFloat(),tween(850,easing=FastOutSlowInEasing),label="milestoneProgressV15")
    Panel{
        Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(10.dp)){
            Box(Modifier.size(44.dp).clip(RoundedCornerShape(15.dp)).background(Purple.copy(alpha=.18f)),contentAlignment=Alignment.Center){Glyph("goal",Lilac,25)}
            Column(Modifier.weight(1f)){Small("PRÓXIMO MARCO",Lilac);Text(milestone.target?.let{"$it kg"}?:"Marcos registrados",fontSize=26.sp,fontWeight=FontWeight.Bold)}
            Small("${milestone.achieved}/${milestone.total}",Lilac)
        }
        if(milestone.confirmation)Small("Confirme a leitura antes de concluir o próximo marco.",Amber)
        else if(milestone.target!=null) {
            LinearProgressIndicator(progress={animated},modifier=Modifier.fillMaxWidth().height(8.dp).clip(RoundedCornerShape(8.dp)),color=Lilac,trackColor=Border)
            Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){Small("${milestone.previous} kg");Small("Faltam "+kg(milestone.remaining),Lilac);Small("${milestone.target} kg")}
        } else Small("Todos os marcos foram registrados; acompanhe a manutenção.")
    }
}
@Composable private fun MonthlyProgress(s:UiState,now:LocalDate){
    val months=remember(s.weights,now){ProgressInsights.months(s.weights,now)}
    if(months.isEmpty())return
    var monthKey by rememberSaveable{mutableStateOf(months.first().month.toString())}
    val index=months.indexOfFirst{it.month.toString()==monthKey}.coerceAtLeast(0)
    val month=months[index]
    val names=listOf("Janeiro","Fevereiro","Março","Abril","Maio","Junho","Julho","Agosto","Setembro","Outubro","Novembro","Dezembro")
    Panel{
        Small("RELATÓRIO MENSAL",Lilac)
        Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically){
            TextButton(onClick={monthKey=months[index+1].month.toString()},enabled=index<months.lastIndex){Text("‹",fontSize=24.sp)}
            Column(Modifier.weight(1f),horizontalAlignment=Alignment.CenterHorizontally){
                Text(names[month.month.monthValue-1]+" "+month.month.year,fontWeight=FontWeight.Bold)
                Small(if(month.partial)"Mês em andamento" else "Mês encerrado")
            }
            TextButton(onClick={monthKey=months[index-1].month.toString()},enabled=index>0){Text("›",fontSize=24.sp)}
        }
        key(month.month){
            val reveal=remember{Animatable(0f)}
            LaunchedEffect(reveal){reveal.animateTo(1f,tween(750,easing=FastOutSlowInEasing))}
            val ws=s.weights.filter{java.time.YearMonth.from(it.date)==month.month&&it.date<=now}.sortedBy{it.date}
            if(ws.size>=2){
                Canvas(Modifier.fillMaxWidth().height(94.dp).semantics{contentDescription="Evolução do peso no mês selecionado"}){
                    val min=ws.minOf{it.kg}-.5;val max=ws.maxOf{it.kg}+.5
                    fun xy(w:Weighing)=Offset((w.date.dayOfMonth-1f)/(month.month.lengthOfMonth()-1f)*size.width,((max-w.kg)/(max-min)*size.height).toFloat())
                    repeat(3){i->val y=size.height*i/2;drawLine(Border,Offset(0f,y),Offset(size.width,y))}
                    clipRect(right=size.width*reveal.value){
                        ws.zipWithNext().forEach{(a,b)->drawLine(Lilac,xy(a),xy(b),strokeWidth=3.dp.toPx(),cap=StrokeCap.Round)}
                        ws.forEach{drawCircle(Lilac,3.dp.toPx(),xy(it))}
                    }
                }
                Two("Primeiro registro",kg(month.first?.kg),"Último registro",kg(month.last?.kg))
                Two("Variação observada",signed(month.change),"Ritmo de perda / sem",signed(month.weeklyLoss))
            }else Small(if(ws.isEmpty())"Nenhum registro neste mês." else "Apenas uma pesagem; ainda não é possível calcular a variação.")
            Two("Registros","${month.count}","Até 100 kg no último registro",kg(month.remaining))
            Small(if(month.unusual)"Leituras a conferir; ritmo não estimado." else "Dados observados • ${month.span} dias entre registros. Ritmo estimado somente com dados suficientes.")
        }
    }
}
'''
p.write_text(s)
# Test the analytical contract independently of Compose and the database.
p=root/"engine/src/test/kotlin/br/projeto100/engine/SelfTest.kt"
s=p.read_text()
anchor='        test("Mifflin–St Jeor: 2372 kcal/dia")'
assert anchor in s
i=s.index(anchor)
s=s[:i]+'''        test("Insight: platô exige dois períodos distintos com dados suficientes"){
            val start=date.plusWeeks(1)
            val xs=(0..10).map{Weighing(start.plusDays(it*4L),142.0)}
            check(ProgressInsights.signal(xs,xs.last().date).signal==ProgressInsights.Signal.PLATEAU)
            check(ProgressInsights.signal(xs.takeLast(5),xs.last().date).signal!=ProgressInsights.Signal.PLATEAU)
            val weekly=(0..6).map{Weighing(start.plusWeeks(it.toLong()),142.0)}
            check(ProgressInsights.signal(weekly,weekly.last().date).signal==ProgressInsights.Signal.PLATEAU)
            check(ProgressInsights.signal(xs,xs.last().date.plusDays(8)).signal==ProgressInsights.Signal.INSUFFICIENT)
        }
        test("Insight: pesagem isolada não determina estagnação"){
            val xs=(0..10).map{Weighing(date.plusDays(it*4L),142.0-it*.4+(if(it==10) .7 else 0.0))}
            check(ProgressInsights.signal(xs,xs.last().date).signal==ProgressInsights.Signal.OSCILLATION)
        }
        test("Insight: relatório mensal usa somente observações reais e separa meses vazios"){
            val xs=listOf(Weighing(date,142.2),Weighing(date.plusDays(7),141.0),Weighing(date.plusMonths(2),139.0))
            val m=ProgressInsights.months(xs,date.plusMonths(2))
            check(m.size==3&&m[0].partial&&m[0].change==null&&m[1].count==0&&m[1].remaining==null)
            close(m[2].change!!,-1.2);check(m[2].weeklyLoss==null)
            check(ProgressInsights.months(xs,date).single().count==1)
        }
        test("Insight: marcos seguem cruzamentos plausíveis, nunca perdem conquistas"){
            val m=ProgressInsights.milestone(seed,date)
            check(m.target==140&&m.achieved==2);close(m.remaining!!,2.2)
            val higher=seed+Weighing(date.plusDays(7),146.0)
            check(ProgressInsights.milestone(higher,higher.last().date).target==140)
            check(ProgressInsights.milestone(seed+Weighing(date.plusDays(1),100.0),date.plusDays(1)).confirmation)
        }
        test("Insight: segurança supera metas e sugestões"){
            val x=w.copy(symptoms=setOf(Symptom.CHEST_PAIN))
            val list=seed.dropLast(1)+x
            val action=ProgressInsights.action(list,date,null,ProgressInsights.signal(list,date))
            check(action.urgent&&action.message==SafetyCore.URGENT_MESSAGE)
            check(ProgressInsights.action(seed,date.plusDays(9),evaluation,ProgressInsights.signal(seed,date.plusDays(9))).attention)
        }
'''+s[i:]
p.write_text(s)
# UI smoke covers the new cards and month navigation.
p=root/"app/src/androidTest/java/br/projeto100/app/NavigationTest.kt"
s=p.read_text().replace("PREMIUM • 0.14.0","PREMIUM • 0.15.0")
s=s.replace('        compose.onNodeWithText("Primeiro registro").assertExists()','''        compose.onNodeWithText("Primeiro registro").assertExists()
        compose.onNodeWithText("RELATÓRIO MENSAL").assertExists()
''')
s=s.replace('        compose.onNodeWithText("Seu próximo passo").assertExists()','''        compose.onNodeWithText("Seu próximo passo").assertExists()
        compose.onNodeWithText("AÇÃO PRIORITÁRIA DA SEMANA").assertExists()
        compose.onNodeWithText("LEITURA DA TENDÊNCIA").assertExists()
''')
p.write_text(s)
p=root/"app/build.gradle.kts"
s=p.read_text();assert 'versionCode = 14; versionName = "0.14.0"' in s
p.write_text(s.replace('versionCode = 14; versionName = "0.14.0"','versionCode = 15; versionName = "0.15.0"'))
p=root/"scripts/build.sh";p.write_text(p.read_text().replace("Projeto100-0.14.0-debug.apk","Projeto100-0.15.0-debug.apk"))
p=Path("ci/smoke_v13.sh");p.write_text(p.read_text().replace("PREMIUM • 0.14.0","PREMIUM • 0.15.0"))
print("0.15: evidence-based stagnation, monthly report, milestone and weekly priority integrated")
