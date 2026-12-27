package de.epimediahub.app.data

internal object V2000ResourcePolicy {
    private const val MIB = 1024 * 1024
    data class Budget(val constrained: Boolean, val memoryBytes: Int, val diskBytes: Long)
    fun budget(heapMiB: Int, lowRam: Boolean): Budget {
        val heap = heapMiB.coerceAtLeast(16)
        val constrained = lowRam || heap <= 128
        val memoryMiB = if (constrained) (heap / 8).coerceIn(2, 16)
            else (heap / 8).coerceIn(16, 48)
        return Budget(constrained, memoryMiB * MIB,
            (if (constrained) 64L else 128L) * MIB)
    }
    fun catalogueAllowed(intro: Boolean, paired: Boolean, licensed: Boolean, routeReady: Boolean,
        enabled: Boolean, foreground: Boolean): Boolean =
        !intro && paired && licensed && routeReady && enabled && foreground
}
