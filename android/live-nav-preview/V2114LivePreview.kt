package de.epimediahub.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.boundsInWindow
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.zIndex
import de.epimediahub.app.model.MediaEntry
import kotlin.math.roundToInt

/** Geometry only; a preview never creates a player or network request. */
internal class V2114PreviewPlacement {
    var hostOrigin by mutableStateOf(Offset.Zero)
    var frame by mutableStateOf<Rect?>(null)
        private set
    private var owner:Any?=null
    fun set(token:Any,rect:Rect) {
        owner=token
        if(rect.width>1f && rect.height>1f && frame!=rect)frame=rect
    }
    fun clear(token:Any) {
        if(owner===token){owner=null;frame=null}
    }
}
internal val LocalV2114PreviewPlacement=staticCompositionLocalOf<V2114PreviewPlacement?>{null}

@Composable
internal fun v2114PlayerPlacement(placement:V2114PreviewPlacement,covered:Boolean):Modifier {
    val frame=placement.frame
    if(!covered || frame==null)return Modifier.fillMaxSize()
    val density=LocalDensity.current
    val origin=placement.hostOrigin
    val width=with(density){frame.width.toDp()}
    val height=with(density){frame.height.toDp()}
    // The existing player and native surface stay in the same composition slot.
    // Only their measured bounds change: no new decoder or play() request.
    return Modifier.offset{IntOffset((frame.left-origin.x).roundToInt(),(frame.top-origin.y).roundToInt())}
        .size(width,height).zIndex(1f)
}

@Composable
internal fun V2114PreviewFrame(height:Dp,selected:MediaEntry?,playing:MediaEntry?,accent:Color,
    modifier:Modifier=Modifier,senior:Boolean=false) {
    val placement=LocalV2114PreviewPlacement.current
    val owner=remember{Any()}
    DisposableEffect(placement,owner){onDispose{placement?.clear(owner)}}
    Column(modifier.fillMaxWidth(),horizontalAlignment=Alignment.CenterHorizontally) {
        Surface(Modifier.fillMaxWidth(),shape=RoundedCornerShape(10.dp),color=Color(0xD90A1019),
            border=BorderStroke(1.dp,accent.copy(alpha=.6f))) {
            Box(Modifier.fillMaxWidth().padding(3.dp),contentAlignment=Alignment.Center) {
                Box(Modifier.height(height).aspectRatio(16f/9f,matchHeightConstraintsFirst=true)
                    .background(Color.Black).testTag("epi-live-preview-frame")
                    .onGloballyPositioned{placement?.set(owner,it.boundsInWindow())},
                    contentAlignment=Alignment.Center) {
                    if(playing==null)Text("▶",color=accent,fontSize=if(senior)34.sp else 28.sp)
                }
            }
        }
        val text=if(playing==null)epiText("OK · Vorschau starten")
            else if(selected?.resumeKey==playing.resumeKey)epiText("OK · Vollbild")
            else "LIVE · "+playing.name
        Text(text,Modifier.fillMaxWidth().padding(top=3.dp,bottom=3.dp),
            color=Color.White,fontSize=if(senior)16.sp else 12.sp,fontWeight=FontWeight.Bold,
            maxLines=1,overflow=TextOverflow.Ellipsis)
    }
}
