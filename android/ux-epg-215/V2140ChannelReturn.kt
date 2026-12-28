package de.epimediahub.app.ui

import android.view.KeyEvent
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.input.key.onPreviewKeyEvent

/** The right-hand return is addressed by category and stable channel ID,
 * not by geometry or the row adjacent to the category. */
internal fun Modifier.v2140Right(rail:V2114RailReturn?,category:String):Modifier =
    if(rail==null)this else onPreviewKeyEvent { event ->
        val k=event.nativeKeyEvent
        if(k.keyCode!=KeyEvent.KEYCODE_DPAD_RIGHT)false else {
            if(k.action==KeyEvent.ACTION_DOWN && k.repeatCount==0)rail.requestChannels(category)
            true
        }
    }
@Composable
internal fun V2140RestoreChannel(rail:V2114RailReturn?,category:String,selectedId:String,
    ids:List<String>,state:LazyListState,requester:FocusRequester,focused:()->String) {
    val request=rail?.channelPending
    val index=ids.indexOf(selectedId).takeIf{it>=0} ?: if(ids.isNotEmpty())0 else -1
    val target=ids.getOrNull(index)
    val currentFocus by rememberUpdatedState(focused)
    LaunchedEffect(request,category,target,index,state,requester) {
        if(request==null || rail==null || request.id!=category || target==null)return@LaunchedEffect
        // The channel may be far down the virtualized list or its category
        // may just have finished loading. Do not lose the request on either.
        if(state.layoutInfo.visibleItemsInfo.none{it.index==index})state.scrollToItem(index)
        repeat(8) {
            withFrameNanos{}
            if(currentFocus()==target){rail.finishChannels(request);return@LaunchedEffect}
            runCatching{requester.requestFocus()}
        }
        withFrameNanos{}
        if(currentFocus()==target)rail.finishChannels(request)
    }
}
