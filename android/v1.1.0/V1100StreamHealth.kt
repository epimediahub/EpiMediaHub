package de.epimediahub.app.ui

/**
 * Persistable, provider-scoped stream health. One record per station and variant.
 * Use wall time only for expiry; the failover controller uses monotonic time.
 * Call successful() only after at least 30 seconds of verified stable playback.
 * Call failed() once per real failover, not for user navigation or VPN/HDMI changes.
 */
internal object V1100StreamHealth {
    const val STALE_MS = 7L * 24 * 60 * 60 * 1000
    private const val BASE_COOLDOWN_MS = 30_000L
    private const val MAX_COOLDOWN_MS = 10 * 60_000L
    data class Record(
        val station: String,
        val variant: String,
        val successes: Int = 0,
        val failures: Int = 0,
        val streak: Int = 0,
        val updatedAt: Long = 0,
        val retryAfter: Long = 0
    )
    private fun fresh(record: Record?, station: String, variant: String, now: Long): Record {
        return record?.takeIf {
            it.station == station && it.variant == variant &&
                it.updatedAt in 0..now && now - it.updatedAt <= STALE_MS &&
                it.successes in 0..20 && it.failures in 0..20 && it.streak in 0..6
        } ?: Record(station, variant)
    }
    fun successful(record: Record?, station: String, variant: String, now: Long): Record {
        val old = fresh(record, station, variant, now)
        return old.copy(successes = (old.successes + 1).coerceAtMost(20),
            failures = (old.failures - 1).coerceAtLeast(0),
            streak = 0, updatedAt = now, retryAfter = 0)
    }
    fun failed(record: Record?, station: String, variant: String, now: Long): Record {
        val old = fresh(record, station, variant, now)
        val streak = (old.streak + 1).coerceAtMost(6)
        val delay = (BASE_COOLDOWN_MS * (1L shl (streak - 1))).coerceAtMost(MAX_COOLDOWN_MS)
        return old.copy(failures = (old.failures + 1).coerceAtMost(20),
            streak = streak, updatedAt = now,
            retryAfter = now.coerceAtMost(Long.MAX_VALUE - delay) + delay)
    }
    /**
     * Baseline playlist order breaks ties. A cooled-down variant is deferred,
     * not removed, so an exhausted station can still try all available streams.
     * Call once per user station selection; do not promote during stable playback.
     */
    fun rank(station: String, variants: List<String>, records: List<Record>, now: Long): List<String> {
        val known = records.filter { it.station == station }.associateBy { it.variant }
        return variants.filter { it.isNotBlank() }.distinct().map { id ->
            val r = fresh(known[id], station, id, now)
            val cooling = r.retryAfter > now && r.retryAfter - now <= MAX_COOLDOWN_MS
            Triple(id, cooling, 3 * r.successes - 5 * r.failures - 4 * r.streak)
        }.sortedWith(compareBy<Triple<String, Boolean, Int>> { it.second }
            .thenByDescending { it.third }).map { it.first }
    }
}
