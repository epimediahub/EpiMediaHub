package de.epimediahub.app.data
import org.junit.Assert.*
import org.junit.Test

class V2000ResourcePolicyTest {
    @Test fun smallHeapAndLowRamAlwaysBounded() {
        for (heap in listOf(16,32,64,96,128,256,512)) {
            val b = V2000ResourcePolicy.budget(heap,true)
            assertTrue(b.constrained)
            assertTrue(b.memoryBytes in 2*1024*1024..16*1024*1024)
            assertEquals(64L*1024*1024,b.diskBytes)
        }
    }
    @Test fun normalHeapBudgetCapped() {
        assertTrue(V2000ResourcePolicy.budget(128,false).constrained)
        assertEquals(16*1024*1024,V2000ResourcePolicy.budget(129,false).memoryBytes)
        assertEquals(48*1024*1024,V2000ResourcePolicy.budget(1024,false).memoryBytes)
        assertEquals(128L*1024*1024,V2000ResourcePolicy.budget(256,false).diskBytes)
    }
    @Test fun noSpeculativeCatalogueBeforeEveryGate() {
        for (bits in 0 until 64) {
            fun flag(n:Int)=bits and (1 shl n)!=0
            assertEquals(bits==62,V2000ResourcePolicy.catalogueAllowed(
                flag(0),flag(1),flag(2),flag(3),flag(4),flag(5)))
        }
    }
}
