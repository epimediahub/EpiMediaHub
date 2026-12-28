package de.epimediahub.app.ui

import androidx.compose.foundation.layout.*
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.InputMode
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.platform.LocalInputModeManager
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.unit.dp
import de.epimediahub.app.Screen
import de.epimediahub.app.model.MediaCategory
import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.annotation.LooperMode

@OptIn(ExperimentalTestApi::class,ExperimentalComposeUiApi::class)
@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28],qualifiers="w960dp-h540dp-land")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@LooperMode(LooperMode.Mode.PAUSED)
class V2140ChannelReturnTest {
    @get:Rule val compose=createComposeRule()
    @Test fun liveLeftRightReturnsToExactPreviousSender(){
        var category by mutableStateOf("top")
        val cats=listOf(MediaCategory("top","Top Italia"),MediaCategory("hd","Top Italia HD"),
            MediaCategory("shift","Canali +2 e +3 ORE"),MediaCategory("other","Pluto TV"))
        val channels=(0..20).map{MediaEntry("c$it","Channel $it",MediaKind.LIVE)}
        compose.setContent {
            val mode=LocalInputModeManager.current
            SideEffect{mode.requestInputMode(InputMode.Keyboard)}
            val rail=remember{V2114RailReturn()}
            MaterialTheme {
                Row(Modifier.width(800.dp).height(350.dp)) {
                    V076CategoryPane(cats,"test-right-rail","test-right-focus",category,Color.Cyan,
                        {category=it.id},Modifier.width(180.dp).fillMaxHeight(),railReturn=rail)
                    V076ChannelPane(channels,"test-right-channels","test-right-focus","c5",Color.Cyan,true,{_,_->},{},
                        Modifier.weight(1f).fillMaxHeight().v2114Left(rail,category),railReturn=rail,categoryId=category)
                }
            }
        }
        compose.mainClock.advanceTimeBy(300)
        compose.waitForIdle()
        compose.onNodeWithTag("live-channel:c5").performSemanticsAction(SemanticsActions.RequestFocus){assertTrue(it())}
        compose.waitForIdle()
        compose.onNodeWithTag("live-channel:c5").performKeyInput{keyDown(Key.DirectionLeft);keyUp(Key.DirectionLeft)}
        compose.waitForIdle()
        compose.onNodeWithTag("live-category-Top Italia").assertIsFocused()
        compose.runOnIdle{assertEquals("top",category)}
        compose.onNodeWithTag("live-category-Top Italia").performKeyInput{keyDown(Key.DirectionRight);keyUp(Key.DirectionRight)}
        compose.mainClock.advanceTimeBy(500)
        compose.waitForIdle()
        compose.onNodeWithTag("live-channel:c5").assertIsFocused()
    }
}
