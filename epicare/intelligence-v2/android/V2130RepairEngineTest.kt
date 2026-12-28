package de.epimediahub.app.data

import org.junit.Assert.*
import org.junit.Test

class V2130RepairEngineTest {
    private var clock=0L
    private var ids=0
    private val events=mutableListOf<V2130RepairEngine.Event>()
    private val engine=V2130RepairEngine({clock},{(++ids).toString()},{events.add(it)})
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
    @Test fun allIdleAdaptersRequireFreshScopedEvidence(){
        val pairs=mapOf("vod" to "refresh_vod","epg" to "refresh_epg","playlist" to "refresh_playlist",
            "network" to "retry_network","memory" to "reduce_cache","vpn" to "vpn_reconnect","configuration" to "restore_good")
        for((problem,action) in pairs){
            engine.clear();events.clear();engine.configure(true,setOf(action))
            assertTrue(engine.detect(scope,problem))
            assertNull(engine.next("test",false,setOf(action)))
            val t=engine.next("test",true,setOf(action))!!
            engine.applied(t,true)
            assertEquals("applied",events.last().stage)
            engine.complete(t.copy(episode="wrong"),true)
            assertEquals("applied",events.last().stage)
            engine.complete(t,true)
            assertEquals("verified",events.last().stage)
        }
    }
    @Test fun existingPlayerTransitionsAreObservedNotCommanded(){
        for((problem,action) in mapOf("stream" to "stream_alternative","decoder" to "player_compatibility")){
            engine.clear();events.clear();engine.configure(true,setOf(action))
            engine.detect(scope,problem)
            assertNull(engine.next("test",true,emptySet()))
            val t=engine.existing(scope,problem)!!
            engine.applied(t,true)
            assertEquals("applied",events.last().stage)
            engine.observation(scope,true)
            assertEquals("verified",events.last().stage)
        }
    }
    @Test fun disabledActionsAndUnrelatedScopesNeverVerify(){
        engine.configure(true,emptySet())
        engine.detect(scope,"vpn")
        assertNull(engine.existing(scope,"vpn"))
        assertNull(engine.next("test",true,setOf("vpn_reconnect")))
        assertEquals("unresolved",events.last().stage)
        engine.observation(V2130RepairEngine.Scope("test","other"),true)
        assertEquals("unresolved",events.last().stage)
        engine.clear()
        engine.observation(scope,true)
        assertEquals("unresolved",events.last().stage)
    }
}
