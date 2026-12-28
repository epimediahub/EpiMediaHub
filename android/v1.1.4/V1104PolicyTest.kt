package de.epimediahub.app.ui
import de.epimediahub.app.model.*
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
class V1104PolicyTest{
    private fun film(id:String,name:String,year:String="",tmdb:String="")=MediaEntry(id,name,MediaKind.MOVIE,streamUrl="https://example.invalid/$id",year=year,tmdbId=tmdb)
    private fun event(title:String,description:String="")=EpgItem(title,description,1,1000)
    @Test fun exactAliasesQualityAndLanguage()=runBlocking{
        val index=V1104MovieIndex.build(listOf(film("a","DE: Fast Five (2011) HD","2011","1"),film("b","DE: Fast & Furious 5 (2011) UHD","2011","1"),film("c","IT: Fast Five (2011) 4K","2011","1"),film("d","Fast & Furious 6 (2013)","2013","2")))
        assertEquals("b",index.match(event("Fast & Furious 5"),"de").media?.id)
        assertEquals("d",index.match(event("Fast & Furious 6"),"de").media?.id)
        assertNull(index.match(event("Fast & Furious 4"),"de").media)
    }
    @Test fun remakesRemainDistinct()=runBlocking{
        val index=V1104MovieIndex.build(listOf(film("a","King Kong (1933)","1933","1"),film("b","King Kong (2005)","2005","2")))
        assertNull(index.match(event("King Kong"),"de").media)
        assertEquals("b",index.match(event("King Kong (2005)"),"de").media?.id)
    }
    @Test fun variantsRequirePositiveIdentity()=runBlocking{
        val index=V1104MovieIndex.build(listOf(film("a","Alien HD"),film("b","Alien 4K")))
        assertEquals("ambiguous_variants",index.match(event("Alien"),"de").reason)
        val known=V1104MovieIndex.build(listOf(film("a","Alien HD","1979"),film("b","Alien 4K","1979")))
        assertEquals("b",known.match(event("Alien"),"de").media?.id)
    }
    @Test fun rawAndTimeShift(){
        val list=V1100Lineup(listOf(MediaEntry("a","RTL HD",MediaKind.LIVE),MediaEntry("b","RTL RAW",MediaKind.LIVE),
            MediaEntry("c","RTL +1 RAW",MediaKind.LIVE),MediaEntry("d","Rai 1 HD",MediaKind.LIVE)), "p",hideDelayed=true)
        assertEquals(listOf("a","d"),list.channels.map{it.id})
        assertEquals(listOf("a","b"),list.stations.first().streams.map{it.id})
        assertTrue(V1100StationGrouping.isTimeShifted("RTL + 1 VIP"))
        assertFalse(V1100StationGrouping.isTimeShifted("Sky Sport 1 RAW"))
        assertFalse(V1100StationGrouping.isTimeShifted("Rai 1"))
    }
}
