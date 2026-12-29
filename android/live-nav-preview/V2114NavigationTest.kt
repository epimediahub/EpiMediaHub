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

@OptIn(ExperimentalTestApi::class,ExperimentalComposeUiApi::class)
@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28],qualifiers="w960dp-h540dp-land")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class V2114NavigationTest {
    @get:Rule val compose=createComposeRule()
    @Test fun liveLeftReturnsToActiveCategoryNotNearestRow(){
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
                    V076CategoryPane(cats,"test-rail","test-focus",category,Color.Cyan,
                        {category=it.id},Modifier.width(180.dp).fillMaxHeight(),railReturn=rail)
                    V076ChannelPane(channels,"test-channels","test-focus","c5",Color.Cyan,true,{_,_->},{},
                        Modifier.weight(1f).fillMaxHeight().v2114Left(rail,category))
                }
            }
        }
        compose.onNodeWithTag("live-channel:c5").performSemanticsAction(SemanticsActions.RequestFocus){it()}
        compose.waitForIdle()
        compose.onNodeWithTag("live-channel:c5").performKeyInput{keyDown(Key.DirectionLeft);keyUp(Key.DirectionLeft)}
        compose.waitForIdle()
        compose.onNodeWithTag("live-category-Top Italia").assertIsFocused()
        compose.runOnIdle{assertEquals("top",category)}
    }
    @Test fun movieAndSeriesReturnToActiveShelfOnlyAtLeftEdge(){
        val categories=(0..18).map{MediaCategory("c$it","Category $it")}
        val items=(0..3).map{MediaEntry("movie$it","Title $it",MediaKind.MOVIE)}
        var selected by mutableStateOf("c16")
        compose.setContent {
            val mode=LocalInputModeManager.current
            SideEffect{mode.requestInputMode(InputMode.Keyboard)}
            val rail=remember{V2114RailReturn()}
            MaterialTheme {
                Row(Modifier.width(900.dp).height(350.dp)) {
                    V071CategoryRail(categories,selected,Color.Cyan,{selected=""},{_,cat->selected=cat.id},
                        showContinue=true,railReturn=rail,memoryKey="test-vod-rail",focusScope="test-vod")
                    Column(Modifier.weight(1f)) {
                        V060PosterRow("Category 16",items,Color.Cyan,true,onMore=null,
                            railReturn=rail,categoryId="c16",onShelfFocus={selected="c16"}){}
                    }
                }
            }
        }
        compose.onNodeWithTag("poster-"+items[1].resumeKey)
            .performSemanticsAction(SemanticsActions.RequestFocus){it()}
        compose.waitForIdle()
        compose.onNodeWithTag("poster-"+items[1].resumeKey)
            .performKeyInput{keyDown(Key.DirectionLeft);keyUp(Key.DirectionLeft)}
        compose.waitForIdle()
        compose.onNodeWithTag("poster-"+items[0].resumeKey).assertIsFocused()
        compose.onNodeWithTag("poster-"+items[0].resumeKey)
            .performKeyInput{keyDown(Key.DirectionLeft);keyUp(Key.DirectionLeft)}
        compose.waitForIdle()
        compose.onNodeWithTag("vod-category-Category 16").assertIsFocused()
        compose.runOnIdle{assertEquals("c16",selected)}
    }
    @Test fun syntheticVodRailIndicesRespectContinueRow(){
        val ids=listOf("__recently_added__","drama","crime")
        assertEquals(0,V2114RailIndex.vod(ids,"",true))
        assertEquals(1,V2114RailIndex.vod(ids,"__continue__",true))
        assertEquals(3,V2114RailIndex.vod(ids,"drama",true))
        assertEquals(2,V2114RailIndex.vod(ids,"drama",false))
        assertEquals(0,V2114RailIndex.vod(ids,"removed",true))
    }
    @Test fun previewGeometryDoesNotRecreateRetainedPlayer(){
        val item=MediaEntry("1","Channel",MediaKind.LIVE)
        val playing=Screen.Player(item,listOf(item),1L)
        var screen:Screen by mutableStateOf(Screen.Categories(MediaKind.LIVE))
        var background:Screen.Player? by mutableStateOf(playing)
        var created=0
        var released=0
        compose.setContent {
            MaterialTheme {
                V164PlayerHost(screen,background,player={_,_->
                    DisposableEffect(Unit){created++;onDispose{released++}}
                    Box(Modifier.fillMaxSize())
                },browser={
                    Box(Modifier.width(300.dp).height(200.dp)) {
                        V2114PreviewFrame(100.dp,item,item,Color.Cyan)
                    }
                })
            }
        }
        compose.waitForIdle()
        compose.onNodeWithTag("epi-live-preview-frame").assertIsDisplayed()
        compose.runOnIdle{screen=playing;background=null}
        compose.waitForIdle()
        compose.runOnIdle{assertEquals(1,created);assertEquals(0,released)}
        compose.runOnIdle{screen=Screen.Categories(MediaKind.LIVE);background=playing}
        compose.waitForIdle()
        compose.runOnIdle{assertEquals(1,created);assertEquals(0,released)}
        compose.runOnIdle{screen=Screen.Home;background=null}
        compose.waitForIdle()
        compose.runOnIdle{assertEquals(1,released)}
    }
}
