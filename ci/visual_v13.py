from pathlib import Path
import textwrap

root=Path("Projeto100")
ui=root/"app/src/main/java/br/projeto100/app/Ui.kt"
s=ui.read_text()
def replace(a,b):
    global s
    assert a in s, "UI baseline mismatch: "+a[:140]
    s=s.replace(a,b,1)
def section(a,b,content):
    global s
    i=s.index(a);j=s.index(b,i)
    s=s[:i]+textwrap.dedent(content).strip()+"\n"+s[j:]

# Real, packaged native vector assets, with a shared 24 dp visual grid.
paths={
"home":["M3,11 L12,3 L21,11 M6,10 V21 H10 V15 H14 V21 H18 V10"],
"chart":["M4,4 V20 H21 M7,8 L12,13 L16,10 L21,16","M17,16 H21 V12"],
"strategy":["M12,3 A9,9 0,1 1,11.99,3 Z","M12,6 V8 M12,16 V18 M6,12 H8 M16,12 H18 M9,15 L15,9"],
"goal":["M12,3 A9,9 0,1 1,11.99,3 Z","M12,7 A5,5 0,1 1,11.99,7 Z","M12,11 A1,1 0,1 1,11.99,11 Z"],
"settings":["M12,5 A7,7 0,1 1,11.99,5 Z M12,9 A3,3 0,1 1,11.99,9 Z","M12,2 V5 M12,19 V22 M2,12 H5 M19,12 H22 M5,5 L7,7 M17,17 L19,19 M5,19 L7,17 M17,7 L19,5"],
"plus":["M12,5 V19 M5,12 H19"],
"check":["M5,12 L10,17 L19,7"],
"alert":["M12,3 A9,9 0,1 1,11.99,3 Z","M12,6 V13 M12,17 V17.1"],
"down":["M5,6 L12,13 L19,20 M12,20 H19 V13"],
"clock":["M12,3 A9,9 0,1 1,11.99,3 Z","M12,6 V12 L16,15"],
"chevron":["M8,10 L12,14 L16,10"],
"arrow":["M4,12 H20 M15,7 L20,12 L15,17"],
"scale":["M5,4 H19 Q21,4 21,6 V19 Q21,21 19,21 H5 Q3,21 3,19 V6 Q3,4 5,4 Z","M8,10 A4,4 0,0 1,16,10 M12,10 L14,7"],
}
res=root/"app/src/main/res/drawable"
for name,parts in paths.items():
    xml=['<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24">']
    for part in parts:
        xml.append('<path android:pathData="'+part+'" android:fillColor="@android:color/transparent" android:strokeColor="#FFFFFFFF" android:strokeWidth="1.8" android:strokeLineCap="round" android:strokeLineJoin="round"/>')
    xml.append('</vector>')
    (res/("premium_"+name+".xml")).write_text("\n".join(xml))
