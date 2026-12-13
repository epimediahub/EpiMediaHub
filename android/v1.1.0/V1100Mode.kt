package de.epimediahub.app.ui

/** The local preference survives an administrative override and its removal. */
internal data class V1100Mode(val local: Boolean, val policy: String = "local", val revision: Long = -1) {
    val managed get() = policy != "local"
    val enabled get() = if (managed) policy == "on" else local
    fun receive(value: String, version: Long): V1100Mode {
        if (value !in setOf("local", "on", "off") || version < 0 || version <= revision) return this
        return copy(policy = value, revision = version)
    }
}
