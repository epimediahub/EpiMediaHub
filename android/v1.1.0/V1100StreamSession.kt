package de.epimediahub.app.ui

/**
 * Main-thread coordinator for a single logical live station.
 * The player integration MUST release the previous stream and cancel its data
 * source before acknowledging a pending Attempt via beginAfterRelease().
 * Callbacks must carry the immutable token captured when that attempt was started.
 */
internal class V1100StreamSession(
    private val station: String,
    variants: List<String>,
    private val wallTime: () -> Long,
    readHealth: (String, List<String>) -> List<V1100StreamHealth.Record>,
    private val saveHealth: (String, String, Boolean, Long) -> Unit
) {
    data class Attempt(val token: Long, val variant: String)
    data class Switch(val reason: V1100Failover.Reason, val next: Attempt?)
    private val order = V1100StreamHealth.rank(station, variants, runCatching { readHealth(station, variants) }.getOrDefault(emptyList()), wallTime())
    private val policy = V1100Failover(order)
    private var sequence = 0L
    private var pending = order.firstOrNull()?.let { Attempt(++sequence, it) }
    private var active: Attempt? = null
    private var closed = false
    private var suspended = false
    private var buffering = false
    private var stableSince: Long? = null
    private var lastFrame: Long? = null
    private var rewarded = false
    fun pendingAttempt(): Attempt? = if (closed) null else pending
    fun beginAfterRelease(attempt: Attempt, now: Long): Boolean {
        if (closed || active != null || pending != attempt) return false
        pending = null
        active = attempt
        suspended = false
        buffering = false
        stableSince = null
        lastFrame = null
        rewarded = false
        policy.begin(attempt.variant, now)
        return true
    }
    private fun accepts(token: Long) = !closed && active?.token == token && !suspended
    fun frame(token: Long, now: Long) {
        if (!accepts(token)) return
        policy.renderedFrame(now)
        if (!buffering) {
            val last = lastFrame
            if (stableSince == null || last == null || now < last || now - last > 1000)
                stableSince = now
            lastFrame = now
            if (!rewarded && now - (stableSince ?: now) >= 30_000L) {
                rewarded = true
                active?.let { runCatching { saveHealth(station, it.variant, true, wallTime()) } }
            }
        }
    }
    fun buffering(token: Long, activeBuffer: Boolean, now: Long) {
        if (!accepts(token)) return
        buffering = activeBuffer
        if (activeBuffer) { stableSince = null; lastFrame = null }
        policy.buffering(activeBuffer, now)
    }
    fun suspend(token: Long) {
        if (!accepts(token)) return
        suspended = true
        stableSince = null
        lastFrame = null
        policy.suspendMonitoring()
    }
    fun resume(token: Long, now: Long) {
        if (closed || active?.token != token || !suspended) return
        suspended = false
        buffering = false
        policy.resumeMonitoring(now)
    }
    fun tick(token: Long, now: Long): Switch? =
        if (accepts(token)) handle(policy.tick(now)) else null
    fun error(token: Long): Switch? =
        if (accepts(token)) handle(policy.playerError()) else null
    fun frameWindow(token: Long, rendered: Int, dropped: Int, now: Long): Switch? {
        if (!accepts(token)) return null
        if (dropped > 0) { stableSince = null; lastFrame = null }
        return handle(policy.frameWindow(rendered, dropped, now))
    }
    private fun handle(decision: V1100Failover.Decision?): Switch? {
        if (decision == null) return null
        active = null
        pending = decision.next?.let { Attempt(++sequence, it) }
        runCatching { saveHealth(station, decision.failed, false, wallTime()) }
        return Switch(decision.reason, pending)
    }
    fun close() { closed = true; active = null; pending = null }
}
