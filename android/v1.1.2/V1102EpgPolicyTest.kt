package de.epimediahub.app.ui
import de.epimediahub.app.model.EpgItem
import org.junit.Assert.*
import org.junit.Test
class V1102EpgPolicyTest {
    private val now=2000000000L
    private val wrong=listOf(EpgItem("Alien: Romulus","",now-60,now+300))
    private val right=listOf(EpgItem("WWE NXT","",now-60,now+300))
    @Test fun replacesEvenPopulatedPlaylistEpg(){
        val guide=V1102Guide("verified",right,now+300)
        assertEquals(right,V1102EpgPolicy.effective(guide,wrong,now))
        assertTrue(V1102EpgPolicy.safeForOffer(guide,now))
    }
    @Test fun conflictNeverAuthorizesOffer(){
        val guide=V1102Guide("conflict")
        assertEquals(emptyList<EpgItem>(),V1102EpgPolicy.effective(guide,wrong,now))
        assertFalse(V1102EpgPolicy.safeForOffer(guide,now))
    }
    @Test fun unavailableOrExpiredFallsBackWithoutOffer(){
        val guide=V1102Guide("verified",right,now-1)
        assertEquals(wrong,V1102EpgPolicy.effective(guide,wrong,now))
        assertFalse(V1102EpgPolicy.safeForOffer(guide,now))
        assertEquals(wrong,V1102EpgPolicy.effective(null,wrong,now))
    }
}
