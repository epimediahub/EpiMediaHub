package de.epimediahub.app.ui

import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind
import org.junit.Assert.*
import org.junit.Test

class V2007SmartStreamGroupingTest {
    private fun ch(id:String, name:String, profile:String="4k") =
        MediaEntry(id,name,MediaKind.LIVE,sourceProfileId=profile)

    @Test fun photographedPlaylistGroupsExactAliasesAndUsesVipRepresentative() {
        val raw=listOf(
            ch("rtl","DE: RTL FHD"), ch("rtl-v","DE: RTL (VIP)"),
            ch("rtl2","DE: RTL 2 FHD"),ch("rtl2-v","DE: RTL ZWEI HD (VIP)"),
            ch("pro7","DE: Pro 7 HD"),ch("pro7-plus","DE: Pro 7 FHD+"),
            ch("sat-em","DE: Sat 1 Emotions HD"),ch("sat-em-v","DE: SAT.1 emotions (VIP)"),
            ch("sat-gold","DE: SAT.1 GOLD HD"),
            ch("maxx-v","DE: PRO7 MAXX (VIP)"),ch("maxx","DE: PRO 7 MAXX FHD"),
            ch("kabel","DE: kabel 1 FHD"),ch("class","DE: Kabel 1 Classics HD"),
            ch("class-v","DE: Kabel Eins CLASSICS (VIP)"),
            ch("tele","DE: TELE 5 TV"),ch("tele-v","DE: TELE 5 (VIP)")
        )
        val book=V1100Lineup(raw,"4k",hideDelayed=true)
        assertEquals(listOf("rtl-v","rtl2-v","pro7","sat-em-v","sat-gold","maxx-v","kabel","class-v","tele-v"),book.channels.map{it.id})
        assertEquals(raw.size,book.stations.sumOf{it.streams.size})
        assertEquals(book.position("rtl"),book.position("rtl-v"))
        assertEquals(book.position("pro7"),book.position("pro7-plus"))
        assertEquals("rtl2-v",book.step("rtl",1)?.first?.id)
        assertEquals("RTL",V1100StationGrouping.displayName("RTL FHD+"))
        assertEquals("RTL +1",V1100StationGrouping.displayName("RTL +1 FHD+"))
    }

    @Test fun exactIdentityDoesNotCollapseDifferentChannelsCountriesOrRegions() {
        val entries=listOf(
            ch("rtl","DE: RTL (VIP)"),ch("rtl2","DE: RTL 2 FHD"),ch("up","DE: RTLup HD"),
            ch("crime","DE: RTL Crime HD"),ch("plus","DE: RTL +1 FHD+"),
            ch("zdf","DE: ZDF HD"),ch("neo","DE: ZDFneo HD"),
            ch("wdr1","DE: WDR Köln HD"),ch("wdr2","DE: WDR Bonn HD"),
            ch("sky1","DE: Sky Sport 1 FHD"),ch("sky2","DE: Sky Sport 2 FHD"),
            ch("it","IT: RTL HD"),ch("at","AT: RTL HD"),ch("foreign","DE: RTL VIP","different"),
            ch("unknown1","DE: X-Y HD"),ch("unknown2","DE: XY HD")
        )
        val smart=V1100Lineup(entries,"4k",hideDelayed=true)
        assertEquals(entries.size-2,smart.stations.size)
        assertEquals(-1,smart.position("foreign"))
        assertEquals(-1,smart.position("plus"))
        assertNotEquals(smart.position("rtl"),smart.position("it"))
        assertNotEquals(smart.position("rtl"),smart.position("rtl2"))
        val manual=V1100Lineup(entries,"4k")
        assertNotEquals(manual.position("rtl"),manual.position("plus"))
    }

    @Test fun vipTagMustBeVariantMetadata() {
        assertTrue(V1100StationGrouping.isVip("DE: RTL HD (VIP)"))
        assertTrue(V1100StationGrouping.isVip("[VIP] DE: RTL FHD"))
        assertTrue(V1100StationGrouping.isVip("DE: RTL VIP RAW"))
        assertFalse(V1100StationGrouping.isVip("DE: VIP TV HD"))
        assertFalse(V1100StationGrouping.isVip("DE: RTL WIP"))
        assertFalse(V1100StationGrouping.isVip("DE: RTL VIPER FHD"))
    }

    @Test fun vipWinsEvenOverPreviouslyStableButWrongStream() {
        val now=100000L
        val station="4k:de: rtl"
        var stable=V1100StreamHealth.successful(null,station,"fhd",now)
        repeat(10){stable=V1100StreamHealth.successful(stable,station,"fhd",now)}
        assertEquals(listOf("vip","fhd"),V1100StreamHealth.rank(station,listOf("fhd","vip"),listOf(stable),now,setOf("vip")))
        val session=V1100StreamSession(station,listOf("fhd","vip"),{now},{_,_->listOf(stable)},{_,_,_,_->},setOf("vip"))
        val first=session.pendingAttempt()!!
        assertEquals("vip",first.variant)
        assertTrue(session.beginAfterRelease(first,0))
        assertEquals("fhd",session.error(first.token)?.next?.variant)
    }

    @Test fun failedVipYieldsDuringCooldownThenReturnsToDefault() {
        val now=100000L
        val station="4k:de: rtl"
        val vip=V1100StreamHealth.failed(null,station,"vip",now)
        val variants=listOf("vip","fhd","hd")
        assertEquals(listOf("fhd","hd","vip"),V1100StreamHealth.rank(station,variants,listOf(vip),now,setOf("vip")))
        assertEquals("vip",V1100StreamHealth.rank(station,variants,listOf(vip),vip.retryAfter,setOf("vip")).first())
        assertEquals(variants,V1100StreamHealth.rank(station,variants,emptyList(),now))
    }

    @Test fun playlistWithoutVipRetainsOriginalOrder() {
        val book=V1100Lineup(listOf(ch("a","DE: RTL FHD"),ch("b","DE: RTL RAW")),"4k")
        assertEquals(listOf("a","b"),book.stations.single().streams.map{it.id})
        assertEquals("a",book.channels.single().id)
    }

    @Test fun scopeAndAliasesRemainIndependentFromOtherCountries() {
        assertEquals(V1100StationGrouping.identity("DE: Pro 7 MAXX HD"),V1100StationGrouping.identity("[DE] ProSieben MAXX (VIP)"))
        assertNotEquals(V1100StationGrouping.identity("DE: Sky Cinema Premieren HD"),V1100StationGrouping.identity("IT: Sky Cinema Premiere VIP"))
        assertNotEquals(V1100StationGrouping.identity("Sky Cinema Premieren HD"),V1100StationGrouping.identity("DE: Sky Cinema Premiere VIP"))
        assertNotEquals(V1100StationGrouping.identity("DE: Kabel 1 FHD"),V1100StationGrouping.identity("DE: Kabel 1 Classics HD"))
    }
}
