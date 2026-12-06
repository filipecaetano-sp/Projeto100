from pathlib import Path
import re
root=Path("Projeto100")
engine=root/"engine/src/main/kotlin/br/projeto100/engine"
app=root/"app/src/main/java/br/projeto100/app"
def edit(p,a,b):
    s=p.read_text()
    assert a in s,"Missing anchor: "+a[:140]
    p.write_text(s.replace(a,b,1))
(engine/"IntegratedReview.kt").write_text('''package br.projeto100.engine

import java.time.LocalDate

/** A single read-only priority. No writes to the plan, history or forecast. */
object IntegratedReview {
    enum class Focus(val label:String) {
        URGENT("Segurança imediata"), RECOVERY("Recuperação"), NUTRITION("Alimentação"),
        DATA("Qualidade dos registros"), MAINTENANCE("Manutenção"), CLINICAL("Revisão profissional"),
        ACTIVITY("Atividade física"), METABOLIC("Estimativas metabólicas"), TREND("Evolução")
    }
    data class Result(val decision:AdaptiveIntensification.Decision,val focus:Focus)
    // Explicit, deterministic precedence, independent of UI rendering order.
    fun resolve(d:AdaptiveIntensification.Decision,
                recovery:RecoveryReview.Status?,nutrition:NutritionReview.Status?,
                activity:ActivityReview.Status?,metabolic:MetabolicReview.Status?,
                hunger:Int?,ready:Boolean,reached:Boolean):Result {
        fun override(f:Focus,title:String,message:String,blocked:Boolean=true,urgent:Boolean=false,level:AdaptiveIntensification.Level=AdaptiveIntensification.Level.CHECK)=
            Result(d.copy(level=level,blocked=blocked,reason=message,
                action=ProgressInsights.Action(title,message,urgent, f!=Focus.MAINTENANCE&&f!=Focus.TREND)),f)
        if(d.action.urgent||recovery==RecoveryReview.Status.URGENT)
            return override(Focus.URGENT,"Priorize sua saúde",SafetyCore.URGENT_MESSAGE,urgent=true)
        if(recovery==RecoveryReview.Status.REVIEW || activity==ActivityReview.Status.SAFETY || metabolic==MetabolicReview.Status.SAFETY)
            return override(Focus.RECOVERY,"Revise a recuperação","Sinais ou informações de recuperação exigem atenção. Não intensifique para compensar atrasos.")
        if((hunger?:0)>=4||nutrition==NutritionReview.Status.SAFETY)
            return override(Focus.NUTRITION,"Revise a tolerância alimentar","Priorize alimentação adequada e discuta os sintomas com um profissional; não prolongue o jejum ou restrinja mais.")
        if(reached)
            return override(Focus.MAINTENANCE,"Objetivo registrado","Converse com um profissional sobre manutenção, sem definir uma nova meta de perda.",level=AdaptiveIntensification.Level.NORMAL)
        if(!ready)
            return override(Focus.DATA,"Atualize a avaliação","Use uma pesagem atual e registros reais comparáveis. Não altere a estratégia enquanto faltarem informações.")
        if(d.level==AdaptiveIntensification.Level.CLINICAL)
            return Result(d,Focus.CLINICAL)
        if(d.blocked)
            return override(Focus.DATA,"Confira a avaliação",d.reason)
        if(nutrition==NutritionReview.Status.REVIEW)
            return override(Focus.NUTRITION,"Confira alimentação e registros","Há diferença recorrente entre o plano e os relatos. Revise a precisão e a tolerância com um profissional, sem compensação.",level=d.level)
        if(activity==ActivityReview.Status.REVIEW)
            return override(Focus.ACTIVITY,"Confira a rotina de treino","Há diferença recorrente entre o volume registrado e o planejado. Revise a rotina e a recuperação; não compense minutos.",level=d.level)
        if(d.level==AdaptiveIntensification.Level.PLATEAU||d.level==AdaptiveIntensification.Level.REVIEW)
            return Result(d,Focus.CLINICAL)
        if(d.level==AdaptiveIntensification.Level.NORMAL)
            return override(Focus.TREND,"Acompanhe a evolução","Não há desvio persistente demonstrado. Preserve o plano acordado e acompanhe a recuperação.",blocked=false,level=d.level)
        return override(Focus.TREND,"Observe a tendência","Registre as próximas avaliações. Uma variação isolada não justifica mudar a estratégia.",level=d.level)
    }
    fun evaluate(p:Profile,input:List<Weighing>,now:LocalDate,e:Evaluation?,
                 signal:ProgressInsights.TrendSignal=ProgressInsights.signal(input,now)):Result {
        val xs=MemoryCore.normalize(input.filter{it.date<=now})
        val w=xs.lastOrNull()
        val d=AdaptiveIntensification.evaluate(p,input,now,e,signal)
        val valid=e?.takeIf{it.current==w}
        val changed=valid?.planObservation?.changedOn
        val recovery=RecoveryReview.evaluate(p,input,now,changed)
        val ready=w!=null&&valid!=null&&days(w.date,now)<=7&&input.none{it.date>now}&&
            valid.planObservation?.pending!=true&&EvaluationPolicy.safetyDataKnown(p,w)&&
            DynamicEnergy.complete(w)&&!GoalPolicy.needsConfirmation(xs,valid.trend)
        val nutrition=if(ready)NutritionReview.evaluate(p,input,now,changed,w?.hunger).status else null
        val activity=if(ready)ActivityReview.evaluate(p,input,now,changed).status else null
        val metabolic=if(ready)MetabolicReview.evaluate(p,input,now,changed).status else null
        val reached=w!=null&&GoalPolicy.reached(xs,valid?.trend)
        return resolve(d,recovery.status,nutrition,activity,metabolic,w?.hunger,ready,reached)
    }
}
''')
p=app/"Ui.kt"
edit(p,'val action=remember(s.weights,s.profile,now,s.evaluation,signal){AdaptiveIntensification.evaluate(s.profile,s.weights,now,s.evaluation,signal).action}',
'''val integrated=remember(s.weights,s.profile,now,s.evaluation,signal){IntegratedReview.evaluate(s.profile,s.weights,now,s.evaluation,signal)}
    val action=integrated.decision.action''')
