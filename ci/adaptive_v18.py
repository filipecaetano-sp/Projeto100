from pathlib import Path
root=Path("Projeto100")
engine=root/"engine/src/main/kotlin/br/projeto100/engine"
app=root/"app/src/main/java/br/projeto100/app"
def rep(s,a,b):
    assert a in s,"Missing anchor: "+a[:160]
    return s.replace(a,b,1)
def edit(p,fn):
    s=p.read_text()
    t=fn(s)
    assert s!=t,str(p)+" unchanged"
    p.write_text(t)

# Optional meal observations, integrated into the existing dated record and encrypted backup.
def models(s):
    s=rep(s,'val dailyActivity:Int?=null) {','''val dailyActivity:Int?=null,
    val lastMealMinute:Int?=null,val firstMealMinute:Int?=null,val hunger:Int?=null) {''')
    return rep(s,'        require(dailyActivity==null || dailyActivity in 1..3)','''        require(dailyActivity==null || dailyActivity in 1..3)
        require((lastMealMinute==null)==(firstMealMinute==null)) { "Informe os dois horários do intervalo alimentar concluído" }
        require(lastMealMinute==null || lastMealMinute in 0..1439 && firstMealMinute!! in 0..1439 && firstMealMinute<lastMealMinute) { "Informe horários de um intervalo noturno concluído de até 24 horas" }
        require(hunger==null || hunger in 1..5) { "Fome deve estar entre 1 e 5" }''')
edit(engine/"Models.kt",models)
def storage(s):
    s=rep(s,'"dailyActivity" to w.dailyActivity).forEach','"dailyActivity" to w.dailyActivity,"lastMealMinute" to w.lastMealMinute,"firstMealMinute" to w.firstMealMinute,"hunger" to w.hunger).forEach')
    return rep(s,'j.i("dailyActivity")) }','j.i("dailyActivity"),j.i("lastMealMinute"),j.i("firstMealMinute"),j.i("hunger")) }')
edit(app/"Storage.kt",storage)

