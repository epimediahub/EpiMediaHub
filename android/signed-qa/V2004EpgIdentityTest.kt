package de.epimediahub.app.ui
import de.epimediahub.app.model.EpgItem
import org.junit.Assert.*
import org.junit.Test
import kotlinx.coroutines.runBlocking

class V2004EpgIdentityTest {
    private val now=2_000_000_000L
    @Test fun germanProviderLabelsResolveIndependentlyOfPlaylistAndId() {
        for(name in listOf("DE RTL FHD","|DE| RTL HD RAW","VIP DE: RTL 4K","[DE] RTL","RTL HD")){
            val q=V2004EpgIdentity.queries(name,"Deutschland").single()
            assertEquals("de:RTL.de",q.name)
            assertTrue(V2004EpgIdentity.accepts(q,"de:RTL.de"))
            assertFalse(V2004EpgIdentity.accepts(q,"de:ProSiebenMAXX.de"))
        }
        assertEquals("de:RTLZWEI.de",V2004EpgIdentity.queries("DE RTL II HD","").single().station)
        val q=V2004EpgIdentity.queries("Pro7 Maxx UHD","DE | Entertainment").single()
        assertEquals("de:ProSiebenMAXX.de",q.station)
    }
    @Test fun missingOrBorrowedProviderIdCannotStopNameLookup() {
        assertTrue(V2004EpgIdentity.contradicts("DE Pro7 MAXX HD","","AUTO","RTL.de"))
        assertFalse(V2004EpgIdentity.contradicts("DE Pro7 MAXX HD","","AUTO",""))
        assertFalse(V2004EpgIdentity.contradicts("DE Pro7 MAXX HD","","AUTO","unknown.123"))
        val wrong=listOf(EpgItem("Falscher Film","",now-600,now+600))
        val right=listOf(EpgItem("Richtige Sendung","",now-300,now+900))
        val guide=V1102Guide("verified",right,now+300,station="de:ProSiebenMAXX.de")
        assertEquals(right,V1102EpgPolicy.effective(guide,wrong,now))
        assertEquals(right,V1102EpgPolicy.effective(guide,emptyList(),now))
    }
    @Test fun germanSkyExceptionNeverLeaksToItalianOrTimeShift() {
        val de=V2004EpgIdentity.queries("DE WOW Sky Cinema Action FHD","").single()
        assertEquals("DE Sky Cinema Action",de.name)
        assertTrue(V2004EpgIdentity.accepts(de,"pl:SkyAction.pl"))
        val it=V2004EpgIdentity.queries("IT Sky Cinema Action HD","DE Movies").first()
        assertEquals("SkyCinemaAction.it",it.name)
        assertFalse(V2004EpgIdentity.accepts(it,"pl:SkyAction.pl"))
        assertTrue(V2004EpgIdentity.queries("Sky Cinema Action","").isEmpty())
        assertTrue(V2004EpgIdentity.queries("DE Sky Cinema Action +1 HD","").isEmpty())
        assertTrue(V2004EpgIdentity.queries("DE RTL Plus 1","").isEmpty())
    }
    @Test fun countryAndNumberAreNeverDiscarded() {
        val q=V2004EpgIdentity.queries("VIP Sky Sport Bundesliga 2 HD","DE Sport").first()
        assertEquals("SkySportBundesliga2.de",q.name)
        assertEquals("DE",q.country)
        assertFalse(V2004EpgIdentity.accepts(q,"it:SkySportBundesliga2.it"))
        assertEquals("it:Rai1.it",V2004EpgIdentity.queries("Rai Uno FHD","ITALIA").single().station)
        assertEquals("IT",V2004EpgIdentity.country("IT Rai 1","DE Sport","DE"))
    }
    @Test fun fullResolutionUsesOnlyTheExternalStationEvenWith4kOnly()=runBlocking {
        val requested=mutableListOf<String>()
        val current=listOf(EpgItem("Richtig","",now-300,now+600))
        val returned=V2004EpgIdentity.resolve("DE Pro7 MAXX RAW","DE Live","AUTO","RTL.de",{now}) { q ->
            requested.add(q.name)
            V1102Guide("verified",current,now+300,station="de:ProSiebenMAXX.de")
        }
        assertEquals(listOf("de:ProSiebenMAXX.de"),requested)
        assertEquals(current,returned.events)
        assertTrue(returned.verified(now))
        val mismatch=V2004EpgIdentity.resolve("DE Pro7 MAXX","DE Live","AUTO","RTL.de",{now}) {
            V1102Guide("verified",current,now+300,station="de:RTL.de")
        }
        assertEquals("conflict",mismatch.status)
        val missing=V2004EpgIdentity.resolve("DE Pro7 MAXX","DE Live","AUTO","RTL.de",{now}) {
            V1102Guide("unmapped")
        }
        assertEquals("conflict",missing.status)
    }
    @Test fun genericCountryAliasesFallBackOnlyAfterUnmapped()=runBlocking {
        val requested=mutableListOf<String>()
        val guide=V2004EpgIdentity.resolve("DE Sky Cinema Premiere HD","","AUTO","",{now}) { query->
            requested.add(query.name)
            V1102Guide("unmapped")
        }
        assertEquals(listOf("SkyCinemaPremiere.de","DE Sky Cinema Premiere"),requested)
        assertEquals("unmapped",guide.status)
        requested.clear()
        V2004EpgIdentity.resolve("DE Sky Cinema Premiere HD","","AUTO","",{now}) { query->
            requested.add(query.name)
            V1102Guide("conflict")
        }
        assertEquals(listOf("SkyCinemaPremiere.de"),requested)
    }
    @Test fun expiredCorrectionNeverRestoresKnownWrongProvider() {
        val wrong=listOf(EpgItem("Falsch","",now-300,now+600))
        val right=listOf(EpgItem("Richtig","",now-300,now+600))
        val recentlyExpired=V1102Guide("verified",right,now-1)
        assertEquals(right,V2004EpgDisplay.effective(recentlyExpired,wrong,now))
        assertFalse(V1102EpgPolicy.safeForOffer(recentlyExpired,now))
        val tooOld=recentlyExpired.copy(expires=now-901)
        assertTrue(V2004EpgDisplay.effective(tooOld,wrong,now).isEmpty())
    }
    @Test fun conflictDoesNotRelabelWrongDirectAsVerified() {
        val direct=listOf(EpgItem("Falsch","",now-300,now+600))
        assertTrue(V1102EpgPolicy.effective(V1102Guide("conflict"),direct,now).isEmpty())
        assertFalse(V1102EpgPolicy.safeForOffer(V1102Guide("conflict"),now))
    }
}
