package de.epimediahub.app.ui

import org.junit.Assert.*
import org.junit.Test

class V2005ShelfLayoutTest {
    @Test fun smallTvRetainsCompleteCardsWithMetadata() {
        for (height in listOf(360f, 420f, 480f, 540f, 720f)) {
            val preview = V2005ShelfLayout.previewHeight(height, 200f, 1f)
            val viewport = height - preview - V2005ShelfLayout.safeBottom
            val budget = V2005ShelfLayout.posterBudget(viewport, 1f)
            for (size in 0..2) {
                val card = V2004PosterLayout.dimensions(true, size, budget, 1f)
                assertTrue("height=$height size=$size", card.showMetadata)
                assertTrue(card.totalHeight + V2005ShelfLayout.headerHeight(1f) + 2 * V2005ShelfLayout.rowPadding <= viewport)
                assertEquals(2f / 3f, card.width / card.artworkHeight, .001f)
            }
        }
    }
    @Test fun largeFontScaleReservesEnoughRoom() {
        val height = 480f
        val scale = 1.3f
        val preview = V2005ShelfLayout.previewHeight(height, 200f, scale)
        val viewport = height - preview - V2005ShelfLayout.safeBottom
        val card = V2004PosterLayout.dimensions(true, 2, V2005ShelfLayout.posterBudget(viewport, scale), scale)
        assertTrue(card.showMetadata)
        assertTrue(card.totalHeight + V2005ShelfLayout.headerHeight(scale) + 2 * V2005ShelfLayout.rowPadding <= viewport)
    }
    @Test fun spaciousTvKeepsExistingPreviewSize() {
        assertEquals(200f, V2005ShelfLayout.previewHeight(540f, 200f, 1f), .01f)
    }
}