# Distinctive geometric brand emblem, actual asset (not a screenshot).
(res/"premium_mark.xml").write_text('''<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="48dp" android:height="48dp" android:viewportWidth="48" android:viewportHeight="48">
<path android:fillColor="#342354" android:pathData="M24,1 A23,23 0,1 1,23.99,1 Z"/>
<path android:fillColor="#A855F7" android:pathData="M24,5 A19,19 0,1 1,23.99,5 Z" android:fillAlpha="0.18"/>
<path android:strokeColor="#C084FC" android:strokeWidth="2.7" android:strokeLineCap="round" android:strokeLineJoin="round" android:fillColor="#00000000" android:pathData="M12,17 L20,25 L27,20 L36,32 M29,32 H36 V25"/>
<path android:fillColor="#F5F3FF" android:pathData="M12,17 A2,2 0,1 1,11.99,17 Z M36,32 A2,2 0,1 1,35.99,32 Z"/>
</vector>''')
replace("import androidx.compose.foundation.*", """import androidx.compose.foundation.selection.selectable
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.draw.rotate
import androidx.compose.foundation.*""")
section('@Composable private fun Glyph(', '@Composable private fun Fold(', '''
@Composable private fun Glyph(kind:String,color:Color=Muted,sizeDp:Int=24){
    val asset=when(kind){
        "home"->R.drawable.premium_home;"chart"->R.drawable.premium_chart;"strategy"->R.drawable.premium_strategy
        "goal"->R.drawable.premium_goal;"settings"->R.drawable.premium_settings;"plus"->R.drawable.premium_plus
        "check"->R.drawable.premium_check;"alert"->R.drawable.premium_alert;"down"->R.drawable.premium_down
        "clock"->R.drawable.premium_clock;"arrow"->R.drawable.premium_arrow;"scale"->R.drawable.premium_scale
        else->R.drawable.premium_chevron
    }
    Icon(painterResource(asset),contentDescription=null,tint=color,modifier=Modifier.size(sizeDp.dp))
}
@Composable private fun PremiumNav(tab:Int,tabs:List<String>,icons:List<String>,onSelect:(Int)->Unit){
    Surface(color=Bg,modifier=Modifier.fillMaxWidth()){
        Row(Modifier.navigationBarsPadding().padding(start=12.dp,end=12.dp,top=6.dp,bottom=10.dp)
            .clip(RoundedCornerShape(26.dp)).background(Color(0xFF1B1428)).padding(5.dp),
            horizontalArrangement=Arrangement.spacedBy(3.dp)){
            tabs.forEachIndexed{i,label->
                val active=tab==i
                val progress by animateFloatAsState(if(active)1f else 0f,tween(260,easing=FastOutSlowInEasing),label="tabSelection")
                val source=remember{MutableInteractionSource()};val pressed by source.collectIsPressedAsState()
                val scale by animateFloatAsState(if(pressed).92f else 1f,tween(150),label="navPress")
                Column(Modifier.weight(1f).heightIn(min=64.dp).clip(RoundedCornerShape(19.dp))
                    .background(Brush.verticalGradient(listOf(Purple.copy(alpha=.36f*progress),Purple.copy(alpha=.09f*progress))))
                    .selectable(selected=active,interactionSource=source,indication=LocalIndication.current,role=Role.Tab,onClick={onSelect(i)})
                    .graphicsLayer{scaleX=scale;scaleY=scale}.padding(vertical=8.dp),
                    horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.Center){
                    Glyph(icons[i],if(active)Lilac else Muted,23)
                    Spacer(Modifier.height(4.dp))
                    Text(label,color=if(active)MainText else Muted,fontSize=11.sp,fontWeight=if(active)FontWeight.Bold else FontWeight.Medium,maxLines=1)
                    Spacer(Modifier.height(4.dp))
                    Box(Modifier.width((5f+13f*progress).dp).height(3.dp).clip(RoundedCornerShape(4.dp)).background(Lilac.copy(alpha=progress)))
                }
            }
        }
    }
}
''')
section('@Composable private fun Fold(', '@Composable private fun StatusLine(', '''
@Composable private fun Fold(title:String,initiallyOpen:Boolean=false,content:@Composable ColumnScope.()->Unit){
    var expanded by rememberSaveable(title){mutableStateOf(initiallyOpen)}
    val angle by animateFloatAsState(if(expanded)180f else 0f,tween(220),label="foldArrow")
    Panel{
        Row(Modifier.fillMaxWidth().heightIn(min=48.dp).clickable(role=Role.Button){expanded=!expanded},verticalAlignment=Alignment.CenterVertically){
            Box(Modifier.size(36.dp).clip(RoundedCornerShape(12.dp)).background(Purple.copy(alpha=.13f)),contentAlignment=Alignment.Center){Glyph("strategy",Lilac,19)}
            Spacer(Modifier.width(11.dp))
            Text(title,modifier=Modifier.weight(1f),fontWeight=FontWeight.SemiBold)
            Box(Modifier.rotate(angle)){Glyph("chevron",Lilac)}
        }
        if(expanded){HorizontalDivider(color=Border);content()}
    }
}
''')
section('@Composable private fun Primary(', '@Composable private fun ScrollContent(', '''
@Composable private fun Primary(label:String,enabled:Boolean=true,click:()->Unit){
    val source=remember{MutableInteractionSource()};val pressed by source.collectIsPressedAsState()
    val scale by animateFloatAsState(if(pressed&&enabled).945f else 1f,tween(145),label="premiumButtonPress")
    val glow by animateFloatAsState(if(pressed&&enabled).3f else 1f,tween(180),label="buttonHighlight")
    val shape=RoundedCornerShape(20.dp)
    val fill=if(enabled)listOf(Color(0xFFAC65FF),Color(0xFF7441ED),Color(0xFF5526AE)) else listOf(Raised,Raised)
    Surface(modifier=Modifier.fillMaxWidth().graphicsLayer{scaleX=scale;scaleY=scale},shape=shape,color=SurfaceColor,
        border=BorderStroke(1.dp,if(enabled)Color.White.copy(alpha=.36f*glow) else Border),shadowElevation=if(enabled)8.dp else 0.dp){
        Row(Modifier.fillMaxWidth().heightIn(min=66.dp).background(Brush.horizontalGradient(fill))
            .clickable(interactionSource=source,indication=LocalIndication.current,enabled=enabled,role=Role.Button,onClick=click)
            .padding(horizontal=15.dp,vertical=12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(13.dp)){
            Box(Modifier.size(40.dp).clip(RoundedCornerShape(13.dp)).background(Color.White.copy(alpha=.18f)),contentAlignment=Alignment.Center){Glyph(if(label=="REGISTRAR PESAGEM")"scale" else "check",if(enabled)Color.White else Muted,22)}
            Column(Modifier.weight(1f)){
                Text(label,color=if(enabled)Color.White else Muted,fontWeight=FontWeight.Bold,fontSize=15.sp,letterSpacing=.2.sp)
                if(label=="REGISTRAR PESAGEM")Text("Atualizar minha evolução",color=Color.White.copy(alpha=.85f),fontSize=11.sp)
            }
            Glyph("arrow",if(enabled)Color.White else Muted,22)
        }
    }
}
''')
# Navigation: more visible transition; version unmistakable even after reinstall.
a=s.index('bottomBar={if(page.isEmpty())NavigationBar(')
b=s.index('}){pad->',a)
s=s[:a]+'bottomBar={if(page.isEmpty())PremiumNav(tab,tabs,icons){tab=it}'+s[b:]
replace('alpha=.72f+.28f*entrance.value;translationY=(1f-entrance.value)*8.dp.toPx()', 'alpha=.25f+.75f*entrance.value;translationY=(1f-entrance.value)*20.dp.toPx()')
replace('entrance.animateTo(1f,tween(220,easing=FastOutSlowInEasing))','entrance.animateTo(1f,tween(310,easing=FastOutSlowInEasing))')
replace('title={Column{Text(if(page=="settings")"Configurações" else if(page=="record")"Pesagem" else "Projeto 100",fontWeight=FontWeight.Bold,letterSpacing=0.2.sp)}','title={Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(10.dp)){Image(painterResource(R.drawable.premium_mark),contentDescription=null,modifier=Modifier.size(42.dp));Column{Text(if(page=="settings")"Configurações" else if(page=="record")"Pesagem" else "Projeto 100",fontWeight=FontWeight.Bold,letterSpacing=0.2.sp);Small("PREMIUM • 0.13.0",Lilac)}}')
# The distinctive redesign is a new dashboard, not another color adjustment.
section('@Composable private fun Home(', '@Composable private fun Strategy(', '''
@Composable private fun Home(s:UiState,add:()->Unit,details:()->Unit){
    val w=s.weights.last();val e=s.evaluation;val now=LocalCivilDate.current
    val reached=GoalPolicy.reached(s.weights,e?.trend)
    val fresh=EvaluationPolicy.freshness(w.date,now,w.kg,reached)
    val suspect=remember(s.weights,e?.trend){GoalPolicy.needsConfirmation(s.weights,e?.trend)}
    val journey=((Official.original-w.kg)/(Official.original-Official.goal)).coerceIn(0.0,1.0)
    val plan=((Official.initial-w.kg)/(Official.initial-Official.goal)).coerceIn(0.0,1.0)
    val next=fresh.nextEvaluation
    val urgent=SafetyCore.hasUrgentSymptoms(w.symptoms)||e?.safety?.level==SafetyCore.Level.URGENT
    val review=e?.safety?.level==SafetyCore.Level.REVIEW
    val prediction=e?.forecast?.takeIf{ForecastFeedback.eligibleForecast(it)&&!fresh.stale&&!suspect&&!urgent}
    val original=s.weights.firstOrNull{it.date==Official.origin}
    val earlier=s.weights.firstOrNull{it.date==Seed.reportDate}
    val arc=remember{Animatable(0f)}
    LaunchedEffect(journey,suspect){arc.animateTo(if(suspect)0f else journey.toFloat(),tween(1150,easing=FastOutSlowInEasing))}
    ScrollContent{
        if(urgent)Panel{StatusLine("Atendimento urgente",SafetyCore.URGENT_MESSAGE,Red)}
        else if(review)Panel{StatusLine("Segurança e recuperação",e!!.safety.messages.firstOrNull()?:e.strategy.title,Amber)}
        if(suspect)Panel{StatusLine("Confirme a pesagem","Confira a leitura. Se a redução abrupta for real, procure avaliação profissional.",Amber)}
        Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.SpaceBetween){
            Column{Text("Sua evolução",fontWeight=FontWeight.Bold,fontSize=24.sp);Small("Desde agosto de 2026")}
            Surface(shape=RoundedCornerShape(50),color=Raised){Text("100 kg",Modifier.padding(horizontal=13.dp,vertical=8.dp),color=Lilac,fontWeight=FontWeight.Bold)}
        }
        Surface(shape=RoundedCornerShape(30.dp),border=BorderStroke(1.dp,Color(0xFF5B3B85)),color=SurfaceColor,modifier=Modifier.fillMaxWidth()){
            Column(Modifier.background(Brush.verticalGradient(listOf(Color(0xFF352151),Color(0xFF20162E),Color(0xFF14101D)))).padding(16.dp),verticalArrangement=Arrangement.spacedBy(12.dp)){
                Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(11.dp)){
                    Box(Modifier.size(44.dp).clip(RoundedCornerShape(15.dp)).background(Color(0xFF553583)),contentAlignment=Alignment.Center){Glyph("clock",Color.White,23)}
                    Column(Modifier.weight(1f)){
                        Small(if(earlier!=null)"Peso informado • ${earlier.date.br()}" else "Referência de início • ${Official.origin.br()}",Lilac)
                        Text(kg(earlier?.kg?:original?.kg?:Official.original),fontWeight=FontWeight.Bold,fontSize=27.sp)
                    }
                    Glyph("down",Lilac,27)
                }
                if(original!=null)Small("Registro de 30/08: ${kg(original.kg)}")
                else Small("Referência de 30/08: 155,0 kg • registro ausente",Amber)
                HorizontalDivider(color=Color.White.copy(alpha=.10f))
                Box(Modifier.fillMaxWidth().heightIn(min=214.dp),contentAlignment=Alignment.Center){
                    Canvas(Modifier.size(208.dp).semantics{contentDescription=if(suspect)"Peso a confirmar" else "${fmt(journey*100,0)}% da jornada"}){
                        val stroke=16.dp.toPx();val inset=stroke/2+5.dp.toPx();val sz=Size(size.width-2*inset,size.height-2*inset)
                        drawArc(Color.White.copy(alpha=.09f),135f,270f,false,Offset(inset,inset),sz,style=Stroke(stroke,cap=StrokeCap.Round))
                        val sweep=270f*arc.value
                        if(!suspect&&sweep>.01f){
                            drawArc(Purple.copy(alpha=.16f),135f,sweep,false,Offset(inset,inset),sz,style=Stroke(stroke+15.dp.toPx(),cap=StrokeCap.Round))
                            drawArc(Brush.sweepGradient(listOf(Color(0xFF7441ED),Color(0xFFE0A7FF),Color(0xFFB25DFA),Color(0xFF7441ED))),135f,sweep,false,Offset(inset,inset),sz,style=Stroke(stroke,cap=StrokeCap.Round))
                            val theta=Math.toRadians((135+sweep).toDouble());val r=sz.width/2
                            val dot=Offset(size.width/2+r*cos(theta).toFloat(),size.height/2+r*sin(theta).toFloat())
                            drawCircle(Color.White,4.dp.toPx(),dot)
                        }
                    }
                    Column(horizontalAlignment=Alignment.CenterHorizontally){
                        Small(if(suspect)"PESO A CONFIRMAR" else "PESO ATUAL",Lilac)
                        Text(fmt(w.kg),fontSize=49.sp,fontWeight=FontWeight.Bold,letterSpacing=(-1.8).sp)
                        Text("kg",color=Muted,fontSize=16.sp)
                        Spacer(Modifier.height(5.dp))
                        Text(if(suspect)"—" else "${fmt(journey*100,1)}%",color=Lilac,fontWeight=FontWeight.Bold,fontSize=21.sp)
                    }
                }
                Row(horizontalArrangement=Arrangement.spacedBy(8.dp)){
                    PremiumMetric("Eliminados",kg(if(suspect)null else Official.original-w.kg),"down",Modifier.weight(1f))
                    PremiumMetric("Faltam",kg(if(suspect)null else max(0.0,w.kg-Official.goal)),"goal",Modifier.weight(1f))
                }
                if(!suspect){
                    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){Small("Plano desde 142,2 kg");Small("${fmt(plan*100,1)}%",Lilac)}
                    LinearProgressIndicator(progress={plan.toFloat()},modifier=Modifier.fillMaxWidth().height(5.dp).clip(RoundedCornerShape(8.dp)),color=Lilac,trackColor=Color.White.copy(alpha=.09f))
                }
                Small("Última pesagem • ${w.date.br()}")
            }
        }
        Primary("REGISTRAR PESAGEM",click=add)
        if(fresh.pending||fresh.stale)Panel{StatusLine(if(fresh.pending)"Avaliação pendente" else "Atualize a pesagem",fresh.message?:"Uma nova pesagem atualiza sua análise.",Amber,"clock")}
        Row(horizontalArrangement=Arrangement.spacedBy(10.dp)){
            PremiumMetric("Próxima meta",kg(next?.let(Official::weight)),"goal",Modifier.weight(1f),next?.br()?:if(reached)"Concluída" else "—")
            PremiumMetric("Última variação",signed(e?.actualLoss?.let{-it}),"down",Modifier.weight(1f),"Entre avaliações")
        }
        Panel{
            StatusLine(if(urgent)"Atendimento urgente" else if(fresh.stale)"Atualize sua pesagem" else e?.strategy?.title?:"Analisando",
                if(urgent)"Priorize sua segurança." else if(fresh.stale)"Os dados precisam ser atualizados." else e?.classification?:"Calculando sua evolução",
                if(urgent)Red else if(review||fresh.stale)Amber else Lilac,"strategy")
            if(!urgent&&!fresh.stale&&!review)e?.strategy?.actions?.firstOrNull()?.let{Text(it,style=MaterialTheme.typography.bodyMedium)}
            OutlinedButton(onClick=details,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),shape=RoundedCornerShape(15.dp),border=BorderStroke(1.dp,Lilac.copy(alpha=.5f))){Text("Ver estratégia",Modifier.weight(1f));Glyph("arrow",Lilac,18)}
        }
        Panel("Plano atual"){Two("Calorias / dia","${s.profile.calories} kcal","Cardio / sessão","${s.profile.cardioMinutes} min");Small("Previsão de chegada: "+(if(prediction!=null)dateText(prediction.centralDate) else "—"))}
    }
}
@Composable private fun PremiumMetric(label:String,value:String,kind:String,modifier:Modifier=Modifier,foot:String?=null){
    Surface(modifier=modifier,shape=RoundedCornerShape(19.dp),color=Color(0xFF21182F),border=BorderStroke(1.dp,Color(0xFF3C2C55))){
        Column(Modifier.padding(12.dp),verticalArrangement=Arrangement.spacedBy(6.dp)){
            Box(Modifier.size(34.dp).clip(RoundedCornerShape(11.dp)).background(Purple.copy(alpha=.19f)),contentAlignment=Alignment.Center){Glyph(kind,Lilac,19)}
            Small(label)
            Text(value,fontSize=23.sp,fontWeight=FontWeight.Bold,letterSpacing=(-.4).sp)
            foot?.let{Small(it)}
        }
    }
}
''')
# Full measured history and its provenance visible outside chart filters.
replace('Heading("Evolução","Seu progresso em números");Row','''Heading("Evolução","Seu progresso em números")
    Panel{
        Row(horizontalArrangement=Arrangement.spacedBy(10.dp)){
            PremiumMetric("Primeiro registro",kg(s.weights.first().kg),"clock",Modifier.weight(1f),s.weights.first().date.br())
            PremiumMetric("Peso atual",kg(s.weights.last().kg),"scale",Modifier.weight(1f),s.weights.last().date.br())
        }
        Small("Histórico completo • "+s.weights.size+" registros")
    }
    Row''')
