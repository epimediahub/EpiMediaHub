package de.epimediahub.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.delay

@Composable
internal fun V1107SmartFunctionsDialog(
    smart:Boolean,sport:Boolean,demand:Boolean,
    onStream:()->Unit,onSport:()->Unit,onDemand:()->Unit,onClose:()->Unit
){
    val first=remember{FocusRequester()}
    val diagnostic=V1104DemandDiagnostics.summary()
    Dialog(onDismissRequest=onClose,properties=DialogProperties(usePlatformDefaultWidth=false)){
        Surface(
            modifier=Modifier.fillMaxWidth(.90f).widthIn(max=760.dp).padding(12.dp),
            color=Color(0xFF101D2C),contentColor=Color.White,
            shape=MaterialTheme.shapes.large,
            border=BorderStroke(1.dp,Color(0xFF58748E))
        ){
            Column(Modifier.padding(20.dp).verticalScroll(rememberScrollState()),
                verticalArrangement=Arrangement.spacedBy(9.dp)){
                Text("EpiMediaHub Smart-Funktionen",color=Color.White,fontSize=24.sp,fontWeight=FontWeight.Bold)
                Text("Automatische Funktionen einzeln aktivieren",color=Color(0xFFD1DCE8),fontSize=14.sp)
                V1107SmartRow("EpiSmartStream","Stabilere Streams desselben Senders automatisch wählen",smart,onStream,Modifier.focusRequester(first))
                V1107SmartRow("Smart Sport","Geeignete flüssige 50-FPS-Streams bevorzugen",sport,onSport)
                V1107SmartRow("Smart On Demand","Passende Inhalte zur laufenden Sendung erkennen",demand,onDemand)
                Text("Smart On Demand · Diagnose",color=Color.White,fontWeight=FontWeight.SemiBold,fontSize=14.sp)
                Text(diagnostic,color=Color(0xFFD1DCE8),fontSize=12.sp)
                V1107SmartRow("Zurück","Zu den Einstellungen",null,onClose)
            }
        }
        LaunchedEffect(Unit){delay(120);runCatching{first.requestFocus()}}
    }
}

@Composable
private fun V1107SmartRow(title:String,description:String,enabled:Boolean?,onClick:()->Unit,modifier:Modifier=Modifier){
    var focused by remember{mutableStateOf(false)}
    Button(onClick=onClick,
        modifier=modifier.fillMaxWidth().onFocusChanged{focused=it.isFocused},
        colors=ButtonDefaults.buttonColors(containerColor=if(focused)Color(0xFF294D70) else Color(0xFF1B3046),contentColor=Color.White),
        border=BorderStroke(if(focused)2.dp else 1.dp,if(focused)Color.White else Color(0xFF496079)),
        shape=MaterialTheme.shapes.medium,contentPadding=PaddingValues(horizontal=15.dp,vertical=10.dp)
    ){
        Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically){
            Column(Modifier.weight(1f)){
                Text(title,color=Color.White,fontSize=17.sp,fontWeight=FontWeight.Bold)
                Text(description,color=Color(0xFFDCE5EE),fontSize=13.sp)
            }
            if(enabled!=null)Text(if(enabled)"Ein" else "Aus",color=Color.White,
                fontWeight=FontWeight.Bold,modifier=Modifier.padding(start=12.dp))
        }
    }
}
