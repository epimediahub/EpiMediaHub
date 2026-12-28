package de.epimediahub.app.ui

import org.junit.Assert.*
import org.junit.Test

class V1100StreamHealthTest {
    private val now = 1_000_000L
    @Test fun noHistoryPreservesPlaylistOrder() {
        assertEquals(listOf("a", "b", "c"), V1100StreamHealth.rank("DE:RTL",
            listOf("a", "b", "a", "", "c"), emptyList(), now))
    }
    @Test fun stableAlternativeWinsAndCoolingIsNotRemoved() {
        val station = "DE:RTL"
        val a = V1100StreamHealth.failed(null, station, "a", now)
        val b = V1100StreamHealth.successful(null, station, "b", now)
        assertEquals(listOf("b", "c", "a"), V1100StreamHealth.rank(station,
            listOf("a", "b", "c"), listOf(a,b), now))
        assertEquals(listOf("a"), V1100StreamHealth.rank(station,listOf("a"),listOf(a),now))
    }
    @Test fun staleOrDifferentStationRecordsCannotInfluenceSelection() {
        val a = V1100StreamHealth.failed(null, "IT:RTL", "a", now)
        val b = V1100StreamHealth.successful(null, "DE:RTL", "b", now)
        assertEquals(listOf("a","b"), V1100StreamHealth.rank("DE:RTL",listOf("a","b"),listOf(a,b),
            now + V1100StreamHealth.STALE_MS + 1))
        assertEquals(listOf("a","b"), V1100StreamHealth.rank("DE:RTL",listOf("a","b"),listOf(a),now))
    }
    @Test fun recoveryClearsCooldownAndFailurePenalty() {
        val station = "DE:RTL"
        val failed = V1100StreamHealth.failed(null,station,"a",now)
        val good = V1100StreamHealth.successful(failed,station,"a",now + 1000)
        assertEquals(0,good.streak)
        assertEquals(0,good.failures)
        assertEquals(0L,good.retryAfter)
        assertEquals(1,good.successes)
    }
    @Test fun cooldownIsBoundedAndClockRollbackIgnored() {
        var r = V1100StreamHealth.failed(null,"DE:RTL","a",now)
        repeat(30) { r = V1100StreamHealth.failed(r,"DE:RTL","a",now) }
        assertEquals(20,r.failures)
        assertEquals(6,r.streak)
        assertEquals(600_000L,r.retryAfter-now)
        assertEquals(listOf("a","b"), V1100StreamHealth.rank("DE:RTL",listOf("a","b"),listOf(r),now-1))
    }
}
