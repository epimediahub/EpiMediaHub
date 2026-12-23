package de.epimediahub.app.ui

import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind
import org.junit.Assert.*
import org.junit.Test

class V2003SeriesPolicyTest {
    private val series = MediaEntry("s", "MasterChef Italia (2011)", MediaKind.SERIES, image = "cover", sourceProfileId = "one")
    private fun e(id: String, season: Int, episode: Int, name: String = "Episodio $episode", image: String = "cover", profile: String = "one") =
        MediaEntry(id, name, MediaKind.EPISODE, image = image, sourceProfileId = profile, seriesId = "s", season = season, episode = episode)
    @Test fun removeDuplicateSeriesAndEpisodeCodeWithoutInventingTitle() {
        assertEquals("", V2003SeriesPolicy.title(series, e("1", 1, 1, "MasterChef Italia - S01E01 - Episodio")))
        assertEquals("La sfida", V2003SeriesPolicy.title(series, e("1", 1, 1, "MasterChef Italia (2011) - S01E01 - La sfida")))
        assertEquals("MasterChef Italia in viaggio", V2003SeriesPolicy.title(series.copy(name="Other"), e("1", 1, 1, "MasterChef Italia in viaggio")))
        assertEquals("Episode 61: The beginning", V2003SeriesPolicy.title(series, e("1", 1, 61, "Episode 61: The beginning")))
    }
    @Test fun numericallyOrderSeasonsAndPreserveSpecials() {
        val ordered = V2003SeriesPolicy.ordered(listOf(e("9", 14, 1), e("4", 2, 10), e("3", 2, 2), e("0", 0, 1), series))
        assertEquals(listOf("0", "3", "4", "9"), ordered.map { it.id })
        assertEquals("Spezialfolgen", V2003SeriesPolicy.seasonLabel(0))
        assertEquals("Staffel 14", V2003SeriesPolicy.seasonLabel(14))
    }
    @Test fun rememberedOrRecentlyPlayedSeasonIsScopedToCurrentPlaylist() {
        val ordered = listOf(e("1", 1, 1), e("9", 14, 1))
        assertEquals(2, V2003SeriesPolicy.initialSeason(listOf(e("4",2,1), e("9",14,1)),2,listOf(e("9",14,1))))
        assertEquals(14, V2003SeriesPolicy.initialSeason(ordered, 7, listOf(e("9", 14, 1))))
        assertEquals(1, V2003SeriesPolicy.initialSeason(ordered, null, listOf(e("9", 14, 1, profile="other"))))
        assertNull(V2003SeriesPolicy.initialSeason(emptyList(), 14, emptyList()))
    }
    @Test fun showOnlyGenuineDistinctEpisodeArtwork() {
        val items = listOf(e("1",1,1,image="cover"), e("2",1,2,image="shared"), e("3",1,3,image="shared"), e("4",1,4,image="still"), e("5",1,5,image=""))
        assertEquals(setOf("still"), V2003SeriesPolicy.distinctArtwork(series, items))
    }
    @Test fun stableUniqueKeysEvenForDuplicateProviderIds() {
        val ep=e("1",1,1)
        assertNotEquals(V2003SeriesPolicy.episodeKey(ep,0),V2003SeriesPolicy.episodeKey(ep,1))
    }
}
