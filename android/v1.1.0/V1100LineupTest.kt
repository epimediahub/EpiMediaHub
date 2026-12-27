package de.epimediahub.app.ui

import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind
import org.junit.Assert.*
import org.junit.Test

class V1100LineupTest {
    private fun ch(id: String, name: String, profile: String = "") =
        MediaEntry(id, name, MediaKind.LIVE, sourceProfileId = profile)

    @Test fun failedVariantKeepsItsLogicalPositionAndWraps() {
        val list = V1100Lineup(listOf(ch("0", "--- Deutschland ---"), ch("a","RTL 4K"),
            ch("b","RTL HD"), ch("a","RTL FHD"), ch("c","ZDF SD"), ch("d","RTL +1"),
            ch("e","RTL HD","other"),ch("x", "Film").copy(kind = MediaKind.MOVIE)), "home")
        assertEquals(listOf("a","c","d"), list.channels.map { it.id })
        assertEquals(0, list.position("b"))
        assertEquals("ZDF", list.step("b", 1)?.name)
        assertEquals("RTL +1", list.step("b", -1)?.name)
        assertEquals("RTL", list.step("d", 1)?.name)
        assertNull(list.step("e", 1))
    }

    @Test fun aSingleStationDoesNotZapIntoItsBackup() {
        val list = V1100Lineup(listOf(ch("a","Rai 1 HD"), ch("b","Rai 1 [FHD]")), "it")
        assertEquals(2, list.stations.single().streams.size)
        assertNull(list.step("b", 1))
        assertTrue(V1100Lineup(emptyList(), "it").stations.isEmpty())
    }
}
