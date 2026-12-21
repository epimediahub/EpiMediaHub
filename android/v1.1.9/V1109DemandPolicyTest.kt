package de.epimediahub.app.ui
import de.epimediahub.app.model.*
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class V1109DemandPolicyTest{
    private fun movie(id:String,title:String,year:String="",tmdb:String="")=
        MediaEntry(id,title,MediaKind.MOVIE,streamUrl="https://example.invalid/"+id,year=year,tmdbId=tmdb)
    private fun event(title:String)=EpgItem(title,"",1,1000)
    @Test fun foreignRemakeDoesNotBlockCorrectLanguage()=runBlocking{
        val index=V1104MovieIndex.build(listOf(movie("a","DE: King Kong HD","2005","11"),movie("b","IT: King Kong 4K","1933","22")))
        assertEquals("a",index.match(event("King Kong"),"DE").media?.id)
        assertEquals("b",index.match(event("King Kong"),"IT").media?.id)
    }
    @Test fun equalQualityCopiesAreTentative()=runBlocking{
        val index=V1104MovieIndex.build(listOf(movie("a","DE: Alien HD"),movie("b","DE: Alien HD")))
        val result=index.match(event("Alien"),"DE")
        assertNotNull(result.media)
        assertEquals("match_candidate",result.reason)
    }
    @Test fun conflictingKnownRemakesStillBlocked()=runBlocking{
        val index=V1104MovieIndex.build(listOf(movie("a","DE: King Kong HD","2005","11"),movie("b","DE: King Kong 4K","1933","22")))
        assertNull(index.match(event("King Kong"),"DE").media)
        assertEquals("a",index.match(event("King Kong (2005)"),"DE").media?.id)
    }
}
