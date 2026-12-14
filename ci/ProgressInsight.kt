package br.projeto100.engine

import java.time.LocalDate
import kotlin.math.*

/** Pure local analytics. Loss is positive; dates are actual observation dates. */
object ProgressInsight {
    data class Window(val daysRequested:Int,val from:LocalDate,val to:LocalDate,val loss:Double,val count:Int) {
        val duration get()=days(from,to)
        val weekly get()=loss*7/duration
    }
    data class Summary(val latest:Weighing,val previous:Weighing?,val elapsed:Double,val remainingDays:Double,
        val lost:Double,val remaining:Double,val percent:Double,val bodyPercent:Double,val historical:Double?,
        val recent:Double?,val required:Double?,val planned:Double?,val next:LocalDate?,val nextWeight:Double?,
        val windows:List<Window>,val trend:WeeklyTracker.Trend?,val title:String,val explanation:String,val action:String,
        val change:String,val safety:String?,val best:Double,val largestLoss:Double?,val milestone:Double?,
        val initialBmi:Double,val currentBmi:Double)
    fun window(xs:List<Weighing>,last:LocalDate,n:Int):Window? {
        val rows=xs.filter{days(it.date,last) in 0.0..n.toDouble()}
        if(rows.size<2)return null
        val a=rows.first();val b=rows.last()
        if(a.date>=b.date)return null
        return Window(n,a.date,b.date,a.kg-b.kg,rows.size)
    }
    fun number(x:Double,digits:Int=2)=String.format(java.util.Locale.forLanguageTag("pt-BR"),"%.${digits}f",x)
    fun weight(x:Double)=number(x,1)+" kg"
    fun pace(x:Double?)=x?.let{number(it)+" kg/semana"}?:"Dados insuficientes"
    fun change(a:Weighing?,b:Weighing):String {
        if(a==null)return "Primeiro registro disponível."
        val delta=a.kg-b.kg;val n=days(a.date,b.date).toInt()
        return when {
            delta>.00001->"Você perdeu ${weight(delta)} em $n dias."
            delta<-.00001->"Seu peso aumentou ${weight(-delta)} em $n dias."
            else->"Seu peso ficou igual em $n dias."
        }
    }
    fun summarize(input:List<Weighing>,now:LocalDate):Summary? {
        val xs=WeeklyTracker.valid(input,now)
        val w=xs.lastOrNull()?:return null
        val prev=xs.dropLast(1).lastOrNull()
        val elapsed=days(Official.origin,w.date)
        val remainingDays=max(0.0,days(maxOf(w.date,now),Official.end))
        val lost=Official.original-w.kg
        val remaining=max(0.0,w.kg-Official.goal)
        val historical=if(elapsed>0)lost*7/elapsed else null
        val windows=listOf(7,14,21,28,42,90).mapNotNull{window(xs,w.date,it)}
        val trend=WeeklyTracker.trend(xs,w.date)
        val recent=trend?.let{it.weight*(1-exp(-7*it.rate))}
        val required=if(remainingDays>0)remaining*7/remainingDays else null
        val planned=WeeklyTracker.reference(w.date)
        val next=Official.weeks.firstOrNull{it>w.date&&it>=now}
        val feasible=required!=null&&required<=w.kg*.01
        val target=if(feasible&&next!=null&&remaining>0&&! (days(w.date,now)>8))max(Official.goal,w.kg-required!!*days(w.date,next)/7)else null
        val latestRate=prev?.let{(it.kg-w.kg)*7/days(it.date,w.date)}
        val unusual=prev!=null&&abs(w.kg-prev.kg)/prev.kg*7/max(3.0,days(prev.date,w.date))>.02
        val urgent=SafetyCore.hasUrgentSymptoms(w.symptoms)
        val fast=recent!=null&&recent>w.kg*.01
        val safety=when{
            urgent->SafetyCore.URGENT_MESSAGE
            fast->"A tendência indica perda rápida. Não intensifique a rotina; converse com um profissional de saúde."
            unusual->"Variação muito incomum. Confira a balança e o valor; se persistir, procure orientação profissional."
            latestRate!=null&&latestRate>w.kg*.01->"A queda nesta pesagem foi maior que 1% do peso em ritmo semanal. Uma leitura isolada não mede gordura. Observe; procure orientação se isso persistir ou se houver sintomas."
            else->null
        }
        val stale=days(w.date,now)>8
        val rebound=xs.size>=3&&xs[xs.lastIndex-2].kg<xs[xs.lastIndex-1].kg&&w.kg<xs[xs.lastIndex-1].kg
        val oscillation=prev!=null&&w.kg>prev.kg&&recent!=null&&recent>0
        val adequate=recent!=null&&required!=null&&recent>=required*.95
        val coverage=windows.firstOrNull{it.daysRequested==28}?.let{it.duration>=21&&it.count>=4}==true
        val title=when{
            remaining==0.0->"Meta alcançada na balança"
            stale->"Atualize sua pesagem"
            unusual||urgent->"Evolução em observação"
            required==null||!feasible->"Precisamos revisar o prazo"
            recent==null->"Precisamos de mais pesagens"
            oscillation&&adequate->"Oscilação normal"
            adequate&&recent!!>required!!*1.15&&!fast->"Você está adiantado no ritmo"
            adequate->"Você está dentro da meta de ritmo"
            coverage&&recent!=null&&recent<.15->"Possível estagnação"
            coverage&&recent!=null&&required!=null&&recent<required*.85->"Ritmo insuficiente"
            else->"Atraso leve ou em observação"
        }
        val position=planned?.let{val gap=w.kg-it; when {
            gap>.05->"Você está ${number(gap)} kg acima do planejamento original."
            gap<-.05->"Você está ${number(-gap)} kg abaixo do planejamento original."
            else->"Você está na referência original."
        }}?:"Não havia referência original para essa data."
        val rhythm=when{
            recent==null->" Ainda não há registros suficientes para calcular uma tendência."
            required==null->" O prazo precisa ser revisto."
            adequate->" Seu ritmo recente é compatível com a média necessária, sem garantir a data final."
            else->" Seu ritmo recente está abaixo da média necessária para o prazo."
        }
        val explanation=position+rhythm
        val action=when{
            urgent->SafetyCore.URGENT_MESSAGE
            unusual->"Confira as condições da pesagem. Não compense a variação com restrições ou exercícios."
            fast->"Priorize a recuperação e busque orientação profissional."
            remaining==0.0->"Converse com um profissional sobre manutenção e confirme a tendência nas próximas pesagens."
            !feasible->"Revise o prazo com orientação profissional; não tente recuperar o atraso de uma vez."
            adequate&&!stale->"Mantenha sua estratégia. Não há indicação pelo peso de reduzir calorias ou aumentar exercícios agora."
            coverage&&recent!=null&&recent<required!!*.85->"Revise a consistência da alimentação e da rotina com orientação profissional, sem compensações agressivas."
            else->"Mantenha sua estratégia e observe as próximas pesagens."
        }
        val message=change(prev,w)+(if(rebound)" Após o aumento anterior, o peso voltou a cair. A variação pode envolver líquidos, recuperação muscular e outros fatores." else if(oscillation)" Uma subida isolada não comprova ganho de gordura." else "")
        return Summary(w,prev,elapsed,remainingDays,lost,remaining,(lost/(Official.original-Official.goal)*100).coerceIn(0.0,100.0),lost/Official.original*100,historical,recent,required,planned,next,target,windows,trend,title,explanation,action,message,safety,xs.minOf{it.kg},xs.zipWithNext().maxOfOrNull{it.first.kg-it.second.kg},(140 downTo 100 step 5).firstOrNull{it<w.kg}?.toDouble(),Official.original/(1.76*1.76),w.kg/(1.76*1.76))
    }
    fun milestone(f:WeeklyTracker.Forecast,kg:Double,rate:Double=f.rate):LocalDate? {
        if(f.base.kg<=kg)return f.base.date
        if(rate<=0||f.at(f.base.date.plusDays(730),rate)>kg)return null
        var lo=0L;var hi=730L
        while(hi-lo>1){val mid=(lo+hi)/2;if(f.at(f.base.date.plusDays(mid),rate)<=kg)hi=mid else lo=mid}
        return f.base.date.plusDays(hi)
    }
}
