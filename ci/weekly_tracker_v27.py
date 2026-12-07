from pathlib import Path
import re
root=Path("Projeto100")
app=root/"app/src/main/java/br/projeto100/app"
engine=root/"engine/src/main/kotlin/br/projeto100/engine"

(engine/"WeeklyTracker.kt").write_text('''package br.projeto100.engine

import java.time.*
import java.time.temporal.TemporalAdjusters
import kotlin.math.*

/** Weight-only tracking. Forecast is statistical, not a measurement of energy expenditure. */
object WeeklyTracker {
    enum class Status(val title:String){WAIT("Aguardando"),LOW("Abaixo do esperado"),NORMAL("No ritmo"),HIGH("Acima do esperado"),CHECK("Confirme a pesagem"),GOAL("Meta atingida")}
    data class Interval(val from:Weighing,val to:Weighing,val loss:Double,val target:Double?,val status:Status){
        val span:Double get()=days(from.date,to.date)
    }
    data class Forecast(val rate:Double,val slow:Double,val fast:Double,val base:Weighing){
        fun at(date:LocalDate,r:Double=rate):Double=base.kg*exp(-r*max(0.0,days(base.date,date)))
        fun arrival(r:Double=rate):LocalDate? {
            if(base.kg<=Official.goal)return base.date
            if(r<=0.0)return null
            val n=ln(base.kg/Official.goal)/r
            return if(n.isFinite()&&n<=730)base.date.plusDays(ceil(n).toLong()) else null
        }
    }
    data class Review(val latest:Weighing?,val next:LocalDate?,val weekly:Interval?,val month:Interval?,val gap:Double?,val target:Double?,val pace:Double?,val forecast:Forecast?,val status:Status,val stale:Boolean,val safety:String?)
    fun monday(d:LocalDate)=d.with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY))
    fun valid(xs:List<Weighing>,now:LocalDate)=xs.filter{it.date<=now&&it.kg.isFinite()&&it.kg in 25.0..400.0}.sortedBy{it.date}.distinctBy{it.date}
    // One representative per calendar week: prefer the earliest day, closest to Monday.
    fun samples(xs:List<Weighing>,now:LocalDate)=valid(xs,now).groupBy{monday(it.date)}.values.map{it.first()}.sortedBy{it.date}
    fun reference(d:LocalDate):Double?=if(d<Official.start)null else Official.weight(d)
    fun classify(loss:Double,target:Double,margin:Double=.2):Status=when{
        loss<target-margin->Status.LOW
        loss>target+margin->Status.HIGH
        else->Status.NORMAL
    }
    fun interval(a:Weighing,b:Weighing):Interval {
        val n=days(a.date,b.date)
        val target=if(n>0&&a.date>=Official.start)Official.weight(a.date)-Official.weight(b.date) else null
        val loss=a.kg-b.kg
        val status=when{
            n<=0->Status.WAIT
            abs(loss)/a.kg*7/n>.02->Status.CHECK
            loss/a.kg*7/n>.01->Status.CHECK
            target==null->Status.WAIT
            else->classify(loss,target,.2*sqrt(n/7))
        }
        return Interval(a,b,loss,target,status)
    }
    fun intervals(xs:List<Weighing>,now:LocalDate)=samples(xs,now).zipWithNext().map{(a,b)->interval(a,b)}
    fun months(xs:List<Weighing>,now:LocalDate):List<Interval>{
        val groups=valid(xs,now).groupBy{YearMonth.from(it.date)}.toSortedMap()
        return groups.mapNotNull{(month,rows)->
            val a=groups[month.minusMonths(1)]?.lastOrNull()?:rows.first()
            val b=rows.last()
            if(a.date<b.date&&days(a.date,b.date)<=40)interval(a,b) else null
        }
    }
    fun forecastStatus(f:Forecast):Status{
        val fast=f.arrival(f.fast);val slow=f.arrival(f.slow)
        return when{slow!=null&&slow<=Official.end->Status.HIGH;fast==null||fast>Official.end->Status.LOW;else->Status.NORMAL}
    }
    fun forecast(xs:List<Weighing>,now:LocalDate):Forecast?{
        val last=valid(xs,now).lastOrNull()?:return null
        if(days(last.date,now)>8||last.kg<=Official.goal)return null
        val points=samples(xs,now).filter{days(it.date,last.date) in 0.0..84.0}
        if(points.lastOrNull()?.date!=last.date)return null
        if(points.size<4||days(points.first().date,points.last().date)<21)return null
        if(intervals(points,now).takeLast(2).any{it.status==Status.CHECK})return null
        val pairs=points.indices.flatMap{i->(i+1 until points.size).mapNotNull{j->
            val n=days(points[i].date,points[j].date)
            if(n<14)null else ln(points[i].kg/points[j].kg)/n
        }}
        if(pairs.size<3)return null
        val rate=pairs.median()
        if(!rate.isFinite()||rate<=0.0||rate>ln(1.0/.99)/7)return null
        val spread=maxOf(pairs.map{abs(it-rate)}.median()*1.4826,rate*.20,.00015)
        // Conditional scenarios, not calibrated probability intervals.
        return Forecast(rate,max(0.0,rate-spread),min(ln(1.0/.99)/7,rate+spread),last)
    }
    fun review(xs:List<Weighing>,now:LocalDate):Review{
        val all=valid(xs,now);val last=all.lastOrNull()
        if(last==null)return Review(null,null,null,null,null,null,null,null,Status.WAIT,true,null)
        val recent=intervals(all,now)
        val lastWeek=recent.lastOrNull()?.takeIf{it.to.date==last.date&&it.span in 6.0..8.0}
        val month=months(all,now).lastOrNull()?.takeIf{YearMonth.from(it.to.date)==YearMonth.from(last.date)}
        val next=if(now<=Official.end)Official.weeks.firstOrNull{it>=now&&it>last.date} else null
        val stale=days(last.date,now)>8 || monday(last.date)<monday(now)
        val gap=reference(last.date)?.let{last.kg-it}
        val required=if(last.date<Official.end&&now<Official.end&&last.kg>Official.goal)(last.kg-Official.goal)*7/days(now,Official.end) else null
        val latestInterval=all.takeLast(2).takeIf{it.size==2}?.let{interval(it[0],it[1])}
        val urgent=SafetyCore.hasUrgentSymptoms(last.symptoms)
        val check=latestInterval?.status==Status.CHECK||lastWeek?.status==Status.CHECK
        val safety=when{urgent->SafetyCore.URGENT_MESSAGE;check->"Variação rápida: confira a balança. Se confirmada, procure avaliação profissional.";else->null}
        val f=if(stale||check||urgent)null else forecast(all,now)
        val status=when{
            check||urgent->Status.CHECK
            last.kg<=Official.goal&&all.dropLast(1).lastOrNull()?.kg?.let{it<=Official.goal}==true->Status.GOAL
            last.kg<=Official.goal->Status.CHECK
            stale||gap==null->Status.WAIT
            gap>.3->Status.LOW
            gap<-.3->Status.HIGH
            else->Status.NORMAL
        }
        return Review(last,next,lastWeek,month,gap,next?.let(Official::weight),required,f,status,stale,safety)
    }
}
''')
# Single entry point; legacy UI implementation stays private for compatibility with previous patches.
p=app/"Ui.kt";s=p.read_text()
a=s.index('@Composable fun ProjectApp(')
b=s.index('@Composable private fun Home(',a)
s=s[:a]+'''@Composable fun ProjectApp(vm:ProjectViewModel){
    val state by vm.state.collectAsStateWithLifecycle()
    val saving by vm.saving.collectAsStateWithLifecycle()
    val snack=remember{SnackbarHostState()}
    var tab by rememberSaveable("weekly-tracker-tab"){mutableIntStateOf(0)}
    var page by rememberSaveable("weekly-tracker-page"){mutableStateOf("")}
    var editDate by rememberSaveable{mutableStateOf<String?>(null)}
    var civilDate by remember{mutableStateOf(today())}
    LaunchedEffect(Unit){while(true){civilDate=today();kotlinx.coroutines.delay(30000)}}
    LaunchedEffect(vm){vm.notice.collect{snack.showSnackbar(it)}}
    val openRecord:()->Unit={editDate=civilDate.toString();page="record"}
    BackHandler(page.isNotEmpty()){page=""}
    CompositionLocalProvider(LocalCivilDate provides civilDate){
        Scaffold(containerColor=Bg,snackbarHost={SnackbarHost(snack)},topBar={
            TopAppBar(title={Text(when(page){"record"->"Pesagem";"settings"->"Configurações";else->"Projeto 100"},fontWeight=FontWeight.Bold)},
                navigationIcon={if(page.isNotEmpty())TextButton(onClick={page=""}){Text("Voltar")}},
                actions={if(page.isEmpty())IconButton(onClick={page="settings"},modifier=Modifier.semantics{contentDescription="Configurações"}){Glyph("settings",Lilac)}},
                colors=TopAppBarDefaults.topAppBarColors(containerColor=Bg))
        },bottomBar={if(page.isEmpty())NavigationBar(containerColor=SurfaceColor){
            listOf("Início","Evolução","Histórico").forEachIndexed{i,label->
                NavigationBarItem(selected=tab==i,onClick={tab=i},icon={Glyph(listOf("home","chart","clock")[i],if(tab==i)Lilac else Muted)},label={Text(label)},colors=NavigationBarItemDefaults.colors(indicatorColor=Raised,selectedIconColor=Lilac,selectedTextColor=Lilac))
            }
        }}){pad->Box(Modifier.padding(pad).fillMaxSize()){
            when(page){
                "record"->{val date=editDate?.let(LocalDate::parse)?:civilDate;val old=state.weights.firstOrNull{it.date==date}
                    WeightOnlyForm(old,date,civilDate,saving){w->vm.save(w,old?.date){page="";tab=0}}}
                "settings"->TrackerSettings(state.profile,saving,vm){page=""}
                else->{
                    if(state.weights.isEmpty()&&state.error!=null)Column(Modifier.padding(16.dp)){Text(state.error.orEmpty());Primary("Tentar novamente"){vm.retry()}}
                    else if(state.weights.isEmpty()&&state.busy)Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){CircularProgressIndicator()}
                    else{
                        val r=remember(state.weights,civilDate){WeeklyTracker.review(state.weights,civilDate)}
                        key(tab){when(tab){0->TrackerHome(r,civilDate,openRecord);1->TrackerEvolution(state.weights,r,civilDate);else->TrackerHistory(state.weights,civilDate){editDate=it.toString();page="record"}}}
                    }
                }
            }
        }}
    }
}
'''+s[b:]
p.write_text(s)
with p.open("a") as f:f.write('''
private fun trackerColor(status:WeeklyTracker.Status):Color=when(status){
    WeeklyTracker.Status.LOW->Red
    WeeklyTracker.Status.HIGH,WeeklyTracker.Status.GOAL->Green
    WeeklyTracker.Status.CHECK->Amber
    else->MainText
}
private fun lossText(x:Double)=if(x>=0)kg(x) else "+"+kg(-x)+" (ganho)"
@Composable private fun TrackerHome(r:WeeklyTracker.Review,now:LocalDate,add:()->Unit){
    ScrollContent{
        val w=r.latest
        r.safety?.let{Text(it,color=Amber)}
        Panel{
            Small("PESO ATUAL")
            Text(kg(w?.kg),fontSize=44.sp,fontWeight=FontWeight.Bold)
            if(w!=null)Small("Última pesagem: "+w.date.br())
            Two("Eliminados",kg(w?.let{Official.original-it.kg}),"Faltam",kg(w?.let{max(0.0,it.kg-Official.goal)}))
            LinearProgressIndicator(progress={((Official.original-(w?.kg?:Official.original))/(Official.original-Official.goal)).coerceIn(0.0,1.0).toFloat()},modifier=Modifier.fillMaxWidth(),color=Purple,trackColor=Border)
            Small("Objetivo: 100 kg · "+Official.end.br())
        }
        Primary("REGISTRAR PESAGEM",click=add)
        if(r.stale)Small("Registre a pesagem desta semana.",Amber)
        Panel("Esta semana"){
            val week=r.weekly
            if(week==null||r.stale)Small("Aguardando duas pesagens semanais comparáveis.")
            else{
                Text(week.status.title,color=trackerColor(week.status),fontSize=23.sp,fontWeight=FontWeight.Bold)
                Two("Perda registrada",lossText(week.loss),"Perda prevista",kg(week.target))
                Small(week.from.date.br()+" a "+week.to.date.br())
            }
        }
        Panel("Caminho até 100 kg"){
            val title=when(r.status){WeeklyTracker.Status.LOW->"Atrás do plano";WeeklyTracker.Status.HIGH->"À frente do plano";else->r.status.title}
            Text(title,color=trackerColor(r.status),fontSize=22.sp,fontWeight=FontWeight.Bold)
            r.gap?.takeIf{!r.stale&&r.status!=WeeklyTracker.Status.CHECK}?.let{Small(kg(abs(it)) + if(it>.05)" acima do peso planejado" else if(it<-.05)" abaixo do peso planejado" else " na referência")}
            Two("Próxima referência",kg(r.target),"Data",r.next?.br()?:"—")
            r.forecast?.let{f->
                Small("Previsão: "+(f.arrival()?.br()?:"Sem data confiável"),trackerColor(WeeklyTracker.forecastStatus(f)))
                Small(when(WeeklyTracker.forecastStatus(f)){WeeklyTracker.Status.HIGH->"Cenários dentro do prazo";WeeklyTracker.Status.LOW->"Previsão depois do prazo";else->"Prazo ainda incerto"})
            }?:Small("Previsão: aguardando histórico suficiente.")
            if(r.status==WeeklyTracker.Status.LOW&&!r.stale)Small("Acompanhe as próximas pesagens; não compense atrasos com restrições extremas.")
        }
    }
}
@Composable private fun WeightOnlyForm(old:Weighing?,date:LocalDate,now:LocalDate,saving:Boolean,submit:(Weighing)->Unit){
    var value by rememberSaveable(date.toString()){mutableStateOf(old?.kg?.let{fmt(it)}?:"")}
    var error by rememberSaveable{mutableStateOf("")}
    ScrollContent{
        Text("Registrar peso",fontSize=26.sp,fontWeight=FontWeight.Bold)
        Small(date.br())
        Field("Peso em kg",value,{value=it;error=""},true,"0,0")
        if(error.isNotEmpty())Text(error,color=Red)
        Primary(if(saving)"Salvando…" else "SALVAR PESO",!saving){
            try{val weight=value.optionalDouble()?:throw IllegalArgumentException("Informe seu peso")
                val w=old?.copy(kg=weight)?:Weighing(date,weight)
                w.validate(now);submit(w)
            }catch(e:Exception){error=e.message?.take(150)?:"Confira o peso."}
        }
        Small("De preferência, pese-se segunda-feira, ao acordar e antes do treino.")
    }
}
@Composable private fun TrackerEvolution(weights:List<Weighing>,r:WeeklyTracker.Review,now:LocalDate){
    var period by rememberSaveable{mutableIntStateOf(0)}
    val samples=remember(weights,now){WeeklyTracker.valid(weights,now)}
    val last=samples.lastOrNull()?.date?:now
    val start=when(period){0->last.minusDays(35);1->last.minusDays(90);else->samples.firstOrNull()?.date?:now}
    ScrollContent{
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(6.dp)){listOf("5 sem","3 meses","Tudo").forEachIndexed{i,t->FilterChip(selected=i==period,onClick={period=i},label={Text(t)},modifier=Modifier.weight(1f))}}
        Panel("Peso e meta"){
            TrackerChart(samples.filter{it.date>=start},null,now)
            Small("Roxo: peso registrado · tracejado: meta planejada.")
        }
        Panel("Semanas"){
            val rows=WeeklyTracker.intervals(weights,now).filter{it.to.date>=start}.takeLast(if(period==0)5 else 13).asReversed()
            if(rows.isEmpty())Small("Ainda sem intervalos.")
            else TrackerBars(rows.filter{it.span in 6.0..8.0}.take(6).asReversed(),false)
            rows.forEach{row->
                val comparable=row.span in 6.0..8.0
                Row(verticalAlignment=Alignment.CenterVertically){
                    Column(Modifier.weight(1f)){
                        Text(row.to.date.br(),fontWeight=FontWeight.Medium)
                        Small(if(comparable)row.status.title else "Intervalo de "+row.span.toInt()+" dias",if(comparable)trackerColor(row.status) else Muted)
                    }
                    Column(horizontalAlignment=Alignment.End){Text(lossText(row.loss),color=if(comparable)trackerColor(row.status) else MainText);Small("Meta "+kg(row.target))}
                }
                HorizontalDivider(color=Border)
            }
        }
        Panel("Mês"){
            r.month?.let{m->Two("Perda registrada",lossText(m.loss),"Perda prevista",kg(m.target));Small(m.from.date.br()+" a "+m.to.date.br()+" · período observado")}?:Small("Aguardando registros do mês atual.")
            val monthly=remember(weights,now){WeeklyTracker.months(weights,now).takeLast(6)}
            TrackerBars(monthly,true)
            Small("Barras: perda registrada; traços lilás: referência para as mesmas datas.")
        }
        Panel("Previsão até 100 kg"){
            val f=r.forecast
            if(f==null)Small("São necessárias pelo menos 4 pesagens em 3 semanas, com ritmo estável.")
            else{
                val at=f.arrival()
                Text(at?.br()?:"Sem data no horizonte",fontSize=24.sp,fontWeight=FontWeight.Bold,color=trackerColor(WeeklyTracker.forecastStatus(f)))
                Small("Ritmo recente estimado: "+kg(f.base.kg*(1-exp(-7*f.rate)))+"/sem")
                TrackerChart(listOf(f.base),f,now)
                Small("Projeção no prazo: "+kg(f.at(Official.end))+" · faixa "+kg(f.at(Official.end,f.fast))+" a "+kg(f.at(Official.end,f.slow)))
                Small("Estimativa condicional; pode mudar a cada semana.")
            }
            r.pace?.let{Small("Média matemática restante: "+kg(it)+"/sem")}
        }
    }
}
@Composable private fun TrackerBars(rows:List<WeeklyTracker.Interval>,monthly:Boolean){
    if(rows.isEmpty())return
    val low=minOf(0.0,rows.minOf{min(it.loss,it.target?:0.0)})-.1
    val high=maxOf(.2,rows.maxOf{max(it.loss,it.target?:0.0)})+.1
    Canvas(Modifier.fillMaxWidth().height(100.dp).semantics{contentDescription=rows.joinToString("; "){it.to.date.br()+": "+lossText(it.loss)+"; meta "+kg(it.target)}}){
        fun y(v:Double)=((high-v)/(high-low)*size.height).toFloat()
        val slot=size.width/rows.size
        drawLine(Border,Offset(0f,y(0.0)),Offset(size.width,y(0.0)))
        rows.forEachIndexed{i,w->
            val x=slot*(i+.5f)
            val top=min(y(w.loss),y(0.0))
            drawRoundRect(trackerColor(w.status).copy(alpha=.85f),Offset(x-slot*.23f,top),Size(slot*.46f,abs(y(w.loss)-y(0.0)).coerceAtLeast(2f)),androidx.compose.ui.geometry.CornerRadius(3.dp.toPx()))
            w.target?.let{drawLine(Lilac,Offset(x-slot*.35f,y(it)),Offset(x+slot*.35f,y(it)),strokeWidth=2.dp.toPx())}
        }
    }
    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceAround){rows.forEach{Small(it.to.date.format(DateTimeFormatter.ofPattern(if(monthly)"MM/yy" else "dd/MM")))}}
}
@Composable private fun TrackerChart(ws:List<Weighing>,f:WeeklyTracker.Forecast?,now:LocalDate){
    if(ws.isEmpty()){Small("Sem registros.");return}
    val first=ws.first().date
    val last=if(f!=null)maxOf(first.plusDays(1),Official.end) else maxOf(first.plusDays(1),ws.last().date)
    val span=days(first,last)
    val refs=(listOf(first,last)+Official.weeks.filter{it in first..last}).distinct().sorted().mapNotNull{d->WeeklyTracker.reference(d)?.let{d to it}}
    val future=if(f!=null)(0..32).map{first.plusDays((span*it/32).roundToLong())}.distinct() else emptyList()
    val values=ws.map{it.kg}+refs.map{it.second}+future.flatMap{d->listOf(f!!.at(d,f.fast),f.at(d,f.slow))}
    val low=values.minOrNull()!!-1;val high=values.maxOrNull()!!+1
    val color=if(f!=null)trackerColor(WeeklyTracker.forecastStatus(f)) else Purple
    Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically){
        Column(Modifier.height(170.dp).width(47.dp),verticalArrangement=Arrangement.SpaceBetween){repeat(5){Small(fmt(high-(high-low)*it/4,0))}}
        Canvas(Modifier.weight(1f).height(170.dp).semantics{contentDescription=if(f==null)"Gráfico de peso e meta" else "Gráfico de previsão e meta"}){
            fun point(d:LocalDate,k:Double)=Offset((days(first,d)/span*size.width).toFloat(),((high-k)/(high-low)*size.height).toFloat())
            repeat(5){i->val y=size.height*i/4;drawLine(Border,Offset(0f,y),Offset(size.width,y))}
            refs.zipWithNext().forEach{(a,b)->drawLine(Muted,point(a.first,a.second),point(b.first,b.second),strokeWidth=2.dp.toPx(),pathEffect=PathEffect.dashPathEffect(floatArrayOf(7f,5f)))}
            if(f!=null&&future.size>1){
                val band=Path().apply{future.forEachIndexed{i,d->val q=point(d,f.at(d,f.fast));if(i==0)moveTo(q.x,q.y)else lineTo(q.x,q.y)};future.asReversed().forEach{d->val q=point(d,f.at(d,f.slow));lineTo(q.x,q.y)};close()}
                drawPath(band,color.copy(alpha=.12f))
                future.zipWithNext().forEach{(a,b)->drawLine(color,point(a,f.at(a)),point(b,f.at(b)),strokeWidth=2.5.dp.toPx(),cap=StrokeCap.Round)}
            }else{
                ws.zipWithNext().forEach{(a,b)->drawLine(Purple,point(a.date,a.kg),point(b.date,b.kg),strokeWidth=2.5.dp.toPx(),cap=StrokeCap.Round)}
                ws.forEach{drawCircle(Lilac,3.dp.toPx(),point(it.date,it.kg))}
            }
        }
    }
    Row(Modifier.fillMaxWidth().padding(start=47.dp),horizontalArrangement=Arrangement.SpaceBetween){Small(first.format(DateTimeFormatter.ofPattern("dd/MM")));Small(last.format(DateTimeFormatter.ofPattern("dd/MM/yy")))}
}
@Composable private fun TrackerHistory(weights:List<Weighing>,now:LocalDate,edit:(LocalDate)->Unit){
    val rows=remember(weights,now){WeeklyTracker.valid(weights,now).asReversed()}
    LazyColumn(Modifier.fillMaxSize(),contentPadding=PaddingValues(16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
        item{Text("Pesagens",fontWeight=FontWeight.Bold,fontSize=24.sp);Small("Toque para corrigir um peso.")}
        items(rows,key={it.date.toString()}){w->Panel{Row(Modifier.fillMaxWidth().clickable{edit(w.date)},verticalAlignment=Alignment.CenterVertically){Column(Modifier.weight(1f)){Text(w.date.br());Small("Editar peso")};Text(kg(w.kg),fontWeight=FontWeight.Bold,fontSize=21.sp)}}}
    }
}
@Composable private fun TrackerSettings(p:Profile,saving:Boolean,vm:ProjectViewModel,close:()->Unit){
    val c=LocalContext.current
    var password by remember{mutableStateOf("")}
    var confirm by remember{mutableStateOf(false)}
    var allowed by remember{mutableStateOf(Reminder.canNotify(c))}
    val permission=rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()){allowed=Reminder.canNotify(c)}
    val backup=rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/octet-stream")){uri->if(uri!=null)vm.export(uri,password)}
    val restore=rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()){uri->if(uri!=null)vm.restore(uri,password,close)}
    if(confirm)AlertDialog(onDismissRequest={confirm=false},title={Text("Restaurar backup?")},text={Text("Substituirá o histórico atual. Exporte um backup antes.")},confirmButton={TextButton(onClick={confirm=false;restore.launch(arrayOf("application/octet-stream","*/*"))}){Text("Restaurar")}},dismissButton={TextButton(onClick={confirm=false}){Text("Cancelar")}})
    ScrollContent{
        Panel("Lembrete de segunda-feira"){
            Row(verticalAlignment=Alignment.CenterVertically){Switch(p.reminders,{vm.saveProfile(p.copy(reminders=it)){}},enabled=!saving);Spacer(Modifier.width(8.dp));Text("%02d:%02d".format(p.reminderHour,p.reminderMinute))}
            if(Build.VERSION.SDK_INT>=33&&!allowed)TextButton(onClick={permission.launch(Manifest.permission.POST_NOTIFICATIONS)}){Text("Permitir notificações")}
            if(!allowed)Small("Confira as permissões de notificação do Android.")
        }
        Panel("Backup"){
            OutlinedTextField(password,{password=it},label={Text("Senha (mín. 8 caracteres)")},visualTransformation=PasswordVisualTransformation(),singleLine=true,modifier=Modifier.fillMaxWidth())
            OutlinedButton(enabled=password.length>=8&&!saving,onClick={backup.launch("Projeto100-"+today()+".p100")},modifier=Modifier.fillMaxWidth()){Text("Exportar backup")}
            OutlinedButton(enabled=password.length>=8&&!saving,onClick={confirm=true},modifier=Modifier.fillMaxWidth()){Text("Restaurar backup")}
        }
        Small("Projeto 100 · 0.22.0 · offline")
        Small("Apenas o peso é necessário. A balança não mede ingestão, gasto energético ou composição corporal.")
    }
}
''')
# Retain database and prior engine regressions. Only the new navigation is exposed.
nav=root/"app/src/androidTest/java/br/projeto100/app/NavigationTest.kt"
nav.write_text('''package br.projeto100.app
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.*
import org.junit.Rule
import org.junit.Test
class NavigationTest{
    @get:Rule val compose=createAndroidComposeRule<MainActivity>()
    @Test fun weightOnlyNavigation(){
        compose.waitUntil(60000){compose.onAllNodesWithText("REGISTRAR PESAGEM").fetchSemanticsNodes().isNotEmpty()}
        compose.onNodeWithText("Esta semana").assertExists()
        compose.onNodeWithText("Estratégia",substring=false).assertDoesNotExist()
        compose.onNodeWithText("REGISTRAR PESAGEM").performScrollTo().assertIsDisplayed().performClick()
        compose.waitUntil(15000){compose.onAllNodesWithText("Peso em kg").fetchSemanticsNodes().isNotEmpty()}
        compose.onNodeWithText("Peso em kg").assertExists()
        compose.onNodeWithText("Em jejum?").assertDoesNotExist()
        compose.onNodeWithText("SALVAR PESO").assertExists()
        compose.onNodeWithText("Voltar",substring=false).performClick()
        compose.onNodeWithText("Evolução",substring=false).performClick()
        compose.onNodeWithText("Peso e meta").assertExists()
        compose.onNodeWithText("Semanas",substring=false).assertExists()
        compose.onNodeWithText("Histórico",substring=false).performClick()
        compose.onNodeWithText("Pesagens",substring=false).assertExists()
    }
}
''')
p=root/"engine/src/test/kotlin/br/projeto100/engine/SelfTest.kt";s=p.read_text()
i=s.index('        test("Mifflin–St Jeor: 2372 kcal/dia")')
s=s[:i]+'''        test("WeeklyTracker: peso sem dados complementares, prazo e desaceleração"){
            val start=Official.weeks.first()
            val xs=(0..6).map{val d=start.plusWeeks(it.toLong());Weighing(d,Official.weight(d))}
            val now=xs.last().date
            val r=WeeklyTracker.review(xs,now)
            check(r.weekly?.status==WeeklyTracker.Status.NORMAL)
            check(r.status==WeeklyTracker.Status.NORMAL)
            check(r.forecast!=null)
            val f=requireNotNull(r.forecast)
            check(f.at(now.plusDays(7))<f.base.kg)
            check(f.base.kg-f.at(now.plusDays(7))>f.at(now.plusDays(7))-f.at(now.plusDays(14)))
            check(WeeklyTracker.review(xs,now.plusDays(10)).stale)
            check(WeeklyTracker.review(xs.take(2),xs[1].date).forecast==null)
            check(WeeklyTracker.review(xs.map{it.copy(kg=Official.initial)},now).status==WeeklyTracker.Status.LOW)
            check(WeeklyTracker.review(xs.map{it.copy(kg=Official.initial)},now).forecast==null)
            check(WeeklyTracker.review(xs.dropLast(1)+xs.last().copy(kg=110.0),now).status==WeeklyTracker.Status.CHECK)
            check(WeeklyTracker.review(xs.filterIndexed{i,_->i!=5},now).weekly==null)
            check(WeeklyTracker.classify(.1,.8)==WeeklyTracker.Status.LOW)
            check(WeeklyTracker.classify(.8,.8)==WeeklyTracker.Status.NORMAL)
            check(WeeklyTracker.classify(1.1,.8)==WeeklyTracker.Status.HIGH)
            check(WeeklyTracker.review(xs,now.plusWeeks(1)).stale)
            check(WeeklyTracker.samples(xs+xs.last().copy(date=now.plusDays(1)),now.plusDays(1)).size==xs.size)
            check(WeeklyTracker.months(xs,now).all{it.from.date<it.to.date})
        }
'''+s[i:];p.write_text(s)
p=root/"app/build.gradle.kts";s=p.read_text();assert 'versionCode = 26; versionName = "0.21.0"' in s;p.write_text(s.replace('versionCode = 26; versionName = "0.21.0"','versionCode = 27; versionName = "0.22.0"'))
for p in (root/"scripts/build.sh",root/"scripts/build-windows.ps1"):
    s=re.sub(r'Projeto100-\d+\.\d+\.\d+-debug\.apk',"Projeto100-0.22.0-debug.apk",p.read_text());p.write_text(s)