edit(p,'        Small("AÇÃO PRIORITÁRIA DA SEMANA",Lilac)','        Small("AÇÃO PRIORITÁRIA DA SEMANA",Lilac)\n        Small("Foco: "+integrated.focus.label)')
edit(p,'val decision=remember(s.weights,s.profile,s.evaluation,now){AdaptiveIntensification.evaluate(s.profile,s.weights,now,s.evaluation)}',
'''val integrated=remember(s.weights,s.profile,s.evaluation,now){IntegratedReview.evaluate(s.profile,s.weights,now,s.evaluation)}
    val decision=integrated.decision''')
# Remove the legacy duplicate action and prescriptive-looking alternative ranking, not their stored history.
s=p.read_text()
a=s.index('Text(e.strategy.title,color=Lilac,fontWeight=FontWeight.Bold);',s.index('@Composable private fun Strategy('))
b=s.index('    Panel("Segurança")',a)
# This entire suffix is the old action list and explanatory fold. Keep the classification and plan observation header.
s=s[:a]+'''Small("A orientação prioritária acima reúne os diagnósticos atuais. Classificação do motor anterior mantida para referência.")}
'''+s[b:]
# Existing energy panel contains old food and exercise recommendations. Keep measured/estimated data only.
for old in (';NutritionCore.review(s.profile,e.current).forEach{Text(it)}',';ExerciseCore.review(s.profile,e.current).forEach{Text(it)}'):
    assert old in s,old
    s=s.replace(old,'',1)
