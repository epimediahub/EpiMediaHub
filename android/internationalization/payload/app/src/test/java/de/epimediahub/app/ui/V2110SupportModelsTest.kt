package de.epimediahub.app.ui

import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28])
class V2110SupportModelsTest {
    @Test fun wrongLanguageUsesStructuredCodesAndExplicitContext() {
        val subject=V2110CareSubject("episode","Example series","Test",2,4)
        val details=subject.context("single",true,"wrong_language","it","pl")
        assertEquals("it",details.getString("expected"))
        assertEquals("pl",details.getString("actual"))
        assertEquals(2,details.getInt("season"))
        assertEquals(4,details.getInt("episode"))
        val privateDetails=subject.context("single",false,"wrong_language","it","pl")
        assertFalse(privateDetails.has("title"))
        assertFalse(privateDetails.has("playlist"))
        assertFalse(privateDetails.has("episode"))
    }
    @Test fun neverCollectAdultTitlesOrStreamCredentials() {
        val entry=MediaEntry("1","Private title",MediaKind.MOVIE,adult=true,streamUrl="https://example.invalid/password")
        val c=V2110CareSubject.of(entry,"token=private")
        assertEquals("",c.title)
        assertEquals("",c.playlist)
        assertFalse(c.context("single",true,"vod_unavailable").toString().contains("password"))
    }
    @Test fun historyKeepsOriginalTitleAndQuestionCode() {
        val data=JSONObject().put("id","a".repeat(32)).put("state","question").put("issue","wrong_language")
            .put("context",JSONObject().put("kind","movie").put("title","Original title").put("scope","single"))
            .put("question",JSONObject().put("id","b".repeat(32)).put("template","other_title"))
        val c=V2110Case.parse(data)!!
        assertEquals("Original title",c.title)
        assertEquals("b".repeat(32),c.questionId)
        assertEquals("question",c.state)
    }
    @Test fun onlyExactAvailableAudioLanguageMatches() {
        assertEquals("it",v2110AudioCode("ita"))
        assertEquals("pl",v2110AudioCode("pl-PL"))
        assertEquals("tr",v2110AudioCode("tur"))
    }
}
