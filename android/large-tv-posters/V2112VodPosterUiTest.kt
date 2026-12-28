package de.epimediahub.app.ui

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.SideEffect
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.InputMode
import androidx.compose.ui.platform.LocalInputModeManager
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.unit.dp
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

@OptIn(ExperimentalComposeUiApi::class)
@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28], qualifiers="de-rDE-w960dp-h540dp-land")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@LooperMode(LooperMode.Mode.PAUSED)
class V2112VodPosterUiTest {
    @get:Rule val compose=createComposeRule()
    @Test fun regularSkinLargeShelf() = checkShelf(false)
    @Test fun seniorSkinLargeShelf() = checkShelf(true)
    private fun checkShelf(senior: Boolean) {
        val parent=MediaEntry("parent","MasterChef",MediaKind.SERIES,sourceProfileId="test")
        val episode=MediaEntry("episode","Folge 5",MediaKind.EPISODE,seriesId="parent",sourceProfileId="test")
        val movie=MediaEntry("movie","Ein langer Filmtitel",MediaKind.MOVIE,rating="8.4")
        var focus: MediaEntry?=null
        compose.setContent {
            val input=LocalInputModeManager.current
            SideEffect { input.requestInputMode(InputMode.Keyboard) }
            MaterialTheme {
                CompositionLocalProvider(
                    LocalV1101SeniorSkin provides senior,
                    LocalV2112LargeVod provides true,
                    LocalV2112VodParents provides V2112VodSelection.parents(sequenceOf(parent)),
                    LocalV195PosterSize provides 1,
                    LocalV195PosterFocus provides { _, item, gained -> if(gained) focus=item }
                ) {
                    V2005ShelfViewport(true,rememberLazyListState(),Modifier.width(734.dp).height(400.dp),largeVod=true) {
                        item { Spacer(Modifier.height(95.dp)) }
                        item { V060PosterRow("TV-TESTREGAL",listOf(movie,episode),Color.Cyan,true,onMore={}) {} }
                    }
                }
            }
        }
        compose.waitForIdle()
        for (entry in listOf(movie,episode)) {
            val card=compose.onNodeWithTag("poster-"+entry.resumeKey,useUnmergedTree=true)
            card.performSemanticsAction(SemanticsActions.RequestFocus) { assertTrue(it()) }
            compose.waitForIdle()
            compose.mainClock.advanceTimeBy(500)
            card.assertIsFocused().assertIsDisplayed()
            assertEquals(entry,focus)
            val art=compose.onNodeWithTag("poster-art-"+entry.resumeKey,useUnmergedTree=true).fetchSemanticsNode().boundsInRoot
            val caption=compose.onNodeWithTag("poster-caption-"+entry.resumeKey,useUnmergedTree=true).fetchSemanticsNode().boundsInRoot
            val viewport=compose.onNodeWithTag("v2005-shelf-viewport",useUnmergedTree=true).fetchSemanticsNode().boundsInRoot
            assertTrue(art.width/compose.density.density>=160f)
            assertEquals(2f/3f,art.width/art.height,.035f)
            assertTrue(art.bottom<=caption.top+1f)
            assertTrue(caption.bottom<=viewport.bottom+1f)
            assertTrue(art.top>=viewport.top-1f)
        }
        compose.onNodeWithText("MasterChef",useUnmergedTree=true).assertIsDisplayed()
    }
}
