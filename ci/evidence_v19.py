from pathlib import Path
root=Path("Projeto100")
engine=root/"engine/src/main/kotlin/br/projeto100/engine"
app=root/"app/src/main/java/br/projeto100/app"
def edit(p,a,b):
    s=p.read_text()
    assert a in s,"Missing anchor: "+a[:120]
    p.write_text(s.replace(a,b,1))

(engine/"AieEvidence.kt").write_text('''package br.projeto100.engine

import java.time.LocalDate
import kotlin.math.abs

/** Evidence for review priority, never an authorization for treatment changes. */
object AieEvidence {
    data class Interval(val from: LocalDate, val to: LocalDate, val expectedLoss: Double, val observedLoss: Double)
    data class Review(val consecutive: Int, val usableIntervals: Int)

    fun review(profile: Profile, input: List<Weighing>, now: LocalDate,
               outliers: Set<LocalDate>, tolerance: Double, changedOn: LocalDate?): Review {
        require(tolerance.isFinite() && tolerance>=0)
        val xs=MemoryCore.normalize(input.filter{it.date<=now && it.date<=Official.end})
        val latest=xs.lastOrNull()?:return Review(0,0)
        val start=maxOf(Official.start,changedOn?:Official.start)
        fun usable(w:Weighing)=w.date>=start && !w.imported && w.date !in outliers && w.fasting!=null &&
            DynamicEnergy.complete(w) && EvaluationPolicy.safetyDataKnown(profile,w) &&
            SafetyCore.evaluate(profile,w,StatisticalCore.trend(listOf(w))).level==SafetyCore.Level.NORMAL
        val checkpoints=EvaluationPolicy.calendar(xs.filter(::usable),now).mapNotNull{it.record}
        val accepted=checkpoints.zipWithNext().mapNotNull{(a,b)->
            // Seven-day reports cannot overlap; reject missing weeks and incompatible weighing conditions.
            val gap=days(a.date,b.date)
            if(gap !in 7.0..8.0 || a.fasting!=b.fasting ||
                xs.any{it.date in a.date..b.date && SafetyCore.hasAcuteRisk(it)} ||
                abs(a.kg-b.kg)/gap*7>a.kg*.015) null
            else Interval(a.date,b.date,Official.weight(a.date)-Official.weight(b.date),a.kg-b.kg)
        }
        val last=checkpoints.lastOrNull()?.date?:return Review(0,accepted.size)
        if(days(last,latest.date)>6 || days(latest.date,now)>7)return Review(0,accepted.size)
        var cursor=last
        var consecutive=0
        for(i in accepted.asReversed()){
            if(i.to!=cursor || i.expectedLoss-i.observedLoss<=tolerance)break
            consecutive++;cursor=i.from
        }
        return Review(consecutive,accepted.size)
    }
}
''')

p=engine/"AdaptiveIntensification.kt"
s=p.read_text()
a=s.index('        val checkpoints=EvaluationPolicy.calendar(xs,now)')
b=s.index('        val level=when {',a)
s=s[:a]+'''        val evidence=AieEvidence.review(profile,xs,now,trend.outliers,tolerance,valid.planObservation?.changedOn)
        val consecutive=evidence.consecutive
'''+s[b:]
assert 'consecutive,intervals.size,gap,tolerance)' in s
s=s.replace('consecutive,intervals.size,gap,tolerance)','consecutive,evidence.usableIntervals,gap,tolerance)')
p.write_text(s)
p=root/"engine/src/test/kotlin/br/projeto100/engine/SelfTest.kt"
s=p.read_text()
i=s.index('        test("Mifflin–St Jeor: 2372 kcal/dia")')
s=s[:i]+'''        test("AIE: intervalos independentes e mudança de plano"){
            val start=Official.weeks.first()
            val xs=(0..6).map{Weighing(start.plusWeeks(it.toLong()),142.2,fasting=true,calories=2000.0,strengthDays=5,strengthMinutes=40,cardioDays=5,cardioMinutes=60,sleep=4,fatigue=1,strength=Strength.STABLE,symptoms=setOf(Symptom.NONE),systolic=120,diastolic=80)}
            val now=xs.last().date
            fun review(rows:List<Weighing>,change:LocalDate?=null,outliers:Set<LocalDate> = emptySet(),today:LocalDate=now)=AieEvidence.review(p,rows,today,outliers,.35,change)
            check(review(xs)==AieEvidence.Review(6,6))
            check(review(xs,xs[4].date).consecutive==2)
            val overlap=xs.toMutableList();overlap[5]=overlap[5].copy(date=overlap[5].date.minusDays(1))
            check(review(overlap).consecutive<6)
            val missing=xs.toMutableList();missing[5]=missing[5].copy(calories=null)
            check(review(missing).consecutive==0)
            val changed=xs.toMutableList();changed[6]=changed[6].copy(fasting=false)
            check(review(changed).consecutive==0)
            val acute=xs[5].copy(date=xs[5].date.plusDays(3),systolic=185)
            check(review(xs+acute).consecutive==0)
            check(review(xs,outliers=setOf(xs[5].date)).consecutive==0)
            check(review(xs,today=xs[4].date).consecutive==4)
            check(review(xs,today=now.plusDays(8)).consecutive==0)
            check(review(xs.map{it.copy(imported=true)}).consecutive==0)
        }
'''+s[i:]
p.write_text(s)
p=app/"Ui.kt"
edit(p,"PREMIUM • 0.17.0","PREMIUM • 0.17.1")
p.write_text(p.read_text().replace("Interface 0.17.0 Premium","Interface 0.17.1 Premium"))
p=root/"app/src/androidTest/java/br/projeto100/app/NavigationTest.kt"
edit(p,"PREMIUM • 0.17.0","PREMIUM • 0.17.1")
edit(root/"app/build.gradle.kts",'versionCode = 18; versionName = "0.17.0"','versionCode = 19; versionName = "0.17.1"')
edit(root/"scripts/build.sh","Projeto100-0.17.0-debug.apk","Projeto100-0.17.1-debug.apk")
print("0.17.1: independent evidence, post-plan-change isolation and regression cases")
