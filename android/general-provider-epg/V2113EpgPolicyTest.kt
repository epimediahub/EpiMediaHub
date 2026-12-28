package de.epimediahub.app.data

import de.epimediahub.app.model.EpgItem
import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind
import org.junit.Assert.*
import org.junit.Test

class V2113EpgPolicyTest {
    private val t=1_800_000_000L
    private val xml=(0..23).map{EpgItem("Programme $it","",t+it*3600,t+(it+1)*3600)}
    private fun raw(delta:Long)=xml.map{it.copy(start=it.start+delta,end=it.end+delta)}
    @Test fun provesThreeHourShiftWithoutGlobalOffset(){
        assertEquals(-10800L,V2113EpgPolicy.offset(raw(10800),xml))
        assertEquals(0L,V2113EpgPolicy.offset(raw(0),xml))
        assertEquals(7200L,V2113EpgPolicy.offset(raw(-7200),xml))
        assertNull(V2113EpgPolicy.offset(raw(10800).take(4),xml))
    }
    @Test fun shiftIsDisplayOnlyAndReferenceWins(){
        val result=V2113EpgPolicy.resolve(raw(10800).take(3),raw(10800),xml,false,t+100)!!
        assertEquals("Programme 0",V163Epg.current(result.rows,t+100)?.title)
        assertFalse(result.allowsAutomation(t+100))
    }
    @Test fun provenShiftWinsEvenIfWrongRawCurrentExists(){
        val now=t+4*3600+100
        val result=V2113EpgPolicy.resolve(raw(10800).take(12),raw(10800),xml,false,now)!!
        assertEquals("Programme 4",V163Epg.current(result.rows,now)?.title)
        assertFalse(result.allowsAutomation(now))
    }
    @Test fun exactRawCurrentPreservesTrustEligibility(){
        val result=V2113EpgPolicy.resolve(raw(0),emptyList(),xml,false,t+100)!!
        assertTrue(result.allowsAutomation(t+100))
    }
    @Test fun correctedShortResolvesOverlapForDisplayOnly(){
        val overlap=EpgItem("Other programme","",t,t+1800)
        val result=V2113EpgPolicy.resolve(raw(10800).take(1),raw(10800),xml+overlap,false,t+100)!!
        assertEquals("Programme 0",V163Epg.current(result.rows,t+100)?.title)
        assertFalse(result.allowsAutomation(t+100))
    }
    @Test fun ambiguousWithoutShortEvidenceStaysAmbiguous(){
        val result=V2113EpgPolicy.resolve(emptyList(),raw(10800),xml+EpgItem("Other programme","",t,t+1800),false,t+100)!!
        assertNull(V163Epg.current(result.rows,t+100))
        assertFalse(result.allowsAutomation(t+100))
    }
    @Test fun unexplainedConflictingReferenceDoesNotChooseOne(){
        val raw=listOf(EpgItem("Different show","",t,t+3600))
        val result=V2113EpgPolicy.resolve(raw,emptyList(),xml,false,t+100)!!
        assertNull(V163Epg.current(result.rows,t+100))
        assertFalse(result.allowsAutomation(t+100))
    }
    @Test fun futureOnlyDoesNotBecomeCurrent(){
        assertNull(V2113EpgPolicy.resolve(emptyList(),emptyList(),xml,false,t-100))
    }
    @Test fun siblingRequiresExactlyOneExplicitScopedId(){
        fun item(id:String,name:String,epg:String)=MediaEntry(id,name,MediaKind.LIVE,epgId=epg,sourceProfileId="p")
        val vip=item("1","DE: ZDF (VIP)","")
        val fhd=item("2","DE: ZDF FHD","ZDF.de")
        assertEquals("ZDF.de",V2113EpgPolicy.source(vip,listOf(fhd))?.id)
        assertNull(V2113EpgPolicy.source(vip,listOf(fhd,fhd.copy(epgId="different"))))
        assertNull(V2113EpgPolicy.source(vip,listOf(fhd.copy(sourceProfileId="other"))))
        assertNull(V2113EpgPolicy.source(vip,listOf(fhd.copy(name="DE: ZDF +1"))))
    }
}
