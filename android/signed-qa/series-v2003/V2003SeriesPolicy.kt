package de.epimediahub.app.ui

import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind

/** Presentation-only rules; never alter provider IDs or playback URLs. */
internal object V2003SeriesPolicy {
    private val yearSuffix = Regex("\\s*\\(\\d{4}\\)\\s*$")
    private val code = Regex("^(?:S\\d{1,3}\\s*E\\d{1,4}|\\d{1,3}x\\d{1,4})\\b", RegexOption.IGNORE_CASE)
    private val generic = Regex("^(?:folge|episode|episodio|épisode|episódio|episod|bölüm|puntata)(?:\\s*\\d{1,4})?$", RegexOption.IGNORE_CASE)
    private fun trimSeparators(s: String) = s.trim().trimStart(' ', '-', '–', '—', ':', '|', '.', '_').trim()
    fun ordered(items: List<MediaEntry>): List<MediaEntry> = items.filter { it.kind == MediaKind.EPISODE }
        .sortedWith(compareBy<MediaEntry> { it.season }.thenBy { it.episode }.thenBy { it.name })
    fun seasonLabel(season: Int): String = if (season <= 0) "Spezialfolgen" else "Staffel $season"
    fun episodeLabel(e: MediaEntry): String = if (e.episode > 0) "Folge ${e.episode}" else "Folge"
    fun initialSeason(episodes: List<MediaEntry>, remembered: Int?, recentlyViewed: List<MediaEntry>): Int? {
        val available = episodes.map { it.season }.toSet()
        if (remembered != null && remembered in available) return remembered
        val byKey = episodes.associateBy { it.resumeKey }
        return recentlyViewed.firstNotNullOfOrNull { byKey[it.resumeKey]?.season } ?: episodes.firstOrNull()?.season
    }
    fun title(series: MediaEntry, episode: MediaEntry): String {
        var name = episode.name.trim()
        val candidates = listOf(series.name.trim(), series.name.replace(yearSuffix, "").trim())
            .filter { it.isNotBlank() }.distinct().sortedByDescending { it.length }
        for (prefix in candidates) {
            if (name.equals(prefix, ignoreCase = true)) return ""
            if (name.startsWith(prefix, ignoreCase = true) && name.length > prefix.length &&
                name[prefix.length] in charArrayOf(' ', '-', '–', '—', ':', '|', '.', '_')) {
                name = trimSeparators(name.substring(prefix.length)); break
            }
        }
        name = trimSeparators(name.replaceFirst(code, ""))
        return name.takeUnless { it.isBlank() || generic.matches(it) || it.equals("null", true) }.orEmpty()
    }
    /** A repeated poster is series artwork, not a genuine episode thumbnail. */
    fun distinctArtwork(series: MediaEntry, episodes: List<MediaEntry>): Set<String> {
        val counts = episodes.map { it.image.trim() }.filter { it.isNotBlank() && !it.equals("null", true) }.groupingBy { it }.eachCount()
        return counts.filter { (image, count) -> count == 1 && image != series.image.trim() }.keys
    }
    fun episodeKey(episode: MediaEntry, index: Int): String = "${episode.resumeKey}:${episode.season}:${episode.episode}:$index"
}
