package de.epimediahub.app.data

import de.epimediahub.app.model.EpgItem
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.LooperMode

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28])
@LooperMode(LooperMode.Mode.PAUSED)
class V2140EpgWindowTest {
    @Test fun denseFeedRetainsCurrentPerIdRatherThanDroppingEntireFeed() {
        val now=1_800_000_000L
        val ids=(0..664).map{"channel$it"}.toSet()
        val window=V2140EpgWindow(ids,now)
        for(id in ids) for(n in 1..100) {
            val start=now+n*600L
            window.offer(id,EpgItem("Future $n","",start,start+600))
        }
        for(id in ids)window.offer(id,EpgItem("Current","",now-100,now+500))
        val rows=window.rows()
        assertEquals(665,rows.size)
        assertTrue(rows.values.sumOf{it.size}<=50_000)
        assertTrue(rows.values.all{V163Epg.current(it,now)?.title=="Current"})
    }
    @Test fun exactIdsAndExplicitTimeZones() {
        val now=V2113XmlFeed.time("20261228084500 +0100")!!
        val feed="""<tv><programme channel="other" start="20261228080000 +0100" stop="20261228090000 +0100"><title>Wrong</title></programme><programme channel="rtl" start="20261228080000 +0100" stop="20261228090000 +0100"><title>Current</title></programme><programme channel="rtl" start="20261228080000" stop="20261228090000"><title>No timezone</title></programme></tv>"""
        val rows=V2113XmlFeed.parse(feed.byteInputStream(),setOf("rtl"),now){}
        assertEquals(setOf("rtl"),rows.keys)
        assertEquals("Current",V163Epg.current(rows.getValue("rtl"),now)?.title)
        assertEquals(1,rows.getValue("rtl").size)
    }
}
