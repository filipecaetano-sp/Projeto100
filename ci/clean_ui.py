from pathlib import Path

p = Path("Projeto100/app/src/main/java/br/projeto100/app/Ui.kt")
s = p.read_text()
def replace(old,new):
    global s
    if old not in s: raise RuntimeError("UI baseline mismatch: "+old[:100])
    s=s.replace(old,new,1)
def section(start,end,new):
    global s
    a=s.index(start); b=s.index(end,a)
    s=s[:a]+new+"\n"+s[b:]

# Native vector assets, drawn at density-independent size, no network dependencies.
insert = '''
@Composable private fun Glyph(kind:String, color:Color=Muted, sizeDp:Int=24){
    Canvas(Modifier.size(sizeDp.dp)){
        val k=size.width/24f
        fun pt(x:Int,y:Int)=Offset(x*k,y*k)
        fun line(x:Int,y:Int,a:Int,b:Int)=drawLine(color,pt(x,y),pt(a,b),strokeWidth=1.8f*k,cap=StrokeCap.Round)
        fun circle(x:Int,y:Int,r:Int)=drawCircle(color,r*k,pt(x,y),style=Stroke(1.8f*k))
        when(kind){
            "home"->{line(3,11,12,3);line(12,3,21,11);line(6,10,6,21);line(18,10,18,21);line(6,21,18,21);line(10,21,10,15);line(10,15,14,15);line(14,15,14,21)}
            "chart"->{line(4,4,4,20);line(4,20,21,20);line(7,8,12,13);line(12,13,16,10);line(16,10,21,16);circle(21,16,1)}
            "strategy"->{circle(12,12,9);line(12,5,12,8);line(12,16,12,19);line(5,12,8,12);line(16,12,19,12);line(9,15,15,9)}
            "goal"->{circle(12,12,9);circle(12,12,5);drawCircle(color,1.8f*k,pt(12,12))}
            "settings"->{circle(12,12,7);circle(12,12,3);line(12,2,12,5);line(12,19,12,22);line(2,12,5,12);line(19,12,22,12);line(5,5,7,7);line(17,17,19,19);line(5,19,7,17);line(17,7,19,5)}
            "plus"->{line(12,5,12,19);line(5,12,19,12)}
            "check"->{line(5,12,10,17);line(10,17,19,7)}
            "alert"->{circle(12,12,9);line(12,6,12,13);drawCircle(color,1.2f*k,pt(12,17))}
            "down"->{line(5,6,12,13);line(12,13,19,20);line(12,20,19,20);line(19,13,19,20)}
            "clock"->{circle(12,12,9);line(12,6,12,12);line(12,12,16,15)}
            else->{circle(12,12,9);line(8,10,12,14);line(12,14,16,10)}
        }
    }
}
@Composable private fun Fold(title:String, initiallyOpen:Boolean=false, content:@Composable ColumnScope.()->Unit){
    var expanded by rememberSaveable(title){mutableStateOf(initiallyOpen)}
    Panel{
        Row(Modifier.fillMaxWidth().heightIn(min=48.dp).clickable{expanded=!expanded},verticalAlignment=Alignment.CenterVertically){
            Text(title,modifier=Modifier.weight(1f),fontWeight=FontWeight.SemiBold)
            Text(if(expanded)"−" else "+",color=Lilac,fontSize=22.sp)
        }
        if(expanded)content()
    }
}
@Composable private fun StatusLine(title:String,description:String,color:Color=Muted,kind:String="alert"){
    Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
        Box(Modifier.size(40.dp).clip(RoundedCornerShape(13.dp)).background(color.copy(alpha=.12f)),contentAlignment=Alignment.Center){Glyph(kind,color)}
        Column(Modifier.weight(1f)){Text(title,fontWeight=FontWeight.SemiBold,color=color);Small(description)}
    }
}
'''
replace('@Composable private fun Small(',insert+'\n@Composable private fun Small(')
replace('val icons=listOf("⌂","↘","◎","⚑")','val icons=listOf("home","chart","strategy","goal")')
replace('Text(if(page=="settings")"Configurações" else if(page=="record")"Registrar pesagem" else "PROJETO 100",fontWeight=FontWeight.Bold,letterSpacing=0.5.sp);if(page.isEmpty())Small("ADAPTIVE WEIGHT INTELLIGENCE",Lilac)','Text(if(page=="settings")"Configurações" else if(page=="record")"Pesagem" else "Projeto 100",fontWeight=FontWeight.Bold,letterSpacing=0.2.sp)')
replace('TextButton(onClick={page="settings"}){Text("⚙",color=Lilac,fontSize=24.sp,modifier=Modifier.semantics{contentDescription="Configurações"})}','IconButton(onClick={page="settings"},modifier=Modifier.semantics{contentDescription="Configurações"}){Glyph("settings",Lilac)}')
replace('icon={Text(icons[i],fontSize=22.sp)}','icon={Glyph(icons[i],if(tab==i)Lilac else Muted)}')
replace('verticalArrangement=Arrangement.spacedBy(14.dp),content=content','verticalArrangement=Arrangement.spacedBy(12.dp),content=content')
# Main dashboard is newly composed; numerical engines remain untouched.
section('@Composable private fun Home(', '@Composable private fun Strategy(', '''
@Composable private fun Home(s:UiState,add:()->Unit,details:()->Unit){
    val w=s.weights.last(); val e=s.evaluation; val now=LocalCivilDate.current
    val reached=GoalPolicy.reached(s.weights,e?.trend)
    val fresh=EvaluationPolicy.freshness(w.date,now,w.kg,reached)
    val suspect=remember(s.weights,e?.trend){GoalPolicy.needsConfirmation(s.weights,e?.trend)}
    val journey=((Official.original-w.kg)/(Official.original-Official.goal)).coerceIn(0.0,1.0)
    val plan=((Official.initial-w.kg)/(Official.initial-Official.goal)).coerceIn(0.0,1.0)
    val next=fresh.nextEvaluation
    val urgent=SafetyCore.hasUrgentSymptoms(w.symptoms)||e?.safety?.level==SafetyCore.Level.URGENT
    val review=e?.safety?.level==SafetyCore.Level.REVIEW
    val prediction=e?.forecast?.takeIf{ForecastFeedback.eligibleForecast(it)&&!fresh.stale&&!suspect&&!urgent}
    ScrollContent{
        Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.SpaceBetween){
            Small("Última pesagem • ${w.date.br()}")
            Text(if(urgent)"Atenção" else if(fresh.pending)"Pesagem pendente" else "Meta: 100 kg",color=if(urgent)Red else if(fresh.pending)Amber else Lilac,style=MaterialTheme.typography.labelMedium)
        }
        if(urgent)Panel{StatusLine("Atendimento urgente",SafetyCore.URGENT_MESSAGE,Red)}
        else if(review)Panel{StatusLine("Recuperação e segurança",e!!.safety.messages.firstOrNull()?:e.strategy.title,Amber)}
        if(suspect)Panel{StatusLine("Confirme a pesagem","Confira a leitura. Se a redução abrupta for real, procure avaliação profissional.",Amber)}
        fresh.message?.let{if(!urgent)Panel{StatusLine("Atualize a pesagem",it,Amber,"clock")}}
        Surface(shape=RoundedCornerShape(26.dp),color=SurfaceColor,border=BorderStroke(1.dp,Border),modifier=Modifier.fillMaxWidth()){
            Column(Modifier.background(Brush.verticalGradient(listOf(Raised,SurfaceColor))).padding(16.dp),horizontalAlignment=Alignment.CenterHorizontally){
                Box(Modifier.fillMaxWidth().height(224.dp),contentAlignment=Alignment.Center){
                    Canvas(Modifier.size(210.dp).semantics{contentDescription=if(suspect)"Peso a confirmar" else "${fmt(journey*100,0)}% da jornada"}){
                        val stroke=13.dp.toPx(); val inset=stroke/2; val sz=Size(size.width-stroke,size.height-stroke)
                        drawArc(Border,135f,270f,false,Offset(inset,inset),sz,style=Stroke(stroke,cap=StrokeCap.Round))
                        if(!suspect)drawArc(Brush.sweepGradient(listOf(Purple,Lilac,Purple)),135f,(270*journey).toFloat(),false,Offset(inset,inset),sz,style=Stroke(stroke,cap=StrokeCap.Round))
                    }
                    Column(horizontalAlignment=Alignment.CenterHorizontally){
                        Small(if(suspect)"PESO A CONFIRMAR" else "PESO ATUAL")
                        Text(fmt(w.kg),fontSize=46.sp,fontWeight=FontWeight.Bold)
                        Small("kg  /  100 kg")
                        Spacer(Modifier.height(8.dp))
                        Text(if(suspect)"—" else "${fmt(journey*100,1)}%",color=Lilac,fontWeight=FontWeight.SemiBold)
                    }
                }
                Two("Eliminados",kg(if(suspect)null else Official.original-w.kg),"Faltam",kg(if(suspect)null else max(0.0,w.kg-Official.goal)))
                if(!suspect){LinearProgressIndicator(progress={plan.toFloat()},modifier=Modifier.fillMaxWidth().padding(top=8.dp),color=Purple,trackColor=Border);Small("Plano atual: ${fmt(plan*100)}%")}
            }
        }
        Primary("REGISTRAR PESAGEM",click=add)
        Panel{
            Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(8.dp)){Glyph("goal",Lilac);Text("Próxima meta",fontWeight=FontWeight.SemiBold)}
            Two("Referência oficial",kg(next?.let(Official::weight)),"Data",next?.br()?:if(reached)"Concluída" else "—")
            fresh.pendingReference?.let{Small("Pendente: ${kg(Official.weight(it))} • ${it.br()}",Amber)}
            Two("Última variação",signed(e?.actualLoss?.let{-it}),"Previsão de chegada",if(prediction!=null)dateText(prediction.centralDate) else "—")
            val op=e?.operationalPoints?.firstOrNull{it.first==next&&!fresh.stale}?.second
            if(op!=null&&!suspect&&!urgent)Small("Referência operacional: ${kg(op)}")
        }
        Panel{
            val status=if(urgent)"Atendimento urgente" else if(fresh.stale)"Atualize sua pesagem" else e?.strategy?.title?:"Analisando"
            StatusLine(status,if(urgent)"Priorize sua segurança." else if(fresh.stale)"Uma nova pesagem atualiza a análise." else e?.classification?:"Calculando sua evolução",if(urgent)Red else if(review||fresh.stale)Amber else Lilac,"strategy")
            if(!urgent&&!fresh.stale&&!review)e?.strategy?.actions?.firstOrNull()?.let{Text(it,style=MaterialTheme.typography.bodyMedium)}
            TextButton(onClick=details,modifier=Modifier.fillMaxWidth()){Text("Ver estratégia  ›")}
        }
        Panel("Seu plano"){Two("Calorias / dia","${s.profile.calories} kcal","Cardio / sessão","${s.profile.cardioMinutes} min");Small("Planejado • musculação ${s.profile.strengthDays} dias/sem")}
    }
}
''')
# Strategy retains all technical material, collapsed by default.
replace('Heading("Estratégia adaptativa","Decisões automáticas, fundamentadas e limitadas pela segurança.")','Heading("Estratégia","Seu próximo passo")')
replace('Text(e.strategy.reason);if(!fresh.stale || e.safety.level!=SafetyCore.Level.NORMAL)e.strategy.actions.forEach{Text("• $it")}else Small("Orientação arquivada; atualize os dados antes de mudar a rotina.")','if(!fresh.stale || e.safety.level!=SafetyCore.Level.NORMAL)e.strategy.actions.forEach{Text("• $it")}else Small("Atualize os dados antes de mudar a rotina.");Fold("Por que esta orientação?"){Text(e.strategy.reason);Text(e.coach)}')
replace('e.safety.messages.forEach{Text(it)};Small("Não diagnostica, não prescreve e não confirma ausência de risco.")','if(e.safety.level!=SafetyCore.Level.NORMAL)e.safety.messages.forEach{Text(it)}else Fold("Detalhes de segurança"){e.safety.messages.forEach{Text(it)};Small("Não confirma ausência de risco.")}')
for title in ["Avaliação do último intervalo","Motor estatístico","Energia estimada","Comparação estratégica automática","Memória adaptativa","Mudanças de rotina informadas","Histórico de mudanças no plano","Histórico de avaliações","Limitações"]:
    replace('Panel("'+title+'")','Fold("'+title+'")')
