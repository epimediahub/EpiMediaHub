package de.epimediahub.app.ui

import android.view.KeyEvent
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.input.key.onPreviewKeyEvent

/** Explicit category identity, not the nearest rectangle on screen. */
internal class V2114RailReturn {
    data class Request(val id:String,val serial:Long)
    private var serial=0L
    var pending by mutableStateOf<Request?>(null)
        private set
    fun request(id:String) { pending=Request(id,++serial) }
    fun complete(request:Request) { if(pending==request)pending=null }
}
internal object V2114RailIndex {
    fun live(ids:List<String>,id:String):Int = ids.indexOf(id)
    fun vod(ids:List<String>,id:String,showContinue:Boolean):Int = when {
        id.isBlank() -> 0
        id=="__continue__" && showContinue -> 1
        id in ids -> ids.indexOf(id)+1+(if(showContinue)1 else 0)
        else -> 0
    }
}
internal fun Modifier.v2114Left(rail:V2114RailReturn?,id:String):Modifier =
    if(rail==null)this else onPreviewKeyEvent { event ->
        val key=event.nativeKeyEvent
        if(key.keyCode!=KeyEvent.KEYCODE_DPAD_LEFT)false
        else {
            // Holding LEFT must not start selecting other categories.
            if(key.action==KeyEvent.ACTION_DOWN && key.repeatCount==0)rail.request(id)
            true
        }
    }

@Composable
internal fun V2114RestoreRail(rail:V2114RailReturn?,selectedId:String,index:Int,
    list:LazyListState,requester:FocusRequester) {
    val request=rail?.pending
    LaunchedEffect(request,selectedId,index,list,requester) {
        if(request==null || rail==null || request.id!=selectedId || index<0)return@LaunchedEffect
        if(list.layoutInfo.visibleItemsInfo.none{it.index==index})list.scrollToItem(index)
        // The target may have been outside the lazy-list composition.
        repeat(4) {
            withFrameNanos{}
            if(runCatching{requester.requestFocus()}.isSuccess) {
                rail.complete(request)
                return@LaunchedEffect
            }
        }
        rail.complete(request)
    }
}
