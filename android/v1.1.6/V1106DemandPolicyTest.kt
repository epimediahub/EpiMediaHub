package de.epimediahub.app.ui
import org.junit.Assert.*
import org.junit.Test
import de.epimediahub.app.model.*
import kotlinx.coroutines.runBlocking
class V1106DemandPolicyTest {
    private fun film(id:String,name:String,year:String="") =
        MediaEntry(id,name,MediaKind.MOVIE,streamUrl="https://example.invalid/$id",year=year)
    private fun event(title:String,description:String="")=EpgItem(title,description,1,1000)
    @Test fun metadataFreeQualityVariantsAndYearFallback()=runBlocking{
        val index=V1104MovieIndex.build(listOf(film("a","|IT| Alien HD"),film("b","|IT| Alien 4K")))
        assertEquals("b",index.match(event("Alien (1979)"),"IT").media?.id)
        val ambiguous=V1104MovieIndex.build(listOf(film("a","Alien HD"),film("b","Alien HD")))
        assertNull(ambiguous.match(event("Alien"),"DE").media)
        val different=V1104MovieIndex.build(listOf(film("a","Alien HD","1979"),film("b","Alien 4K","2000")))
        assertNull(different.match(event("Alien"),"DE").media)
        assertNull(different.match(event("Alien (1999)"),"DE").media)
    }
    @Test fun guideDescriptionRefreshDoesNotCancelMatch(){
        val e=event("Alien (1979)")
        assertTrue(V1106DemandPolicy.sameProgramme(e.copy(description="Neue Beschreibung"),e))
        assertFalse(V1106DemandPolicy.sameProgramme(e.copy(end=2000),e))
        assertFalse(V1106DemandPolicy.sameProgramme(event("Alien 2"),e))
    }
    @Test fun languageFollowsChannelNotDevice(){
        assertEquals("IT",V1106DemandPolicy.language("IT: Rai 1 HD","DE: Filme","de"))
        assertEquals("DE",V1106DemandPolicy.language("RTL HD","[GER] Filme","it"))
        assertEquals("IT",V1106DemandPolicy.language("Rai 1","[ITA] Cinema","de"))
        assertEquals("DE",V1106DemandPolicy.language("RTL","Filme","de"))
    }
}
