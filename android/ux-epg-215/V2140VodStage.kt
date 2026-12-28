package de.epimediahub.app.ui

import androidx.compose.foundation.layout.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

/** Keep the actual embedded-video viewport at least 200dp high and wide.
 * On compact, wide television surfaces the preview moves to a right-hand
 * panel instead of consuming the complete vertical shelf budget. */
internal object V2140VodStagePolicy {
    enum class Mode { TOP, SIDE, COMPACT }
    fun mode(height:Float,width:Float):Mode = when {
        height>=490f && width>=400f -> Mode.TOP
        height>=252f && width>=470f -> Mode.SIDE
        else -> Mode.COMPACT
    }
    fun previewHeight(host:Float,scale:Float):Float =
        if(host>=490f) minOf(250f,maxOf(200f,host*.36f)) else minOf(84f*scale.coerceAtLeast(1f),host*.25f)
    fun sideWidth(width:Float):Float = (width*.45f).coerceIn(220f,380f)
}
@Composable
internal fun V2140VodStage(isTv:Boolean, mode:V2140VodStagePolicy.Mode, previewHeight:Float, sideWidth:Float,
    preview:@Composable (Modifier)->Unit, shelves:@Composable (Modifier)->Unit) {
    if(isTv && mode==V2140VodStagePolicy.Mode.SIDE) {
        Row(Modifier.fillMaxSize(),horizontalArrangement=Arrangement.spacedBy(4.dp)) {
            shelves(Modifier.weight(1f).fillMaxHeight())
            preview(Modifier.width(sideWidth.dp).fillMaxHeight().testTag("vod-preview-stage"))
        }
    } else Column(Modifier.fillMaxSize()) {
        if(isTv) preview(Modifier.fillMaxWidth().height(previewHeight.dp).testTag("vod-preview-stage"))
        shelves(Modifier.weight(1f).fillMaxWidth())
    }
}
