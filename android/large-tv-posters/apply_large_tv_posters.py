#!/usr/bin/env python3
"""Apply AFTER all 2.1.2 overlays. No version, workflow, signing or release changes."""
from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent

def edit(s, old, new, count=1):
    if s.count(old) != count:
        raise RuntimeError(f"Unexpected source anchor ({s.count(old)} expected {count}): {old[:120]}")
    return s.replace(old, new, count)

def apply(project):
    ui = project / "app/src/main/java/de/epimediahub/app/ui"
    test = project / "app/src/test/java/de/epimediahub/app/ui"
    hub = (ui / "V060CinematicHub.kt").read_text()
    preview = (ui / "V195LibraryPreview.kt").read_text()
    shelf = (ui / "V2005ShelfLayout.kt").read_text()
    browser = (ui / "BrowserRows.kt").read_text()
    # Full category lists, search and favorites already use a vertical list.
    # Increase the portrait there too without changing list navigation or mobile.
    browser = edit(browser, "val posterWidth = if (isTv) 112.dp else 94.dp",
        "val posterWidth = if (isTv) 154.dp else 94.dp")
    browser = edit(browser, "val posterHeight = if (isTv) 160.dp else 142.dp",
        "val posterHeight = if (isTv) 231.dp else 142.dp")
    hub = edit(hub, """    val v195ReportFocus: (Any, MediaEntry, Boolean) -> Unit =""", """    val largeVod = isTv && (kind == MediaKind.MOVIE || kind == MediaKind.SERIES)
    val vodParents = remember(u.catalogRows, u.details) {
        V2112VodSelection.parents(u.catalogRows.values.asSequence().flatten() + u.details.values.asSequence())
    }
    val v195ReportFocus: (Any, MediaEntry, Boolean) -> Unit =""")
    hub = edit(hub, """        LocalV195PosterFocus provides v195ReportFocus,
""", """        LocalV195PosterFocus provides v195ReportFocus,
        LocalV2112LargeVod provides largeVod,
        LocalV2112VodParents provides (if (largeVod) vodParents else emptyMap()),
""")
    hub = edit(hub, """    Column(Modifier.fillMaxSize().background(if (LocalV1101SeniorSkin.current) V1100Bg else Color.Transparent).v198TrailerShortcut(isTv && v198TrailerAvailable) { v198FullscreenRequest++ }) {
        EpiTopBar(when (kind) { MediaKind.LIVE -> "LIVE TV"; MediaKind.MOVIE -> "FILME"; else -> "SERIEN" }, R.drawable.brand_header, { vm.back() })""", """    BoxWithConstraints(Modifier.fillMaxSize()) {
    val fontScale = LocalDensity.current.fontScale
    val inTopBar = largeVod && V2112VodPosterPolicy.topBarPreview(maxHeight.value, fontScale)
    val selectedForHeading = V2112VodSelection.current(v195Focused, v196LastFocused, hero)
    val section = when (kind) { MediaKind.LIVE -> "LIVE TV"; MediaKind.MOVIE -> "FILME"; else -> "SERIEN" }
    val heading = if (inTopBar && selectedForHeading != null)
        epiText(section) + " · " + V2112VodSelection.heading(selectedForHeading, V2112VodSelection.parent(selectedForHeading, vodParents))
        else epiText(section)
    Column(Modifier.fillMaxSize().background(if (LocalV1101SeniorSkin.current) V1100Bg else Color.Transparent).v198TrailerShortcut(isTv && v198TrailerAvailable) { v198FullscreenRequest++ }) {
        EpiTopBar(heading, R.drawable.brand_header, { vm.back() })""")
    hub = edit(hub, """                val v197PreviewHeight = if (isTv) V2005ShelfLayout.previewHeight(
                    maxHeight.value, V197Layout.previewHeight(v197Height).toFloat(),
                    LocalDensity.current.fontScale).dp else 0.dp""", """                val v197PreviewHeight = when {
                    largeVod -> V2112VodPosterPolicy.previewHeight(maxHeight.value, fontScale, inTopBar).dp
                    isTv -> V2005ShelfLayout.previewHeight(maxHeight.value, V197Layout.previewHeight(v197Height).toFloat(), fontScale).dp
                    else -> 0.dp
                }""")
    hub = edit(hub, """                        Modifier.fillMaxWidth().height(v197PreviewHeight), fullscreenRequest = v198FullscreenRequest)""", """                        Modifier.fillMaxWidth().height(v197PreviewHeight), fullscreenRequest = v198FullscreenRequest,
                        parents = vodParents)""")
    hub = edit(hub, """                    isTv = isTv,
                    state = contentState,""", """                    isTv = isTv,
                    state = contentState,
                    largeVod = largeVod,""")
    hub = edit(hub, """    if (v195OptionsOpen) {
        V195LibraryOptions(v195Preferences.value, { v195Preferences.update(it) }, { v195OptionsOpen = false })
    }
    }
}""", """    }
    if (v195OptionsOpen) {
        V195LibraryOptions(v195Preferences.value, { v195Preferences.update(it) }, { v195OptionsOpen = false })
    }
    }
}""")
    hub = edit(hub, """    val rowKey = "cinematic-row:" + title
""", """    val largeVod = isTv && LocalV2112LargeVod.current
    val rowKey = "cinematic-row:" + title
""")
    hub = edit(hub, """contentPadding = PaddingValues(horizontal = if (isTv) 44.dp else 14.dp, vertical = if (isTv) V2005ShelfLayout.rowPadding.dp else 9.dp),""", """contentPadding = PaddingValues(horizontal = if (largeVod) 24.dp else if (isTv) 44.dp else 14.dp,
                vertical = if (largeVod) V2112VodPosterPolicy.rowPadding.dp else if (isTv) V2005ShelfLayout.rowPadding.dp else 9.dp),""")
    hub = edit(hub, """    val dimensions = V2004PosterLayout.dimensions(isTv, v195Size, LocalV196PosterHeight.current.value, LocalDensity.current.fontScale)""", """    val largeVod = isTv && LocalV2112LargeVod.current
    val parent = if (largeVod) V2112VodSelection.parent(item, LocalV2112VodParents.current) else null
    // Keep episode identity and playback intact; parent is presentation-only.
    val effectiveArtwork = when {
        LocalV128ArtworkLocked.current(item) -> item
        parent != null && LocalV128ArtworkLocked.current(parent) -> parent
        parent != null && parent.image.isNotBlank() -> parent
        else -> item
    }
    val title = parent?.name ?: item.name
    val dimensions = if (largeVod) V2112VodPosterPolicy.dimensions(v195Size, LocalV196PosterHeight.current.value, LocalDensity.current.fontScale)
        else V2004PosterLayout.dimensions(isTv, v195Size, LocalV196PosterHeight.current.value, LocalDensity.current.fontScale)""")
    hub = edit(hub, """                if (item.image.isNotBlank() || LocalV128ArtworkLocked.current(item))
                    V128MediaArtwork(item, Modifier.fillMaxSize(), ContentScale.Fit)""", """                if (effectiveArtwork.image.isNotBlank() || LocalV128ArtworkLocked.current(effectiveArtwork))
                    V128MediaArtwork(effectiveArtwork, Modifier.fillMaxSize(), ContentScale.Fit)""")
    hub = edit(hub, """                Text(item.name, color = Color.White, fontSize = if (isTv) listOf(14.sp, 18.sp, 21.sp)[v195Size] else 12.sp,
                    lineHeight = if (isTv) listOf(17.sp, 20.sp, 23.sp)[v195Size] else 15.sp,""", """                Text(title, color = Color.White, fontSize = if (largeVod) V2112VodPosterPolicy.titleSize(v195Size).sp else if (isTv) listOf(14.sp, 18.sp, 21.sp)[v195Size] else 12.sp,
                    lineHeight = if (largeVod) V2112VodPosterPolicy.titleLineHeight(v195Size).sp else if (isTv) listOf(17.sp, 20.sp, 23.sp)[v195Size] else 15.sp,""")
    shelf = edit(shelf, """    modifier: Modifier = Modifier,
    content: LazyListScope.() -> Unit""", """    modifier: Modifier = Modifier,
    largeVod: Boolean = false,
    content: LazyListScope.() -> Unit""")
    shelf = edit(shelf, """    BoxWithConstraints(modifier.padding(bottom = if (isTv) V2005ShelfLayout.safeBottom.dp else 0.dp)) {
        val budget = V2005ShelfLayout.posterBudget(maxHeight.value, LocalDensity.current.fontScale)""", """    BoxWithConstraints(modifier.padding(bottom = if (largeVod) V2112VodPosterPolicy.safeBottom.dp else if (isTv) V2005ShelfLayout.safeBottom.dp else 0.dp)) {
        val budget = if (largeVod) V2112VodPosterPolicy.posterBudget(maxHeight.value, LocalDensity.current.fontScale)
            else V2005ShelfLayout.posterBudget(maxHeight.value, LocalDensity.current.fontScale)""")
    preview = edit(preview, """internal val LocalV196PosterHeight = compositionLocalOf { 10000.dp }""", """internal val LocalV196PosterHeight = compositionLocalOf { 10000.dp }
internal val LocalV2112LargeVod = compositionLocalOf { false }
internal val LocalV2112VodParents = compositionLocalOf<Map<Pair<String, String>, MediaEntry>> { emptyMap() }""")
    preview = edit(preview, """    accent: Color, settings: V195LibrarySettings, modifier: Modifier = Modifier, fullscreenRequest: Int = 0
""", """    accent: Color, settings: V195LibrarySettings, modifier: Modifier = Modifier, fullscreenRequest: Int = 0,
    parents: Map<Pair<String, String>, MediaEntry> = emptyMap()
""")
    preview = edit(preview, """    val candidate = (selected ?: remembered)?.takeIf { it.kind == MediaKind.MOVIE || it.kind == MediaKind.SERIES }
    val item = candidate ?: fallback
    val detail = item?.let { u.details[it.resumeKey] ?: it }""", """    val candidate = selected ?: remembered
    val item = V2112VodSelection.current(selected, remembered, fallback)
    val parent = item?.let { V2112VodSelection.parent(it, parents) }
    val detail = item?.let { original ->
        val display = parent ?: original
        u.details[display.resumeKey] ?: display
    }
    val heading = item?.let { V2112VodSelection.heading(it, parent) }.orEmpty()""")
    preview = edit(preview, """        if (selected == null || candidate == null || !allowed) return@LaunchedEffect""", """        if (selected == null || candidate == null || !allowed ||
            (candidate.kind != MediaKind.MOVIE && candidate.kind != MediaKind.SERIES)) return@LaunchedEffect""")
    preview = edit(preview, """    val trailer = if (allowed && candidate != null && item?.resumeKey == candidate.resumeKey)""", """    val trailer = if (allowed && candidate != null && item?.resumeKey == candidate.resumeKey &&
        (candidate.kind == MediaKind.MOVIE || candidate.kind == MediaKind.SERIES))""")
    preview = edit(preview, """        val videoWidth = maxWidth * .50f
        val canPreview = videoWidth >= 200.dp && maxHeight >= 200.dp
        val compact = maxHeight < 180.dp
        if (item != null && detail != null) {""", """        val videoWidth = maxWidth * .50f
        val canPreview = videoWidth >= 200.dp && maxHeight >= 200.dp
        val compact = maxHeight < 180.dp
        val scaledLine = 24.dp * androidx.compose.ui.platform.LocalDensity.current.fontScale.coerceAtLeast(1f)
        val availablePreviewHeight = maxHeight
        if (maxHeight <= 0.dp) {
            // The focused title is already shown in the existing top bar.
        } else if (maxHeight < 140.dp && item != null && detail != null) {
            Row(Modifier.fillMaxSize().padding(horizontal = 16.dp, vertical = 2.dp),
                verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.Center) {
                    Text(heading, color = Color.White, fontSize = 21.sp, lineHeight = 24.sp,
                        maxLines = if (availablePreviewHeight >= scaledLine * 2 + 4.dp) 2 else 1,
                        fontWeight = FontWeight.Black, overflow = TextOverflow.Ellipsis)
                    if (availablePreviewHeight >= scaledLine * 3 + 4.dp) {
                        val metadata = if (locked || detailLocked) epiText("PIN erforderlich") else
                            listOf(detail.year, detail.genre, detail.rating.takeIf { it.isNotBlank() }?.let { "★ $it" }.orEmpty())
                                .filter { it.isNotBlank() }.joinToString(" · ")
                        if (metadata.isNotBlank()) Text(metadata, color = Color.White.copy(.91f), fontSize = 15.sp,
                            maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                }
                if (trailer != null && availablePreviewHeight >= 48.dp) {
                    TextButton(onClick = { fullscreen = true }) { Text("▶ Trailer", color = Color.White, fontSize = 16.sp) }
                }
            }
        } else if (item != null && detail != null) {""")
    preview = edit(preview, """                    Text(detail.name, color = Color.White, fontSize = 24.sp, lineHeight = 27.sp,""", """                    Text(heading, color = Color.White, fontSize = 24.sp, lineHeight = 27.sp,""")
    preview = edit(preview, """                                V128MediaArtwork(detail, Modifier.fillMaxSize(), ContentScale.Fit)""", """                                V128MediaArtwork(if (locked) item else detail, Modifier.fillMaxSize(), ContentScale.Fit)""")
    preview = edit(preview, """                    } else V128MediaArtwork(detail, Modifier.fillMaxSize(), ContentScale.Fit)""", """                    } else V128MediaArtwork(if (locked) item else detail, Modifier.fillMaxSize(), ContentScale.Fit)""")
    outputs = {ui / "V060CinematicHub.kt": hub, ui / "V195LibraryPreview.kt": preview,
        ui / "V2005ShelfLayout.kt": shelf,
        ui / "BrowserRows.kt": browser,
        ui / "V2112VodPosterPolicy.kt": (HERE / "V2112VodPosterPolicy.kt").read_text(),
        test / "V2112VodPosterPolicyTest.kt": (HERE / "V2112VodPosterPolicyTest.kt").read_text(),
        test / "V2112VodPosterUiTest.kt": (HERE / "V2112VodPosterUiTest.kt").read_text()}
    for p in list(outputs)[4:]:
        if p.exists(): raise RuntimeError(f"Already present: {p}")
    for p, content in outputs.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
    print("Large TV movie/series posters and selected-title preview staged; no build or release.")

if __name__ == "__main__":
    apply(Path(sys.argv[1]))
