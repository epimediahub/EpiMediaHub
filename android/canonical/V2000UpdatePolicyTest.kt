package de.epimediahub.app.data

import org.junit.Assert.*
import org.junit.Test

class V2000UpdatePolicyTest {
    private val p = V2000UpdatePolicy
    @Test fun versionAndBuildMustBothIncrease() {
        assertTrue(p.eligible("2.0.1",2001,"2.0.0",2000))
        assertFalse(p.eligible("2.0.0",2000,"2.0.0",2000))
        assertFalse(p.eligible("1.1.10",1110,"2.0.0",2000))
        assertFalse(p.eligible("2.0.0",2001,"2.0.0",2000))
        assertThrows(IllegalArgumentException::class.java){p.eligible("2.0.1",1999,"2.0.0",2000)}
        assertThrows(IllegalArgumentException::class.java){p.eligible("2.0.1",0,"2.0.0",2000)}
    }
    @Test fun malformedVersionsRejected() {
        for (s in listOf("2.x.1","v2.0.1","2.0.1-test","2.9999999999.1","2.1","2.0.1.2.3","")) assertNull(p.version(s))
        assertTrue(p.compare("2.10.0","2.9.9")>0)
    }
    @Test fun strictHashAndPublisherUrl() {
        assertTrue(p.validHash("a".repeat(64)))
        for (s in listOf("", "g".repeat(64), "a".repeat(63), "a".repeat(65))) assertFalse(p.validHash(s))
        assertTrue(p.allowedDownload("https://download.epimediahub.com/android/Epi.apk"))
        for (s in listOf("http://download.epimediahub.com/android/Epi.apk","https://download.epimediahub.com.evil.example/android/a.apk","https://download.epimediahub.com@evil.example/android/a.apk","https://download.epimediahub.com:444/android/a.apk","https://download.epimediahub.com/other/a.apk","https://download.epimediahub.com/android/a.zip")) assertFalse(p.allowedDownload(s))
    }
    @Test fun archiveMatchesExactInstalledIdentity() {
        p.verifyArchive("app","2.0.1",2001,"app","2.0.1",2001,2000,setOf("cert"),setOf("cert"))
        for (x in listOf("wrong","empty","extra")) {
            val signers = when(x) {"wrong" -> setOf("other"); "empty" -> emptySet(); else -> setOf("cert","other")}
            assertThrows(IllegalArgumentException::class.java) {
                p.verifyArchive("app","2.0.1",2001,"app","2.0.1",2001,2000,setOf("cert"),signers)
            }
        }
        assertThrows(IllegalArgumentException::class.java){p.verifyArchive("app","2.0.1",2001,"other","2.0.1",2001,2000,setOf("cert"),setOf("cert"))}
        assertThrows(IllegalArgumentException::class.java){p.verifyArchive("app","2.0.1",2001,"app","2.0.0",2000,2000,setOf("cert"),setOf("cert"))}
        assertThrows(IllegalArgumentException::class.java){p.verifyArchive("app","2.0.1",2001,"app","2.0.1",2002,2000,setOf("cert"),setOf("cert"))}
    }
}
