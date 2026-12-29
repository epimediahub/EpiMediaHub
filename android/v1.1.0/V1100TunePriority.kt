package de.epimediahub.app.ui

/**
 * Main-thread arbitration only; no I/O, timers or player operations.
 * Call manual() on every accepted remote tune request BEFORE scheduling work.
 * Cancel previous jobs, coalesce queued requests to the latest ticket and check
 * isCurrent() immediately before every deferred player mutation.
 * Never await health writes or sport probing before starting a manual tune.
 */
internal class V1100TunePriority {
    enum class Cause { MANUAL, FAILOVER, SPORT }
    data class Ticket(val generation: Long, val station: String, val cause: Cause)
    private var generation = 0L
    private var current: Ticket? = null
    private var firstFrame = false
    private var manualPending = false

    fun manual(station: String): Ticket {
        manualPending = true
        return replace(station, Cause.MANUAL)
    }

    private fun replace(station: String, cause: Cause): Ticket {
        firstFrame = false
        return Ticket(++generation, station, cause).also { current = it }
    }

    fun isCurrent(ticket: Ticket): Boolean = current == ticket

    /** First visible frame, not merely STATE_READY or decoded metadata. */
    fun rendered(ticket: Ticket) {
        if (!isCurrent(ticket)) return
        firstFrame = true
        manualPending = false
    }

    /** Startup errors may fall back on the same station even before first frame. */
    fun failover(ticket: Ticket): Ticket? {
        if (!isCurrent(ticket)) return null
        return replace(ticket.station, Cause.FAILOVER)
    }

    /** No speculative sport switch during startup or an ongoing tune. */
    fun sport(ticket: Ticket): Ticket? {
        if (!isCurrent(ticket) || manualPending || !firstFrame) return null
        return replace(ticket.station, Cause.SPORT)
    }

    fun stop() {
        current = null
        firstFrame = false
        manualPending = false
    }
}
