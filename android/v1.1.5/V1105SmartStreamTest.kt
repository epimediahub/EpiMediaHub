package de.epimediahub.app.ui

import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind
import org.junit.Assert.*
import org.junit.Test

class V1105SmartStreamTest {
    private fun ch(id: String, name: String, profile: String = "home") =
        MediaEntry(id, name, MediaKind.LIVE, sourceProfileId = profile)

    @Test fun onDemandDefaultsAreIndependentOfSkin() {
        assertTrue(V1102Options.defaultEnabled("ondemand", false))
        assertTrue(V1102Options.defaultEnabled("ondemand", true))
        assertFalse(V1102Options.defaultEnabled("sport", false))
        assertTrue(V1102Options.defaultEnabled("sport", true))
    }

    @Test fun groupedBrowserKeepsAllOriginalVariantsForFailover() {
        val raw = listOf(ch("a", "RTL 4K"), ch("b", "RTL HD RAW"),
            ch("c", "RTL SD"), ch("d", "RTL +1 HD"), ch("e", "ZDF FHD"))
        val book = V1100Lineup(raw, "home", hideDelayed = true)
        assertEquals(listOf("a", "e"), book.channels.map { it.id })
        assertEquals(listOf("a", "b", "c"), book.stations.first().streams.map { it.id })
        assertEquals(-1, book.position("d"))
        assertEquals("ZDF", book.step("b", 1)?.name)
        assertEquals("ZDF", book.step("c", -1)?.name)
        assertEquals(5, raw.size)
    }

    @Test fun groupingDoesNotMergeOtherProfilesOrRegionalChannels() {
        val book = V1100Lineup(listOf(ch("a", "Rai 1 RAW"), ch("b", "Rai 1 HD"),
            ch("c", "Rai 1 HD", "other"), ch("d", "Rai 2 HD"),
            ch("e", "Rai 1 +1 RAW")), "home", hideDelayed = true)
        assertEquals(listOf("a", "d"), book.channels.map { it.id })
        assertEquals(listOf("a", "b"), book.stations.first().streams.map { it.id })
        assertEquals(-1, book.position("c"))
        assertEquals(-1, book.position("e"))
    }
}