replace('reveal.animateTo(1f,tween(680,easing=FastOutSlowInEasing))','reveal.animateTo(1f,tween(1050,easing=FastOutSlowInEasing))')
replace('height(236.dp)','height(260.dp)')
replace('height(236.dp)','height(260.dp)')
replace('else 2.6.dp.toPx()','else 3.5.dp.toPx()')
replace('Purple.copy(alpha=.23f),Purple.copy(alpha=.015f)','Lilac.copy(alpha=.35f),Purple.copy(alpha=.025f)')
replace('if(w.imported)"Importado · condições desconhecidas"','if(w.imported&&w.date==Seed.reportDate)"Peso informado em conversa · condições desconhecidas" else if(w.imported)"Importado · condições desconhecidas"')
replace('Interface 0.12.0','Interface 0.13.0 Premium')
ui.write_text(s)

# Recovered historical statement. Official planning dates and equations remain intact.
model=root/"engine/src/main/kotlin/br/projeto100/engine/Models.kt"
m=model.read_text()
assert 'object Seed {\n    val weights = """2026-08-30 155.0' in m
m=m.replace('object Seed {\n    val weights = """2026-08-30 155.0','''object Seed {
    // Weight reported in conversation on 28 August; measurement conditions unknown.
    val reportDate:LocalDate = LocalDate.parse("2026-08-28")
    val weights = """2026-08-28 155.0
2026-08-30 155.0''')
assert 'Weighing(LocalDate.parse(d),w.toDouble(),imported=true) }\n}' in m
m=m.replace('Weighing(LocalDate.parse(d),w.toDouble(),imported=true) }\n}','''Weighing(LocalDate.parse(d),w.toDouble(),imported=true) }
    fun missingHistory(existing:Set<LocalDate>,edited:Set<LocalDate>,profile:Profile,now:LocalDate):List<Weighing> =
        weights.filter{it.date<=now && profile.age(it.date)>=18 && it.date !in existing && it.date !in edited}
}''')
model.write_text(m)

