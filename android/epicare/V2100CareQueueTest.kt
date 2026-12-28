package de.epimediahub.app.data

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28])
class V2100CareQueueTest {
    private val now=1800000000L
    private fun queue()=V2100CareQueue(RuntimeEnvironment.getApplication()).also{it.clear()}
    private fun report(id:String)=JSONObject().put("id",id).put("issue","no_audio").put("confirmed",true).put("diagnostic",JSONObject())
    @Test fun noDuplicatesAndPersistentUntilAck() {
        val q=queue()
        assertTrue(q.add("paired",now,report("one")))
        assertTrue(q.add("paired",now,report("one")))
        assertEquals(1,V2100CareQueue(RuntimeEnvironment.getApplication()).pending("paired",now).size)
        q.delivered("paired",now,"one")
        assertTrue(q.pending("paired",now).isEmpty())
    }
    @Test fun rePairAndLateAckDoNotLeakOrEraseNewReports() {
        val q=queue()
        assertTrue(q.add("old",now,report("one")))
        assertTrue(q.pending("new",now).isEmpty())
        assertTrue(q.add("new",now,report("two")))
        q.delivered("old",now,"one")
        assertEquals("two",q.pending("new",now).single().getString("id"))
    }
    @Test fun expiresAndBoundsQueue() {
        val q=queue()
        repeat(12){assertTrue(q.add("paired",now,report("id"+it)))}
        assertFalse(q.add("paired",now,report("extra")))
        assertTrue(q.pending("paired",now+86401).isEmpty())
    }
}