(engine/"AdaptiveIntensification.kt").write_text('''package br.projeto100.engine

import java.time.LocalDate
import java.time.LocalTime
import kotlin.math.*

/**
 * Evidence-based triage, not a prescription engine. The levels express review priority.
 * No level computes a larger deficit, longer fasting window, additional exercise or medication dose.
 * Official trajectory, current plan, safety rules and historical measurements stay unchanged.
 */
object AdaptiveIntensification {
    enum class Level(val rank:Int,val title:String){
        NORMAL(0,"Manutenção"),CHECK(1,"Conferir registros"),REVIEW(2,"Revisão direcionada"),
        PLATEAU(3,"Revisão antiplatô"),CLINICAL(4,"Revisão profissional intensiva")
    }
    data class Decision(val level:Level,val blocked:Boolean,val reason:String,
        val action:ProgressInsights.Action,val consecutive:Int,val usableIntervals:Int,val gap:Double?,val tolerance:Double?)
    data class MealSummary(val observations:Int,val medianMinutes:Int?,val latestHunger:Int?)
    data class StrategyTopic(val name:String,val detail:String,val clinical:Boolean=false)
    // This is a discussion library, not an automated intervention prescription.
    val topics=listOf(
        StrategyTopic("Jejum e janela alimentar","Registre intervalos já concluídos e sua tolerância; não prolongue o jejum para compensar peso."),
        StrategyTopic("Horários das refeições","Observe regularidade, fome e compatibilidade com a rotina."),
        StrategyTopic("Déficit energético","Compare ingestão registrada e gasto estimado, sem confundir estimativas com medições."),
        StrategyTopic("Densidade calórica","Revise a qualidade e a composição das refeições com nutricionista."),
        StrategyTopic("Proteínas","Acompanhe ingestão, força e recuperação; meta individualizada com profissional."),
        StrategyTopic("Carboidratos","Considere preferências, energia no treino e adequação nutricional."),
        StrategyTopic("Cardio","Compare volume realmente realizado e tolerância; preserve descanso."),
        StrategyTopic("Caminhadas","Observe movimentação habitual, sem exercício compensatório."),
        StrategyTopic("Treino intervalado","Discuta adequação cardiovascular e articular antes de iniciar.",true),
        StrategyTopic("Baixo impacto","Discuta alternativas confortáveis se houver dor ou limitação."),
        StrategyTopic("Atividade cotidiana (NEAT)","Registre a movimentação fora dos treinos; evite dupla contagem."),
        StrategyTopic("Alimentos ultraprocessados","Revise frequência, saciedade e praticidade sem proibições rígidas."),
        StrategyTopic("Alimentação e treino","Revise adequação das refeições à rotina e recuperação."),
        StrategyTopic("Fome e saciedade","Sinalize fome intensa; não interprete desconforto como sucesso."),
        StrategyTopic("Pausa e manutenção","Discuta recuperação e sustentabilidade, não uma meta de perda maior."),
        StrategyTopic("Sono","Registre qualidade do sono e fadiga."),
        StrategyTopic("Antiplatô","Revise comparabilidade das medidas e evidência independente."),
        StrategyTopic("Nutrição clínica de baixa energia","Somente avaliação e acompanhamento profissional.",true),
        StrategyTopic("Tratamento medicamentoso","Discuta indicações, riscos e seguimento com médico; sem dose ou prescrição.",true),
        StrategyTopic("Plano individual supervisionado","Use os limites profissionais já disponíveis no perfil; não presume liberação para intensificar.",true)
    )
    fun minuteOfDay(text:String):Int? {
        if(text.isBlank())return null
        require(Regex("[0-9]{2}:[0-9]{2}").matches(text)){"Use HH:mm nos horários alimentares"}
        val t=LocalTime.parse(text)
        return t.hour*60+t.minute
    }
    fun clock(minutes:Int?)=minutes?.let{require(it in 0..1439);"%02d:%02d".format(java.util.Locale.ROOT,it/60,it%60)}?:""
    /** A completed overnight observation, never a target or a running fasting timer. */
    fun intervalMinutes(w:Weighing):Int? {
        val a=w.lastMealMinute?:return null
        val b=w.firstMealMinute?:return null
        if(a !in 0..1439||b !in 0..1439||b>=a)return null
        return (1440-a+b).takeIf{it in 1..1440}
    }
    fun mealSummary(input:List<Weighing>,now:LocalDate):MealSummary {
        val xs=MemoryCore.normalize(input.filter{it.date<=now&&days(it.date,now)<=42})
        val intervals=xs.mapNotNull(::intervalMinutes).map{it.toDouble()}
        return MealSummary(intervals.size,intervals.takeIf{it.isNotEmpty()}?.median()?.roundToInt(),xs.lastOrNull{it.hunger!=null}?.hunger)
    }
    fun evaluate(profile:Profile,input:List<Weighing>,now:LocalDate,e:Evaluation?,signal:ProgressInsights.TrendSignal=ProgressInsights.signal(input,now)):Decision {
        val xs=MemoryCore.normalize(input.filter{it.date<=now})
        val w=xs.lastOrNull()
        val base=ProgressInsights.action(input,now,e,signal)
        fun result(level:Level,reason:String,blocked:Boolean=false,action:ProgressInsights.Action=base,
                   n:Int=0,usable:Int=0,gap:Double?=null,tolerance:Double?=null)=Decision(level,blocked,reason,action,n,usable,gap,tolerance)
        if(w==null)return result(Level.CHECK,"Nenhuma pesagem disponível.",true)
        val trend=StatisticalCore.trend(xs)
        val safety=SafetyCore.evaluate(profile,xs,trend)
        val valid=e?.takeIf{it.current==w}
        if(safety.level==SafetyCore.Level.URGENT||valid?.safety?.level==SafetyCore.Level.URGENT||base.urgent)
            return result(Level.CHECK,"Segurança tem prioridade sobre o prazo.",true,
                ProgressInsights.Action("Priorize sua saúde",SafetyCore.URGENT_MESSAGE,true,true))
        if(safety.level!=SafetyCore.Level.NORMAL||valid?.safety?.level==SafetyCore.Level.REVIEW)
            return result(Level.CHECK,"Recuperação e segurança exigem revisão.",true,
                ProgressInsights.Action("Cuide da recuperação",safety.messages.firstOrNull()?:valid?.safety?.messages?.firstOrNull()?:base.message,attention=true))
        if((w.hunger?:0)>=4)
            return result(Level.CHECK,"Fome intensa informada.",true,
                ProgressInsights.Action("Revise a tolerância alimentar","Não aumente o jejum ou a restrição para cumprir o prazo. Discuta saciedade e adequação nutricional.",attention=true))
        if(GoalPolicy.needsConfirmation(xs,trend)||signal.signal==ProgressInsights.Signal.UNUSUAL)
            return result(Level.CHECK,"Medição a confirmar.",true)
        if(GoalPolicy.reached(xs,trend))return result(Level.NORMAL,"Objetivo registrado; não gerar nova meta de perda.",true)
        if(now>Official.end)return result(Level.CLINICAL,"Prazo oficial encerrado.",true,
            ProgressInsights.Action("Revise o planejamento com profissional","O prazo não justifica compensações.",attention=true))
        val fresh=EvaluationPolicy.freshness(w.date,now,w.kg,false)
        if(fresh.stale||fresh.pending||valid==null||input.any{it.date>now})return result(Level.CHECK,"Aguardando avaliação atualizada.",true)
        if(valid.planObservation?.pending==true)return result(Level.CHECK,"Mudança recente do plano; aguarde períodos independentes.",true)
        if(!EvaluationPolicy.safetyDataKnown(profile,w)||!DynamicEnergy.complete(w))
            return result(Level.CHECK,"Dados de alimentação, treino ou recuperação incompletos.",true,
                ProgressInsights.Action("Complete a avaliação semanal","Informe dados reais disponíveis; não estime valores ausentes para desbloquear um nível.",attention=true))
        val gap=w.kg-Official.weight(w.date)
        // Engineering noise gate, not a medical threshold or a required weight-loss rate.
        val tolerance=max(.35,2*trend.noise)
        if(trend.noise>1.5||signal.signal==ProgressInsights.Signal.OSCILLATION)
            return result(Level.CHECK,"Oscilação ou dispersão elevada; evite conclusões precipitadas.",true,gap=gap,tolerance=tolerance)
        if(gap<=tolerance)return result(Level.NORMAL,"Sem desvio persistente acima da variabilidade observada.",gap=gap,tolerance=tolerance)
        val checkpoints=EvaluationPolicy.calendar(xs,now).mapNotNull{it.record}.filter{
            it.date>=Official.start&&!it.imported&&it.date !in trend.outliers&&it.fasting!=null
        }
        val intervals=checkpoints.zipWithNext().filter{(a,b)->days(a.date,b.date) in 6.0..8.0&&a.fasting==b.fasting}
        var consecutive=0
        var expectedEnd=checkpoints.lastOrNull()?.date
        if(expectedEnd!=null&&days(expectedEnd,w.date)<=7){
            for((a,b) in intervals.asReversed()){
                if(b.date!=expectedEnd||!DynamicEnergy.complete(b)||!EvaluationPolicy.safetyDataKnown(profile,b)||SafetyCore.hasAcuteRisk(b))break
                val expected=Official.weight(a.date)-Official.weight(b.date)
                val observed=a.kg-b.kg
                if(expected-observed<=tolerance)break
                consecutive++;expectedEnd=a.date
            }
        }
        val level=when {
            consecutive>=4 && signal.signal in setOf(ProgressInsights.Signal.PLATEAU,ProgressInsights.Signal.SLOWING,ProgressInsights.Signal.GAIN)->Level.CLINICAL
            consecutive>=3->Level.PLATEAU
            consecutive>=2->Level.REVIEW
            else->Level.CHECK
        }
        val reason=when(level){
            Level.CLINICAL->"Desvio repetido com tendência compatível; requer revisão individual."
            Level.PLATEAU->"Três ou mais intervalos comparáveis abaixo da trajetória."
            Level.REVIEW->"Dois intervalos comparáveis abaixo da trajetória."
            else->"Ainda não há evidência independente de atraso persistente."
        }
        val action=when(level){
            Level.CLINICAL->ProgressInsights.Action("Agende uma revisão clínica","Leve o histórico, a ingestão registrada, o treino e a recuperação para avaliar opções individualizadas.",attention=true)
            Level.PLATEAU->ProgressInsights.Action("Revise a estagnação com profissional","Confira dados e mudanças recentes. Não compense com jejum prolongado, restrição ou exercício extra.",attention=true)
            Level.REVIEW->ProgressInsights.Action("Confira alimentação e recuperação","Revise os registros reais e discuta a tolerância ao plano; não altere várias variáveis ao mesmo tempo.",attention=true)
            else->ProgressInsights.Action("Observe as próximas pesagens","Um desvio isolado não justifica intensificação.",attention=true)
        }
        return result(level,reason,level==Level.CLINICAL,action,consecutive,intervals.size,gap,tolerance)
    }
}
''')
# Keep home simple; integrate a single authoritative priority instead of contradictory recommendations.
def ui(s):
    s=rep(s,'val action=remember(s.weights,now,s.evaluation,signal){ProgressInsights.action(s.weights,now,s.evaluation,signal)}','val action=remember(s.weights,s.profile,now,s.evaluation,signal){AdaptiveIntensification.evaluate(s.profile,s.weights,now,s.evaluation,signal).action}')
    s=rep(s,'InsightAction(s,LocalCivilDate.current);TrendCard(s,LocalCivilDate.current);','InsightAction(s,LocalCivilDate.current);IntensificationCard(s,LocalCivilDate.current);TrendCard(s,LocalCivilDate.current);')
    s=rep(s,'    val symptomSet=symptomNames.split', '''    var lastMeal by rememberSaveable(old?.date){mutableStateOf(AdaptiveIntensification.clock(old?.lastMealMinute))}
    var firstMeal by rememberSaveable(old?.date){mutableStateOf(AdaptiveIntensification.clock(old?.firstMealMinute))}
    var hunger by rememberSaveable(old?.date){mutableIntStateOf(old?.hunger?:0)}
    val symptomSet=symptomNames.split''')
    # New fields have their own fold to avoid clutter; no goal, streak or reward for fasting.
    a=s.index('        Fold("Treino",false)')
    s=s[:a]+'''        Fold("Horários alimentares e fome"){
            Small("Opcional: informe um intervalo noturno já concluído nos últimos sete dias, não uma meta.")
            Field("Última refeição (dia anterior, HH:mm)",lastMeal,{lastMeal=it.take(5)})
            Field("Primeira refeição (dia seguinte, HH:mm)",firstMeal,{firstMeal=it.take(5)})
            Choices("Fome percebida (1 = leve, 5 = intensa)",listOf("—","1","2","3","4","5"),hunger){hunger=it}
            Small("Não prolongue o intervalo para cumprir a meta. Se houver tontura ou fraqueza, interrompa e avalie sua saúde.")
        }
'''+s[a:]
    s=rep(s,'dailyActivity.takeIf{it>0});w.validate(today())','dailyActivity.takeIf{it>0},AdaptiveIntensification.minuteOfDay(lastMeal),AdaptiveIntensification.minuteOfDay(firstMeal),hunger.takeIf{it>0});w.validate(today());require(w.lastMealMinute==null||AdaptiveIntensification.intervalMinutes(w)!=null){"Informe um intervalo noturno concluído de até 24 horas"}')
    s=s.replace('PREMIUM • 0.16.1','PREMIUM • 0.17.0').replace('Interface 0.16.1 Premium','Interface 0.17.0 Premium')
    s+='''
@Composable private fun IntensificationCard(s:UiState,now:LocalDate){
    val decision=remember(s.weights,s.profile,s.evaluation,now){AdaptiveIntensification.evaluate(s.profile,s.weights,now,s.evaluation)}
    val meals=remember(s.weights,now){AdaptiveIntensification.mealSummary(s.weights,now)}
    Panel{
        Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(10.dp)){
            Box(Modifier.size(44.dp).clip(RoundedCornerShape(15.dp)).background(Purple.copy(alpha=.18f)),contentAlignment=Alignment.Center){Glyph("strategy",Lilac,25)}
            Column(Modifier.weight(1f)){Small("INTENSIFICAÇÃO ADAPTATIVA",Lilac);Text(decision.level.title,fontWeight=FontWeight.Bold,fontSize=21.sp)}
            Small("Nível "+decision.level.rank+"/4",Lilac)
        }
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(5.dp)){
            repeat(5){i->Box(Modifier.weight(1f).height(7.dp).clip(RoundedCornerShape(5.dp)).background(if(i<=decision.level.rank)Lilac else Border))}
        }
        Small(decision.reason)
        if(decision.blocked)Small("Revisão necessária antes de qualquer mudança",Amber)
        if(decision.gap!=null)Two("Desvio da trajetória",signed(decision.gap),"Intervalos abaixo do previsto",decision.consecutive.toString())
        Small("Nenhum nível altera automaticamente alimentação, jejum ou exercícios.")
    }
    Fold("Janela alimentar e tolerância"){
        Two("Intervalos informados",meals.observations.toString(),"Duração mediana observada",meals.medianMinutes?.let{"%dh %02dmin".format(it/60,it%60)}?:"—")
        Small("Fome mais recente: "+(meals.latestHunger?.let{"$it/5"}?:"não informada"))
        Small("Dados descritivos dos últimos 42 dias. Não estimam perda de gordura nem definem uma duração ideal.")
    }
    Fold("Biblioteca de estratégias"){
        Small("20 temas para revisão. Nenhum é ativado automaticamente.")
        AdaptiveIntensification.topics.forEach{topic->
            Text(topic.name,fontWeight=FontWeight.SemiBold)
            Small(topic.detail,if(topic.clinical)Amber else Muted)
            HorizontalDivider(color=Border)
        }
    }
}
'''
    return s
