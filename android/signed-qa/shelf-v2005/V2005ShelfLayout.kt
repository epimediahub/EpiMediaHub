package de.epimediahub.app.ui

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

/** Measure the poster against the actual shelf, not the height of the whole screen. */
internal object V2005ShelfLayout {
    const val safeBottom = 16f
    const val rowPadding = 8f
    fun headerHeight(fontScale: Float): Float = maxOf(48f, 35f * fontScale.coerceAtLeast(1f) + 8f)
    fun posterBudget(viewport: Float, fontScale: Float): Float =
        (viewport - headerHeight(fontScale) - 2 * rowPadding - 4f).coerceAtLeast(2f)

    fun previewHeight(host: Float, preferred: Float, fontScale: Float): Float {
        // Keep a full poster and its metadata when the preview and shelf share
        // a short TV viewport. Inline trailers keep their existing safety gate.
        val reserve = safeBottom + headerHeight(fontScale) + 2 * rowPadding + 4f +
            176f * fontScale.coerceAtLeast(1f)
        return minOf(preferred, (host - reserve).coerceAtLeast(0f))
    }
}

@Composable
internal fun V2005ShelfViewport(
    isTv: Boolean,
    state: LazyListState,
    modifier: Modifier = Modifier,
    content: LazyListScope.() -> Unit
) {
    BoxWithConstraints(modifier.padding(bottom = if (isTv) V2005ShelfLayout.safeBottom.dp else 0.dp)) {
        val budget = V2005ShelfLayout.posterBudget(maxHeight.value, LocalDensity.current.fontScale)
        CompositionLocalProvider(LocalV196PosterHeight provides budget.dp) {
            LazyColumn(
                modifier = Modifier.fillMaxSize().testTag("v2005-shelf-viewport"),
                state = state,
                contentPadding = PaddingValues(bottom = if (isTv) 8.dp else 34.dp),
                verticalArrangement = Arrangement.spacedBy(if (isTv) 21.dp else 15.dp),
                content = content
            )
        }
    }
}
