package de.epimediahub.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.delay

/** Dialogs use the normal player-offer skin or the existing senior palette.
 * Opaque surfaces and explicit text colors keep all labels readable. */
@Composable
internal fun V2000DialogFrame(senior:Boolean,accent:Color,tag:String,eyebrow:String,
    onDismiss:()->Unit,content:@Composable ColumnScope.()->Unit) {
    val wide=LocalConfiguration.current.screenWidthDp>=600
    val border=if(senior) V1100OutlineColor() else lerp(accent,Color.White,.45f)
    val bg=if(senior) V1100Bg else Color(0xFF0A0F17)
    Dialog(onDismissRequest=onDismiss,properties=DialogProperties(usePlatformDefaultWidth=false)){
        Surface(modifier=Modifier.fillMaxWidth(if(wide && !senior) .78f else .94f)
            .widthIn(max=if(senior) 760.dp else 700.dp)
            .padding(vertical=12.dp).testTag(tag),
            shape=RoundedCornerShape(if(senior) 14.dp else 18.dp),
            color=bg,contentColor=Color.White,
            border=BorderStroke(if(senior) 2.dp else 1.dp,border),
            shadowElevation=12.dp){
            Column(Modifier.fillMaxWidth().background(
                Brush.horizontalGradient(listOf(
                    if(senior) Color.Transparent else accent.copy(alpha=.10f),Color.Transparent))
            ).verticalScroll(rememberScrollState()).padding(if(wide)24.dp else 16.dp),
                verticalArrangement=Arrangement.spacedBy(if(senior) 16.dp else 12.dp)){
                Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(9.dp)){
                    if(!senior)Box(Modifier.width(4.dp).height(18.dp).background(border,RoundedCornerShape(2.dp)))
                    Text(eyebrow,color=border,fontSize=if(senior)18.sp else 13.sp,fontWeight=FontWeight.Bold,
                        letterSpacing=if(senior)0.sp else .7.sp)
                }
                content()
            }
        }
    }
}

@Composable
internal fun V2000DialogTitle(text:String,senior:Boolean){
    Text(text,color=Color.White,fontSize=if(senior)28.sp else 24.sp,fontWeight=FontWeight.Bold)
}

@Composable
internal fun V2000DialogBody(text:String,senior:Boolean){
    Text(text,color=if(senior)Color(0xFFDCE6F3) else Color(0xFFE5EDF5),
        fontSize=if(senior)22.sp else 17.sp,lineHeight=if(senior)30.sp else 24.sp)
}

@Composable
internal fun V2000DialogAction(label:String,senior:Boolean,accent:Color,primary:Boolean,
    modifier:Modifier=Modifier,onClick:()->Unit){
    var focused by remember{mutableStateOf(false)}
    val border=if(senior)V1100OutlineColor() else lerp(accent,Color.White,.45f)
    val base=if(senior) V1100TileBg else Color(0xFF172331)
    val fill=when {
        senior && (focused || primary) -> V1100Focus
        senior -> base
        focused -> lerp(Color(0xFF101923),accent,.42f)
        primary -> lerp(Color(0xFF101923),accent,.22f)
        else -> base
    }
    Button(onClick=onClick,modifier=modifier.heightIn(min=if(senior)60.dp else 48.dp)
        .onFocusChanged{focused=it.isFocused}.v114FocusRing(),
        colors=ButtonDefaults.buttonColors(containerColor=fill,contentColor=Color.White),
        shape=RoundedCornerShape(if(senior)14.dp else 11.dp),
        border=BorderStroke(if(focused)3.dp else 1.dp,if(focused)Color.White else border),
        contentPadding=PaddingValues(horizontal=16.dp,vertical=if(senior)14.dp else 12.dp)){
        Text(label,color=Color.White,fontSize=if(senior)21.sp else 16.sp,fontWeight=FontWeight.Bold)
    }
}

@Composable
internal fun V2000ExitDialog(senior:Boolean,accent:Color,onDismiss:()->Unit,onExit:()->Unit){
    val cancel=remember{FocusRequester()}
    val wide=LocalConfiguration.current.screenWidthDp>=600
    V2000DialogFrame(senior,accent,"exit-dialog","EpiMediaHub",onDismiss){
        V2000DialogTitle("App beenden?",senior)
        V2000DialogBody("Die Wiedergabe und Hintergrundaufgaben werden beendet.",senior)
        if(wide && !senior){
            Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(12.dp)){
                V2000DialogAction("Abbrechen",senior,accent,true,Modifier.weight(1f).focusRequester(cancel).testTag("exit-cancel"),onDismiss)
                V2000DialogAction("Beenden",senior,accent,false,Modifier.weight(1f).testTag("exit-confirm"),onExit)
            }
        }else{
            V2000DialogAction("Abbrechen",senior,accent,true,Modifier.fillMaxWidth().focusRequester(cancel).testTag("exit-cancel"),onDismiss)
            V2000DialogAction("Beenden",senior,accent,false,Modifier.fillMaxWidth().testTag("exit-confirm"),onExit)
        }
        // Request inside the dialog's own composition/focus owner.
        LaunchedEffect(Unit){delay(100L);runCatching{cancel.requestFocus()}}
    }
}
