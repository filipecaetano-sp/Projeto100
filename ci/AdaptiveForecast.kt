package br.projeto100.engine

import java.time.LocalDate
import kotlin.math.*

/** Statistical scenarios; no estimates of individual energy intake or expenditure. */
object AdaptiveForecast {
    val MAX_RATE = ln(1.0/.99)/7
    enum class Kind(val prior:Double,val halfLife:Double){ EXP(.45,0.0), DAMPED(.35,112.0), RECENT(.20,56.0) }
    data class Estimate(val kg:Double,val rate:Double,val recentRate:Double?,val spread:Double)
    data class Curve(val kind:Kind,val rate:Double,val weight:Double){
        fun exposure(days:Double):Double {
            val d=max(0.0,days)
            if(kind.halfLife==0.0)return d
            val k=ln(2.0)/kind.halfLife
            return .35*d+.65*(-expm1(-k*d))/k
        }
        fun predict(base:Double,days:Double,scale:Double=1.0):Double = base*exp(-(rate*scale).coerceIn(-MAX_RATE,MAX_RATE)*exposure(days))
    }
    data class Calibration(val weights:List<Double>,val count:Int,val mae:Double?,val baselineMae:Double?,val monthCount:Int,val monthMae:Double?)
    data class Model(val curves:List<Curve>,val calibration:Calibration){
        val rate get()=curves.sumOf{it.rate*it.weight}
        fun at(kg:Double,days:Double,rateOverride:Double=rate):Double{
            if(rate<=0.0)return kg
            return curves.sumOf{it.weight*it.predict(kg,days,rateOverride.coerceIn(0.0,MAX_RATE)/rate)}
        }
    }
    private fun rate(kind:Kind,e:Estimate):Double = (if(kind==Kind.RECENT)e.recentRate?:e.rate else e.rate).coerceIn(-MAX_RATE,MAX_RATE)
    fun calibrate(points:List<Weighing>,fit:(List<Weighing>,LocalDate)->Estimate?):Calibration{
        val kinds=Kind.values().toList()
        val rows=points.sortedBy{it.date}.distinctBy{it.date}
        val errors=Array(kinds.size){mutableListOf<Double>()}
        val monthErrors=Array(kinds.size){mutableListOf<Double>()}
        val baseline=mutableListOf<Double>()
        for(i in max(3,rows.size-15) until rows.lastIndex){
            val prefix=rows.take(i+1)
            val origin=prefix.last()
            val e=fit(prefix,origin.date)?:continue
            if(!e.kg.isFinite()||!e.rate.isFinite())continue
            val next=rows[i+1]
            val n=days(origin.date,next.date)
            if(n in 6.0..8.0){
                kinds.forEachIndexed{j,k->errors[j].add(abs(Curve(k,rate(k,e),1.0).predict(e.kg,n)-next.kg))}
                baseline.add(abs(origin.kg-next.kg))
            }
            val month=rows.drop(i+1).firstOrNull{days(origin.date,it.date) in 26.0..30.0}
            if(month!=null){
                val span=days(origin.date,month.date)
                kinds.forEachIndexed{j,k->monthErrors[j].add(abs(Curve(k,rate(k,e),1.0).predict(e.kg,span)-month.kg))}
            }
        }
        val count=baseline.size
        val mCount=monthErrors[0].size
        val scores=kinds.mapIndexed{i,k->
            val week=errors[i].takeIf{it.isNotEmpty()}?.average()?:1.0
            val month=monthErrors[i].takeIf{it.isNotEmpty()}?.average()?.div(2)?:week
            val loss=.65*week+.35*month
            val strength=(count/8.0).coerceIn(0.0,1.0)
            k.prior*((1-strength)+strength/(.25+loss))
        }
        val sum=scores.sum()
        val weights=scores.map{it/sum}
        // Weighted component errors are conservative diagnostics, not ensemble out-of-sample scores.
        val mae=if(count>0)errors.indices.sumOf{weights[it]*errors[it].average()}else null
        val monthMae=if(mCount>0)monthErrors.indices.sumOf{weights[it]*monthErrors[it].average()}else null
        return Calibration(weights,count,mae,baseline.takeIf{it.isNotEmpty()}?.average(),mCount,monthMae)
    }
    data class Replay(val count:Int,val adaptiveMae:Double?,val exponentialMae:Double?,val baselineMae:Double?)
    // Independent walk-forward assessment: calibrate weights only with earlier completed outcomes.
    fun replay(points:List<Weighing>,fit:(List<Weighing>,LocalDate)->Estimate?):Replay{
        val rows=points.sortedBy{it.date}.distinctBy{it.date}
        val adaptive=mutableListOf<Double>()
        val exp=mutableListOf<Double>()
        val naive=mutableListOf<Double>()
        for(i in max(4,rows.size-30) until rows.lastIndex){
            val prefix=rows.take(i+1);val origin=prefix.last();val target=rows[i+1]
            val span=days(origin.date,target.date)
            if(span !in 6.0..8.0)continue
            val e=fit(prefix,origin.date)?:continue
            val m=model(e,calibrate(prefix,fit))
            adaptive.add(abs(m.at(e.kg,span)-target.kg))
            exp.add(abs(Curve(Kind.EXP,rate(Kind.EXP,e),1.0).predict(e.kg,span)-target.kg))
            naive.add(abs(origin.kg-target.kg))
        }
        return Replay(adaptive.size,adaptive.takeIf{it.isNotEmpty()}?.average(),exp.takeIf{it.isNotEmpty()}?.average(),naive.takeIf{it.isNotEmpty()}?.average())
    }
    fun model(e:Estimate,c:Calibration):Model = Model(Kind.values().mapIndexed{i,k->Curve(k,rate(k,e).coerceAtLeast(0.0),c.weights[i])},c)
}
