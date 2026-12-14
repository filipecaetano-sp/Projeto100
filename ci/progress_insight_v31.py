from pathlib import Path
import re, shutil
root=Path("Projeto100")
engine=root/"engine/src/main/kotlin/br/projeto100/engine"
app=root/"app/src/main/java/br/projeto100/app"
shutil.copyfile("ci/ProgressInsight.kt",engine/"ProgressInsight.kt")
def rep(a,b):
    global s
    assert a in s,"Missing v31 anchor: "+a[:150]
    s=s.replace(a,b,1)

p=engine/"WeeklyTracker.kt";s=p.read_text()
rep('abs(fraction)*7/n>.02||fraction*7/n>.01','abs(fraction)*7/n>.02')
rep('val a=groups[month.minusMonths(1)]?.lastOrNull()?:rows.first()','val a=rows.first()')
rep('val points=samples(all,now)','val points=(samples(all,now).filter{monday(it.date)!=monday(last.date)}+last).sortedBy{it.date}')
rep('val required=remainingAverage(planningWeight,now)','val required=remainingAverage(last.kg,now)')
rep('return max(Official.goal,weight*exp(-rate*days(date,next)))','return max(Official.goal,weight-(weight-Official.goal)*days(date,next)/days(date,Official.end))')
rep('nextReference(planningWeight,last.date,next)','nextReference(last.kg,last.date,next)')
rep('val f=if(stale||check||urgent)null else forecast(all,now)','val f=if(urgent||stale)null else if(check)forecast(all.dropLast(1),all.dropLast(1).lastOrNull()?.date?:now) else forecast(all,now)')
rep('val safety=when{urgent->SafetyCore.URGENT_MESSAGE;check->"Variação rápida: confira a balança. Se confirmada, procure avaliação profissional.";else->null}','val safety=when{urgent->SafetyCore.URGENT_MESSAGE;check->"Variação muito incomum: confira a balança e o valor. Se persistir, procure orientação profissional.";else->null}')
p.write_text(s)

