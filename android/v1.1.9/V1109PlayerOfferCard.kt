package de.epimediahub.app.ui

import android.view.KeyEvent
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.input.key.onPreviewKeyEvent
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
import kotlinx.coroutines.delay

/** Same player card and selected skin accent for both normal-mode Smart offers. */
@Composable
internal fun V1109PlayerOfferCard(
    accent:Color, eyebrow:String, title:String, detail:String, footnote:String,
    positive:String, negative:String, tag:String, acceptTag:String, declineTag:String,
    onAccept:()->Unit, onDismiss:()->Unit,onZap:(Int)->Unit
){
    val decline=remember{FocusRequester()}
    val wide=LocalConfiguration.current.screenWidthDp>=600
    val accentInk=lerp(accent,Color.White,.45f)
    val actionColor=lerp(Color(0xFF101923),accent,.42f)
    Dialog(onDismissRequest=onDismiss,properties=DialogProperties(usePlatformDefaultWidth=false)){
        val window=(LocalView.current.parent as? DialogWindowProvider)?.window
        SideEffect{window?.setDimAmount(0f)}
        Surface(
            modifier=Modifier.fillMaxWidth(if(wide).76f else .94f).widthIn(max=760.dp)
                .testTag(tag).onPreviewKeyEvent{e->
                    val direction=when(e.nativeKeyEvent.keyCode){
                        KeyEvent.KEYCODE_DPAD_UP,KeyEvent.KEYCODE_CHANNEL_UP,KeyEvent.KEYCODE_PAGE_UP->1
                        KeyEvent.KEYCODE_DPAD_DOWN,KeyEvent.KEYCODE_CHANNEL_DOWN,KeyEvent.KEYCODE_PAGE_DOWN->-1
                        else->return@onPreviewKeyEvent false
                    }
                    if(e.nativeKeyEvent.action==KeyEvent.ACTION_DOWN)onZap(direction)
                    true
                },
            color=Color(0xF00A0F17),contentColor=Color.White,
            shape=RoundedCornerShape(18.dp),border=BorderStroke(1.dp,accent.copy(alpha=.85f)),
            shadowElevation=12.dp
        ){
            Column(Modifier.fillMaxWidth().background(
                Brush.horizontalGradient(listOf(accent.copy(alpha=.12f),Color.Transparent))
            ).padding(horizontal=if(wide)24.dp else 16.dp,vertical=if(wide)20.dp else 16.dp),
                verticalArrangement=Arrangement.spacedBy(9.dp)){
                Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(9.dp)){
                    Box(Modifier.width(4.dp).height(18.dp).background(accent,RoundedCornerShape(2.dp)))
                    Text(eyebrow,color=accentInk,fontSize=11.sp,fontWeight=FontWeight.Bold,letterSpacing=1.1.sp)
                }
                Text(title,color=Color.White,fontSize=if(wide)26.sp else 21.sp,fontWeight=FontWeight.Bold,
                    maxLines=2,overflow=TextOverflow.Ellipsis)
                Text(detail,color=Color(0xFFE5EDF5),fontSize=if(wide)16.sp else 14.sp)
                if(footnote.isNotBlank())Text(footnote,color=Color(0xFFBBC9D6),fontSize=13.sp,maxLines=3,overflow=TextOverflow.Ellipsis)
                Divider(color=accent.copy(alpha=.28f),modifier=Modifier.padding(vertical=3.dp))
                if(wide){
                    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(12.dp)){
                        V1109OfferAction(positive,Modifier.weight(1f).testTag(acceptTag),actionColor,accent,false,onAccept)
                        V1109OfferAction(negative,Modifier.weight(1f).focusRequester(decline).testTag(declineTag),Color(0xFF172331),accent,true,onDismiss)
                    }
                }else{
                    Column(verticalArrangement=Arrangement.spacedBy(7.dp)){
                        V1109OfferAction(positive,Modifier.fillMaxWidth().testTag(acceptTag),actionColor,accent,false,onAccept)
                        V1109OfferAction(negative,Modifier.fillMaxWidth().focusRequester(decline).testTag(declineTag),Color(0xFF172331),accent,true,onDismiss)
                    }
                }
            }
        }
        LaunchedEffect(Unit){delay(100L);runCatching{decline.requestFocus()}}
    }
}
@Composable
private fun V1109OfferAction(label:String,modifier:Modifier,background:Color,accent:Color,secondary:Boolean,onClick:()->Unit){
    Button(onClick=onClick,modifier=modifier.heightIn(min=48.dp).v114FocusRing(),
        shape=RoundedCornerShape(11.dp),
        colors=ButtonDefaults.buttonColors(containerColor=background,contentColor=Color.White),
        border=BorderStroke(1.dp,accent.copy(alpha=if(secondary).42f else .9f)),
        contentPadding=PaddingValues(horizontal=12.dp,vertical=10.dp)){
        Text(label,fontSize=15.sp,fontWeight=FontWeight.SemiBold)
    }
}
