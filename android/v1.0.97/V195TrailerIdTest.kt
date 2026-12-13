package de.epimediahub.app.ui

import org.junit.Assert.*
import org.junit.Test

class V195TrailerIdTest {
    private val id = "Abcdef_12-3"
    @Test fun acceptsOnlyKnownVideoFormats() {
        assertEquals(id, V195TrailerId.from(id))
        assertEquals(id, V195TrailerId.from("https://www.youtube.com/watch?v=" + id + "&t=3"))
        assertEquals(id, V195TrailerId.from("https://youtu.be/" + id))
        assertEquals(id, V195TrailerId.from("https://www.youtube.com/embed/" + id))
    }
    @Test fun rejectsUnknownHostsAndUnsafeIds() {
        assertNull(V195TrailerId.from("https://youtube.com.evil.example/watch?v=" + id))
        assertNull(V195TrailerId.from("https://youtube.com@evil.example/watch?v=" + id))
        assertNull(V195TrailerId.from("javascript:alert(1)"))
        assertNull(V195TrailerId.from("https://www.youtube.com/watch?v=short"))
        assertNull(V195TrailerId.from("https://www.youtube.com/playlist?list=" + id))
    }
}

class V197LayoutTest {
    @Test fun fullWidthShelfHasSpaceForCompletePoster() {
        for (height in listOf(300, 360, 419, 420, 480, 540, 720)) {
            val preview = V197Layout.previewHeight(height)
            val poster = V197Layout.posterHeight(height)
            assertTrue(preview + poster + 104 <= height)
            assertTrue(poster >= 100)
            assertTrue(preview < 200 || preview == 200)
        }
    }
    @Test fun embeddedPlayerOnlyReceivesFullHeightOnLargerScreens() {
        assertTrue(V197Layout.previewHeight(419) < 200)
        assertEquals(200, V197Layout.previewHeight(420))
        assertEquals(200, V197Layout.previewHeight(540))
    }
}
