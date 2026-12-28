package de.epimediahub.app.ui

import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind
import org.junit.Assert.*
import org.junit.Test

class V2112VodPosterPolicyTest {
    @Test fun completeLargerCardsAtCommonTvSizes() {
        for (screen in listOf(360f, 480f, 540f, 720f, 1080f)) {
            val host = screen - 76f
            val preview = V2112VodPosterPolicy.previewHeight(host, 1f, V2112VodPosterPolicy.topBarPreview(screen, 1f))
            val viewport = host - preview - V2112VodPosterPolicy.safeBottom
            val budget = V2112VodPosterPolicy.posterBudget(viewport, 1f)
            val oldPreview = V2005ShelfLayout.previewHeight(host, V197Layout.previewHeight(host.toInt()).toFloat(), 1f)
            val oldBudget = V2005ShelfLayout.posterBudget(host-oldPreview-V2005ShelfLayout.safeBottom, 1f)
            for (size in 0..2) {
                val d = V2112VodPosterPolicy.dimensions(size, budget, 1f)
                val old = V2004PosterLayout.dimensions(true, size, oldBudget, 1f)
                assertTrue("screen=$screen size=$size width=${d.width} old=${old.width}", d.width > old.width)
                assertEquals(2f/3f, d.width/d.artworkHeight, .001f)
                assertTrue(d.totalHeight + V2112VodPosterPolicy.headerHeight(1f) + 2 * V2112VodPosterPolicy.rowPadding <= viewport)
                assertTrue(d.titleLines >= 1)
            }
        }
    }

    @Test fun wideDefaultTvUsesLargeTwoLinePosters() {
        val host = 464f
        val preview = V2112VodPosterPolicy.previewHeight(host, 1f, false)
        val d = V2112VodPosterPolicy.dimensions(1, V2112VodPosterPolicy.posterBudget(host-preview-12f, 1f), 1f)
        assertTrue(d.width >= 160f)
        assertEquals(2,d.titleLines)
        assertTrue(d.showMetadata)
        assertTrue((734f-48f+15f)/(d.width+15f) < 4.5f)
    }

    @Test fun systemFontScaleAndTrailerSpaceRemainBounded() {
        for (scale in listOf(1f, 1.3f, 1.8f, 2f)) {
            val host=464f
            val preview=V2112VodPosterPolicy.previewHeight(host,scale,V2112VodPosterPolicy.topBarPreview(540f,scale))
            val viewport=host-preview-12f
            val budget=V2112VodPosterPolicy.posterBudget(viewport, scale)
            assertTrue(V2112VodPosterPolicy.dimensions(2,budget,scale).totalHeight <= budget+.001f)
        }
        assertEquals(200f, V2112VodPosterPolicy.previewHeight(1004f,1f,false),.01f)
    }

    @Test fun selectedEpisodeNeverFallsBackToUnrelatedSeries() {
        val fallback=MediaEntry("2","Aremorden",MediaKind.SERIES,sourceProfileId="one")
        val episode=MediaEntry("3","MasterChef – Folge 1",MediaKind.EPISODE,seriesId="1",season=2,episode=1,sourceProfileId="one")
        val series=MediaEntry("1","MasterChef",MediaKind.SERIES,sourceProfileId="one")
        val other=series.copy(name="Different playlist",sourceProfileId="two")
        val index=V2112VodSelection.parents(sequenceOf(other,series,fallback))
        assertEquals(episode,V2112VodSelection.current(episode,null,fallback))
        assertEquals(episode,V2112VodSelection.current(null,episode,fallback))
        assertEquals(series,V2112VodSelection.parent(episode,index))
        assertEquals("MasterChef · S2 E1",V2112VodSelection.heading(episode,series))
        assertNull(V2112VodSelection.parent(episode.copy(sourceProfileId=""),index))
        assertNull(V2112VodSelection.parent(episode.copy(seriesId="missing"),index))
        assertEquals(episode.name,V2112VodSelection.heading(episode,null))
        assertEquals(fallback,V2112VodSelection.current(null,null,fallback))
    }
}