p=app/"Ui.kt";s=p.read_text()
rep('0->TrackerHome(r,civilDate,openRecord)','0->InsightHome(state.weights,r,civilDate,openRecord)')
# Real observation conditions are optional and preserved on edits.
rep('var error by rememberSaveable{mutableStateOf("")}\n    ScrollContent{\n        Text("Registrar peso"','var error by rememberSaveable{mutableStateOf("")}\n    var fasting by rememberSaveable(date.toString()){mutableStateOf(old?.fasting==true)}\n    ScrollContent{\n        Text("Registrar peso"')
rep('Field("Peso em kg",value,{value=it;error=""},true,"0,0")','Field("Peso em kg",value,{value=it;error=""},true,"0,0")\n        Row(verticalAlignment=Alignment.CenterVertically){Checkbox(checked=fasting,onCheckedChange={fasting=it});Text("Pesagem em jejum (opcional)")}')
rep('val w=old?.copy(kg=weight)?:Weighing(date,weight)','val w=old?.copy(kg=weight,fasting=if(fasting)true else old?.fasting?.let{false})?:Weighing(date,weight,fasting=if(fasting)true else null)')
rep('listOf("5 sem","3 meses","Até a meta").forEachIndexed','listOf("5 sem","3 meses","6 meses","Tudo","Até a meta").forEachIndexed')
rep('1->last.minusDays(90);else->samples.firstOrNull()?.date?:now','1->last.minusDays(90);2->last.minusDays(183);else->samples.firstOrNull()?.date?:now')
rep('Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(6.dp)){listOf("5 sem","3 meses","6 meses","Tudo","Até a meta").forEachIndexed{i,t->FilterChip(selected=i==period,onClick={period=i},label={Text(t)},modifier=Modifier.weight(1f))}}','Column{Row(horizontalArrangement=Arrangement.spacedBy(5.dp)){listOf("5 sem","3 meses","6 meses").forEachIndexed{i,t->FilterChip(selected=i==period,onClick={period=i},label={Text(t)})}};Row(horizontalArrangement=Arrangement.spacedBy(5.dp)){listOf("Tudo","Até a meta").forEachIndexed{i,t->FilterChip(selected=i+3==period,onClick={period=i+3},label={Text(t)})}}}')
rep('if(period==2)r.forecast else null,now,r.status,trend.filter{it.first>=start})','if(period==4)r.forecast else null,now,r.status,trend.filter{it.first>=start},period==4)')
rep('if(period==2&&r.forecast!=null)','if(period==4&&r.forecast!=null)')
rep('trend:List<Pair<LocalDate,Double>> = emptyList()){','trend:List<Pair<LocalDate,Double>> = emptyList(),full:Boolean=false){')
rep('val last=if(f!=null)maxOf(first.plusDays(1),Official.end) else maxOf(first.plusDays(1),ws.last().date)','val last=if(full||f!=null)maxOf(first.plusDays(1),Official.end,f?.arrival()?:Official.end,ws.last().date) else maxOf(first.plusDays(1),ws.last().date)')
rep('val color=if(f!=null)trackerColor(if(WeeklyTracker.forecastStatus(f)==WeeklyTracker.Status.LOW&&status!=WeeklyTracker.Status.LOW)WeeklyTracker.Status.NORMAL else WeeklyTracker.forecastStatus(f)) else Purple','val color=if(f!=null)Lilac else Purple')
rep('drawLine(color,point(a,f.at(a)),point(b,f.at(b)),strokeWidth=2.5.dp.toPx(),cap=StrokeCap.Round)','drawLine(color,point(a,f.at(a)),point(b,f.at(b)),strokeWidth=2.5.dp.toPx(),cap=StrokeCap.Round,pathEffect=PathEffect.dashPathEffect(floatArrayOf(8f,5f)))')
rep('else rows.filter{it.span in 6.0..8.0}.asReversed().chunked(6).forEach{TrackerBars(it,false)}','else {val comparable=rows.filter{it.span in 6.0..8.0}.asReversed();comparable.chunked(6).forEach{TrackerBars(it,false,comparable)}}')
rep('monthly.chunked(6).forEach{TrackerBars(it,true)}','monthly.chunked(6).forEach{TrackerBars(it,true,monthly)}')
rep('private fun TrackerBars(rows:List<WeeklyTracker.Interval>,monthly:Boolean){','private fun TrackerBars(rows:List<WeeklyTracker.Interval>,monthly:Boolean,scale:List<WeeklyTracker.Interval> = rows){')
rep('rows.minOf{min(it.loss,it.target?:0.0)}','scale.minOf{min(it.loss,it.target?:0.0)}')
rep('rows.maxOf{max(it.loss,it.target?:0.0)}','scale.maxOf{max(it.loss,it.target?:0.0)}')
rep('trackerColor(w.status).copy(alpha=.85f)','(if(w.loss<0)Amber else if(w.status==WeeklyTracker.Status.CHECK||w.status==WeeklyTracker.Status.OSCILLATION)Amber else Green).copy(alpha=.85f)')
rep('Small("Barras: perda registrada; traços lilás: referência para as mesmas datas.")','Small("Cada mês contém apenas as pesagens do próprio mês. A cobertura é parcial quando faltam registros nos limites do calendário. Traços lilás: referência das mesmas datas.")\n            monthly.forEach{m->Small(m.from.date.br()+" a "+m.to.date.br()+" · "+lossText(m.loss))}')
rep('Small("Roxo: pesagens · azul: tendência · cinza tracejado: meta.")','Small("Roxo: pesagens · azul: tendência · cinza tracejado: planejamento · lilás tracejado: projeção.")\n            ProgressInsight.summarize(weights,now)?.let{Small(it.explanation)}')
rep('r.pace?.let{Small("Média matemática restante: "+kg(it)+"/sem")}','r.pace?.let{Small("Média matemática restante: "+ProgressInsight.pace(it))}\n            ProgressInsight.summarize(weights,now)?.let{a->Small("Ritmo histórico: "+ProgressInsight.pace(a.historical));Small("Tendência recente: "+ProgressInsight.pace(a.recent));a.windows.forEach{w->Small("Últimos "+w.daysRequested+" dias: "+ProgressInsight.pace(w.weekly)+" (observados "+w.duration.toInt()+" dias)")}}')
rep('Small("Editar peso")','Small(ProgressInsight.change(weights.filter{it.date<w.date}.maxByOrNull{it.date},w));Small(WeeklyTracker.reference(w.date)?.let{"Planejamento: "+kg(it)}?:"Não havia meta para esta data");Small("Toque para editar")')
rep('Small("Projeto 100 · 0.24.0 · offline")','Small("Projeto 100 · 0.25.0 · offline")')
s=s.replace('WAIT("Aguardando")','WAIT("Dados insuficientes")')
p.write_text(s)
with p.open("a") as f:f.write('''
@Composable private fun InsightHome(weights:List<Weighing>,r:WeeklyTracker.Review,now:LocalDate,add:()->Unit){
    val a=remember(weights,now){ProgressInsight.summarize(weights,now)}
    var expanded by rememberSaveable{mutableStateOf(false)}
    val context=LocalContext.current
    ScrollContent{
        if(a==null){Panel("Seu progresso"){Small("Registre seu peso para iniciar a análise.")};Primary("REGISTRAR PESAGEM",click=add)}
        else{
            Panel{
                Text(a.title,fontSize=23.sp,fontWeight=FontWeight.Bold,color=if(a.safety!=null)Amber else Lilac)
                Small(a.explanation)
                Text(kg(a.latest.kg),fontSize=44.sp,fontWeight=FontWeight.Bold)
                Small(a.change)
                Small("Última pesagem: "+a.latest.date.br())
            }
            Primary("REGISTRAR PESAGEM",click=add)
            a.safety?.let{Panel("Atenção à saúde"){Text(it,color=Amber)}}
            Panel("Progresso geral"){
                Two("Peso inicial",kg(Official.original),"Objetivo",kg(Official.goal))
                Two("Eliminados",kg(a.lost),"Faltam",kg(a.remaining))
                LinearProgressIndicator(progress={ (a.percent/100).toFloat() },modifier=Modifier.fillMaxWidth(),color=Purple,trackColor=Border)
                Small(ProgressInsight.number(a.percent,1)+"% do objetivo concluído")
            }
            Panel("Estou dentro da meta?"){
                Two("Planejamento original",kg(a.planned),"Peso registrado",kg(a.latest.kg))
                Small("Ritmo recente: "+ProgressInsight.pace(a.recent))
                Small("Ritmo necessário: "+ProgressInsight.pace(a.required))
                Small(a.explanation)
            }
            Panel("Esta semana"){
                Text(a.action,fontWeight=FontWeight.Medium)
                Small("Alimentação e treinos: o peso sozinho não confirma ingestão, gasto energético ou recuperação. Não faça compensações por uma oscilação.")
                OutlinedButton(onClick={expanded=!expanded},modifier=Modifier.fillMaxWidth()){Text(if(expanded)"Ocultar detalhes" else "Ver análise detalhada")}
                if(expanded){
                    Small("Ritmo histórico: "+ProgressInsight.pace(a.historical))
                    Small("Melhor peso: "+kg(a.best))
                    Small("IMC atual: "+ProgressInsight.number(a.currentBmi,1)+" · inicial: "+ProgressInsight.number(a.initialBmi,1))
                    a.windows.forEach{w->Small("Últimos "+w.daysRequested+" dias: "+ProgressInsight.pace(w.weekly)+" · "+w.duration.toInt()+" dias observados")}
                }
                OutlinedButton(onClick={
                    val clipboard=context.getSystemService(android.content.Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
                    clipboard.setPrimaryClip(android.content.ClipData.newPlainText("Projeto 100",a.change+"\\n"+a.explanation+"\\n"+a.action+"\\nPróxima referência: "+kg(a.nextWeight)))
                },modifier=Modifier.fillMaxWidth()){Text("Copiar relatório")}
            }
            Panel("Próxima pesagem"){
                Two("Data",a.next?.br()?:"—","Referência",kg(a.nextWeight))
                Small("Referência matemática, não obrigação. Pese-se em jejum, após o banheiro e antes do treino.")
            }
            Panel("Previsão até 100 kg"){
                val f=r.forecast
                if(f==null)Small(r.forecastReason.ifEmpty{"Ainda precisamos de mais pesagens para estimar uma data."})
                else{
                    Text(f.arrival()?.br()?:"Sem data confiável",fontSize=24.sp,fontWeight=FontWeight.Bold)
                    Small("Prazo oficial: "+Official.end.br())
                    Small("Favorável: "+(f.arrival(f.fast)?.br()?:"Sem data no horizonte"))
                    Small("Conservador: "+(f.arrival(f.slow)?.br()?:"Sem data no horizonte"))
                    Small("Cenários condicionais; não são garantias nem probabilidades calibradas.")
                    if(f.base.date<a.latest.date)Small("Estimativa anterior à leitura em observação.")
                }
            }
            a.milestone?.let{m->Panel("Próxima conquista"){Text(kg(m),fontSize=26.sp,fontWeight=FontWeight.Bold);Small("Faltam "+kg(a.latest.kg-m));r.forecast?.let{f->Small("Estimativa: "+(ProgressInsight.milestone(f,m)?.br()?:"Ainda sem data"))}}}
        }
    }
}
''')
p=root/"engine/src/test/kotlin/br/projeto100/engine/SelfTest.kt";s=p.read_text()
anchor='        test("AdaptiveForecast: validação temporal sem dados futuros e cenários")'
rep(anchor,'''        test("ProgressInsight: caso de dezembro, intervalos e referência linear"){
            fun w(d:String,k:Double)=Weighing(LocalDate.parse(d),k)
            val xs=listOf(w("2026-08-30",155.0),w("2026-11-16",145.9),w("2026-11-23",143.8),w("2026-12-01",142.2),w("2026-12-07",143.1),w("2026-12-14",141.4))
            val now=xs.last().date
            val a=requireNotNull(ProgressInsight.summarize(xs,now))
            fun near(x:Double,y:Double)=check(kotlin.math.abs(x-y)<.00001)
            near(a.lost,13.6);near(a.remaining,41.4);near(a.elapsed,106.0)
            near(a.percent,13.6/55*100);near(a.historical!!,13.6*7/106)
            near(a.required!!,.828);near(a.nextWeight!!,140.572)
            val m=a.windows.single{it.daysRequested==28}
            near(m.loss,4.5);near(m.weekly,1.125)
            check(a.change.contains("1,7")&&a.change.contains("voltou a cair"))
            check(WeeklyTracker.review(xs,now).status!=WeeklyTracker.Status.CHECK)
            check(WeeklyTracker.months(xs,now).all{it.from.date.month==it.to.date.month})
            check(ProgressInsight.summarize(xs.reversed(),now)==a)
            check(ProgressInsight.summarize(emptyList(),now)==null)
            check(ProgressInsight.summarize(xs.take(1),now)?.recent==null)
            check(ProgressInsight.summarize(xs,Official.end.plusDays(1))?.next==null)
        }
'''+anchor)
p.write_text(s)
p=root/"app/src/androidTest/java/br/projeto100/app/NavigationTest.kt";s=p.read_text();s=s.replace('compose.onNodeWithText("Esta semana").assertExists()','compose.onNodeWithText("Estou dentro da meta?").assertExists()');p.write_text(s)
p=root/"app/build.gradle.kts";s=p.read_text();rep('versionCode = 30; versionName = "0.24.0"','versionCode = 31; versionName = "0.25.0"');p.write_text(s)
for p in (root/"scripts/build.sh",root/"scripts/build-windows.ps1"):
    s=p.read_text(); assert "Projeto100-0.24.0-debug.apk" in s; p.write_text(s.replace("Projeto100-0.24.0-debug.apk","Projeto100-0.25.0-debug.apk"))
print("0.25.0: integrated progress insight, non-blocking plausible fluctuation, shared scales and calendar months")
