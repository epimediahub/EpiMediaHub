package de.epimediahub.app.data

import org.junit.Assert.*
import org.junit.Test

class ManagedUpdatePolicyTest {
    private val grant = ManagedUpdateGrant("required",2010,"a".repeat(32),5000)
    @Test fun exactVerifiedBuildOnly() {
        assertTrue(grant.valid(1000,2008,2010))
        assertFalse(grant.valid(1000,2008,2009))
        assertFalse(grant.valid(1000,2008,2011))
        assertFalse(grant.valid(1000,2010,2010))
    }
    @Test fun expiresAndRejectsBadPolicy() {
        assertFalse(grant.valid(5000,2008,2010))
        assertFalse(grant.copy(generation="bad").valid(1000,2008,2010))
        assertFalse(grant.copy(mode="off").valid(1000,2008,2010))
    }
    @Test fun neverBlocksPlaybackOrRecovery() {
        assertTrue(grant.required(1000,2008,2010,true,false))
        assertFalse(grant.required(1000,2008,2010,false,false))
        assertFalse(grant.required(1000,2008,2010,true,true))
        assertFalse(grant.copy(mode="optional").required(1000,2008,2010,true,false))
    }
    @Test fun onlySafeHomeScreen() {
        assertTrue(ManagedUpdatePolicy.safe(true,false,true,false,false,false))
        assertFalse(ManagedUpdatePolicy.safe(false,false,true,false,false,false))
        assertFalse(ManagedUpdatePolicy.safe(true,true,true,false,false,false))
        assertFalse(ManagedUpdatePolicy.safe(true,false,false,false,false,false))
        assertFalse(ManagedUpdatePolicy.safe(true,false,true,true,false,false))
        assertFalse(ManagedUpdatePolicy.safe(true,false,true,false,true,false))
        assertFalse(ManagedUpdatePolicy.safe(true,false,true,false,false,true))
    }
}
