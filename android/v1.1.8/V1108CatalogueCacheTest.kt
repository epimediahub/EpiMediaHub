package de.epimediahub.app.ui
import org.junit.Assert.*
import org.junit.Test
import de.epimediahub.app.model.*
class V1108CatalogueCacheTest{
    @Test fun dailyRefresh(){
        val t=1_000_000L
        assertTrue(V1108CatalogueCache.refreshDue(0,t))
        assertFalse(V1108CatalogueCache.refreshDue(t,t+86_399_999L))
        assertTrue(V1108CatalogueCache.refreshDue(t,t+86_400_000L))
        assertTrue(V1108CatalogueCache.refreshDue(t,t-1))
    }
    @Test fun changedCredentialsInvalidate(){
        val p=PlaylistProfile("p","A","",PlaylistType.XTREAM,server="https://example.invalid",username="u",password="secret")
        assertEquals(V1108CatalogueCache.identity(p),V1108CatalogueCache.identity(p.copy(name="B")))
        assertNotEquals(V1108CatalogueCache.identity(p),V1108CatalogueCache.identity(p.copy(password="new")))
        assertNotEquals(V1108CatalogueCache.identity(p),V1108CatalogueCache.identity(p.copy(id="other")))
        assertFalse(V1108CatalogueCache.identity(p).contains("secret"))
    }
}
