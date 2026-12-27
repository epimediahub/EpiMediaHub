package de.epimediahub.app.ui

/** Poster area and its caption must fit INSIDE the safe shelf viewport. */
internal object V2004PosterLayout {
    data class Dimensions(val width: Float, val artworkHeight: Float, val captionHeight: Float,
        val titleLines: Int, val showMetadata: Boolean) {
        val totalHeight: Float get() = artworkHeight + captionHeight
    }

    fun dimensions(isTv: Boolean, size: Int, budget: Float, fontScale: Float): Dimensions {
        val index = size.coerceIn(0, 2)
        val available = if (isTv) budget.coerceAtLeast(2f) else Float.POSITIVE_INFINITY
        val scale = fontScale.coerceAtLeast(1f)
        val line = if (isTv) listOf(17f, 20f, 23f)[index] else 15f
        val compact = isTv && available < 210f * scale
        val titleLines = if (compact) 1 else 2
        val showMetadata = !compact || available >= 170f * scale
        // Explicit line heights + padding, no overlay on the artwork. A single
        // metadata line is sufficient; the focused preview shows the full title.
        val requestedCaption = (line * titleLines + if (showMetadata) 16f else 0f) * scale + 12f
        val caption = minOf(requestedCaption, available - 1f)
        val desiredArtwork = if (isTv) listOf(250f, 278f, 318f)[index] else 189f
        val artwork = minOf(desiredArtwork, available - caption).coerceAtLeast(1f)
        return Dimensions(artwork * (2f / 3f), artwork, caption, titleLines, showMetadata)
    }
}
