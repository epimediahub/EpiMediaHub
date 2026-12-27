package de.epimediahub.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import de.epimediahub.app.R
import kotlinx.coroutines.delay

private val pale=Color(0xFFE0EDF8)
private val green=Color(0xFF80E5B6)
private val amber=Color(0xFFFFCF85)
private val navy=Color(0xFF101D2B)
private val panel=Color(0xFF182A3A)

/** A bounded native TV/mobile tutorial. Simulations never touch playback or settings. */
@Composable internal fun V2006VisualGuideHost(eligible:Boolean,senior:Boolean,accent:Color){
    val context=LocalContext.current
    val version=remember(context){runCatching{context.packageManager.getPackageInfo(context.packageName,0).versionCode}.getOrDefault(1102)}
    val requested=V1102Options.requested()
    var seen by remember{mutableIntStateOf(V1102Options.seen(context))}
    if(!eligible || (!requested && seen==version))return
    val initial=remember(version,requested){V2006GuideContent.chapters(requested,seen)}
    var chapters by remember(version,requested){mutableStateOf(initial)}
    var index by remember(version,requested){mutableIntStateOf(0)}
    var overview by remember(version,requested){mutableStateOf(false)}
    val finish={V1102Options.finish(context,version);seen=version}
    val lesson=chapters[index.coerceIn(0,chapters.lastIndex)]
    var phase by remember(lesson.id){mutableIntStateOf(0)}
    val mainFocus=remember{FocusRequester()}
    val indexFocus=remember{FocusRequester()}
    val config=LocalConfiguration.current
    val wide=config.screenWidthDp>=600
    val ink=if(senior)V1100OutlineColor() else lerp(accent,Color.White,.45f)
    val bg=if(senior)V1100Bg else Color(0xFF0A111B)
    val h=(config.screenHeightDp*.91f).coerceAtLeast(240f).dp
    Dialog(onDismissRequest={if(overview)overview=false else finish()},properties=DialogProperties(usePlatformDefaultWidth=false,dismissOnClickOutside=false)){
        Surface(Modifier.widthIn(max=1060.dp).fillMaxWidth(.96f).height(h).testTag("epiguide"),
            color=bg,contentColor=Color.White,shape=RoundedCornerShape(if(senior)14.dp else 20.dp),
            border=BorderStroke(if(senior)2.dp else 1.dp,ink),shadowElevation=12.dp){
            Column(Modifier.fillMaxSize().padding(if(wide)16.dp else 12.dp),verticalArrangement=Arrangement.spacedBy(9.dp)){
                Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(8.dp)){
                    Box(Modifier.size(if(senior)40.dp else 34.dp).background(ink.copy(alpha=.15f),RoundedCornerShape(9.dp)),contentAlignment=Alignment.Center){
                        Text("?",fontSize=if(senior)25.sp else 22.sp,fontWeight=FontWeight.Bold,color=ink)
                    }
                    Column(Modifier.weight(1f)){
                        Text("EpiGuide",color=Color.White,fontSize=if(senior)24.sp else 21.sp,fontWeight=FontWeight.Bold)
                        Text(if(overview)"Alle Themen" else "${index+1} von ${chapters.size} · Schritt für Schritt",color=ink,fontSize=if(senior)16.sp else 12.sp,maxLines=1)
                    }
                    if(!overview) V2000DialogAction("Themen",senior,accent,false,Modifier.testTag("guide-topics")){overview=true}
                }
                if(!overview) LinearProgressIndicator(progress=(index+1f)/chapters.size,modifier=Modifier.fillMaxWidth().height(if(senior)6.dp else 4.dp),color=ink,trackColor=Color(0xFF35465A))
                if(overview){
                    val scroll=rememberScrollState()
                    Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(scroll),verticalArrangement=Arrangement.spacedBy(8.dp)){
                        // Two columns on TV: predictable directional focus, no tiny grid tiles.
                        val rows=V2006GuideContent.lessons.chunked(if(wide)2 else 1)
                        rows.forEachIndexed{row,group->
                            Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(8.dp)){
                                group.forEachIndexed{col,item->
                                    V2000DialogAction(item.title,senior,accent,item.id==lesson.id,
                                        Modifier.weight(1f).then(if(row==0 && col==0)Modifier.focusRequester(indexFocus)else Modifier).testTag("guide-topic-${item.id.name.lowercase()}")){
                                        chapters=V2006GuideContent.lessons;index=chapters.indexOfFirst{it.id==item.id}.coerceAtLeast(0);overview=false
                                    }
                                }
                                if(wide && group.size==1)Spacer(Modifier.weight(1f))
                            }
                        }
                    }
                    V2000DialogAction("Zur Anleitung",senior,accent,true,Modifier.fillMaxWidth().testTag("guide-index-back")){overview=false}
                    LaunchedEffect(Unit){delay(100);runCatching{indexFocus.requestFocus()}}
                }else{
                    // Navigation remains outside the scroll area. Even the 960 × 540 dp
                    // Fire TV layout and enlarged font settings can reach every control.
                    if(wide){
                        Row(Modifier.weight(1f).fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(14.dp)){
                            Column(Modifier.weight(.95f).fillMaxHeight().verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(10.dp)){
                                LessonText(lesson,senior,ink)
                            }
                            Column(Modifier.weight(1.05f).fillMaxHeight().verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(8.dp)){
                                GuideExample(lesson.id,phase,senior,ink)
                                PracticeButton(lesson,phase,senior,accent){phase=V2006GuideContent.nextPhase(lesson,phase)}
                            }
                        }
                    }else{
                        Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(12.dp)){
                            LessonText(lesson,senior,ink)
                            GuideExample(lesson.id,phase,senior,ink)
                            PracticeButton(lesson,phase,senior,accent){phase=V2006GuideContent.nextPhase(lesson,phase)}
                        }
                    }
                    if(wide){
                        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(8.dp)){
                            V2000DialogAction(if(index==0)"Schließen" else "Zurück",senior,accent,false,Modifier.weight(1f).testTag("guide-back")){
                                val previous=V2006GuideContent.previousPage(index);if(previous==null)finish()else index=previous
                            }
                            V2000DialogAction("Überspringen",senior,accent,false,Modifier.weight(1f).testTag("guide-skip")){finish()}
                            V2000DialogAction(if(index==chapters.lastIndex)"Los geht’s" else "Weiter",senior,accent,true,Modifier.weight(1.1f).focusRequester(mainFocus).testTag("guide-next")){
                                val next=V2006GuideContent.nextPage(index,chapters.size);if(next==null)finish()else index=next
                            }
                        }
                    }else{
                        V2000DialogAction(if(index==chapters.lastIndex)"Los geht’s" else "Weiter",senior,accent,true,Modifier.fillMaxWidth().focusRequester(mainFocus).testTag("guide-next")){
                            val next=V2006GuideContent.nextPage(index,chapters.size);if(next==null)finish()else index=next
                        }
                        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(8.dp)){
                            V2000DialogAction(if(index==0)"Schließen" else "Zurück",senior,accent,false,Modifier.weight(1f).testTag("guide-back")){
                                val previous=V2006GuideContent.previousPage(index);if(previous==null)finish()else index=previous
                            }
                            V2000DialogAction("Überspringen",senior,accent,false,Modifier.weight(1f).testTag("guide-skip")){finish()}
                        }
                    }
                    LaunchedEffect(lesson.id,overview){delay(100);runCatching{mainFocus.requestFocus()}}
                }
            }
        }
    }
}

