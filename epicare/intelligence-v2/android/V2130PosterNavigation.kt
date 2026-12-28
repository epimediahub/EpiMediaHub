package de.epimediahub.app.ui

import android.view.KeyEvent
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.input.key.onPreviewKeyEvent

/** Parent-level D-pad navigation follows the logical poster index even when
 * a previous card is outside the lazy row's current composition. */
internal class V2130PosterNavigator {
    data class Move(val index:Int,val serial:Long)
    private var serial=0L
    var focusedIndex=-1
        private set
    var pending by mutableStateOf<Move?>(null)
        private set
    fun focus(index:Int,focused:Boolean) {
        if(focused)focusedIndex=index
        else if(focusedIndex==index)focusedIndex=-1
    }
    fun left(rail:V2114RailReturn?,category:String):Boolean {
        if(focusedIndex<0)return false
        if(focusedIndex==0){
            if(rail==null)return false
            pending=null
            rail.request(category)
        }else pending=Move(focusedIndex-1,++serial)
        return true
    }
    fun complete(move:Move){if(pending==move)pending=null}
}
internal fun Modifier.v2130PosterKeys(nav:V2130PosterNavigator,rail:V2114RailReturn?,category:String):Modifier=onPreviewKeyEvent { event ->
    val key=event.nativeKeyEvent
    if(key.keyCode!=KeyEvent.KEYCODE_DPAD_LEFT)false
    else if(key.action==KeyEvent.ACTION_DOWN && key.repeatCount==0)nav.left(rail,category)
    else nav.focusedIndex>0 || (nav.focusedIndex==0 && rail!=null)
}
@Composable
internal fun V2130RestorePoster(nav:V2130PosterNavigator,state:LazyListState,targets:List<FocusRequester>){
    val move=nav.pending
    LaunchedEffect(move,state,targets){
        if(move==null || move.index !in targets.indices)return@LaunchedEffect
        if(state.layoutInfo.visibleItemsInfo.none{it.index==move.index})state.scrollToItem(move.index)
        // The lazy row may still be scrolling after the previous focus action.
        // Verify actual focused index rather than trusting requestFocus's return.
        repeat(6){
            withFrameNanos{}
            if(nav.focusedIndex==move.index){nav.complete(move);return@LaunchedEffect}
            runCatching{targets[move.index].requestFocus()}
        }
        withFrameNanos{}
        nav.complete(move)
    }
}