# Transactional repair for upgrades/older backups; never overwrite an existing or deliberately moved record.
storage=root/"app/src/main/java/br/projeto100/app/Storage.kt"
t=storage.read_text()
a='dao.seed(Seed.weights.map(Codec::row))}}}'
assert a in t
t=t.replace(a,'dao.seed(Seed.weights.map(Codec::row))};importMissingHistory()}}',1)
anchor='    suspend fun save(w:Weighing,old:LocalDate?)'
assert anchor in t
t=t.replace(anchor,'''    private suspend fun importMissingHistory(){
        val marker="history_import_v13";val markerDate=Seed.reportDate.toString()
        if(dao.auditCount(marker,markerDate)>0)return
        val profile=Codec.profile(JSONObject(requireNotNull(dao.profile()).payload))
        val existing=dao.weights().map{LocalDate.parse(it.date)}.toSet()
        val edited=dao.audit().filter{it.kind=="weight"}.flatMap{row->
            val payload=JSONObject(row.payload)
            listOfNotNull(payload.optJSONObject("old"),payload.optJSONObject("new")).mapNotNull{value->runCatching{LocalDate.parse(value.optString("date"))}.getOrNull()}
        }.toSet()
        val additions=Seed.missingHistory(existing,edited,profile,today())
        if(additions.isNotEmpty()){
            val cutoff=additions.first().date.toString()
            dao.evaluations().filter{it.date>=cutoff&&!JSONObject(it.payload).optBoolean("reconstructed")}.forEach{archive(it)}
            dao.seed(additions.map(Codec::row));dao.invalidate(cutoff)
        }
        dao.append(AuditRow(date=markerDate,kind=marker,payload=JSONObject().put("added",additions.size).toString()))
    }
'''+anchor,1)
assert '        Unit}}\n}' in t
t=t.replace('        Unit}}\n}','        importMissingHistory();Unit}}\n}',1)
storage.write_text(t)

