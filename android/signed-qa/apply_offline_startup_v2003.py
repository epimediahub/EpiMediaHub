#!/usr/bin/env python3
"""2.0.3 candidate: isolate a failed optional Live-TV request during startup."""
from pathlib import Path
import sys

project = Path(sys.argv[1])
main = project / "app/src/main/java/de/epimediahub/app"
tests = project / "app/src/test/java/de/epimediahub/app"
vm = main / "MainViewModel.kt"
source = vm.read_text()
start = source.index("    fun v160WarmLiveDuringIntro()")
end = source.index("    private fun v160CancelLiveIntroWarmup()", start)
warmup = source[start:end]

def once(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"Startup hotfix anchor mismatch: {old[:100]!r} count={text.count(old)}")
    return text.replace(old, new, 1)

# Bound the existing network task without absorbing lifecycle cancellation.
# Never attach the exception or its message to logs: provider URLs may contain credentials.
warmup = once(warmup,
    "val prepared = kotlinx.coroutines.withTimeoutOrNull(7500L) {",
    """val prepared = v2003OptionalStartupRequest(7_500L, onFailure = { error ->
                android.util.Log.w("EpiMediaHubIntroWarmup",
                    "Live metadata preload skipped: " + error.javaClass.simpleName)
            }) {""")
warmup = once(warmup, "return@withTimeoutOrNull null", "return@v2003OptionalStartupRequest null")
vm.write_text(source[:start] + warmup + source[end:])

policy = main / "V2003OptionalStartupRequest.kt"
if policy.exists():
    raise SystemExit("Startup request helper already exists")
policy.write_text('''package de.epimediahub.app

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.withTimeoutOrNull

/**
 * Optional startup network work must never escape to Android's uncaught
 * coroutine handler. A failed or timed-out preload has no result; normal
 * navigation and lazy loading can proceed. Parent cancellation still propagates.
 */
internal suspend fun <T> v2003OptionalStartupRequest(
    timeoutMs: Long,
    onFailure: (Exception) -> Unit = {},
    block: suspend () -> T
): T? {
    return try {
        withTimeoutOrNull(timeoutMs) { block() }
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (failure: Exception) {
        onFailure(failure)
        null
    }
}
''')

test = tests / "V2003OptionalStartupRequestTest.kt"
if test.exists():
    raise SystemExit("Startup request test already exists")
test.write_text('''package de.epimediahub.app

import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Test
import java.io.IOException
import java.net.SocketTimeoutException
import java.net.UnknownHostException

class V2003OptionalStartupRequestTest {
    @Test fun offlineAndMalformedResponsesAreOptional() = runBlocking {
        val failures = listOf(UnknownHostException("offline"),
            SocketTimeoutException("slow"), IOException("HTTP 503"),
            IllegalArgumentException("malformed response"))
        for (error in failures) {
            var logged: Exception? = null
            val result = v2003OptionalStartupRequest<String>(2_000, { logged = it }) {
                throw error
            }
            assertNull(result)
            // Coroutine stack-trace recovery may create an equivalent exception instance.
            assertEquals(error.javaClass, logged?.javaClass)
            assertEquals(error.message, logged?.message)
        }
    }

    @Test fun childFailureDoesNotEscapeAndCancelsSibling() = runBlocking {
        var siblingCancelled = false
        val result = v2003OptionalStartupRequest<String>(2_000) {
            coroutineScope {
                val sibling = async(start = CoroutineStart.UNDISPATCHED) {
                    try { awaitCancellation() } finally { siblingCancelled = true }
                }
                val category = async<String> { throw UnknownHostException("offline") }
                category.await()
                sibling.await()
            }
        }
        assertNull(result)
        assertTrue(siblingCancelled)
    }

    @Test fun aTimedOutRequestDoesNotPreventFollowingSuccess() = runBlocking {
        assertNull(v2003OptionalStartupRequest<String>(30) {
            delay(10_000)
            "should never be used"
        })
        assertEquals("new playlist", v2003OptionalStartupRequest(2_000) { "new playlist" })
    }

    @Test fun cancellationStillPropagates() = runBlocking {
        val started = CompletableDeferred<Unit>()
        var caught = false
        var reportedFailure = false
        val work = launch {
            try {
                v2003OptionalStartupRequest<Unit>(10_000, { reportedFailure = true }) {
                    started.complete(Unit)
                    awaitCancellation()
                }
                fail("Cancellation must not return normally")
            } catch (e: CancellationException) {
                caught = true
                throw e
            }
        }
        started.await()
        work.cancelAndJoin()
        assertTrue(caught)
        assertFalse(reportedFailure)
    }

    @Test fun validResultIsPreserved() = runBlocking {
        assertEquals(listOf("Live TV"), v2003OptionalStartupRequest(2_000) { listOf("Live TV") })
    }
}
''')
print("Optional intro preload exception isolation and five regression tests applied")
