package de.epimediahub.app.ui
import org.junit.Assert.*
import org.junit.Test
class V1106DemandPolicyTest {
    @Test fun languageFollowsChannelNotDevice(){
        assertEquals("IT",V1106DemandPolicy.language("IT: Rai 1 HD","DE: Filme","de"))
        assertEquals("DE",V1106DemandPolicy.language("RTL HD","[GER] Filme","it"))
        assertEquals("IT",V1106DemandPolicy.language("Rai 1","[ITA] Cinema","de"))
        assertEquals("DE",V1106DemandPolicy.language("RTL","Filme","de"))
    }
}
