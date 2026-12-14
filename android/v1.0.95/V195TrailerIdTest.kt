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
