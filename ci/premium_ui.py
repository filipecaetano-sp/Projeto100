from pathlib import Path

root=Path("Projeto100")
p=root/"app/src/main/java/br/projeto100/app/Ui.kt"
s=p.read_text()
def replace(a,b):
    global s
    if a not in s: raise RuntimeError("Premium UI baseline mismatch: "+a[:150])
    s=s.replace(a,b,1)

replace("import androidx.compose.foundation.*", """import androidx.compose.animation.animateContentSize
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.semantics.Role
import androidx.compose.foundation.*""")

# Shared premium surfaces; no changes to the model or data store.
replace('@Composable private fun Panel(title:String?=null,content:@Composable ColumnScope.()->Unit){Surface(shape=RoundedCornerShape(20.dp),color=SurfaceColor,border=BorderStroke(1.dp,Border),modifier=Modifier.fillMaxWidth()){Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){title?.let{Text(it,style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.SemiBold)};content()}}}',
'''@Composable private fun Panel(title:String?=null,content:@Composable ColumnScope.()->Unit){
    Surface(shape=RoundedCornerShape(22.dp),color=SurfaceColor,border=BorderStroke(1.dp,Border),modifier=Modifier.fillMaxWidth()){
        Column(Modifier.background(Brush.verticalGradient(listOf(Color(0xFF1D1729),SurfaceColor))).animateContentSize(tween(220,easing=FastOutSlowInEasing)).padding(16.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
            title?.let{Text(it,style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.SemiBold)}
            content()
        }
    }
}''')
a=s.index('@Composable private fun Primary(')
b=s.index('@Composable private fun ScrollContent(',a)
s=s[:a]+'''@Composable private fun Primary(label:String,enabled:Boolean=true,click:()->Unit){
    val source=remember{MutableInteractionSource()}
    val pressed by source.collectIsPressedAsState()
    val scale by animateFloatAsState(if(pressed&&enabled).975f else 1f,tween(130),label="buttonPress")
    val shape=RoundedCornerShape(18.dp)
    val fill=if(enabled)listOf(Color(0xFF7040D8),Color(0xFF5329B7)) else listOf(Raised,Raised)
    Surface(modifier=Modifier.fillMaxWidth().graphicsLayer{scaleX=scale;scaleY=scale},shape=shape,color=SurfaceColor,
        border=BorderStroke(1.dp,if(enabled)Lilac.copy(alpha=.55f) else Border),shadowElevation=if(enabled)5.dp else 0.dp){
        Box(Modifier.fillMaxWidth().heightIn(min=58.dp).background(Brush.horizontalGradient(fill))
            .clickable(interactionSource=source,indication=LocalIndication.current,enabled=enabled,role=Role.Button,onClick=click)
            .padding(horizontal=18.dp,vertical=14.dp),contentAlignment=Alignment.Center){
            Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(10.dp)){
                if(label=="REGISTRAR PESAGEM")Glyph("plus",Color.White,22)
                Text(label,color=if(enabled)Color.White else Muted,fontWeight=FontWeight.Bold,letterSpacing=.35.sp)
            }
        }
    }
}
'''+s[b:]

# Entrance transition: only the active tab is composed, preserving the existing saveable state holder.
replace('}){pad->Box(Modifier.padding(pad).fillMaxSize()){',
'''}){pad->
        val entrance=remember(page,tab){Animatable(0f)}
        LaunchedEffect(entrance){entrance.animateTo(1f,tween(220,easing=FastOutSlowInEasing))}
        Box(Modifier.padding(pad).fillMaxSize().graphicsLayer{alpha=.72f+.28f*entrance.value;translationY=(1f-entrance.value)*8.dp.toPx()}){''')
replace('NavigationBar(containerColor=SurfaceColor)','NavigationBar(containerColor=Color(0xFF100D18),tonalElevation=0.dp)')
replace('indicatorColor=Raised,selectedIconColor=Lilac','indicatorColor=Color(0xFF382459),selectedIconColor=Lilac')

# Historical origin: don't manufacture a row after a restore or overwrite corrections.
replace('    val next=fresh.nextEvaluation\n','''    val next=fresh.nextEvaluation
    val originalRecord=s.weights.firstOrNull{it.date==Official.origin}
    val animatedJourney=remember{Animatable(0f)}
    LaunchedEffect(journey,suspect){animatedJourney.animateTo(if(suspect)0f else journey.toFloat(),tween(720,easing=FastOutSlowInEasing))}
''')
replace('listOf(Raised,SurfaceColor))).padding(16.dp)','listOf(Color(0xFF2C2043),Color(0xFF181322),SurfaceColor))).padding(16.dp)')
replace('if(!suspect)drawArc(Brush.sweepGradient(listOf(Purple,Lilac,Purple)),135f,(270*journey).toFloat(),false,Offset(inset,inset),sz,style=Stroke(stroke,cap=StrokeCap.Round))',
'''if(!suspect){
                            val sweep=270f*animatedJourney.value
                            if(sweep>0f){
                                drawArc(Lilac.copy(alpha=.08f),135f,sweep,false,Offset(inset,inset),sz,style=Stroke(stroke+10.dp.toPx(),cap=StrokeCap.Round))
                                drawArc(Brush.sweepGradient(listOf(Purple,Lilac,Color(0xFFA855F7),Purple)),135f,sweep,false,Offset(inset,inset),sz,style=Stroke(stroke,cap=StrokeCap.Round))
                            }
                        }''')
