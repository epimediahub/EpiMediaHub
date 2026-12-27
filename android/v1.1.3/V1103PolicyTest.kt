package de.epimediahub.app.ui
import org.junit.Test
import org.junit.Assert.*
import de.epimediahub.app.model.EpgItem
class V1103PolicyTest {
    @Test fun vipGroupingPreservesRegionsAndNumbers(){
        assertEquals("Das Erste",V1100StationGrouping.displayName("Das Erste FHD VIP"))
        assertEquals("RTL +1",V1100StationGrouping.displayName("RTL +1 VIP"))
        assertEquals("DE: WDR Köln",V1100StationGrouping.displayName("DE: WDR Köln [VIP]"))
        assertEquals("Sky Sport 1",V1100StationGrouping.displayName("Sky Sport 1 VIP"))
    }
    @Test fun titleNormalizationDoesNotMergeSequels(){
        assertEquals(V1102Match.title("Fast & Furious 5"),V1102Match.title("Fast and Furious 5 (FHD)"))
        assertNotEquals(V1102Match.title("Fast & Furious 5"),V1102Match.title("Fast & Furious 6"))
    }
    @Test fun trustedGuideStillRequiresCurrentUniqueEventAndBoundary(){
        val e=EpgItem("Film","",1000,3000)
        val g=V1102Guide("playlist-trusted",listOf(e),2500)
        assertTrue(V1102EpgPolicy.safeForOffer(g,2000))
        assertFalse(V1102EpgPolicy.safeForOffer(g,1050))
        assertFalse(V1102EpgPolicy.safeForOffer(g,2500))
        assertFalse(V1102EpgPolicy.safeForOffer(g.copy(status="conflict"),2000))
        assertFalse(V1102EpgPolicy.safeForOffer(g.copy(events=listOf(e,e)),2000))
    }
}