@Composable private fun LessonText(lesson:V2006GuideLesson,senior:Boolean,ink:Color){
    Text(lesson.title,color=Color.White,fontSize=if(senior)26.sp else 24.sp,fontWeight=FontWeight.Bold,lineHeight=if(senior)32.sp else 29.sp)
    Text(lesson.description,color=pale,fontSize=if(senior)19.sp else 16.sp,lineHeight=if(senior)26.sp else 22.sp)
    lesson.steps.forEachIndexed{i,step->
        Row(verticalAlignment=Alignment.Top,horizontalArrangement=Arrangement.spacedBy(9.dp)){
            Box(Modifier.size(if(senior)30.dp else 24.dp).background(ink.copy(alpha=.15f),CircleShape),contentAlignment=Alignment.Center){
                Text("${i+1}",color=ink,fontWeight=FontWeight.Bold,fontSize=if(senior)18.sp else 14.sp)
            }
            Text(step,color=Color.White,fontSize=if(senior)18.sp else 15.sp,lineHeight=if(senior)25.sp else 20.sp,modifier=Modifier.weight(1f))
        }
    }
}
@Composable private fun PracticeButton(lesson:V2006GuideLesson,phase:Int,senior:Boolean,accent:Color,advance:()->Unit){
    V2000DialogAction(if(phase==lesson.phases-1)"Beispiel zurücksetzen" else lesson.practice,senior,accent,false,
        Modifier.fillMaxWidth().testTag("guide-practice"),advance)
}

