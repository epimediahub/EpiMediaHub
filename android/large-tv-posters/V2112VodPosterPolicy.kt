package de.epimediahub.app.ui

import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind

/** Only for movie/series TV shelves: prioritize complete, readable artwork. */
internal object V2112VodPosterPolicy {
    const val safeBottom = 12f
    const val rowPadding = 4f
    fun topBarPreview(screenHeight: Float, fontScale: Float): Boolean =
        screenHeight < 430f * fontScale.coerceAtLeast(1f)
    fun headerHeight(fontScale: Float): Float = maxOf(48f, 35f * fontScale.coerceAtLeast(1f) + 8f)
    fun previewHeight(host: Float, fontScale: Float, inTopBar: Boolean): Float {
        if (inTopBar) return 0f
        val scale = fontScale.coerceAtLeast(1f)
        val preferred = when {
            host >= 760f * scale -> 200f
            host >= 600f * scale -> 110f * scale
            else -> 64f * scale
        }
        val reserve = safeBottom + headerHeight(scale) + 2 * rowPadding + 4f + 252f * scale
        return minOf(preferred, (host - reserve).coerceAtLeast(44f * scale), host.coerceAtLeast(0f))
    }
    fun posterBudget(viewport: Float, fontScale: Float): Float =
        (viewport - headerHeight(fontScale) - 2 * rowPadding - 4f).coerceAtLeast(2f)
    fun dimensions(size: Int, budget: Float, fontScale: Float): V2004PosterLayout.Dimensions {
        val index = size.coerceIn(0, 2)
        val available = budget.coerceAtLeast(2f)
        val scale = fontScale.coerceAtLeast(1f)
        val line = titleLineHeight(index)
        val titleLines = if (available >= (line * 2 + 100f) * scale) 2 else 1
        val metadata = available >= (line * titleLines + 16f + 172f) * scale
        val caption = minOf((line * titleLines + if (metadata) 16f else 0f) * scale + 12f, available - 1f)
        val targetArtwork = listOf(300f, 360f, 420f)[index]
        val artwork = minOf(targetArtwork, available - caption).coerceAtLeast(1f)
        return V2004PosterLayout.Dimensions(artwork * (2f / 3f), artwork, caption, titleLines, metadata)
    }
    fun titleSize(size: Int): Float = listOf(18f, 19f, 20f)[size.coerceIn(0, 2)]
    fun titleLineHeight(size: Int): Float = 22f
}

/** Exact parent association only: never borrow artwork from a different playlist or title. */
internal object V2112VodSelection {
    fun parents(entries: Sequence<MediaEntry>): Map<Pair<String, String>, MediaEntry> = buildMap {
        entries.forEach { media ->
            if (media.kind == MediaKind.SERIES && media.sourceProfileId.isNotBlank()) {
                for (id in listOf(media.seriesId.ifBlank { media.id }).filter(String::isNotBlank)) {
                    val k = media.sourceProfileId to id
                    val previous = get(k)
                    if (previous == null || media.image.isNotBlank()) put(k, media)
                }
            }
        }
    }
    fun parent(item: MediaEntry, parents: Map<Pair<String, String>, MediaEntry>): MediaEntry? =
        if (item.kind == MediaKind.EPISODE && item.sourceProfileId.isNotBlank() && item.seriesId.isNotBlank())
            parents[item.sourceProfileId to item.seriesId] else null
    fun current(selected: MediaEntry?, remembered: MediaEntry?, fallback: MediaEntry?): MediaEntry? =
        selected ?: remembered ?: fallback
    fun heading(item: MediaEntry, parent: MediaEntry?): String =
        if (parent == null) item.name else parent.name + if (item.episode > 0) " · S"+item.season+" E"+item.episode else ""
}
