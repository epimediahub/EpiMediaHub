package de.epimediahub.app.ui
import org.junit.Assert.*
import org.junit.Test
import de.epimediahub.app.model.*
import kotlinx.coroutines.runBlocking

class V1108DemandPolicyTest {
    @Test fun activeIndexIsReusedAcrossZaps(){
        assertTrue(V1108DemandPolicy.reuse(true,0,100,100_000))
        assertTrue(V1108DemandPolicy.reuse(false,50_000,100,600_000))
        assertFalse(V1108DemandPolicy.reuse(false,50_000,100,650_000))
    }
    @Test fun failedIndexRetriesWithoutRequestFlood(){
        assertTrue(V1108DemandPolicy.reuse(false,0,100,10_000))
        assertFalse(V1108DemandPolicy.reuse(false,0,100,16_000))
    }
    @Test fun broadcastLabelsMatchWithoutCollapsingSequels()=runBlocking{
        val rows=listOf(
            MediaEntry("a","DE: Alien (1979) HD",MediaKind.MOVIE,streamUrl="https://example.invalid/a",year="1979"),
            MediaEntry("b","DE: Alien 2 (1986)",MediaKind.MOVIE,streamUrl="https://example.invalid/b",year="1986"))
        val index=V1104MovieIndex.build(rows)
        assertEquals("a",index.match(EpgItem("Spielfilm: Alien (1979)","",1,1000),"DE").media?.id)
        assertEquals("b",index.match(EpgItem("Film: Alien 2","",1,1000),"DE").media?.id)
        assertNull(index.match(EpgItem("Film: Alien 3","",1,1000),"DE").media)
    }
}
