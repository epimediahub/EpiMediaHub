package de.epimediahub.app.ui

import org.junit.Assert.*
import org.junit.Test

class V1100ModeTest {
    @Test fun dashboardOverridesAreReversibleAndIgnoreLateResponses() {
        val start = V1100Mode(false)
        val forced = start.receive("on", 10)
        assertTrue(forced.enabled)
        assertEquals(forced, forced.receive("off", 9))
        assertEquals(forced, forced.receive("off", 10))
        assertEquals(forced, forced.receive("unknown", 12))
        assertFalse(forced.receive("local", 11).enabled)
        val off = V1100Mode(true).receive("off", 1)
        assertFalse(off.enabled)
        assertTrue(off.receive("local", 2).enabled)
        assertFalse(off.receive("local", 2).managed)
    }
}
