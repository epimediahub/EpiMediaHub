package de.epimediahub.app.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.itemsIndexed as gridItemsIndexed
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import de.epimediahub.app.MainViewModel
import de.epimediahub.app.R
import de.epimediahub.app.model.ContinueItem
import de.epimediahub.app.model.MediaEntry

@Composable
internal fun V2003SeriesScreen(vm: MainViewModel, series: MediaEntry, accent: Color, isTv: Boolean, senior: Boolean) {
    val u by vm.ui.collectAsState()
    val ordered = remember(u.items) { V2003SeriesPolicy.ordered(u.items) }
    val finished = remember(ordered, u.continueWatching, u.recentlyWatched) {
        ordered.filter { vm.v2003EpisodeCompleted(it) }.map { it.resumeKey }.toSet()
    }
    BackHandler { vm.back() }
    V2003SeriesBrowser(series, ordered, u.continueWatching, u.recentlyWatched, finished,
        u.loading, u.error, accent, isTv, senior, onBack = { vm.back() }, onEpisode = { vm.play(it, ordered) })
}

@Composable
internal fun V2003SeriesBrowser(
    series: MediaEntry, ordered: List<MediaEntry>, continuing: List<ContinueItem>, recent: List<MediaEntry>,
    completed: Set<String>, loading: Boolean, error: String, accent: Color, isTv: Boolean, senior: Boolean,
    onBack: () -> Unit, onEpisode: (MediaEntry) -> Unit
) {
    val seasons = remember(ordered) { ordered.groupBy { it.season } }
    val seasonIds = remember(seasons) { seasons.keys.sorted() }
    val memory = "episodes:" + series.resumeKey
    val scope = "$memory:series2003:${if (senior) "senior" else "normal"}"
    var selected by remember(memory, seasonIds) { mutableStateOf(V2003SeriesPolicy.initialSeason(ordered,
        V111MenuMemory.text("$memory:season").toIntOrNull(), recent)) }
    val selection = selected
    val entries = selection?.let { seasons[it] }.orEmpty()
    val artwork = remember(series.image, ordered) { V2003SeriesPolicy.distinctArtwork(series, ordered) }
    val progress = remember(continuing) { continuing.associateBy { it.media.resumeKey } }
    val started = remember(recent) { recent.map { it.resumeKey }.toSet() }
    val compact = LocalConfiguration.current.screenWidthDp < 600 && !isTv
    // Keep the existing theme backdrop and tune each surface to its active accent.
    val panel = lerp(Color(0xFF0A1017), accent, .10f).copy(alpha = .96f)
    val tile = lerp(Color(0xFF141E29), accent, .19f)
    val selectedTile = lerp(Color(0xFF101A26), accent, .42f)
    val shape = RoundedCornerShape(14.dp)
    fun choose(season: Int) {
        selected = season
        V111MenuMemory.rememberText("$memory:season", season.toString())
    }
    var chooser by remember(memory) { mutableStateOf(false) }
    val selector = remember(scope) { FocusRequester() }
    var restoreSelector by remember(scope) { mutableStateOf(false) }
    val selectorKey = "$scope:selector"
    val rowsKey = "$scope:episodes:$selection"
    val railKey = "$scope:seasons"
    val hasPrevious = V111MenuMemory.id(rowsKey).isNotBlank() && V111MenuMemory.ownsFocus(rowsKey, scope)
    val useRail = senior && !compact
    // Do not steal focus from an episode restored after playback.
    LaunchedEffect(scope, selection != null, restoreSelector) {
        if (selection != null && isTv && !useRail && (!hasPrevious || restoreSelector)) {
            withFrameNanos { }
            runCatching { selector.requestFocus() }
            restoreSelector = false
        }
    }
    Column(Modifier.fillMaxSize().testTag(if (senior) "series-senior" else "series-normal")) {
        EpiTopBar(series.name, R.drawable.brand_header, onBack)
        LoadingOrError(loading, error)
        if (!loading && seasonIds.isEmpty()) {
            if (error.isBlank()) EmptyState("Keine Episoden", "Für diese Serie wurden keine Folgen geliefert.")
        } else if (selection != null) {
            if (useRail) {
                Row(Modifier.fillMaxSize().padding(horizontal = 16.dp, vertical = 6.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    val railState = v111RememberLazyListState(railKey)
                    val first = remember(scope) { FocusRequester() }
                    val initialSeason = remember(scope, seasonIds) { selection }
                    val fresh = remember(scope) { V111MenuMemory.id(railKey).isBlank() && !hasPrevious }
                    Column(Modifier.widthIn(min = 132.dp).weight(.28f).fillMaxHeight().background(panel, shape).padding(10.dp)) {
                        Text("Staffeln", color = Color.White, fontSize = 22.sp, fontWeight = FontWeight.Bold, modifier = Modifier.padding(4.dp))
                        LazyColumn(Modifier.weight(1f).fillMaxWidth().testTag("series-season-rail"), state = railState, verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            itemsIndexed(seasonIds, key = { _, id -> id }) { index, id ->
                                V2003SeasonTile(id, seasons[id].orEmpty().size, selection == id, tile, selectedTile, true,
                                    v111RememberFocus(railKey, id.toString(), index, isTv, scopeKey = scope)
                                        .then(if (id == initialSeason && fresh) Modifier.focusRequester(first) else Modifier)) { choose(id) }
                            }
                        }
                    }
                    LaunchedEffect(scope, seasonIds) {
                        if (isTv && fresh) {
                            val index = seasonIds.indexOf(initialSeason).coerceAtLeast(0)
                            railState.scrollToItem(index)
                            withFrameNanos { }
                            runCatching { first.requestFocus() }
                        }
                    }
                    Column(Modifier.weight(.72f).fillMaxHeight().background(panel, shape).padding(10.dp)) {
                        Text(V2003SeriesPolicy.seasonLabel(selection), color = Color.White, fontSize = 24.sp,
                            fontWeight = FontWeight.Bold, modifier = Modifier.padding(4.dp).testTag("series-active-season"))
                        V2003EpisodeList(entries, series, progress, started, completed, rowsKey, scope, tile, accent, isTv, onEpisode)
                    }
                }
            } else {
                Column(Modifier.fillMaxSize().padding(horizontal = if (isTv) 16.dp else 12.dp, vertical = 6.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Row(Modifier.fillMaxWidth().background(panel, shape).padding(10.dp), verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        if (!senior && (series.image.isNotBlank() || LocalV128ArtworkLocked.current(series))) {
                            Box(Modifier.size(width = if (isTv) 64.dp else 46.dp, height = if (isTv) 90.dp else 64.dp).clip(RoundedCornerShape(8.dp)).background(tile)) {
                                V128MediaArtwork(series, Modifier.fillMaxSize())
                            }
                        }
                        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Row(Modifier.fillMaxWidth().heightIn(min = if (isTv) 54.dp else 48.dp)
                                .focusRequester(selector).then(v111RememberFocus(selectorKey, "select", 0, isTv, scopeKey = scope))
                                .clip(shape).background(selectedTile).border(1.dp, accent.copy(alpha = .75f), shape)
                                .v114FocusRing().clickable { chooser = true }.testTag("series-season-selector").padding(horizontal = 14.dp, vertical = 8.dp),
                                verticalAlignment = Alignment.CenterVertically) {
                                Text(V2003SeriesPolicy.seasonLabel(selection), color = Color.White,
                                    fontSize = if (isTv || senior) 23.sp else 20.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f).testTag("series-active-season"))
                                if (!compact) Text("${entries.size} Folgen", color = Color.White, fontSize = 14.sp)
                                Spacer(Modifier.width(10.dp))
                                Icon(Icons.Default.KeyboardArrowDown, "Staffel auswählen", tint = Color.White, modifier = Modifier.size(26.dp))
                            }
                        }
                    }
                    Box(Modifier.weight(1f).fillMaxWidth().background(panel, shape).padding(8.dp)) {
                        if (senior) V2003EpisodeList(entries, series, progress, started, completed, rowsKey, scope, tile, accent, isTv, onEpisode)
                        else {
                            val showArtwork = entries.any { it.image.trim() in artwork }
                            LazyVerticalGrid(columns = GridCells.Fixed(if (isTv) 3 else 2), state = v111RememberLazyGridState(rowsKey),
                                modifier = Modifier.fillMaxSize().testTag("series-episode-grid"), contentPadding = PaddingValues(4.dp),
                                horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                gridItemsIndexed(entries, key = { index, item -> V2003SeriesPolicy.episodeKey(item, index) }) { index, episode ->
                                    V2003EpisodeTile(series, episode, progress[episode.resumeKey], episode.resumeKey in started,
                                        episode.resumeKey in completed, tile, accent, false, isTv, showArtwork,
                                        episode.image.trim() in artwork, v111RememberFocus(rowsKey, V2003SeriesPolicy.episodeKey(episode, index), index, isTv, scopeKey = scope)) {
                                        onEpisode(episode)
                                    }
                                }
                            }
                        }
                    }
                }
                if (chooser) V2003SeasonDialog(seasonIds, seasons.mapValues { it.value.size }, selection, tile, selectedTile, panel, isTv,
                    onClose = { chooser = false; restoreSelector = true }, onChoose = { choose(it); chooser = false; restoreSelector = true })
            }
        }
    }
}

