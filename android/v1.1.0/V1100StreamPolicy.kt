package de.epimediahub.app.ui

import java.util.Locale

/** Station policy. No network or player side effects. One session per logical station. */
internal object V1100StationGrouping {
    data class Variant(val profile: String, val id: String, val name: String)
    data class Group(val key: String, val name: String, val variants: List<Variant>)
    private const val FORMAT = """(?:8K|4K|UHD|FHD|FULL\s*HD|HD|SD|(?:2160|1080|720|576|480)[pi](?:25|30|50|60)?|(?:24|25|30|50|60)\s*fps|HEVC|H\.?26[45]|AVC|HDR10|HDR|BACKUP)"""
    private val spaces = Regex("""\s+""")
    private val suffix = Regex("""(?i)(?:\s*[-|·]\s*|\s+|\s*\[|\s*\()$FORMAT\s*[\])]?\s*$""")
    private val prefix = Regex("""(?i)^(?:\[$FORMAT\]|\($FORMAT\)|\|$FORMAT\|)\s*""")
    fun displayName(name: String): String {
        var result = name.trim().replace(spaces, " ")
        while (true) {
            val next = suffix.replace(prefix.replace(result, ""), "").trim()
            if (next == result || next.isBlank()) return result
            result = next
        }
    }
    fun groups(items: List<Variant>): List<Group> {
        val valid = items.filter { it.profile.isNotBlank() && it.id.isNotBlank() }
            .distinctBy { it.profile to it.id }
        return valid.groupBy {
            it.profile to displayName(it.name).lowercase(Locale.ROOT)
        }.map { (identity, variants) ->
            // Preserve input order and provider boundaries; never strip region, language or +1.
            Group(identity.first.length.toString() + ":" + identity.first + identity.second,
                displayName(variants.first().name), variants)
        }
    }
}

/** Monotonic time in ms; called only for active live playback, never during user pause,
 * surface recreation, HDMI transitions or app background. Caller must release old playback
 * and its network requests before starting the returned variant. */
internal class V1100Failover(ids: List<String>) {
    private val ordered = ids.filter { it.isNotBlank() }.distinct()
    private val tried = linkedSetOf<String>()
    private val bufferingStarts = ArrayDeque<Long>()
    private var current: String? = null
    private var startMs = 0L
    private var firstFrame = false
    private var buffering = false
    private var bufferSince = 0L
    private var lastProgress = 0L
    private var droppedWindows = 0
    private var suspended = false
    private var resumeGraceUntil = 0L
    enum class Reason { START_TIMEOUT, BUFFERING, STALL, FRAME_DROPS, PLAYER_ERROR }
    data class Decision(val failed: String, val next: String?, val reason: Reason)

    fun begin(id: String, now: Long) {
        require(id in ordered && id !in tried)
        tried.add(id)
        current = id
        startMs = now
        firstFrame = false
        buffering = false
        bufferSince = now
        lastProgress = now
        bufferingStarts.clear()
        droppedWindows = 0
        suspended = false
        resumeGraceUntil = now
    }

    fun suspendMonitoring() { suspended = true }
    fun resumeMonitoring(now: Long) {
        if (!suspended) return
        suspended = false
        startMs = now
        lastProgress = now
        bufferSince = now
        buffering = false
        bufferingStarts.clear()
        droppedWindows = 0
        resumeGraceUntil = now + 3000L
    }
    fun renderedFrame(now: Long) {
        if (current == null || suspended) return
        firstFrame = true
        lastProgress = now
    }
    fun buffering(active: Boolean, now: Long) {
        if (suspended || current == null) return
        if (active && !buffering) {
            bufferSince = now
            if (firstFrame) bufferingStarts.addLast(now)
        }
        if (!active && buffering) lastProgress = now
        buffering = active
    }
    // Each sample must be a non-overlapping measured window, not nominal 25/50-fps metadata.
    fun frameWindow(rendered: Int, dropped: Int, now: Long): Decision? {
        if (current == null || suspended || now < resumeGraceUntil || !firstFrame || buffering) return null
        val total = rendered.toLong() + dropped.toLong()
        droppedWindows = if (rendered >= 0 && dropped >= 0 && total >= 30 && dropped * 5L >= total)
            droppedWindows + 1 else 0
        return if (droppedWindows >= 3) fail(Reason.FRAME_DROPS) else null
    }
    fun tick(now: Long): Decision? {
        if (current == null || suspended || now < resumeGraceUntil) return null
        while (bufferingStarts.isNotEmpty() && now - bufferingStarts.first() > 30000L)
            bufferingStarts.removeFirst()
        return when {
            !firstFrame && now - startMs >= 4000L -> fail(Reason.START_TIMEOUT)
            firstFrame && (bufferingStarts.size >= 3 || buffering && now - bufferSince >= 3000L) ->
                fail(Reason.BUFFERING)
            firstFrame && !buffering && now - lastProgress >= 3000L -> fail(Reason.STALL)
            else -> null
        }
    }
    fun playerError(): Decision? = if (suspended) null else fail(Reason.PLAYER_ERROR)
    private fun fail(reason: Reason): Decision? {
        val failed = current ?: return null
        current = null // stale callbacks cannot initiate another decision before begin()
        return Decision(failed, ordered.firstOrNull { it !in tried }, reason)
    }
}
