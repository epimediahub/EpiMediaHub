package de.epimediahub.app.ui

import androidx.compose.foundation.layout.Row
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.graphics.Color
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

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [28], qualifiers = "de-rDE-w960dp-h540dp-land")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@LooperMode(LooperMode.Mode.PAUSED)
class V2004PosterUiTest {
    @get:Rule val compose=createComposeRule()
    @Test fun movieAndSeriesArtworkAndCaptionDoNotOverlap() {
        val movies=listOf(
            MediaEntry("movie-test","Ein langer Filmtitel im deutschen Programm",MediaKind.MOVIE),
            MediaEntry("series-test","Eine Serie mit einem langen Titel",MediaKind.SERIES))
        compose.setContent {
            MaterialTheme {
                CompositionLocalProvider(LocalV196PosterHeight provides 220.dp, LocalV195PosterSize provides 1) {
                    Row {
                        movies.forEach { V060Poster(it,Color.Cyan,true,infoText="Fortsetzen · 25 Min.") {} }
                    }
                }
            }
        }
        compose.waitForIdle()
        movies.forEach { item ->
            val card=compose.onNodeWithTag("poster-${item.resumeKey}",useUnmergedTree=true).assertIsDisplayed().fetchSemanticsNode().boundsInRoot
            val art=compose.onNodeWithTag("poster-art-${item.resumeKey}",useUnmergedTree=true).assertIsDisplayed().fetchSemanticsNode().boundsInRoot
            val caption=compose.onNodeWithTag("poster-caption-${item.resumeKey}",useUnmergedTree=true).assertIsDisplayed().fetchSemanticsNode().boundsInRoot
            assertTrue(art.bottom <= caption.top + 1f)
            assertTrue(caption.bottom <= card.bottom + 1f)
            assertTrue(art.top >= card.top - 1f)
            assertEquals(2f/3f,art.width / art.height,.03f)
        }
    }
}
