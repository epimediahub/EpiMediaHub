package de.epimediahub.app.data

import de.epimediahub.app.ui.V1100SimplePreferences
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.After
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28])
class V2100RemoteTest {
    private val now=1800000000L
    @After fun reset(){V2100RemoteState.clear();V2100Telemetry.configure(null,false)}
    private val context get()=RuntimeEnvironment.getApplication()
    private fun command(id:String="a".repeat(32),action:String="refresh_epg",expires:Long=now+60,params:JSONObject=JSONObject())=
        JSONObject().put("id",id).put("action",action).put("params",params).put("expires",expires)
    @Test fun strictConfigAndCommandAllowlist(){
        assertNotNull(V2100Settings.parse(JSONObject().put("senior",true).put("player_profile","auto")))
        assertNull(V2100Settings.parse(JSONObject().put("senior","true")))
        assertNull(V2100Settings.parse(JSONObject().put("playlist_url","evil")))
        assertNull(V2100Settings.parse(JSONObject().put("player_profile","shell")))
        assertNotNull(V2100Command.parse(command(),now))
        assertNull(V2100Command.parse(command(action="shell"),now))
        assertNull(V2100Command.parse(command(params=JSONObject().put("url","secret")),now))
        assertNull(V2100Command.parse(command(expires=now),now))
        assertNull(V2100Command.parse(command(action="set_player_profile",params=JSONObject().put("profile","fast;rm")),now))
    }
    @Test fun overlayDoesNotDestroyLocalChoices(){
        val token="test-local-preferences"
        V2100RemoteState.bind(token)
        V2100RemoteState.clear()
        V1100SimplePreferences.setEnabled(context,false)
        V1100SimplePreferences.setSmartEnabled(context,false)
        V2100RemoteState.apply(token,1,V2100Settings(senior=true,smartStream=true))
        assertTrue(V1100SimplePreferences.enabled(context))
        assertTrue(V1100SimplePreferences.smartEnabled(context))
        V1100SimplePreferences.setEnabled(context,true)
        V1100SimplePreferences.setSmartEnabled(context,true)
        V2100RemoteState.clear()
        assertFalse(V1100SimplePreferences.enabled(context))
        assertFalse(V1100SimplePreferences.smartEnabled(context))
    }
    @Test fun recoverySuppressesSameRevisionAndNewRevisionWins(){
        val token="test-recovery"
        V2100RemoteState.bind(token)
        V2100RemoteState.apply(token,1,V2100Settings(senior=true))
        V2100RemoteState.markGood()
        V2100RemoteState.apply(token,2,V2100Settings(senior=false))
        assertTrue(V2100RemoteState.restore())
        assertEquals(true,V2100RemoteState.current.senior)
        assertEquals(emptySet<String>(),V2100RemoteState.apply(token,2,V2100Settings(senior=false)))
        assertEquals(true,V2100RemoteState.current.senior)
        assertEquals(setOf("senior"),V2100RemoteState.apply(token,3,V2100Settings(senior=false)))
        assertEquals(false,V2100RemoteState.current.senior)
        V2100RemoteState.bind("different-token")
        assertNull(V2100RemoteState.current.senior)
    }
    @Test fun journalNeverReplaysAndAcknowledgedIdsRemainBlocked(){
        val j=V2100CommandJournal(context)
        val c=V2100Command.parse(command(),now)!!
        assertTrue(j.begin("paired",c,now))
        assertFalse(j.begin("paired",c,now))
        assertTrue(j.finish("paired",c,"success",null,now))
        assertEquals("success",j.completed("paired",now).single().getString("result"))
        j.ack("paired",c.id,now)
        assertTrue(j.completed("paired",now).isEmpty())
        assertFalse(j.begin("paired",c,now))
        assertTrue(j.begin("new",c,now))
        assertFalse(j.finish("paired",c,"success",null,now))
    }
    @Test fun localConsentIndependentAndPairingBound(){
        val c=V2100LocalConsent(context)
        assertFalse(c.allowed("old","remote"))
        assertTrue(c.set("old","remote",true))
        assertTrue(c.allowed("old","remote"))
        assertFalse(c.allowed("old","monitor"))
        assertFalse(c.allowed("new","remote"))
        c.set("new","monitor",true)
        assertFalse(c.allowed("old","remote"))
        assertTrue(c.allowed("new","monitor"))
    }
    @Test fun selfHealIsBoundedToMetadataAndIdleExecutor(){
        val repair=de.epimediahub.app.ui.V2100SelfHeal
        repair.configure("heal-test",false);repair.failure("refresh_epg")
        assertNull(repair.next("heal-test"))
        repair.configure("heal-test",true)
        repair.failure("shell");assertNull(repair.next("heal-test"))
        repair.failure("refresh_vod")
        assertNull(repair.next("other-device"))
        assertEquals("refresh_vod",repair.next("heal-test")?.action)
        repair.failure("refresh_epg")
        assertNull(repair.next("heal-test"))
        repair.configure("heal-test",false)
        repair.configure("heal-test",true)
        repair.failure("refresh_epg")
        assertNull(repair.next("heal-test"))
    }
    @Test fun telemetryIsOptInBoundedAndClosedVocabulary(){
        V2100Telemetry.configure(null,false)
        V2100Telemetry.record("playback_error","unknown")
        assertTrue(V2100Telemetry.next("paired").isEmpty())
        V2100Telemetry.configure("paired",true)
        V2100Telemetry.record("playback_error","decoder")
        V2100Telemetry.record("playback_error","decoder")
        V2100Telemetry.record("playback_error","https://secret")
        assertEquals(2,V2100Telemetry.next("paired").size)
        assertTrue(V2100Telemetry.next("different").isEmpty())
        V2100Telemetry.configure("paired",false)
        assertTrue(V2100Telemetry.next("paired").isEmpty())
    }
}