replace('                Two("Eliminados",kg(if(suspect)null else Official.original-w.kg),"Faltam",kg(if(suspect)null else max(0.0,w.kg-Official.goal)))',
'''                HorizontalDivider(color=Border)
                Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(10.dp)){
                    Box(Modifier.size(40.dp).clip(RoundedCornerShape(12.dp)).background(Purple.copy(alpha=.16f)),contentAlignment=Alignment.Center){Glyph("clock",Lilac)}
                    Column(Modifier.weight(1f)){
                        Small(if(originalRecord!=null)"Peso inicial registrado" else "Referência original")
                        Text(Official.origin.br(),style=MaterialTheme.typography.bodyMedium,color=Muted)
                    }
                    Text(kg(originalRecord?.kg?:Official.original),fontWeight=FontWeight.Bold,fontSize=22.sp,color=MainText)
                }
                if(originalRecord==null)Small("O registro desta data não está no histórico local.",Amber)
                else if(originalRecord.kg!=Official.original)Small("Registro corrigido • referência oficial: 155,0 kg.")
                HorizontalDivider(color=Border)
                Two("Perda desde 155 kg",kg(if(suspect)null else Official.original-w.kg),"Até a meta",kg(if(suspect)null else max(0.0,w.kg-Official.goal)))''')
replace('Small("Plano atual: '+chr(36)+'{fmt(plan*100)}%")','Small("Plano desde 142,2 kg: '+chr(36)+'{fmt(plan*100)}%")')

# Show the complete measured journey by default; preserve date filters for the chart.
replace('var filter by rememberSaveable{mutableIntStateOf(1)}','var filter by rememberSaveable{mutableIntStateOf(3)}')
replace('Fold("Histórico de pesagens"){shown.reversed().forEach','Fold("Histórico completo · "+s.weights.size+" pesagens"){s.weights.reversed().forEach')
replace('Panel("Trajetórias"){Row','Panel("Seu histórico de peso"){Row')

# Chart animation is a visual reveal, not interpolated data. Axes remain fixed and data stay tappable.
replace('val span=days(start,end).coerceAtLeast(1.0)\n    Row',
'''val span=days(start,end).coerceAtLeast(1.0)
    val reveal=remember(start,end,showForecast){Animatable(0f)}
    LaunchedEffect(reveal){reveal.animateTo(1f,tween(680,easing=FastOutSlowInEasing))}
    Row''')
replace('height(210.dp)','height(236.dp)')
replace('height(210.dp)','height(236.dp)')
replace('strokeWidth=2.dp.toPx(),pathEffect=if(dash)','strokeWidth=if(dash)1.6.dp.toPx() else 2.6.dp.toPx(),cap=StrokeCap.Round,pathEffect=if(dash)')
replace('        if(forecast.size>1){val band=Path();','''        clipRect(right=size.width*reveal.value){
        if(ws.size>1){
            val area=Path()
            ws.forEachIndexed{i,w->val pt=xy(w.date,w.kg);if(i==0)area.moveTo(pt.x,pt.y)else area.lineTo(pt.x,pt.y)}
            area.lineTo(xy(ws.last().date,ws.last().kg).x,size.height)
            area.lineTo(xy(ws.first().date,ws.first().kg).x,size.height)
            area.close()
            drawPath(area,Brush.verticalGradient(listOf(Purple.copy(alpha=.23f),Purple.copy(alpha=.015f))))
        }
        if(forecast.size>1){val band=Path();''')
replace('ws.forEach{drawCircle(Purple,3.dp.toPx(),xy(it.date,it.kg))};selected?.let','''ws.forEach{drawCircle(Lilac,2.5.dp.toPx(),xy(it.date,it.kg))}
        val latestPoint=xy(ws.last().date,ws.last().kg)
        drawCircle(Purple.copy(alpha=.25f),9.dp.toPx(),latestPoint)
        drawCircle(Lilac,4.dp.toPx(),latestPoint)
        }
        selected?.let''')
# Keep axis labels and chart selection unchanged.

# Settings and form visual polish.
replace('singleLine=true,keyboardOptions=KeyboardOptions(keyboardType=if(numeric)KeyboardType.Decimal else KeyboardType.Text),modifier=Modifier.fillMaxWidth())',
'''singleLine=true,shape=RoundedCornerShape(16.dp),keyboardOptions=KeyboardOptions(keyboardType=if(numeric)KeyboardType.Decimal else KeyboardType.Text),modifier=Modifier.fillMaxWidth())''')
s=s.replace('Interface 0.11.0','Interface 0.12.0')
p.write_text(s)

p=root/"app/build.gradle.kts"
s=p.read_text()
assert 'versionCode = 11; versionName = "0.11.0"' in s
s=s.replace('versionCode = 11; versionName = "0.11.0"','versionCode = 12; versionName = "0.12.0"')
# Explicit dependency for the animation API, aligned by existing Compose BOM.
s=s.replace('implementation("androidx.compose.foundation:foundation")','implementation("androidx.compose.foundation:foundation")\n    implementation("androidx.compose.animation:animation")')
p.write_text(s)
p=root/"scripts/build.sh"
p.write_text(p.read_text().replace("Projeto100-0.11.0-debug.apk","Projeto100-0.12.0-debug.apk"))

# Update existing UI smoke test to the current labels, add verification of the baseline.
p=root/"app/src/androidTest/java/br/projeto100/app/NavigationTest.kt"
s=p.read_text().replace("Medições reais e tendências independentes.","Seu progresso em números").replace('compose.onNodeWithText("Estratégia adaptativa").assertExists()','compose.onNodeWithText("Seu próximo passo").assertExists()').replace("Trajetória oficial fixa · 29/11/2027","100 kg • 29/11/2027")
s=s.replace('        compose.onNodeWithText("Evolução",substring=false).performClick()','        compose.onNodeWithText("Peso inicial registrado").assertExists()\n        compose.onNodeWithText("155,0 kg").assertExists()\n        compose.onNodeWithText("Evolução",substring=false).performClick()')
p.write_text(s)
