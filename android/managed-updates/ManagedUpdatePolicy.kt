package de.epimediahub.app.data

internal data class ManagedUpdateGrant(
    val mode: String,
    val targetBuild: Int,
    val generation: String,
    val expiresAtElapsed: Long
) {
    fun valid(now: Long, installed: Int, available: Int): Boolean =
        mode in setOf("optional", "required") && now < expiresAtElapsed &&
            targetBuild > installed && targetBuild == available &&
            generation.matches(Regex("[a-f0-9]{32}"))

    fun required(now: Long, installed: Int, available: Int, safe: Boolean, suppressed: Boolean): Boolean =
        mode == "required" && safe && !suppressed && valid(now, installed, available)
}

internal object ManagedUpdatePolicy {
    fun safe(foreground: Boolean, intro: Boolean, home: Boolean, playback: Boolean,
             radio: Boolean, otherGate: Boolean): Boolean =
        foreground && !intro && home && !playback && !radio && !otherGate
}
