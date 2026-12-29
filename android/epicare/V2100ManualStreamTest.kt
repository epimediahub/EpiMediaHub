package de.epimediahub.app.ui

import org.junit.Test
import org.junit.Assert.*

class V2100ManualStreamTest {
    @Test fun cyclesWithinStationAndKeepsOriginalLast() {
        assertEquals(listOf("c","a","b"),V2100ManualStream.order("b",listOf("a","b","c"),setOf("a","b","c")))
    }
    @Test fun duplicateCrossStationAndBlankExcluded() {
        assertEquals(listOf("b","a"),V2100ManualStream.order("a",listOf("a","b","b","foreign",""),setOf("a","b","")))
    }
    @Test fun boundedAlternatives() {
        val variants=(1..10).map{it.toString()}
        assertEquals(listOf("2","3","4","1"),V2100ManualStream.order("1",variants,variants.toSet()))
    }
    @Test fun noCurrentOrNoAlternativesNeverSwitches() {
        assertTrue(V2100ManualStream.order("missing",listOf("a","b"),setOf("a","b")).isEmpty())
        assertTrue(V2100ManualStream.order("a",listOf("a"),setOf("a")).isEmpty())
    }
    @Test fun explicitSessionOrderAndOriginalNotPunished() {
        val records=mutableListOf<String>()
        val session=V1100StreamSession("station",listOf("a","b","c"),{0L},{_,_->emptyList()},
            {_,id,success,_->if(!success)records.add(id)},manualOrder=listOf("b","c","a"))
        val first=session.pendingAttempt()!!
        assertEquals("b",first.variant)
        assertTrue(session.beginAfterRelease(first,0))
        val next=session.error(first.token)!!.next!!
        assertEquals("c",next.variant)
        assertTrue(session.beginAfterRelease(next,1))
        assertEquals("a",session.error(next.token)!!.next!!.variant)
        assertEquals(listOf("b","c"),records)
    }
}
