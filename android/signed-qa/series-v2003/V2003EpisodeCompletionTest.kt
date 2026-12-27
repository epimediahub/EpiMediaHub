package de.epimediahub.app.ui

import android.content.Context
import de.epimediahub.app.data.PrefsRepository
import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28])
class V2003EpisodeCompletionTest {
    @Test fun markOnlyCompletedEpisodesAndKeepProfilesSeparate() {
        val app = RuntimeEnvironment.getApplication()
        app.getSharedPreferences("epimediahub", Context.MODE_PRIVATE).edit().clear().commit()
        val prefs = PrefsRepository(app)
        val episode = MediaEntry("id", "Folge 1", MediaKind.EPISODE, sourceProfileId="a", seriesId="s", season=1, episode=1)
        val other=episode.copy(sourceProfileId="b")
        prefs.recordRecentlyWatched(episode)
        assertFalse(prefs.v2003EpisodeCompleted(episode))
        prefs.savePlayback(episode, 50_000, 100_000)
        assertFalse(prefs.v2003EpisodeCompleted(episode))
        assertEquals(50_000L, prefs.getResume(episode.resumeKey))
        prefs.savePlayback(episode, 95_000, 100_000)
        assertTrue(prefs.v2003EpisodeCompleted(episode))
        assertEquals(0L, prefs.getResume(episode.resumeKey))
        assertFalse(prefs.v2003EpisodeCompleted(other))
        prefs.clearPlaylistCollections("a")
        assertFalse(prefs.v2003EpisodeCompleted(episode))
    }
}
