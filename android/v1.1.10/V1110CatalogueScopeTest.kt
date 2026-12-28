package de.epimediahub.app.ui

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import de.epimediahub.app.model.*
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import kotlinx.coroutines.runBlocking

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28])
class V1110CatalogueScopeTest {
    private fun profile(id:String)=PlaylistProfile(id,id,"",PlaylistType.XTREAM,
        server="https://example.invalid",username=id,password="test")
    private fun movie(p:PlaylistProfile,id:String,title:String)=MediaEntry(id,title,MediaKind.MOVIE,
        streamUrl="https://example.invalid/"+id,sourceProfileId=p.id)

    @Test fun activeFirstButEveryConfiguredPlaylistRemains(){
        val a=profile("4K");val b=profile("THE BEST");val c=profile("EFE")
        assertEquals(listOf(b,a,c),V1110CatalogueScope.ordered(listOf(a,b,c),b))
        assertEquals(listOf(c,a,b),V1110CatalogueScope.ordered(listOf(a,b,c),c))
        assertEquals(listOf(a,b,c),V1110CatalogueScope.ordered(listOf(a,b,c),null))
        assertEquals(listOf(a,c),V1110CatalogueScope.ordered(listOf(a,c),b))
    }
    @Test fun allCachesRemainIndependentAndCrossPlaylistTitleIsFindable()=runBlocking{
        val context=ApplicationProvider.getApplicationContext<Context>()
        val cache=V1108CatalogueCache(context)
        val a=profile("cache-a");val b=profile("cache-b");val c=profile("cache-c")
        cache.replace(a,MediaKind.MOVIE,listOf(movie(a,"same","Alien")),emptyMap()){}
        cache.replace(b,MediaKind.MOVIE,listOf(movie(b,"same","(DE-) Scary Movie 3 - 2003")),emptyMap()){}
        cache.replace(c,MediaKind.MOVIE,listOf(movie(c,"same","The Matrix")),emptyMap()){}
        assertEquals(1,cache.count(a,MediaKind.MOVIE))
        assertEquals(1,cache.count(b,MediaKind.MOVIE))
        assertEquals(1,cache.count(c,MediaKind.MOVIE))
        val sources=V1110CatalogueScope.ordered(listOf(a,b,c),a)
        val title=V1108DemandPolicy.eventKey("Scary Movie 3")
        val match=sources.firstNotNullOfOrNull{p->cache.find(p,MediaKind.MOVIE,title)?.singleOrNull()}
        assertEquals(b.id,match?.sourceProfileId)
        assertEquals("same",match?.id)
        assertEquals(emptyList<MediaEntry>(),cache.find(a,MediaKind.MOVIE,title))
        assertNull(cache.find(a,MediaKind.SERIES,title))
        val updated=cache.updated(b,MediaKind.MOVIE)
        assertTrue(updated>0L)
        assertEquals(0,cache.replace(b,MediaKind.MOVIE,emptyList(),emptyMap()){})
        assertEquals(updated,cache.updated(b,MediaKind.MOVIE))
        assertEquals(b.id,cache.find(b,MediaKind.MOVIE,title)?.single()?.sourceProfileId)
        assertEquals(1,cache.count(c,MediaKind.MOVIE))
    }
    @Test fun failedImportDoesNotEraseOtherOrPreviousCatalogue(){
        val cache=V1108CatalogueCache(ApplicationProvider.getApplicationContext<Context>())
        val a=profile("rollback-a");val b=profile("rollback-b")
        cache.replace(a,MediaKind.MOVIE,listOf(movie(a,"1","Alien")),emptyMap()){}
        cache.replace(b,MediaKind.MOVIE,listOf(movie(b,"2","The Matrix")),emptyMap()){}
        var checks=0
        try{
            cache.replace(a,MediaKind.MOVIE,listOf(movie(a,"3","Other")),emptyMap()){
                if(++checks>=2)throw IllegalStateException("simulated failure")
            }
            fail("Expected failure")
        }catch(_:IllegalStateException){}
        assertEquals("1",cache.find(a,MediaKind.MOVIE,V1104MovieIndex.key("Alien"))?.single()?.id)
        assertEquals("2",cache.find(b,MediaKind.MOVIE,V1104MovieIndex.key("The Matrix"))?.single()?.id)
    }
}