test=root/"engine/src/test/kotlin/br/projeto100/engine/SelfTest.kt"
t=test.read_text().replace("Histórico real: 20 registros","Histórico real: 21 registros").replace("seed.size==20","seed.size==21").replace("seed.map{it.date}.distinct().size==20","seed.map{it.date}.distinct().size==21")
a='close(seed.first().kg,155.0);close(w.kg,142.2)}'
assert a in t
t=t.replace(a,a+'''
        test("Recuperação de histórico é idempotente e preserva correções"){check(seed.first().date==Seed.reportDate);check(seed.any{it.date==Official.origin&&it.kg==155.0});val existing=seed.drop(1).map{it.date}.toSet();check(Seed.missingHistory(existing,emptySet(),p,date).single().date==Seed.reportDate);check(Seed.missingHistory(existing+Seed.reportDate,emptySet(),p,date).isEmpty());check(Seed.missingHistory(existing,setOf(Seed.reportDate),p,date).isEmpty())}
''',1)
t=t.replace("3.0*7/30","3.0*7/32")
test.write_text(t)
repoTest=root/"app/src/androidTest/java/br/projeto100/app/RepositoryTest.kt"
t=repoTest.read_text().replace("assertEquals(20,repo.dao.weights().size)","assertEquals(21,repo.dao.weights().size)")
a='    @Test fun codecPreservesNulls()'
assert a in t
t=t.replace(a,'''    @Test fun recoveredHistoryMergesOnOldBackupWithoutOverwrite()=runBlocking{
        val db=Room.inMemoryDatabaseBuilder(InstrumentationRegistry.getInstrumentation().targetContext,Store::class.java).build()
        try{
            val repo=Repository(db);repo.initialize()
            val old=org.json.JSONObject(repo.backup())
            val weights=old.getJSONArray("weights");val audit=old.getJSONArray("audit")
            old.put("weights",org.json.JSONArray((0 until weights.length()).map{weights.getJSONObject(it)}.filter{it.getString("date")!=Seed.reportDate.toString()}))
            old.put("audit",org.json.JSONArray((0 until audit.length()).map{audit.getJSONObject(it)}.filter{it.getString("kind")!="history_import_v13"}))
            repo.restore(old.toString());repo.initialize()
            assertEquals(21,repo.dao.weights().size)
            assertEquals(155.0,repo.dao.weights().first().kg,0.001)
            val edited=Codec.weight(repo.dao.weights().first()).copy(kg=154.9)
            repo.save(edited,edited.date);repo.initialize();assertEquals(154.9,repo.dao.weights().first().kg,0.001)
        }finally{db.close()}
    }
'''+a,1)
repoTest.write_text(t)
nav=root/"app/src/androidTest/java/br/projeto100/app/NavigationTest.kt"
nav.write_text('''package br.projeto100.app

import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.*
import org.junit.Rule
import org.junit.Test

class NavigationTest{
    @get:Rule val compose=createAndroidComposeRule<MainActivity>()
    @Test fun premiumHomeHistoryAndNavigation(){
        compose.waitUntil(60000){compose.onAllNodesWithText("REGISTRAR PESAGEM").fetchSemanticsNodes().isNotEmpty()}
        compose.onNodeWithText("PREMIUM • 0.13.0").assertExists()
        compose.onNodeWithText("Peso informado • 28/08/2026").assertExists()
        compose.onNodeWithText("155,0 kg").assertExists()
        compose.onNodeWithText("Registro de 30/08: 155,0 kg").assertExists()
        compose.onNodeWithText("Evolução",substring=false).performClick()
        compose.onNodeWithText("Seu progresso em números").assertExists()
        compose.onNodeWithText("Primeiro registro").assertExists()
        compose.onNodeWithText("Estratégia",substring=false).performClick()
        compose.onNodeWithText("Seu próximo passo").assertExists()
        compose.onNodeWithText("Metas",substring=false).performClick()
        compose.onNodeWithText("100 kg • 29/11/2027").assertExists()
        compose.onNodeWithText("Início",substring=false).performClick()
        compose.onNodeWithText("REGISTRAR PESAGEM").performClick()
        compose.onNodeWithText("Peso em kg").assertExists()
    }
}
''')

gradle=root/"app/build.gradle.kts"
g=gradle.read_text()
assert 'versionCode = 12; versionName = "0.12.0"' in g
gradle.write_text(g.replace('versionCode = 12; versionName = "0.12.0"','versionCode = 13; versionName = "0.13.0"'))
build=root/"scripts/build.sh"
b=build.read_text().replace("Projeto100-0.12.0-debug.apk","Projeto100-0.13.0-debug.apk").replace(":app:assembleDebug :app:lintDebug",":app:assembleDebug :app:assembleDebugAndroidTest :app:lintDebug")
build.write_text(b)
print("Premium v0.13: 14 vector resources, recovered history and transactional upgrade ready")
