package de.epimediahub.app.ui

import org.junit.Assert.*
import org.junit.Test

class V1100TunePriorityTest {
    @Test fun rapidManualZappingInvalidatesAllPreviousWork() {
        val p = V1100TunePriority()
        val a = p.manual("ARD")
        val b = p.manual("ZDF")
        val c = p.manual("RTL")
        assertFalse(p.isCurrent(a))
        assertFalse(p.isCurrent(b))
        assertTrue(p.isCurrent(c))
        assertNull(p.failover(a))
        p.rendered(b)
        assertNull(p.sport(c))
    }

    @Test fun manualTunePreemptsSportAndFailover() {
        val p = V1100TunePriority()
        val a = p.manual("ARD")
        p.rendered(a)
        val sport = p.sport(a)!!
        val b = p.manual("ZDF")
        assertFalse(p.isCurrent(sport))
        assertNull(p.failover(sport))
        val fallback = p.failover(b)!!
        assertEquals("ZDF", fallback.station)
        val c = p.manual("RTL")
        assertFalse(p.isCurrent(fallback))
        assertTrue(p.isCurrent(c))
    }

    @Test fun startupFallbackAllowedButSportWaitsForVisibleFrame() {
        val p = V1100TunePriority()
        val a = p.manual("ARD")
        assertNull(p.sport(a))
        val b = p.failover(a)!!
        assertNull(p.sport(b))
        p.rendered(b)
        assertNotNull(p.sport(b))
        p.stop()
        assertFalse(p.isCurrent(b))
    }
}
