package de.epimediahub.app.data

import org.junit.Assert.*
import org.junit.Test

class V2130RepairEngineTest {
    private var clock=0L
    private var ids=0
    private val events=mutableListOf<V2130RepairEngine.Event>()
    private val engine=V2130RepairEngine({clock},{(++ids).toString()},events::add)
    private val scope=V2130RepairEngine.Scope("test","movie")
    private fun start():V2130RepairEngine.Ticket {
        engine.configure(true,setOf("refresh_vod"))
        assertTrue(engine.detect(scope,"vod"))
        assertFalse(engine.detect(scope,"vod"))
        assertNull(engine.next("other",true,setOf("refresh_vod")))
        assertNull(engine.next("test",false,setOf("refresh_vod")))
        return engine.next("test",true,setOf("refresh_vod"))!!
    }
    @Test fun executionIsNotVerification(){
        val t=start();engine.applied(t,true)
        assertEquals(listOf("detected","started","applied"),events.map{it.stage})
        engine.observation(V2130RepairEngine.Scope("other","movie"),true)
        assertEquals("applied",events.last().stage)
        engine.observation(scope,true)
        assertEquals("verified",events.last().stage)
    }
    @Test fun failedOrTimedOutRepairDoesNotClaimSuccess(){
        val t=start();engine.applied(t,true);clock+=600001;engine.expire()
        assertEquals("unresolved",events.last().stage)
        engine.observation(scope,true)
        assertEquals("recovered",events.last().stage)
    }
    @Test fun cooldownAndFeatureSwitch(){
        val t=start();engine.applied(t,false)
        val next=V2130RepairEngine.Scope("test","series")
        assertTrue(engine.detect(next,"vod"))
        assertNull(engine.next("test",true,setOf("refresh_vod")))
        clock+=19*60_000L
        engine.observation(next,true)
        assertTrue(engine.detect(next,"vod"))
        clock+=60_000L
        assertNotNull(engine.next("test",true,setOf("refresh_vod")))
        engine.configure(false,emptySet())
        assertFalse(engine.detect(scope,"vod"))
    }
}
