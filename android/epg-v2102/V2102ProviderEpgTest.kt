package de.epimediahub.app.ui

import de.epimediahub.app.data.V163Epg
import de.epimediahub.app.model.EpgItem
import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind
import org.junit.Assert.*
import org.junit.Test

class V2102ProviderEpgTest {
    private val now=1_798_411_200L
    private val first=EpgItem("Programma","",now-10600,now+200)
    private val later=EpgItem("Programma","Descrizione",now-10360,now+260)
    private val future=EpgItem("Dopo","",now+260,now+3600)
    private fun item(name:String,id:String="Italia1.it")=MediaEntry("42",name,MediaKind.LIVE,epgId=id)

    @Test fun exactItalianIdentityOnly(){
        assertTrue(V2102ProviderEpg.eligible(item("IT Italia 1 HD")))
        assertTrue(V2102ProviderEpg.eligible(item("Canale 5","Canale5.it")))
        assertTrue(V2102ProviderEpg.eligible(item("Rete 4","Rete4.it")))
        assertFalse(V2102ProviderEpg.eligible(item("Italia 1 +1")))
        assertFalse(V2102ProviderEpg.eligible(item("DE Italia 1")))
        assertFalse(V2102ProviderEpg.eligible(item("Italia 1","")))
        assertFalse(V2102ProviderEpg.eligible(item("Italia 1","rtl.de")))
        assertFalse(V2102ProviderEpg.eligible(item("Italia 1 Extra")))
        assertFalse(V2102ProviderEpg.eligible(item("Italia 1").copy(kind=MediaKind.MOVIE)))
    }
    @Test fun sameTitleDifferentTimesObservedOnRete4(){
        val raw=listOf(first,later,future)
        assertEquals(later,V2102ProviderEpg.current(raw,now))
        assertEquals(future,V2102ProviderEpg.next(raw,now))
        assertNull(V163Epg.current(raw,now))
    }
    @Test fun oneCurrentObservedOnItalia1AndCanale5(){
        val row=EpgItem("Programma","",now-700,now+1700)
        assertEquals(row,V2102ProviderEpg.current(listOf(row,future),now))
    }
    @Test fun genuinelyDifferentTitlesRemainAmbiguous(){
        val raw=listOf(first,later.copy(title="Altro"),future)
        assertNull(V2102ProviderEpg.current(raw,now))
        assertNull(V163Epg.current(raw,now))
    }
    @Test fun neverFutureOrExpiredAsNow(){
        assertNull(V2102ProviderEpg.current(listOf(future,first.copy(end=now)),now))
        assertEquals(future,V2102ProviderEpg.next(listOf(future),now))
    }
    @Test fun conflictDoesNotEraseDirectAuditedRows(){
        val raw=listOf(first,later,future)
        val conflict=V1102Guide("conflict")
        assertSame(raw,V2102ProviderEpg.resolve(conflict,raw,emptyList(),now))
        assertTrue(V2102ProviderEpg.resolve(conflict,emptyList(),raw,now).isEmpty())
        assertTrue(V2102ProviderEpg.resolve(conflict,listOf(future),raw,now).isEmpty())
    }
    @Test fun generalMergeRecoversRawGuideWithoutTrustUpgrade(){
        val raw=listOf(first,later,future)
        val old=mapOf("any-channel" to listOf(future.copy(start=now+1000,end=now+2000),future.copy(start=now+2000,end=now+3000),future.copy(start=now+3000,end=now+4000),future.copy(start=now+4000,end=now+5000)))
        val result=V2102ProviderEpg.merge(old,mapOf("any-channel" to raw),now).getValue("any-channel")
        assertEquals(raw,result)
        assertNull(V163Epg.current(result,now))
        assertEquals(later,V2102ProviderEpg.current(result,now))
        assertEquals(raw,V2102ProviderEpg.merge(mapOf("any-channel" to raw),old,now).getValue("any-channel"))
    }
    @Test fun noFalseFutureDuplicate(){
        val duplicate=later.copy(start=now+100,end=now+260)
        assertEquals(future,V2102ProviderEpg.next(listOf(first,later,duplicate,future),now))
    }
}
