package de.epimediahub.app.data

import de.epimediahub.app.model.EpgItem
import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.ui.V1100StationGrouping
import de.epimediahub.app.ui.V2004EpgIdentity
import java.util.Locale
import kotlin.math.abs

/** XMLTV is a provider reference, not independent proof of what is being broadcast.
 * Never mutate provider timestamps: archive requests depend on the original timeline. */
internal object V2113EpgPolicy {
    private fun title(value: String) = value.trim().replace(Regex("\\s+"), " ").lowercase(Locale.ROOT)
    private fun valid(id: String) = id.isNotBlank() && !id.equals("null", true)
    data class Source(val id: String, val borrowed: Boolean)
    fun source(item: MediaEntry, siblings: List<MediaEntry>): Source? {
        val country = V2004EpgIdentity.country(item.name, item.categoryName, "AUTO")
        if (valid(item.epgId)) return if (V2004EpgIdentity.contradicts(item.name,item.categoryName,"AUTO",item.epgId))
            null else Source(item.epgId.trim(),false)
        // No loose name/substring matching. Only an explicitly country-scoped,
        // identical station (same region/timeshift), with exactly one ID.
        val normalized = V1100StationGrouping.identity(item.name)
        if (country == null || !normalized.contains(":") || '+' in normalized) return null
        val ids = siblings.asSequence().filter {
            it.sourceProfileId == item.sourceProfileId &&
                V1100StationGrouping.identity(it.name) == normalized &&
                V2004EpgIdentity.country(it.name,it.categoryName,"AUTO") == country &&
                valid(it.epgId) &&
                !V2004EpgIdentity.contradicts(it.name,it.categoryName,"AUTO",it.epgId)
        }.map { it.epgId.trim() }.distinct().take(2).toList()
        return ids.singleOrNull()?.let { Source(it,true) }
    }
    fun sisters(entries:List<MediaEntry>,check:()->Unit):Map<String,Source> {
        val groups=entries.filter{it.kind==de.epimediahub.app.model.MediaKind.LIVE}
            .groupBy{it.sourceProfileId to V1100StationGrouping.identity(it.name)}
        val out=mutableMapOf<String,Source>()
        for(group in groups.values) {
            check()
            if(group.size<2)continue
            for(item in group) if(!valid(item.epgId))source(item,group)?.let{out[item.id]=it}
        }
        return out
    }
    fun distinct(rows: List<EpgItem>): List<EpgItem> =
        rows.filter { it.title.isNotBlank() && it.end > it.start }
            .distinctBy { Triple(it.start,it.end,title(it.title)) }.sortedBy { it.start }
    fun matches(raw: EpgItem, reference: EpgItem, shift: Long = 0): Boolean =
        title(raw.title) == title(reference.title) && abs(raw.start + shift - reference.start) <= 120 &&
            abs(raw.end + shift - reference.end) <= 120
    /** Evidence must span distinct titles and windows. Repeated shows cannot vote
     * multiple times for a candidate. Zero and runner-up must lose decisively. */
    fun offset(raw: List<EpgItem>, xml: List<EpgItem>): Long? {
        val reference = distinct(xml)
        val byTitle = distinct(raw).groupBy { title(it.title) }
        val eligible = reference.filter { title(it.title) in byTitle }
        if (eligible.size < 12 || eligible.map { title(it.title) }.distinct().size < 6) return null
        fun score(delta: Long): Int = eligible.count { event ->
            byTitle[title(event.title)].orEmpty().any { matches(it,event,delta) }
        }
        val scores = (-48..48).map { it * 900L }.map { it to score(it) }.sortedByDescending { it.second }
        val best = scores[0]
        if (best.second < 12 || best.second * 100 < eligible.size * 75 ||
            (best.second - scores[1].second) * 100 < eligible.size * 30) return null
        val zero = scores.first { it.first == 0L }.second
        if (best.first != 0L && zero * 100 > eligible.size * 30) return null
        return best.first
    }
    data class Resolution(val rows: List<EpgItem>, val original: List<EpgItem>, val borrowed: Boolean) {
        fun allowsAutomation(now: Long): Boolean {
            if (borrowed) return false
            val reference = V163Epg.current(rows,now) ?: return false
            val raw = V163Epg.current(original,now) ?: return false
            return matches(raw,reference) && raw.start == reference.start && raw.end == reference.end
        }
    }
    fun resolve(short: List<EpgItem>, full: List<EpgItem>, xml: List<EpgItem>,
        borrowed: Boolean, now: Long): Resolution? {
        val rows = distinct(xml)
        val active = rows.filter { it.start <= now && now < it.end }
        if (active.isEmpty()) return null // no reliable current reference, retain existing policy
        val raw = distinct(short + full).filter { it.end >= now - 36*3600 && it.start <= now + 30*3600 }
        val rawCurrent = raw.filter { it.start <= now && now < it.end }
        // A provider with a healthy, agreeing raw timeline must not be changed.
        if (active.size == 1 && rawCurrent.size == 1 && matches(rawCurrent.single(),active.single())) {
            return Resolution(rows,raw,borrowed)
        }
        // A proven offset is per channel and requires distinct title/time pairs.
        // No blind preference for XML on providers with unexplained disagreements.
        val shift = offset(full,rows)
        if (active.size == 1) {
            if (rawCurrent.isEmpty() || shift != null && shift != 0L)
                return Resolution(rows,raw,borrowed || shift != null && shift != 0L)
            // A differing direct current title/window and no proven shift is a conflict.
            return Resolution(distinct(rows+rawCurrent),emptyList(),true)
        }
        // Overlap is real even on XMLTV. A uniquely matching corrected SHORT
        // response may inform presentation, but never silently approve automation.
        val corrected = if (shift == null) emptyList() else distinct(short).filter {
            it.start + shift <= now && now < it.end + shift
        }
        val candidates = active.filter { ref -> corrected.any { matches(it,ref,shift ?: 0L) } }
        if (candidates.size == 1) {
            val chosen = candidates.single()
            // Remove conflicting current rows from the display only, not archive or trust data.
            return Resolution(rows.filter { it !in active || it == chosen },emptyList(),true)
        }
        return Resolution(rows,emptyList(),true)
    }
}
