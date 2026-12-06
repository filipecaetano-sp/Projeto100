from pathlib import Path
import re
root=Path("Projeto100")
engine=root/"engine/src/main/kotlin/br/projeto100/engine"
app=root/"app/src/main/java/br/projeto100/app"
def edit(p,a,b):
    s=p.read_text()
    assert a in s,"Missing anchor: "+a[:140]
    p.write_text(s.replace(a,b,1))

# H1, H5, H9: preserve actionable safety detail; no generic warning hides a serious reading.
p=engine/"IntegratedReview.kt"
edit(p,'hunger:Int?,ready:Boolean,reached:Boolean):Result {','hunger:Int?,ready:Boolean,reached:Boolean,recoveryDetail:String?=null):Result {')
edit(p,'''        if(recovery==RecoveryReview.Status.REVIEW || activity==ActivityReview.Status.SAFETY || metabolic==MetabolicReview.Status.SAFETY)
            return override(Focus.RECOVERY,"Revise a recuperação","Sinais ou informações de recuperação exigem atenção. Não intensifique para compensar atrasos.")''','''        if(recovery==RecoveryReview.Status.REVIEW || activity==ActivityReview.Status.SAFETY || metabolic==MetabolicReview.Status.SAFETY)
            return override(Focus.RECOVERY,"Revise a recuperação",
                recoveryDetail?.takeIf{it.isNotBlank()}?:d.action.message.takeIf{d.action.attention&&d.blocked}
                ?:"Sinais de recuperação exigem atenção. Não intensifique para compensar atrasos.")''')
# Data/plan gates preserve the original reason, rather than implying that every problem is stale data.
edit(p,'''        if(!ready)
            return override(Focus.DATA,"Atualize a avaliação","Use uma pesagem atual e registros reais comparáveis. Não altere a estratégia enquanto faltarem informações.")''','''        if(!ready)
            return override(Focus.DATA,"Confira a avaliação",
                d.reason.takeIf{d.blocked&&it.isNotBlank()}
                ?:"Use uma pesagem atual e registros reais comparáveis. Não altere a estratégia enquanto faltarem informações.")''')
# A review action cannot be displayed as a green/normal level.
edit(p,'sem compensação.",level=d.level)','sem compensação.",level=if(d.level==AdaptiveIntensification.Level.NORMAL)AdaptiveIntensification.Level.CHECK else d.level)')
edit(p,'não compense minutos.",level=d.level)','não compense minutos.",level=if(d.level==AdaptiveIntensification.Level.NORMAL)AdaptiveIntensification.Level.CHECK else d.level)')
edit(p,'return resolve(d,recovery.status,nutrition,activity,metabolic,w?.hunger,ready,reached)','return resolve(d,recovery.status,nutrition,activity,metabolic,w?.hunger,ready,reached,recovery.detail)')
# Do not lose the safety context in the action body for a recent severe reading.
# H2, H5, H9: strict localized meal time validation, no silent coercion of pasted input.
p=engine/"AdaptiveIntensification.kt"
edit(p,'''        if(text.isBlank())return null
        require(Regex("[0-9]{2}:[0-9]{2}").matches(text)){"Use HH:mm nos horários alimentares"}
        val t=LocalTime.parse(text)
        return t.hour*60+t.minute''','''        if(text.isBlank())return null
        val value=text.trim()
        require(Regex("[0-9]{2}:[0-9]{2}").matches(value)){"Use o formato HH:mm, por exemplo 21:00"}
        val hour=value.substring(0,2).toInt()
        val minute=value.substring(3,5).toInt()
        require(hour in 0..23 && minute in 0..59){"Horário inválido. Informe um horário entre 00:00 e 23:59"}
        return hour*60+minute''')