edit(app/"Ui.kt",ui)

# Unit tests run in the same pure JVM suite as the existing engine.
p=root/"engine/src/test/kotlin/br/projeto100/engine/SelfTest.kt"
s=p.read_text()
anchor='        test("Mifflin–St Jeor: 2372 kcal/dia")'
i=s.index(anchor)
s=s[:i]+'''        test("AIE: horários concluídos, sem inferir duração ausente"){
            val x=w.copy(lastMealMinute=1260,firstMealMinute=810,hunger=3)
            x.validate(date)
            check(AdaptiveIntensification.intervalMinutes(x)==990)
            check(AdaptiveIntensification.intervalMinutes(w)==null)
            check(AdaptiveIntensification.intervalMinutes(x.copy(lastMealMinute=500,firstMealMinute=600))==null)
            check(AdaptiveIntensification.minuteOfDay("21:00")==1260)
            fails{AdaptiveIntensification.minuteOfDay("25:00")}
            fails{x.copy(firstMealMinute=null).validate(date)}
            fails{x.copy(lastMealMinute=500,firstMealMinute=600).validate(date)}
            fails{x.copy(lastMealMinute=500,firstMealMinute=500).validate(date)}
            fails{x.copy(hunger=6).validate(date)}
            check(AdaptiveIntensification.mealSummary(listOf(x),date).medianMinutes==990)
            check(AdaptiveIntensification.mealSummary(listOf(x),date.minusDays(1)).observations==0)
        }
        test("AIE: dados ausentes e sintomas bloqueiam mudanças"){
            val a=AdaptiveIntensification.evaluate(p,seed,date,evaluation)
            check(a.blocked&&a.level==AdaptiveIntensification.Level.CHECK)
            val x=w.copy(symptoms=setOf(Symptom.CHEST_PAIN))
            val urgent=AdaptiveIntensification.evaluate(p,seed.dropLast(1)+x,date,null)
            check(urgent.blocked&&urgent.action.urgent)
            val hungry=w.copy(hunger=5,symptoms=setOf(Symptom.NONE),systolic=120,diastolic=80,sleep=4,fatigue=1,strength=Strength.STABLE)
            val hungerDecision=AdaptiveIntensification.evaluate(p,seed.dropLast(1)+hungry,date,null)
            check(hungerDecision.blocked&&hungerDecision.action.attention)
        }
        test("AIE: períodos independentes e ausência de prescrição"){
            val start=Official.weeks.first()
            val records=(0..6).map{Weighing(start.plusWeeks(it.toLong()),142.2,fasting=true,calories=2000.0,strengthDays=5,strengthMinutes=40,cardioDays=5,cardioMinutes=60,sleep=4,fatigue=1,strength=Strength.STABLE,symptoms=setOf(Symptom.NONE),systolic=120,diastolic=80)}
            val now=records.last().date
            val e=Engine.evaluate(records,p,64)
            val a=AdaptiveIntensification.evaluate(p,records,now,e)
            check(a.level==AdaptiveIntensification.Level.CLINICAL&&a.blocked&&a.consecutive>=4)
            val few=records.takeLast(2)
            check(AdaptiveIntensification.evaluate(p,few,now,Engine.evaluate(few,p,64)).level==AdaptiveIntensification.Level.CHECK)
            check(AdaptiveIntensification.topics.size==20)
        }
        test("AIE: plano alterado e dados futuros não geram intensificação"){
            val pending=evaluation.copy(planObservation=PlanHistory.Observation(date,0,true))
            check(AdaptiveIntensification.evaluate(p,seed,date,pending).blocked)
            check(AdaptiveIntensification.evaluate(p,seed+Weighing(date.plusDays(1),143.0),date,evaluation).blocked)
        }
'''+s[i:]
p.write_text(s)
p=root/"app/src/androidTest/java/br/projeto100/app/RepositoryTest.kt"
s=p.read_text()
i=s.index('    @Test fun codecPreservesNulls()')
s=s[:i]+'''    @Test fun mealObservationRoundTrip(){
        val w=Weighing(Official.start,142.2,lastMealMinute=1260,firstMealMinute=810,hunger=3)
        assertEquals(w,Codec.weight(Codec.weight(w)))
        val old=Codec.weight(w).apply{remove("lastMealMinute");remove("firstMealMinute");remove("hunger")}
        assertNull(Codec.weight(old).lastMealMinute)
        assertNull(Codec.weight(old).firstMealMinute)
        assertNull(Codec.weight(old).hunger)
    }
'''+s[i:]
p.write_text(s)
p=root/"app/src/androidTest/java/br/projeto100/app/NavigationTest.kt"
s=p.read_text().replace("PREMIUM • 0.16.1","PREMIUM • 0.17.0")
s=rep(s,'        compose.onNodeWithText("LEITURA DA TENDÊNCIA").assertExists()','        compose.onNodeWithText("LEITURA DA TENDÊNCIA").assertExists()\n        compose.onNodeWithText("INTENSIFICAÇÃO ADAPTATIVA").assertExists()')
p.write_text(s)
edit(root/"app/build.gradle.kts",lambda s:rep(s,'versionCode = 17; versionName = "0.16.1"','versionCode = 18; versionName = "0.17.0"'))
edit(root/"scripts/build.sh",lambda s:s.replace("Projeto100-0.16.1-debug.apk","Projeto100-0.17.0-debug.apk"))
print("0.17.0: AIE evidence gates, 20 review topics, optional meal records, backward-compatible backups and tests")
