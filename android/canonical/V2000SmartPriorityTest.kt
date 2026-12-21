package de.epimediahub.app.ui

import org.junit.Assert.*
import org.junit.Test
import de.epimediahub.app.ui.V1100TunePriority.OptionalWork

class V2000SmartPriorityTest {
    @Test fun startupAndFailoverAlwaysWin() {
        var time=0L
        val p=V1100TunePriority { time }
        val a=p.manual("Sky")
        time=10_000L
        for(w in OptionalWork.values()) assertFalse(p.optional(a,w))
        val b=p.failover(a)!!
        assertFalse(p.optional(a,OptionalWork.SPORT))
        assertFalse(p.optional(b,OptionalWork.SPORT))
        p.rendered(b)
        assertTrue(p.optional(b,OptionalWork.SPORT))
        assertFalse(p.optional(b,OptionalWork.CATALOGUE))
        time+=3_000L
        assertTrue(p.optional(b,OptionalWork.CATALOGUE))
        assertFalse(p.optional(b,OptionalWork.DEMAND))
        time+=4_000L
        assertTrue(p.optional(b,OptionalWork.DEMAND))
    }

    @Test fun manualTuneInvalidatesSameStationAndLateCallbacks() {
        var time=0L
        val p=V1100TunePriority { time }
        val a=p.manual("RTL")
        p.rendered(a)
        time=8_000L
        assertTrue(p.optional(a,OptionalWork.DEMAND))
        val b=p.manual("RTL")
        p.rendered(a)
        p.playback(a,true)
        assertFalse(p.optional(a,OptionalWork.DEMAND))
        assertFalse(p.optional(b,OptionalWork.DEMAND))
        assertNull(p.failover(a))
        p.stop()
        assertFalse(p.hasCurrent())
        assertFalse(p.optional(b,OptionalWork.SPORT))
    }

    @Test fun bufferResetsGraceAndLateFrameDoesNotRestartIt() {
        var time=0L
        val p=V1100TunePriority { time }
        val a=p.manual("Rai")
        p.rendered(a)
        time=8_000
        assertTrue(p.optional(a,OptionalWork.DEMAND))
        assertTrue(p.playback(a,false))
        assertFalse(p.playback(a,false))
        assertFalse(p.optional(a,OptionalWork.SPORT))
        p.rendered(a)
        assertFalse(p.optional(a,OptionalWork.DEMAND))
        time=9_000
        p.playback(a,true)
        time=15_999
        assertFalse(p.optional(a,OptionalWork.DEMAND))
        time=16_000
        assertTrue(p.optional(a,OptionalWork.DEMAND))
    }

    @Test fun sportTrialSuppressesOtherSmartWork() {
        var time=0L
        val p=V1100TunePriority { time }
        val a=p.manual("Sky Sport")
        p.rendered(a)
        time=8_000
        val b=p.sport(a)!!
        p.rendered(b)
        time=20_000
        for(w in OptionalWork.values()) assertFalse(p.optional(b,w,sportBusy=true))
        assertTrue(p.optional(b,OptionalWork.DEMAND,sportBusy=false))
        val c=p.manual("ZDF")
        assertFalse(p.optional(b,OptionalWork.DEMAND))
        assertTrue(p.isCurrent(c))
        assertEquals(3,V1100TunePriority.MAX_SPORT_TRIALS)
    }

    @Test fun backwardClockCannotOpenGate() {
        var time=100L
        val p=V1100TunePriority { time }
        val a=p.manual("ARD")
        p.rendered(a)
        time=99L
        assertFalse(p.optional(a,OptionalWork.SPORT))
    }
}
