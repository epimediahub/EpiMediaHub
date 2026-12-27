package de.epimediahub.app.ui
import android.view.KeyEvent
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.window.DialogWindowProvider
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.media3.common.Player
import de.epimediahub.app.MainViewModel
import de.epimediahub.app.model.*
import kotlinx.coroutines.delay

private val blue=Color(0xFF0B2039)
private val pale=Color(0xFFB8E5FF)
private val primary=Color(0xFF125D91)
@Composable private fun EpiButton(label:String,modifier:Modifier=Modifier,onClick:()->Unit){
    Button(onClick=onClick,modifier=modifier.v114FocusRing(),colors=ButtonDefaults.buttonColors(containerColor=primary,contentColor=Color.White)){
        Text(label,fontSize=16.sp,fontWeight=FontWeight.Bold)
    }
}
@Composable internal fun V1102OfferDialog(offer:V1102Offer,onAccept:()->Unit,onDismiss:()->Unit,onZap:(Int)->Unit){
    val no=remember{FocusRequester()}
    Dialog(onDismissRequest=onDismiss,properties=DialogProperties(usePlatformDefaultWidth=false)){
        val window=(LocalView.current.parent as? DialogWindowProvider)?.window
        SideEffect{window?.setDimAmount(0f)}
        Surface(modifier=Modifier.fillMaxWidth(.90f).widthIn(max=620.dp).testTag("smart-ondemand")
            .onPreviewKeyEvent{e->
                val direction=when(e.nativeKeyEvent.keyCode){
                    KeyEvent.KEYCODE_DPAD_UP,KeyEvent.KEYCODE_CHANNEL_UP,KeyEvent.KEYCODE_PAGE_UP->1
                    KeyEvent.KEYCODE_DPAD_DOWN,KeyEvent.KEYCODE_CHANNEL_DOWN,KeyEvent.KEYCODE_PAGE_DOWN->-1
                    else->return@onPreviewKeyEvent false
                }
                if(e.nativeKeyEvent.action==KeyEvent.ACTION_DOWN)onZap(direction)
                true
            },shape=RoundedCornerShape(18.dp),color=blue,border=BorderStroke(1.dp,pale)){
            Column(Modifier.padding(20.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
                Text("EpiSmartStream · On Demand",color=pale,fontWeight=FontWeight.Bold,fontSize=15.sp)
                Text(offer.programme.title,color=Color.White,fontWeight=FontWeight.Bold,fontSize=26.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                Text("In "+offer.source+" verfügbar. Möchten Sie von Anfang an schauen?",color=Color.White,fontSize=17.sp)
                Text("Start · Pause · Zurück- und Vorspulen, sofern der Stream dies unterstützt.",color=pale,fontSize=14.sp)
                if(LocalConfiguration.current.screenWidthDp>=600){
                    Row(horizontalArrangement=Arrangement.spacedBy(10.dp)){
                        EpiButton("Von Anfang an ansehen",Modifier.testTag("smart-accept"),onAccept)
                        EpiButton("Weiter Live-TV",Modifier.focusRequester(no).testTag("smart-decline"),onDismiss)
                    }
                } else Column(verticalArrangement=Arrangement.spacedBy(6.dp)){
                    EpiButton("Von Anfang an ansehen",Modifier.fillMaxWidth().testTag("smart-accept"),onAccept)
                    EpiButton("Weiter Live-TV",Modifier.fillMaxWidth().focusRequester(no).testTag("smart-decline"),onDismiss)
                }
            }
        }
        LaunchedEffect(Unit){delay(80);runCatching{no.requestFocus()}}
    }
}
@Composable internal fun V1102OfferHost(vm:MainViewModel,item:MediaEntry,player:Player,covered:Boolean,
    sportOffer:Boolean,onZap:(Int)->Unit){
    val enabled=V1102Options.observe("ondemand")
    val lifecycle=LocalLifecycleOwner.current.lifecycle
    var offer by remember(player,item.resumeKey){mutableStateOf<V1102Offer?>(null)}
    LaunchedEffect(player,item.resumeKey,covered,sportOffer,enabled){
        offer=null
        if(!enabled || covered || sportOffer || item.kind!=MediaKind.LIVE)return@LaunchedEffect
        var stable=0
        var lastAttempt=""
        while(true){
            delay(1000L)
            if(!lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)||!player.isPlaying){
                stable=0;offer=null;continue
            }
            if(++stable<5)continue
            val guide=vm.v1102VerifiedGuide(item)?:continue
            val now=System.currentTimeMillis()/1000
            val programme=guide.events.singleOrNull{it.start<=now && now<it.end}?:continue
            val attempt=programme.start.toString()+":"+programme.title
            if(attempt==lastAttempt)continue
            lastAttempt=attempt
            val candidate=vm.v1102FindOffer(item,guide)
            if(candidate!=null && player.isPlaying && vm.v1102CanOffer(item,candidate) && vm.v1102RememberOffer(candidate.key)){
                offer=candidate
                delay(15_000L)
                offer=null
            }
        }
    }
    val shown=offer
    if(shown!=null && !covered && !sportOffer && enabled){
        LaunchedEffect(shown){
            while(true){delay(500L)
                if(!player.isPlaying || !lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED) || !vm.v1102CanOffer(item,shown)){offer=null;break}
            }
        }
        V1102OfferDialog(shown,{offer=null;vm.v1102Accept(item,shown)},{offer=null},{d->offer=null;onZap(d)})
    }
}
@Composable internal fun V1102TransitionCover(vm:MainViewModel,item:MediaEntry,player:Player){
    if(!vm.v1102Restarting(item))return
    var visible by remember(player,item.resumeKey){mutableStateOf(!player.isPlaying)}
    DisposableEffect(player,item.resumeKey){
        val l=object:Player.Listener{override fun onRenderedFirstFrame(){visible=false}
            override fun onPlayerError(error:androidx.media3.common.PlaybackException){visible=false}}
        player.addListener(l);onDispose{player.removeListener(l)}
    }
    LaunchedEffect(player){delay(8000L);visible=false}
    androidx.compose.animation.AnimatedVisibility(visible,enter=androidx.compose.animation.fadeIn(),exit=androidx.compose.animation.fadeOut()){
        Box(Modifier.fillMaxSize().background(blue),contentAlignment=Alignment.Center){
            Column(horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(12.dp)){
                Text("EpiSmartStream",color=pale,fontWeight=FontWeight.Bold,fontSize=20.sp)
                Text(item.name,color=Color.White,fontSize=24.sp,maxLines=2)
                CircularProgressIndicator(color=pale)
                Text("Wiedergabe wird vorbereitet …",color=Color.White,fontSize=15.sp)
            }
        }
    }
}
private data class GuidePage(val title:String,val body:String)
private val allPages=listOf(
    GuidePage("Willkommen bei EpiMediaHub","Live-TV, Filme, Serien und Mediatheken in einer App. Wählen Sie eine Kachel mit OK. Mit Zurück gelangen Sie zur vorherigen Ansicht."),
    GuidePage("Live-TV und Programm","Mit Hoch und Runter wechseln Sie Sender. OK öffnet die Kanalliste. Das EPG zeigt die aktuelle und nächste Sendung, sofern Programmdaten verfügbar sind."),
    GuidePage("Filme, Serien und Mediatheken","Wählen Sie einen Film oder eine Staffel und Folge. Nutzen Sie Pause, Spulen und Weiterschauen, sofern der Inhalt dies unterstützt."),
    GuidePage("EpiSmartStream","Smart Failover sucht bei Störungen alternative Streams desselben Senders. Smart Sport bevorzugt geeignete 50-FPS-Varianten. Smart On Demand bietet bestätigte Inhalte von Anfang an an."),
    GuidePage("EpiScene und Favoriten","Erkannte Intros, Rückblicke und Abspänne können übersprungen werden. Favoriten und zuletzt angesehene Inhalte bleiben schnell erreichbar."),
    GuidePage("Seniorenmodus und Einstellungen","Der Seniorenmodus bietet große Schrift, klare Kategorien und intelligente Funktionen. Sie können Smart-Funktionen einzeln ändern. Diese Anleitung finden Sie jederzeit in den Einstellungen.")
)
private val updatePages=listOf(
    GuidePage("Neu: EpiSmartStream","Smart On Demand kann passende Inhalte aus der Mediathek oder Videothek anbieten. Unbestätigte Programmdaten lösen keinen Vorschlag aus."),
    GuidePage("Neu: EpiSmart EPG","Geprüfte externe Programmdaten haben Vorrang. Bei fehlender unabhängiger Bestätigung bleibt die On-Demand-Erkennung zurückhaltend."),
    GuidePage("Verbesserte Bedienung","Der Seniorenmodus erhält übersichtliche Kategorien, Wetter, Uhrzeit und besser lesbare Film- und Serienansichten. Die Smart-Funktionen bleiben einzeln einstellbar.")
)
@Composable internal fun V1102GuideHost(eligible:Boolean,senior:Boolean){
    val c=LocalContext.current
    val version=remember(c){runCatching{c.packageManager.getPackageInfo(c.packageName,0).versionCode}.getOrDefault(1102)}
    val request=V1102Options.requested()
    var seen by remember{mutableIntStateOf(V1102Options.seen(c))}
    if(!eligible || (!request && seen==version))return
    val pages=if(request || seen==0)allPages else updatePages
    var page by remember(version,request){mutableIntStateOf(0)}
    val first=remember{FocusRequester()}
    fun finish(){V1102Options.finish(c,version);seen=version}
    Dialog(onDismissRequest={finish()},properties=DialogProperties(usePlatformDefaultWidth=false)){
        Surface(modifier=Modifier.fillMaxWidth(.92f).widthIn(max=690.dp).testTag("epiguide"),
            shape=RoundedCornerShape(20.dp),color=blue,border=BorderStroke(1.dp,pale)){
            Column(Modifier.padding(20.dp).verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(14.dp)){
                Text("EpiGuide · "+(page+1)+" / "+pages.size,color=pale,fontSize=15.sp,fontWeight=FontWeight.Bold)
                LinearProgressIndicator(progress=(page+1).toFloat()/pages.size,modifier=Modifier.fillMaxWidth(),color=pale)
                Text(pages[page].title,color=Color.White,fontSize=if(senior)28.sp else 24.sp,fontWeight=FontWeight.Bold)
                Text(pages[page].body,color=Color.White,fontSize=if(senior)21.sp else 18.sp,lineHeight=if(senior)28.sp else 24.sp)
                EpiButton(if(page==pages.lastIndex)"Los geht’s" else "Weiter",Modifier.fillMaxWidth().focusRequester(first).testTag("guide-next")){
                    if(page==pages.lastIndex)finish() else page++
                }
                Row(horizontalArrangement=Arrangement.spacedBy(10.dp)){
                    if(page>0)EpiButton("Zurück"){page--}
                    EpiButton("Überspringen"){finish()}
                }
            }
        }
        LaunchedEffect(Unit){delay(80);runCatching{first.requestFocus()}}
    }
}
