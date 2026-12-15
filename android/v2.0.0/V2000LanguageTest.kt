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
}