a=s.index('    Fold("Comparação estratégica automática"')
b=s.index('    Fold("Memória adaptativa"',a)
s=s[:a]+'''    Fold("Comparação estratégica: metodologia"){
        Small("As projeções condicionais do motor anterior permanecem no histórico. Elas não são intervenções recomendadas. Use a ação prioritária integrada para revisar os registros com um profissional.")
    }
'''+s[b:]
s=s.replace('PREMIUM • 0.19.1','PREMIUM • 0.20.0').replace('Interface 0.19.1 Premium','Interface 0.20.0 Premium')
p.write_text(s)
p=root/"engine/src/test/kotlin/br/projeto100/engine/SelfTest.kt"
s=p.read_text()
i=s.index('        test("Mifflin–St Jeor: 2372 kcal/dia")')
s=s[:i]+'''        test("Integração: precedência das orientações e manutenção da segurança"){
            val d=AdaptiveIntensification.Decision(AdaptiveIntensification.Level.REVIEW,false,"Desvio observado",ProgressInsights.Action("Revisão","Revisão dos registros",attention=true),2,3,1.0,.35)
            fun r(decision:AdaptiveIntensification.Decision=d,recovery:RecoveryReview.Status?=RecoveryReview.Status.OBSERVE,nutrition:NutritionReview.Status?=NutritionReview.Status.OBSERVE,activity:ActivityReview.Status?=ActivityReview.Status.OBSERVE,metabolic:MetabolicReview.Status?=MetabolicReview.Status.ESTIMATED,hunger:Int?=null,ready:Boolean=true,reached:Boolean=false)=
                IntegratedReview.resolve(decision,recovery,nutrition,activity,metabolic,hunger,ready,reached)
            check(r(recovery=RecoveryReview.Status.URGENT,nutrition=NutritionReview.Status.REVIEW,ready=false,reached=true).let{it.focus==IntegratedReview.Focus.URGENT&&it.decision.action.urgent&&it.decision.blocked})
            check(r(decision=d.copy(action=ProgressInsights.Action("Urgência","",true,true)),recovery=null).focus==IntegratedReview.Focus.URGENT)
            check(r(recovery=RecoveryReview.Status.REVIEW,hunger=5,reached=true).focus==IntegratedReview.Focus.RECOVERY)
            check(r(activity=ActivityReview.Status.SAFETY).focus==IntegratedReview.Focus.RECOVERY)
            check(r(metabolic=MetabolicReview.Status.SAFETY).focus==IntegratedReview.Focus.RECOVERY)
            check(r(hunger=4,reached=true).focus==IntegratedReview.Focus.NUTRITION)
            check(r(reached=true).focus==IntegratedReview.Focus.MAINTENANCE)
            check(r(ready=false,nutrition=NutritionReview.Status.REVIEW).focus==IntegratedReview.Focus.DATA)
            check(r(decision=d.copy(blocked=true),nutrition=NutritionReview.Status.REVIEW).focus==IntegratedReview.Focus.DATA)
            check(r(decision=d.copy(level=AdaptiveIntensification.Level.CLINICAL,blocked=true),nutrition=NutritionReview.Status.REVIEW).focus==IntegratedReview.Focus.CLINICAL)
            check(r(nutrition=NutritionReview.Status.REVIEW,activity=ActivityReview.Status.REVIEW).focus==IntegratedReview.Focus.NUTRITION)
            check(r(activity=ActivityReview.Status.REVIEW).focus==IntegratedReview.Focus.ACTIVITY)
            check(r(decision=d.copy(level=AdaptiveIntensification.Level.NORMAL)).let{it.focus==IntegratedReview.Focus.TREND&&!it.decision.blocked})
            check(r(decision=d.copy(level=AdaptiveIntensification.Level.CHECK)).decision.blocked)
            check(r().focus==IntegratedReview.Focus.CLINICAL)
        }
'''+s[i:]
p.write_text(s)
edit(root/"app/src/androidTest/java/br/projeto100/app/NavigationTest.kt","PREMIUM • 0.19.1","PREMIUM • 0.20.0")
edit(root/"app/build.gradle.kts",'versionCode = 23; versionName = "0.19.1"','versionCode = 24; versionName = "0.20.0"')
for p in (root/"scripts/build.sh",root/"scripts/build-windows.ps1"):
    s,n=re.subn(r'Projeto100-\d+\.\d+\.\d+-debug\.apk',"Projeto100-0.20.0-debug.apk",p.read_text())
    assert n>=2,"Missing output/checksum names"
    p.write_text(s)
print("0.20.0: single integrated review, deterministic priorities, 15 regression assertions")
