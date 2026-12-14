package de.epimediahub.app.ui

import org.junit.Assert.*
import org.junit.Test

class V1100StreamPolicyTest {
    private fun channel(id: String, name: String, profile: String = "DE") =
        V1100StationGrouping.Variant(profile, id, name)

    @Test fun groupingKeepsOrderRegionsAndProviders() {
        val groups = V1100StationGrouping.groups(listOf(
            channel("1", "Das Erste UHD"), channel("2", "Das Erste FHD"),
            channel("3", "ZDF HD"), channel("4", "Das Erste SD"),
            channel("5", "RTL HD"), channel("6", "RTL +1 HD"),
            channel("7", "WDR Köln HD"), channel("8", "WDR Bonn HD"),
            channel("1", "Das Erste HD", "IT")
        ))
        assertEquals(listOf("Das Erste", "ZDF", "RTL", "RTL +1", "WDR Köln", "WDR Bonn", "Das Erste"),
            groups.map { it.name })
        assertEquals(listOf("1", "2", "4"), groups.first().variants.map { it.id })
        assertNotEquals(groups.first().key, groups.last().key)
    }

    @Test fun suffixesDoNotStripStationNumbers() {
        assertEquals("Sky Sport 1", V1100StationGrouping.displayName("Sky Sport 1 FHD 50 fps"))
        assertEquals("Rai 2", V1100StationGrouping.displayName("Rai 2 [HD]"))
        assertEquals("RTL +1", V1100StationGrouping.displayName("RTL +1 HD"))
    }

    @Test fun startupTimeoutAndExhaustionAreBounded() {
        val p = V1100Failover(listOf("a", "b", "b", "c"))
        p.begin("a", 0)
        assertNull(p.tick(3999))
        val first = p.tick(4000)!!
        assertEquals("b", first.next)
        assertEquals(V1100Failover.Reason.START_TIMEOUT, first.reason)
        assertNull(p.playerError())
        p.begin("b", 4100)
        assertEquals("c", p.playerError()!!.next)
        p.begin("c", 4200)
        assertNull(p.playerError()!!.next)
        assertNull(p.tick(100000))
    }

    @Test fun repeatedRebufferingTriggersFailover() {
        val p = V1100Failover(listOf("a", "b"))
        p.begin("a", 0)
        p.renderedFrame(100)
        p.buffering(true, 1000)
        p.buffering(false, 1200)
        p.buffering(true, 2000)
        p.buffering(false, 2200)
        p.buffering(true, 3000)
        assertEquals(V1100Failover.Reason.BUFFERING, p.tick(3000)!!.reason)
    }

    @Test fun frameProgressAndTransitionGrace() {
        val p = V1100Failover(listOf("a", "b"))
        p.begin("a", 0)
        p.renderedFrame(200)
        p.suspendMonitoring()
        assertNull(p.tick(10000))
        p.resumeMonitoring(10000)
        assertNull(p.tick(12999))
        p.renderedFrame(13000)
        assertNull(p.tick(15999))
        assertEquals(V1100Failover.Reason.STALL, p.tick(16000)!!.reason)
    }

    @Test fun frameDropsNeedThreeBadWindows() {
        val p = V1100Failover(listOf("a", "b"))
        p.begin("a", 0)
        p.renderedFrame(100)
        assertNull(p.frameWindow(25, 0, 1000))
        assertNull(p.frameWindow(80, 20, 2000))
        assertNull(p.frameWindow(100, 0, 3000))
        assertNull(p.frameWindow(80, 20, 4000))
        assertNull(p.frameWindow(80, 20, 5000))
        assertEquals(V1100Failover.Reason.FRAME_DROPS, p.frameWindow(80, 20, 6000)!!.reason)
    }

    @Test fun taggedFormatsDoNotEraseRegionLanguageAndChannelNumber() {
        assertEquals("DE: WDR Köln", V1100StationGrouping.displayName("DE: WDR Köln Full HD HEVC"))
        assertEquals("IT: Sky 2", V1100StationGrouping.displayName("[FHD] IT: Sky 2 (1080p50)"))
        assertEquals("RTL +1", V1100StationGrouping.displayName("RTL +1 | HD H.265"))
        assertEquals("ZDF", V1100StationGrouping.displayName("|UHD| ZDF (50 fps)"))
        assertEquals("Sky Sport 1", V1100StationGrouping.displayName("Sky Sport 1 [HD] [Backup]"))
    }

    @Test fun isolatedBufferingOverLongIntervalsDoesNotCauseFailover() {
        val p = V1100Failover(listOf("a", "b"))
        p.begin("a", 0)
        p.renderedFrame(100)
        for (now in listOf(1000L, 17000L, 33000L)) {
            p.buffering(true, now)
            p.buffering(false, now + 250)
            p.renderedFrame(now + 300)
            assertNull(p.tick(now + 500))
        }
    }
}