edit(p,'''    fun clock(minutes:Int?)''','''    fun mealInputError(last:String,first:String):String? {
        if(last.isBlank()&&first.isBlank())return null
        return try{
            val a=minuteOfDay(last)
            val b=minuteOfDay(first)
            when {
                a==null||b==null->"Informe os dois horários ou deixe ambos vazios."
                b>=a->"Informe um intervalo noturno já concluído: última refeição no dia anterior e primeira no dia seguinte."
                else->null
            }
        }catch(e:IllegalArgumentException){e.message?:"Confira os horários."}
    }
    fun clock(minutes:Int?)''')
# H1/H4: date changes cannot show a normal readiness label if the current assessment is not valid.
p=app/"Ui.kt"
edit(p,'Field("Última refeição (dia anterior, HH:mm)",lastMeal,{lastMeal=it.take(5)})','Field("Última refeição (dia anterior, HH:mm)",lastMeal,{lastMeal=it.take(16)},placeholder="Ex.: 21:00")')
edit(p,'Field("Primeira refeição (dia seguinte, HH:mm)",firstMeal,{firstMeal=it.take(5)})','''Field("Primeira refeição (dia seguinte, HH:mm)",firstMeal,{firstMeal=it.take(16)},placeholder="Ex.: 08:00")
            val mealError=AdaptiveIntensification.mealInputError(lastMeal,firstMeal)
            if(mealError!=null && (lastMeal.length>=5||firstMeal.length>=5))
                Small(mealError,Amber)''')
edit(p,'Choices("Fome percebida (1 = leve, 5 = intensa)",listOf("—","1","2","3","4","5"),hunger)','Choices("Fome percebida (1 = leve, 5 = intensa)",listOf("Não informado","1","2","3","4","5"),hunger)')
edit(p,'val w=Weighing(LocalDate.parse(date),weight.optionalDouble()','require(AdaptiveIntensification.mealInputError(lastMeal,firstMeal)==null){AdaptiveIntensification.mealInputError(lastMeal,firstMeal)?:"Confira os horários"};val w=Weighing(LocalDate.parse(date),weight.optionalDouble()')
# H8: descriptive data and level are not competing recommendations.
edit(p,'Small("Nível "+decision.level.rank+"/4",Lilac)','Small("Revisão "+decision.level.rank+"/4",if(decision.blocked)Amber else Lilac)')
edit(p,'if(i<=decision.level.rank)Lilac else Border','if(i<=decision.level.rank){if(decision.blocked)Amber else Lilac}else Border')
edit(p,'Small("Níveis de revisão, não níveis de restrição.")' if 'Small("Níveis de revisão, não níveis de restrição.")' in p.read_text() else 'Small("Nenhum nível altera automaticamente alimentação, jejum ou exercícios.")',
'''Small("O nível indica prioridade de revisão, não intensidade de dieta ou treino. Nenhum plano muda automaticamente.")''')
# H10: explain how to interpret missing measurements, and avoid old-plan results in recovery.
edit(p,'val r=remember(s.profile,s.weights,now,e){RecoveryReview.evaluate(s.profile,s.weights,now,e?.planObservation?.changedOn)}',
'''val r=remember(s.profile,s.weights,now,e){
        val observed=RecoveryReview.evaluate(s.profile,s.weights,now,e?.planObservation?.changedOn)
        if(e==null&&observed.status==RecoveryReview.Status.OBSERVE)
            RecoveryReview.Result(RecoveryReview.Status.INSUFFICIENT,"Aguardando avaliação atualizada do plano.")
        else observed
    }''')
# H6: expose expanded/collapsed state to TalkBack rather than relying on an animated arrow.
s=p.read_text()
if "import androidx.compose.ui.semantics.stateDescription" not in s:
    s=s.replace("import androidx.compose.ui.semantics.semantics\n","import androidx.compose.ui.semantics.semantics\nimport androidx.compose.ui.semantics.stateDescription\n",1)
