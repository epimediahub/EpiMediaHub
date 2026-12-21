package de.epimediahub.app.ui

import de.epimediahub.app.model.*
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class V2000LanguageTest {
    @Test fun bareStationOverridesDevice(){
        assertEquals("DE",V2000Language.resolve("DE Sky Cinema","IT Movies","it").code)
        assertEquals("Sender",V2000Language.resolve("DE Sky Cinema","","it").source)
        assertEquals("IT",V2000Language.resolve("Rai 1","IT Cinema","de").code)
        assertEquals("DE",V2000Language.resolve("DE: Sky Cinema","","it").code)
        assertEquals("DE",V2000Language.resolve("(DE-) Sky Cinema","","it").code)
        assertEquals("EN",V2000Language.resolve("GB Cinema","","it").code)
        assertEquals("IT",V2000Language.resolve("DEMO TV","","it").code)
    }
    @Test fun explicitCorrectLanguageWinsWithoutAllowingForeign(){
        assertTrue(V2000Language.offerPriority("DE","DE",false)>V2000Language.offerPriority(null,"DE",false))
        assertEquals(-1,V2000Language.offerPriority("IT","DE",false))
        assertTrue(V2000Language.offerPriority(null,"DE",false)>V2000Language.offerPriority("DE","DE",true))
    }
    @Test fun efeExampleUsesCorrectLanguage()=runBlocking{
        val language=V1106DemandPolicy.language("DE Sky Cinema","","it")
        val rows=listOf(
            MediaEntry("de","(DE-) Scary Movie 3 - 2003",MediaKind.MOVIE,streamUrl="https://example.invalid/de"),
            MediaEntry("it","(IT-) Scary Movie 3 - 2003",MediaKind.MOVIE,streamUrl="https://example.invalid/it"))
        val index=V1104MovieIndex.build(rows)
        assertEquals("de",index.match(EpgItem("Scary Movie 3","",1,1000),language).media?.id)
        assertNull(index.match(EpgItem("Scary Movie 4","",1,1000),language).media)
    }
    @Test fun foreignExactYearDoesNotEliminateGermanUnknownYear()=runBlocking{
        val rows=listOf(
            MediaEntry("de","(DE-) King Kong",MediaKind.MOVIE,streamUrl="https://example.invalid/de"),
            MediaEntry("it","(IT-) King Kong - 2005",MediaKind.MOVIE,streamUrl="https://example.invalid/it"))
        val result=V1104MovieIndex.build(rows).match(EpgItem("King Kong (2005)","",1,1000),"DE")
        assertEquals("de",result.media?.id)
        assertEquals("match_candidate",result.reason)
    }
    @Test fun titleNumbersAreNotReleaseYears()=runBlocking{
        assertEquals("blade runner 2049",V1104MovieIndex.key("DE: Blade Runner 2049 - 2017 UHD"))
        assertEquals("1917",V1104MovieIndex.key("(DE-) 1917 - 2019"))
        assertEquals("alien",V1104MovieIndex.keyWithYear("Alien 1979 HD","1979"))
        assertEquals("scary movie 3",V1104MovieIndex.key("(DE-) Scary Movie 3 - 2003"))
        val rows=listOf(MediaEntry("a","Blade Runner 2049 - 2017",MediaKind.MOVIE,streamUrl="https://example.invalid/a"))
        val index=V1104MovieIndex.build(rows)
        assertEquals("a",index.match(EpgItem("Blade Runner 2049","",1,1000),"DE").media?.id)
        assertNull(index.match(EpgItem("Blade Runner","",1,1000),"DE").media)
    }
    @Test fun categoryAndEventHints(){
        assertEquals("DE",V2000Language.mediaLanguage("Alien","DE Filme"))
        assertEquals("IT",V2000Language.mediaLanguage("IT: Alien","DE Filme"))
        assertEquals("DE",V1108DemandPolicy.eventLanguage("Film: (DE-) Alien"))
        assertEquals("alien",V1108DemandPolicy.eventKey(EpgItem("Film: Alien 1979","Jahr: 1979",1,1000)))
    }
}
