package de.epimediahub.app.ui

import org.junit.Assert.*
import org.junit.Test

class V2110EpgTest {
    @Test fun italianNetworkNamesRetainStationAndCountry() {
        for (name in listOf("Italia 1","IT Italia 1","Canale 5","Rete 4")) {
            val cleaned=V2004EpgIdentity.clean(name)
            assertEquals("IT",cleaned.country)
            assertTrue(cleaned.label.any { it.isLetter() })
            assertTrue(V2004EpgIdentity.queries(name,"").all { it.country=="IT" })
        }
        assertEquals("Italia 1",V2004EpgIdentity.clean("Italia 1").label)
    }
    @Test fun shiftedItalianStationsAreNotMatchedToMainSchedule() {
        assertTrue(V2004EpgIdentity.queries("IT Canale 5 +1","").isEmpty())
    }
}
