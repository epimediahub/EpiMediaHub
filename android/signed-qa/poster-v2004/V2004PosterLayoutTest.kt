package de.epimediahub.app.ui

import org.junit.Assert.*
import org.junit.Test

class V2004PosterLayoutTest {
    @Test fun allTvSizesFitShelfAndMaintainPortraitRatio() {
        for (height in listOf(300,360,419,420,480,540,720,1080)) {
            val budget = V197Layout.posterHeight(height).toFloat()
            for (size in 0..2) {
                val d = V2004PosterLayout.dimensions(true,size,budget,1f)
                assertTrue(d.totalHeight <= budget + .001f)
                assertEquals(2f/3f,d.width/d.artworkHeight,.001f)
                assertTrue(d.artworkHeight > 0 && d.captionHeight > 0)
            }
        }
    }
    @Test fun compactViewportPrioritizesArtworkAndRegularKeepsCaption() {
        val compact=V2004PosterLayout.dimensions(true,1,144f,1f)
        val normal=V2004PosterLayout.dimensions(true,1,264f,1f)
        assertEquals(1,compact.titleLines)
        assertEquals(2,normal.titleLines)
        assertTrue(compact.artworkHeight >= 100f)
        assertTrue(normal.artworkHeight >= 190f)
        assertTrue(normal.showMetadata)
    }
    @Test fun largerSettingIncreasesArtworkWhenSpacePermits() {
        val sizes=(0..2).map { V2004PosterLayout.dimensions(true,it,500f,1f).artworkHeight }
        assertEquals(listOf(250f,278f,318f),sizes)
    }
    @Test fun mobilePreservesOriginalPosterWidthWithoutCrowdingCaption() {
        val d=V2004PosterLayout.dimensions(false,1,100f,1f)
        assertEquals(126f,d.width,.01f)
        assertEquals(189f,d.artworkHeight,.01f)
        assertTrue(d.totalHeight > d.artworkHeight)
        assertTrue(d.showMetadata)
    }
    @Test fun enlargedSystemFontDoesNotOverflowTvBudget() {
        for (fontScale in listOf(1.3f,1.8f,2f)) {
            val d=V2004PosterLayout.dimensions(true,2,264f,fontScale)
            assertTrue(d.totalHeight <= 264.001f)
            assertTrue(d.artworkHeight > 0f)
        }
    }
}