replace('    Fold("Avaliação do último intervalo")','    Panel("Resumo"){Two("Ritmo / semana",kg(-e.trend.daily*7),"Desvio da meta",signed(e.gap));Two("Calorias planejadas","${s.profile.calories} kcal","Cardio planejado","${s.profile.cardioMinutes} min")}\n    Fold("Avaliação do último intervalo")')
# Evolution defaults to observed data; long lists and secondary math are optional.
replace('var showForecast by rememberSaveable{mutableStateOf(true)}','var showForecast by rememberSaveable{mutableStateOf(false)}')
replace('Heading("Evolução","Medições reais e tendências independentes.")','Heading("Evolução","Seu progresso em números")')
replace('Small("Roxo: real · azul: suavizada · cinza tracejado: oficial · lilás tracejado: projeção. Azul-claro tracejado: operacional quando disponível. Faixa: sensibilidade.")','Row(horizontalArrangement=Arrangement.spacedBy(12.dp)){Small("● Peso real",Purple);Small("● Tendência",Blue)};if(showForecast)Small("Tracejado: referência e projeção • faixa de sensibilidade")')
for title in ["Comparação de períodos","Progresso mensal","Histórico de pesagens"]:
    replace('Panel("'+title+'")','Fold("'+title+'")')
# Goals: compact milestone cards, only near weeks by default; full calendar remains available.
replace('val calendar=remember(s.weights,now){EvaluationPolicy.calendar(s.weights,now)}','var allWeeks by rememberSaveable{mutableStateOf(false)};val calendar=remember(s.weights,now){EvaluationPolicy.calendar(s.weights,now)};val visibleCalendar=if(allWeeks)calendar else calendar.filter{abs(days(it.reference,now))<=28}.ifEmpty{calendar.takeLast(4)}')
replace('Heading("Metas","Trajetória oficial fixa · 29/11/2027")','Heading("Metas","100 kg • 29/11/2027")')
replace('Panel("Marcos de 5 kg")','Fold("Marcos de 5 kg",true)')
replace('item{Text("Calendário oficial · 52 semanas",fontWeight=FontWeight.Bold);Small("Registro mais próximo da segunda-feira dentro da semana, sem reutilização em outra semana.")}','item{Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically){Text("Semanas",modifier=Modifier.weight(1f),fontWeight=FontWeight.Bold);TextButton(onClick={allWeeks=!allWeeks}){Text(if(allWeeks)"Ver próximas" else "Ver todas (52)")}}}')
replace('items(calendar,key={it.reference.toString()})','items(visibleCalendar,key={it.reference.toString()})')
replace('Panel("Previsões condicionais")','Fold("Previsões de chegada",true)')
# Quick record: fields stay in outer state even while folded; safety remains explicit.
replace('Heading(if(old==null)"Nova avaliação" else "Editar registro","Apenas o peso é obrigatório; a data começa preenchida.")','Heading(if(old==null)"Nova pesagem" else "Editar registro","Só o peso é obrigatório.")')
replace('Field("Data (AAAA-MM-DD)",date,{date=it});Field("Peso em kg",weight,{weight=it},true,"Ex.: 142,2");Choices("Em jejum?",listOf("Não informado","Sim","Não"),fasting){fasting=it}','Field("Peso em kg",weight,{weight=it},true,"Ex.: 142,2");Choices("Em jejum?",listOf("—","Sim","Não"),fasting){fasting=it};Small(date);Fold("Data da pesagem"){Field("Data (AAAA-MM-DD)",date,{date=it})}')
for title,new in [("Alimentação · opcional","Alimentação"),("Treinamento · opcional","Treino"),("Recuperação · opcional","Sono e recuperação"),("Segurança · opcional","Sintomas, pressão e medidas")]:
    replace('Panel("'+title+'")','Fold("'+new+'",'+('symptomSet.isNotEmpty()' if title.startswith("Segurança") else 'false')+')')
replace('        if(error.isNotEmpty())Text(error,color=Red)\n        Primary(if(saving)','        if(SafetyCore.hasUrgentSymptoms(symptomSet))Panel{Text(SafetyCore.URGENT_MESSAGE,color=Red)}\n        if(error.isNotEmpty())Text(error,color=Red)\n        Primary(if(saving)')
# Settings sections no longer open all at once.
for title in ["Perfil","Plano acordado","Limites individuais · opcionais","Lembretes","Backup e restauração","Sobre"]:
    replace('Panel("'+title+'")','Fold("'+title+'")')
replace('Text("Projeto 100 · $MODEL_VERSION")','Text("Projeto 100 · Interface 0.11.0")')
p.write_text(s)

# Bump app version only; keep model version and cached evaluations unchanged.
p=Path("Projeto100/app/build.gradle.kts")
s=p.read_text()
assert 'versionCode = 10; versionName = "0.10.0"' in s
p.write_text(s.replace('versionCode = 10; versionName = "0.10.0"','versionCode = 11; versionName = "0.11.0"'))
p=Path("Projeto100/scripts/build.sh")
p.write_text(p.read_text().replace("Projeto100-0.10.0-debug.apk","Projeto100-0.11.0-debug.apk"))
