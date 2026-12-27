package de.epimediahub.app.ui

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** Render inside the existing sender banner only. Menu activates focus navigation;
 * normal DPAD channel-zapping remains unchanged when that mode is not active. */
@Composable
internal fun V2100BannerActions(switch:(()->Unit)?,report:(()->Unit)?,info:()->Unit,
    request:FocusRequester, focusedMode:Boolean, isTv:Boolean, senior:Boolean, accent:Color) {
    if(switch==null && report==null) return
    Row(Modifier.fillMaxWidth().padding(horizontal=if(senior) 0.dp else 12.dp,vertical=4.dp),
        horizontalArrangement=Arrangement.spacedBy(6.dp)) {
        if(switch!=null) TextButton(onClick=switch,modifier=Modifier.weight(1f)
            .focusRequester(request).v114FocusRing().testTag("care-stream-switch")) {
            Text(v2100Text("Stream wechseln","Cambia stream","Switch stream"),color=accent,fontSize=if(senior) 18.sp else 15.sp)
        }
        if(report!=null) TextButton(onClick=report,modifier=Modifier.weight(1f)
            .then(if(switch==null)Modifier.focusRequester(request) else Modifier).v114FocusRing().testTag("care-report-live")) {
            Text(v2100ReportLabel(),color=Color.White,fontSize=if(senior) 18.sp else 15.sp)
        }
        if(focusedMode || !isTv) TextButton(onClick=info,modifier=Modifier.weight(.7f).v114FocusRing()) {
            Text("Info",color=Color.White,fontSize=if(senior) 18.sp else 15.sp)
        } else Text(v2100Text("Menü drücken","Premi Menu","Press Menu"),color=Color.LightGray,
            modifier=Modifier.weight(.7f).padding(top=12.dp),fontSize=13.sp)
    }
}