@Composable
private fun V2003SeasonTile(id: Int, count: Int, selected: Boolean, tile: Color, selectedTile: Color, large: Boolean,
    modifier: Modifier = Modifier, onClick: () -> Unit) {
    val shape = RoundedCornerShape(10.dp)
    Row(modifier.fillMaxWidth().heightIn(min = if (large) 58.dp else 48.dp).clip(shape)
        .background(if (selected) selectedTile else tile).v114FocusRing().clickable(onClick = onClick)
        .testTag("series-season-$id").padding(horizontal = 12.dp, vertical = 9.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(V2003SeriesPolicy.seasonLabel(id), color = Color.White, fontSize = if (large) 21.sp else 18.sp,
                fontWeight = FontWeight.Bold, maxLines = 2, overflow = TextOverflow.Ellipsis)
            Text("$count Folgen", color = Color.White.copy(alpha = .86f), fontSize = 14.sp)
        }
        if (selected) Icon(Icons.Default.Check, "Ausgewählt", tint = Color.White)
    }
}

@Composable
private fun V2003SeasonDialog(seasons: List<Int>, counts: Map<Int, Int>, selected: Int, tile: Color, selectedTile: Color,
    panel: Color, isTv: Boolean, onClose: () -> Unit, onChoose: (Int) -> Unit) {
    val target = remember(selected) { FocusRequester() }
    val state = rememberLazyListState(initialFirstVisibleItemIndex = seasons.indexOf(selected).coerceAtLeast(0))
    Dialog(onDismissRequest = onClose, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Column(Modifier.fillMaxWidth(if (isTv) .48f else .90f).widthIn(max = 520.dp).fillMaxHeight(.82f)
            .background(panel.copy(alpha = 1f), RoundedCornerShape(18.dp)).padding(18.dp).testTag("series-season-dialog"), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Staffel auswählen", color = Color.White, fontSize = 24.sp, fontWeight = FontWeight.Bold)
            LazyColumn(Modifier.weight(1f).fillMaxWidth().testTag("series-season-dialog-list"), state = state, verticalArrangement = Arrangement.spacedBy(7.dp)) {
                itemsIndexed(seasons, key = { _, id -> id }) { _, id ->
                    V2003SeasonTile(id, counts[id] ?: 0, id == selected, tile, selectedTile, isTv,
                        if (id == selected) Modifier.focusRequester(target) else Modifier) { onChoose(id) }
                }
            }
            TextButton(onClick = onClose, modifier = Modifier.fillMaxWidth().v114FocusRing()) { Text("Schließen", color = Color.White, fontSize = 17.sp) }
        }
        LaunchedEffect(selected) {
            if (isTv) {
                withFrameNanos { }
                runCatching { target.requestFocus() }
            }
        }
    }
}

