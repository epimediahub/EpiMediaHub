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
@Config(sdk = [28], qualifiers = "de-rDE-w960dp-h540dp-land")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@LooperMode(LooperMode.Mode.PAUSED)
class V2005ShelfUiTest {
    @get:Rule val compose = createComposeRule()

    @Test fun focusScrollsWholeMovieAndSeriesShelfIntoConstrainedTvViewport() {
        val movies = listOf(
            MediaEntry("shelf-tv-movie", "Ein langer Filmtitel", MediaKind.MOVIE, rating = "8.4"),
            MediaEntry("shelf-tv-series", "Eine lange Serie", MediaKind.SERIES, rating = "7.6"))
        compose.setContent {
            val input = LocalInputModeManager.current
            SideEffect { input.requestInputMode(InputMode.Keyboard) }
            MaterialTheme {
                CompositionLocalProvider(LocalV195PosterSize provides 1) {
                    V2005ShelfViewport(true, rememberLazyListState(), Modifier.width(720.dp).height(260.dp)) {
                        item { Spacer(Modifier.height(95.dp)) }
                        item { V060PosterRow("TV-TESTREGAL", movies, Color.Cyan, true, onMore = {}) {} }
                        item { Spacer(Modifier.height(180.dp)) }
                    }
                }
            }
        }
        compose.waitForIdle()
        movies.forEach { media ->
            val cardNode = compose.onNodeWithTag("poster-${media.resumeKey}", useUnmergedTree = true)
            cardNode.assertExists().performSemanticsAction(SemanticsActions.RequestFocus) { assertTrue("TV focus request rejected", it()) }
            compose.waitForIdle()
            compose.mainClock.advanceTimeBy(500L)
            compose.waitForIdle()
            cardNode.assertIsFocused().assertIsDisplayed()
            val viewport = compose.onNodeWithTag("v2005-shelf-viewport", useUnmergedTree = true).fetchSemanticsNode().boundsInRoot
            val row = compose.onNodeWithTag("v2005-shelf-row-TV-TESTREGAL", useUnmergedTree = true)
            val rowBounds = row.fetchSemanticsNode().boundsInRoot
            val card = cardNode.fetchSemanticsNode().boundsInRoot
            val art = compose.onNodeWithTag("poster-art-${media.resumeKey}", useUnmergedTree = true).assertIsDisplayed().fetchSemanticsNode().boundsInRoot
            val caption = compose.onNodeWithTag("poster-caption-${media.resumeKey}", useUnmergedTree = true).assertIsDisplayed().fetchSemanticsNode().boundsInRoot
            val rating = compose.onNodeWithText("★ ${media.rating}", useUnmergedTree = true).assertIsDisplayed().fetchSemanticsNode().boundsInRoot
            assertTrue(rowBounds.top >= viewport.top - 1f && rowBounds.bottom <= viewport.bottom + 1f)
            assertTrue(card.top >= viewport.top - 1f && card.bottom <= viewport.bottom + 1f)
            assertEquals(2f / 3f, art.width / art.height, .035f)
            assertEquals(card.height, art.height + caption.height, 2f)
            assertTrue(rating.height > 0f && rating.bottom <= caption.bottom + 1f)
            assertTrue(compose.onNodeWithText("TV-TESTREGAL", useUnmergedTree = true).fetchSemanticsNode().boundsInRoot.height > 0f)
            // Compare clipped and raw height: a partial card/row cannot pass.
            val rawRow = row.getUnclippedBoundsInRoot()
            val rawCard = cardNode.getUnclippedBoundsInRoot()
            assertEquals((rawRow.bottom - rawRow.top).value, rowBounds.height / compose.density.density, 2f)
            assertEquals((rawCard.bottom - rawCard.top).value, card.height / compose.density.density, 2f)
        }
    }
}