# Preserve Monday reminder only; don't schedule extra advice or monthly notification.
p=app/"Reminder.kt";s=p.read_text()
a='val alarms=ReminderPlan.next(p,instant,goalReached)'
assert a in s,"v16 reminder scheduler anchor missing"
s=s.replace(a,a+'.filter{it.id==ReminderPlan.PRIMARY}',1)
a='val queuedToday=old==date&&oldAt<=instant.toEpochMilli()&&p.reminders&&!goalReached'
assert a in s,"v16 queued alarm anchor missing"
s=s.replace(a,'val queuedToday=id==ReminderPlan.PRIMARY&&old==date&&oldAt<=instant.toEpochMilli()&&p.reminders&&!goalReached',1)
# The old receiver also recovered daily/monthly notifications on resume. Restrict delivery itself.
start=s.index('        if(p.reminders&&!reached){',s.index('suspend fun reconcileReminders('))
end=s.index('    }finally{Reminder.schedule(c,p,reached)}',start)
s=s[:start]+'''        if(p.reminders&&!reached&&!done&&date==monday&&monday in Official.weeks&&
            !now.isBefore(ReminderPlan.primaryTime(p,date))){
            Reminder.deliver(c,repo,ReminderPlan.PRIMARY,date,"Hora da pesagem semanal",
                if(confirm)"Confira a leitura registrada." else "Registre seu peso. De preferência, em jejum, após ir ao banheiro e antes do treino.")
        }
'''+s[end:]
p.write_text(s)
# No automatic strategy notifications in the simplified UI; keep repository transactions intact.
p=app/"MainActivity.kt";s=p.read_text()
assert "pendingNotice=w;refresh.value++" in s,"Post-save notice anchor missing"
s=s.replace("pendingNotice=w;refresh.value++","pendingNotice=null;refresh.value++",1)
p.write_text(s)
# UI smoke checks: all three new tabs and one-field record form.
p=Path("ci/verify_android.sh");s=p.read_text()
s=s.replace("""grep -Fq "PREMIUM • $version" visual-evidence/tree.xml && grep -Fq '155,0 kg' visual-evidence/tree.xml""", 'grep -Fq "Projeto 100" visual-evidence/tree.xml && grep -Fq "REGISTRAR PESAGEM" visual-evidence/tree.xml')
s=s.replace('Falha: cabeçalho $version ou peso inicial de 155 kg não encontrado','Falha: tela inicial ou botão de pesagem não encontrado')
s=s.replace("'Evolução:02-evolucao' 'Estratégia:03-estrategia' 'Metas:04-metas'","'Evolução:02-evolucao' 'Histórico:03-historico' 'Início:04-inicio'")
p.write_text(s)
print("0.22.0: weight-only weekly tracker, adaptive statistical forecast, simple navigation and backup")
