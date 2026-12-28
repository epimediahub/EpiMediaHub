package de.epimediahub.app.ui

import android.view.KeyEvent
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.input.key.onPreviewKeyEvent
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch

/** D-pad navigation follows logical list order, not nearest screen rectangle. */
internal fun Modifier.v2130PosterLeft(state:LazyListState,targets:List<FocusRequester>,index:Int,
    scope:CoroutineScope,rail:V2114RailReturn?,category:String):Modifier=onPreviewKeyEvent { event ->
    val key=event.nativeKeyEvent
    if(key.keyCode!=KeyEvent.KEYCODE_DPAD_LEFT || (index==0 && rail==null))false
    else {
        if(key.action==KeyEvent.ACTION_DOWN && key.repeatCount==0){
            if(index==0)rail?.request(category)
            else if(!runCatching{val result:Any?=targets[index-1].requestFocus();result!=false}.getOrDefault(false)){
                scope.launch {
                    state.scrollToItem(index-1)
                    repeat(4){
                        withFrameNanos{}
                        if(runCatching{val result:Any?=targets[index-1].requestFocus();result!=false}.getOrDefault(false))return@launch
                    }
                }
            }
        }
        true
    }
}
