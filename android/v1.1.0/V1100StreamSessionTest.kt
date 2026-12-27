package de.epimediahub.app.ui

import org.junit.Assert.*
import org.junit.Test

class V1100StreamSessionTest {
    @Test fun oldCallbacksCannotSwitchNewAttempt() {
        val records = mutableListOf<Pair<String,Boolean>>()
        val s = V1100StreamSession("DE:ZDF",listOf("a","b"),{100L},{_,_->emptyList()},
            {_,variant,stable,_->records.add(variant to stable)})
        val a = s.pendingAttempt()!!
        assertTrue(s.beginAfterRelease(a,0))
        val b = s.error(a.token)!!.next!!
        assertNull(s.error(a.token))
        assertTrue(s.beginAfterRelease(b,200))
        assertNull(s.error(a.token))
        assertEquals(listOf("a" to false),records)
        assertNull(s.error(b.token)!!.next)
        assertNull(s.pendingAttempt())
    }
    @Test fun stableRewardOnceAndPauseDoesNotPoisonHealth() {
        val records = mutableListOf<Pair<String,Boolean>>()
        val s = V1100StreamSession("DE:RTL",listOf("a","b"),{100L},{_,_->emptyList()},
            {_,variant,stable,_->records.add(variant to stable)})
        val a = s.pendingAttempt()!!
        assertTrue(s.beginAfterRelease(a,0))
        for (i in 0..40) s.frame(a.token,i*1000L)
        assertEquals(listOf("a" to true),records)
        s.suspend(a.token)
        assertNull(s.error(a.token))
        assertNull(s.tick(a.token,100_000))
        s.resume(a.token,100_000)
        assertNull(s.tick(a.token,101_000))
        s.close()
        assertNull(s.error(a.token))
        assertNull(s.pendingAttempt())
        assertEquals(listOf("a" to true),records)
    }
    @Test fun bufferingBreaksStableWindow() {
        val records = mutableListOf<Boolean>()
        val s = V1100StreamSession("DE:RTL",listOf("a"),{100L},{_,_->emptyList()},
            {_,_,stable,_->records.add(stable)})
        val a = s.pendingAttempt()!!
        assertTrue(s.beginAfterRelease(a,0))
        for (i in 0..20) s.frame(a.token,i*1000L)
        s.buffering(a.token,true,21_000)
        s.buffering(a.token,false,22_000)
        for (i in 22..51) s.frame(a.token,i*1000L)
        assertTrue(records.isEmpty())
        s.frame(a.token,52_000)
        assertEquals(listOf(true),records)
    }
}