@Composable
private fun V2003EpisodeList(entries: List<MediaEntry>, series: MediaEntry, progress: Map<String, ContinueItem>, started: Set<String>,
    completed: Set<String>, rowsKey: String, scope: String, tile: Color, accent: Color, isTv: Boolean, onEpisode: (MediaEntry) -> Unit) {
    LazyColumn(Modifier.fillMaxSize().testTag("series-episode-list"), state = v111RememberLazyListState(rowsKey),
        contentPadding = PaddingValues(4.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        itemsIndexed(entries, key = { index, item -> V2003SeriesPolicy.episodeKey(item, index) }) { index, episode ->
            V2003EpisodeTile(series, episode, progress[episode.resumeKey], episode.resumeKey in started, episode.resumeKey in completed,
                tile, accent, true, isTv, false, false, v111RememberFocus(rowsKey, V2003SeriesPolicy.episodeKey(episode, index), index, isTv, scopeKey = scope)) { onEpisode(episode) }
        }
    }
}

@Composable
private fun V2003EpisodeTile(series: MediaEntry, episode: MediaEntry, progress: ContinueItem?, started: Boolean, completed: Boolean,
    tile: Color, accent: Color, senior: Boolean, isTv: Boolean, showArtwork: Boolean, genuineArtwork: Boolean, modifier: Modifier, onClick: () -> Unit) {
    val shape = RoundedCornerShape(12.dp)
    val title = V2003SeriesPolicy.title(series, episode)
    Column(modifier.fillMaxWidth().clip(shape).background(tile).v114FocusRing().clickable(onClick = onClick)
        .testTag("series-episode-${episode.season}-${episode.episode}").padding(if (senior) 14.dp else 9.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        if (showArtwork) {
            Box(Modifier.fillMaxWidth().aspectRatio(16f / 9f).clip(RoundedCornerShape(8.dp))
                .background(Color(0xFF111A24)), contentAlignment = Alignment.Center) {
                if (genuineArtwork || LocalV128ArtworkLocked.current(episode)) V128MediaArtwork(episode, Modifier.fillMaxSize())
                else Icon(Icons.Default.PlayArrow, null, tint = Color.White.copy(alpha = .85f), modifier = Modifier.size(38.dp))
            }
        }
        Row(Modifier.heightIn(min = if (senior) 48.dp else 42.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            if (senior || !showArtwork) Icon(if (LocalV128ArtworkLocked.current(episode)) Icons.Default.Lock else Icons.Default.PlayArrow,
                null, tint = Color.White, modifier = Modifier.size(if (senior) 32.dp else 24.dp))
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(V2003SeriesPolicy.episodeLabel(episode), color = Color.White,
                    fontSize = if (senior) 23.sp else if (isTv) 20.sp else 17.sp, fontWeight = FontWeight.Bold)
                if (title.isNotBlank()) Text(title, color = Color.White.copy(alpha = .90f), fontSize = if (senior) 17.sp else 14.sp,
                    maxLines = 2, overflow = TextOverflow.Ellipsis)
                val state = when {
                    progress != null -> "Fortsetzen"
                    completed -> "Angesehen"
                    started -> "Bereits gestartet"
                    else -> ""
                }
                val duration = episode.duration.takeUnless { it.isBlank() || it.equals("null", true) || it == "0" }.orEmpty()
                val subtitle = listOf(duration, state).filter { it.isNotBlank() }.joinToString(" · ")
                if (subtitle.isNotBlank()) Text(subtitle, color = Color.White.copy(alpha = .85f), fontSize = if (senior) 15.sp else 12.sp, maxLines = 2)
            }
            if (completed && progress == null) Icon(Icons.Default.CheckCircle, "Angesehen", tint = Color.White, modifier = Modifier.size(23.dp))
        }
        if (progress != null && progress.progress > 0f) LinearProgressIndicator(progress = { progress.progress }, modifier = Modifier.fillMaxWidth().height(4.dp), color = accent)
    }
}
