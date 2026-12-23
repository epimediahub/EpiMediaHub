package de.epimediahub.app.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind
import org.junit.Assert.assertEquals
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
class V2003SeriesBrowserUiTest {
    @get:Rule val compose = createComposeRule()
    private var chosen: String? = null
    private fun show(senior: Boolean) {
        val profile = if (senior) "senior-test" else "normal-test"
        val series = MediaEntry("series", "MasterChef Italia (2011)", MediaKind.SERIES, sourceProfileId = profile)
        val episodes = (1..15).flatMap { season -> (1..3).map { ep ->
            MediaEntry("$season-$ep", "MasterChef Italia - Episodio $ep", MediaKind.EPISODE,
                sourceProfileId = profile, seriesId = series.id, season=season, episode=ep)
        } }
        compose.setContent { MaterialTheme {
            V2003SeriesBrowser(series, episodes, emptyList(), emptyList(), emptySet(), false, "",
                Color(0xFF1687B8), true, senior, onBack = {}, onEpisode = { chosen=it.id })
        } }
        compose.waitForIdle()
    }
    @Test fun standardUsesSeasonDialogAndSelectableCompactEpisodes() {
        show(false)
        compose.onNodeWithTag("series-normal").assertIsDisplayed()
        compose.onNodeWithTag("series-season-rail").assertDoesNotExist()
        compose.onNodeWithTag("series-episode-grid").assertIsDisplayed()
        compose.onNodeWithTag("series-season-selector").performClick()
        compose.onNodeWithTag("series-season-dialog-list").performScrollToIndex(13)
        compose.onNodeWithTag("series-season-14").performClick()
        compose.onNodeWithTag("series-active-season", useUnmergedTree = true).assertTextEquals("Staffel 14")
        compose.onNodeWithTag("series-episode-14-1").performClick()
        compose.runOnIdle { assertEquals("14-1", chosen) }
    }
    @Test fun seniorHasIndependentScrollableSeasonRailAndLargeEpisodeList() {
        show(true)
        compose.onNodeWithTag("series-senior").assertIsDisplayed()
        compose.onNodeWithTag("series-episode-grid").assertDoesNotExist()
        compose.onNodeWithTag("series-episode-list").assertIsDisplayed()
        compose.onNodeWithTag("series-season-rail").performScrollToIndex(14)
        compose.onNodeWithTag("series-season-15").performClick()
        compose.onNodeWithTag("series-active-season").assertTextEquals("Staffel 15")
        compose.onNodeWithTag("series-episode-15-2").performClick()
        compose.runOnIdle { assertEquals("15-2", chosen) }
    }
}