a='Row(Modifier.fillMaxWidth().heightIn(min=48.dp).clickable(role=Role.Button){expanded=!expanded}'
b='Row(Modifier.fillMaxWidth().heightIn(min=48.dp).semantics{stateDescription=if(expanded)"Expandido" else "Recolhido"}.clickable(role=Role.Button){expanded=!expanded}'
assert a in s,"Fold header missing"
s=s.replace(a,b,1)
p.write_text(s)
# H4: consistent explicit labels across optional fields; retain index mapping and nullable data.
s=p.read_text()
for label in ("Em jejum?","Qualidade do sono (1 = ruim, 5 = ótima)","Fadiga (1 = leve, 5 = intensa)","Força percebida","Atividade cotidiana fora dos treinos"):
    old='Choices("'+label+'",listOf("—",'
    s=s.replace(old,'Choices("'+label+'",listOf("Não informado",')
s=s.replace('PREMIUM • 0.20.0','PREMIUM • 0.20.1').replace('Interface 0.20.0 Premium','Interface 0.20.1 Premium')
p.write_text(s)
# Add actual regression checks, executed by the existing engine suite.
p=root/"engine/src/test/kotlin/br/projeto100/engine/SelfTest.kt"
s=p.read_text()
i=s.index('        test("Mifflin–St Jeor: 2372 kcal/dia")')
s=s[:i]+'''        test("Auditoria UX: validação de horário e preservação de alertas"){
            check(AdaptiveIntensification.mealInputError("","")==null)
            check(AdaptiveIntensification.mealInputError("21:00","08:00")==null)
            check(AdaptiveIntensification.mealInputError(" 21:00 ","08:00")==null)
            for((a,b) in listOf("21:00" to "", "" to "08:00", "21:00abc" to "08:00", "24:00" to "08:00", "21:60" to "08:00", "21:00" to "21:00","08:00" to "21:00"))
                check(AdaptiveIntensification.mealInputError(a,b)!=null)
            val d=AdaptiveIntensification.Decision(AdaptiveIntensification.Level.NORMAL,false,"Sem desvio",ProgressInsights.Action("Acompanhe",""),0,3,0.0,.35)
            fun r(decision:AdaptiveIntensification.Decision=d,recovery:RecoveryReview.Status?=null,nutrition:NutritionReview.Status?=null,activity:ActivityReview.Status?=null,ready:Boolean=true,detail:String?=null)=
                IntegratedReview.resolve(decision,recovery,nutrition,activity,null,null,ready,false,detail)
            val high="Pressão muito elevada: procure orientação médica imediata se persistir."
            check(r(recovery=RecoveryReview.Status.REVIEW,detail=high).decision.action.message==high)
            val pending=d.copy(level=AdaptiveIntensification.Level.CHECK,blocked=true,reason="Mudança recente do plano")
            check(r(decision=pending,ready=false).decision.action.message==pending.reason)
            check(r(nutrition=NutritionReview.Status.REVIEW).decision.let{it.level==AdaptiveIntensification.Level.CHECK&&it.blocked})
            check(r(activity=ActivityReview.Status.REVIEW).decision.let{it.level==AdaptiveIntensification.Level.CHECK&&it.blocked})
            check(r(recovery=RecoveryReview.Status.URGENT,detail=high).decision.action.urgent)
        }
'''+s[i:]
p.write_text(s)
edit(root/"app/src/androidTest/java/br/projeto100/app/NavigationTest.kt","PREMIUM • 0.20.0","PREMIUM • 0.20.1")
edit(root/"app/build.gradle.kts",'versionCode = 24; versionName = "0.20.0"','versionCode = 25; versionName = "0.20.1"')
for p in (root/"scripts/build.sh",root/"scripts/build-windows.ps1"):
    s,n=re.subn(r'Projeto100-\d+\.\d+\.\d+-debug\.apk',"Projeto100-0.20.1-debug.apk",p.read_text())
    assert n>=2,"Missing output/checksum names"
    p.write_text(s)
print("0.20.1: heuristic audit, localized validation and safety-detail regressions")