@Composable private fun GuideExample(id:V2006GuideId,phase:Int,senior:Boolean,ink:Color){
    Surface(Modifier.fillMaxWidth().testTag("guide-example-${id.name.lowercase()}"),color=navy,shape=RoundedCornerShape(14.dp),border=BorderStroke(1.dp,ink.copy(alpha=.55f))){
        Column(Modifier.fillMaxWidth().padding(11.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
            Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(6.dp)){
                Box(Modifier.size(7.dp).background(ink,CircleShape))
                Text("Bedienbeispiel · keine echte Wiedergabe",color=pale,fontSize=if(senior)14.sp else 11.sp)
            }
            when(id){
                V2006GuideId.REMOTE->RemoteExample(phase,ink,senior)
                V2006GuideId.LIVE->LiveExample(phase,ink,senior)
                V2006GuideId.EPG->EpgExample(phase,ink,senior)
                V2006GuideId.STREAM->StreamExample(phase,ink,senior)
                V2006GuideId.SPORT->SportExample(phase,ink,senior)
                V2006GuideId.DEMAND->DemandExample(phase,ink,senior)
                V2006GuideId.VOD->VodExample(phase,ink,senior)
                V2006GuideId.SCENE->SceneExample(phase,ink,senior)
                V2006GuideId.COLLECTIONS->CollectionsExample(phase,ink,senior)
                V2006GuideId.PLAYLIST->PlaylistExample(phase,ink,senior)
                V2006GuideId.SENIOR->SeniorExample(phase,ink,senior)
                V2006GuideId.SETTINGS->SettingsExample(phase,ink,senior)
            }
        }
    }
}
@Composable private fun DemoText(value:String,senior:Boolean,color:Color=Color.White,bold:Boolean=false){
    Text(value,color=color,fontSize=if(senior)16.sp else 13.sp,fontWeight=if(bold)FontWeight.Bold else FontWeight.Medium,lineHeight=if(senior)21.sp else 17.sp)
}
@Composable private fun DemoCard(label:String,detail:String,selected:Boolean,ink:Color,senior:Boolean,modifier:Modifier=Modifier){
    Column(modifier.background(if(selected)lerp(panel,ink,.12f)else panel,RoundedCornerShape(8.dp))
        .border(if(selected)2.dp else 1.dp,if(selected)Color.White else Color(0xFF3A5065),RoundedCornerShape(8.dp)).padding(8.dp),
        verticalArrangement=Arrangement.spacedBy(3.dp)){
        DemoText(label,senior,bold=true);DemoText(detail,senior,if(selected)ink else pale)
    }
}
@Composable private fun DemoProgress(value:Float,ink:Color){
    Box(Modifier.fillMaxWidth().height(8.dp).background(Color(0xFF3A5065),RoundedCornerShape(4.dp))){
        Box(Modifier.fillMaxWidth(value.coerceIn(.02f,1f)).fillMaxHeight().background(ink,RoundedCornerShape(4.dp)))
    }
}
@Composable private fun HomeTile(label:String,asset:Int,selected:Boolean,ink:Color,senior:Boolean,modifier:Modifier=Modifier){
    Column(modifier.background(if(selected)lerp(panel,ink,.22f)else panel,RoundedCornerShape(8.dp)).border(if(selected)2.dp else 1.dp,if(selected)Color.White else Color(0xFF3A5065),RoundedCornerShape(8.dp)).padding(7.dp),
        horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(4.dp)){
        Image(painterResource(asset),contentDescription=null,modifier=Modifier.size(if(senior)31.dp else 26.dp))
        Text(label,color=Color.White,fontSize=if(senior)15.sp else 12.sp,fontWeight=FontWeight.Bold,maxLines=1,overflow=TextOverflow.Ellipsis)
    }
}
@Composable private fun RemoteExample(phase:Int,ink:Color,senior:Boolean){
    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(9.dp),verticalAlignment=Alignment.CenterVertically){
        // Schematic of the actual D-pad, not a particular manufacturer's hardware.
        Column(Modifier.width(90.dp).background(Color(0xFF070C12),RoundedCornerShape(20.dp)).border(1.dp,Color(0xFF678099),RoundedCornerShape(20.dp)).padding(vertical=9.dp,horizontal=5.dp),horizontalAlignment=Alignment.CenterHorizontally){
            RemoteKey("↑",false,ink)
            Row(verticalAlignment=Alignment.CenterVertically){RemoteKey("←",false,ink);RemoteKey("OK",false,ink);RemoteKey("→",true,ink)}
            RemoteKey("↓",false,ink)
            Spacer(Modifier.height(6.dp));DemoText("Zurück",false,pale)
        }
        Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(7.dp)){
            val labels=listOf("Live-TV","Filme","Serien");val icons=listOf(R.drawable.icon_live,R.drawable.icon_movies,R.drawable.icon_series)
            DemoText("Startseite",senior,ink,true)
            Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(4.dp)){
                labels.forEachIndexed{i,label->HomeTile(label,icons[i],phase==i,ink,senior,Modifier.weight(1f))}
            }
            DemoText("Ausgewählt: ${labels[phase]}",senior,bold=true)
        }
    }
}
@Composable private fun RemoteKey(label:String,selected:Boolean,ink:Color){
    Box(Modifier.size(26.dp).background(if(selected)ink else panel,CircleShape).border(1.dp,if(selected)Color.White else Color(0xFF566D82),CircleShape),contentAlignment=Alignment.Center){Text(label,fontSize=if(label=="OK")9.sp else 15.sp,color=if(selected)Color(0xFF08121B)else Color.White,fontWeight=FontWeight.Bold)}
}
@Composable private fun LiveExample(phase:Int,ink:Color,senior:Boolean){
    val names=listOf("Das Erste","ZDF","RTL Zwei")
    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(7.dp)){
        Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(5.dp)){
            names.forEachIndexed{i,name->DemoCard(name,if(i==phase)"Aktiv" else "Sender",i==phase,ink,senior,Modifier.fillMaxWidth())}
        }
        Column(Modifier.weight(1f).background(Brush.verticalGradient(listOf(Color(0xFF25405C),Color(0xFF0A111B))),RoundedCornerShape(10.dp)).padding(10.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
            Image(painterResource(R.drawable.icon_live),null,Modifier.size(44.dp));DemoText(names[phase],senior,bold=true);DemoText("● LIVE",senior,green,true);DemoText("↑ ↓  Sender wechseln\nOK  Kanalliste",senior,pale)
        }
    }
}
@Composable private fun EpgExample(phase:Int,ink:Color,senior:Boolean){
    DemoText("Beispiel-Sender · Programmübersicht",senior,ink,true)
    DemoCard(if(phase==0)"JETZT · 15:00 – 15:30" else "BEENDET · 15:00 – 15:30","Nachrichten",phase==0,ink,senior,Modifier.fillMaxWidth())
    DemoProgress(if(phase==0).62f else 1f,ink)
    DemoCard(if(phase==0)"DANACH · 15:30 – 16:15" else "JETZT · 15:30 – 16:15","Dokumentation",phase==1,ink,senior,Modifier.fillMaxWidth())
    DemoText(if(phase==0)"Die laufende Sendung ist markiert." else "Die nächste Sendung wird automatisch aktuell.",senior,green)
}
@Composable private fun StreamExample(phase:Int,ink:Color,senior:Boolean){
    DemoText("Beispiel-Kanal · Streamvarianten",senior,ink,true)
    DemoCard("FHD",if(phase==0)"Wiedergabe stockt" else "Alternative gewählt",phase==0,ink,senior,Modifier.fillMaxWidth())
    DemoCard("VIP",if(phase==0)"Alternative verfügbar" else "Läuft stabil",phase==1,ink,senior,Modifier.fillMaxWidth())
    DemoText(if(phase==0)"● Pufferproblem erkannt" else "✓ Wechsel zu anderer Variante",senior,if(phase==0)amber else green,true)
}
@Composable private fun SportExample(phase:Int,ink:Color,senior:Boolean){
    DemoText("Sportübertragung · Beispiel",senior,ink,true)
    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(8.dp)){
        Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(5.dp)){
            DemoCard("25 FPS","Standard",phase==0,ink,senior,Modifier.fillMaxWidth())
            FrameStrips(4,ink)
        }
        Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(5.dp)){
            DemoCard("50 FPS","Flüssiger",phase==1,ink,senior,Modifier.fillMaxWidth())
            FrameStrips(8,ink)
        }
    }
    DemoCard("Sportmodus · Optional",if(phase==0)"Geeignete Alternative gefunden" else "50 FPS ausgewählt",true,ink,senior,Modifier.fillMaxWidth())
}
@Composable private fun FrameStrips(count:Int,ink:Color){
    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(3.dp)){
        repeat(count){Box(Modifier.weight(1f).height(18.dp).background(ink.copy(alpha=.65f),RoundedCornerShape(2.dp)))}
    }
}
@Composable private fun DemandExample(phase:Int,ink:Color,senior:Boolean){
    if(phase==0){
        DemoText("SMART ON DEMAND",senior,ink,true)
        DemoCard("Beispielfilm","In der Videothek verfügbar",true,ink,senior,Modifier.fillMaxWidth())
        DemoCard("Von Anfang an ansehen","OK bestätigen",true,ink,senior,Modifier.fillMaxWidth())
        DemoText("Weiter Live-TV",senior,pale)
    }else{
        DemoText("Beispielfilm · Wiedergabe",senior,ink,true)
        Box(Modifier.fillMaxWidth().height(58.dp).background(Color(0xFF0A111B),RoundedCornerShape(8.dp)),contentAlignment=Alignment.Center){Text("▶",color=ink,fontSize=30.sp)}
        DemoProgress(.02f,ink);DemoText("00:00  ·  Von Anfang an",senior,green,true)
    }
}
@Composable private fun VodExample(phase:Int,ink:Color,senior:Boolean){
    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(6.dp)){
        HomeTile("Filme",R.drawable.icon_movies,true,ink,senior,Modifier.weight(1f));HomeTile("Serien",R.drawable.icon_series,false,ink,senior,Modifier.weight(1f));HomeTile("Mediathek",R.drawable.icon_mediathek,false,ink,senior,Modifier.weight(1f))
    }
    DemoCard("Beispiel-Film",if(phase==0)"▶  Wiedergabe" else "Ⅱ  Pause",true,ink,senior,Modifier.fillMaxWidth())
    DemoProgress(.35f,ink);DemoText("◀◀   ${if(phase==0)"Ⅱ" else "▶"}   ▶▶     Ton / UT",senior,pale)
}
@Composable private fun SceneExample(phase:Int,ink:Color,senior:Boolean){
    DemoText("Beispiel-Serie · Staffel 1, Folge 2",senior,ink,true)
    Box(Modifier.fillMaxWidth().height(62.dp).background(Brush.horizontalGradient(listOf(Color(0xFF294663),Color(0xFF101B2A))),RoundedCornerShape(8.dp)),contentAlignment=Alignment.Center){
        Text(if(phase==0)"Intro erkannt" else "Folge läuft",color=Color.White,fontSize=if(senior)21.sp else 18.sp,fontWeight=FontWeight.Bold)
    }
    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(3.dp)){
        Box(Modifier.weight(.2f).height(9.dp).background(amber,RoundedCornerShape(4.dp)));Box(Modifier.weight(.8f).height(9.dp).background(ink,RoundedCornerShape(4.dp)))
    }
    DemoCard(if(phase==0)"Intro überspringen" else "✓ Intro übersprungen",if(phase==0)"00:12 → 01:05" else "01:05 · Wiedergabe",true,ink,senior,Modifier.fillMaxWidth())
}
@Composable private fun CollectionsExample(phase:Int,ink:Color,senior:Boolean){
    DemoCard(if(phase==0)"☆  Beispiel-Sender" else "★  Beispiel-Sender",if(phase==0)"Zu Favoriten hinzufügen" else "In Favoriten gespeichert",true,ink,senior,Modifier.fillMaxWidth())
    DemoCard("Weitersehen","Beispiel-Serie · Folge 2",false,ink,senior,Modifier.fillMaxWidth());DemoProgress(.45f,ink)
}
@Composable private fun PlaylistExample(phase:Int,ink:Color,senior:Boolean){
    DemoText("Aktive Playlist",senior,ink,true)
    DemoCard("Playlist A",if(phase==0)"✓ Ausgewählt · Deutsch" else "Verfügbar",phase==0,ink,senior,Modifier.fillMaxWidth())
    DemoCard("Playlist B",if(phase==1)"✓ Ausgewählt · Italienisch" else "Verfügbar",phase==1,ink,senior,Modifier.fillMaxWidth())
    DemoText("EPG-Land: ${if(phase==0)"Deutschland" else "Italien"}",senior,green,true)
}
@Composable private fun SeniorExample(phase:Int,ink:Color,senior:Boolean){
    DemoText(if(phase==0)"Standardansicht" else "Seniorenmodus · große Kacheln",senior,ink,true)
    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(6.dp)){
        HomeTile("Live-TV",R.drawable.icon_live,true,ink,senior||phase==1,Modifier.weight(1f));HomeTile("Filme",R.drawable.icon_movies,false,ink,senior||phase==1,Modifier.weight(1f))
    }
    DemoCard("EpiMediaHub Smart-Funktionen","SmartStream · Sport · On Demand",false,ink,senior,Modifier.fillMaxWidth())
}
@Composable private fun SettingsExample(phase:Int,ink:Color,senior:Boolean){
    val labels=listOf("Ton & Untertitel","Kindersicherung & PIN","App-Update")
    val detail=listOf("Bevorzugte Sprache wählen","PIN und Jugendschutz verwalten","Jetzt nach Update suchen")
    labels.forEachIndexed{i,label->DemoCard(label,detail[i],phase==i,ink,senior,Modifier.fillMaxWidth())}
}
