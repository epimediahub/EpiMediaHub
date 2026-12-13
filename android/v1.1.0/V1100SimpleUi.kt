package de.epimediahub.app.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.TextButton
import androidx.compose.runtime.saveable.rememberSaveable
import de.epimediahub.app.MainViewModel
import de.epimediahub.app.Screen
import de.epimediahub.app.data.V163Epg
import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import de.epimediahub.app.R

private val V1100Bg = Color(0xFF080F1D)
private val V1100TileBg = Color(0xFF202D43)
private val V1100Focus = Color(0xFF1261BA)
private val V1100Outline = Color(0xFFB8E5FF)
private val V1100Secondary = Color(0xFFDCE6F3)

@Composable
private fun V1100Tile(label: String, modifier: Modifier, icon: Int? = null,
    subtitle: String? = null, onFocus: () -> Unit = {}, onClick: () -> Unit) {
    var focused by remember { mutableStateOf(false) }
    val compact = androidx.compose.ui.platform.LocalConfiguration.current.screenWidthDp < 600
    val shape = RoundedCornerShape(14.dp)
    Row(modifier.clip(shape)
        .background(if (focused) V1100Focus else V1100TileBg)
        .border(if (focused) 4.dp else 1.dp, if (focused) V1100Outline else Color(0xFF526783), shape)
        .onFocusChanged { state ->
            focused = state.isFocused
            if (state.isFocused) onFocus()
        }
        .clickable(onClick = onClick)
        .padding(horizontal = if (compact) 9.dp else 18.dp, vertical = 9.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.Center) {
        if (icon != null && !compact) {
            Image(painterResource(icon), null, Modifier.size(43.dp), contentScale = ContentScale.Fit)
            Spacer(Modifier.width(14.dp))
        }
        Column(horizontalAlignment = Alignment.Start) {
            Text(label, color = Color.White, fontSize = if (compact) 19.sp else 24.sp, fontWeight = FontWeight.Bold,
                maxLines = 2, overflow = TextOverflow.Ellipsis)
            if (subtitle != null) Text(subtitle, color = V1100Secondary, fontSize = 17.sp,
                maxLines = 2, overflow = TextOverflow.Ellipsis)
        }
    }
}


@Composable
internal fun V1100SimpleHome(
    onLive: () -> Unit, onMovies: () -> Unit, onSeries: () -> Unit,
    onFavorites: () -> Unit, onContinue: () -> Unit, onSettings: () -> Unit
) {
    val compact = androidx.compose.ui.platform.LocalConfiguration.current.screenWidthDp < 600
    var last by rememberSaveable { mutableIntStateOf(0) }
    val first = remember { FocusRequester() }
    fun target(i: Int) = if (i == last) Modifier.focusRequester(first) else Modifier
    LaunchedEffect(Unit) { runCatching { first.requestFocus() } }
    Column(Modifier.fillMaxSize().background(V1100Bg).padding(horizontal = if (compact) 12.dp else 32.dp, vertical = 14.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Image(painterResource(R.drawable.brand_header), "EpiMediaHub",
                Modifier.weight(1f).widthIn(max = 220.dp).height(63.dp), contentScale = ContentScale.Fit)
            Spacer(Modifier.width(12.dp))
            V1100Tile("Einstellungen", Modifier.height(54.dp).then(target(5)), R.drawable.icon_settings, onClick = { last = 5; onSettings() })
        }
        Text("Was möchten Sie heute anschauen?", color = Color.White, fontSize = if (compact) 22.sp else 27.sp,
            fontWeight = FontWeight.Bold)
        Row(Modifier.fillMaxWidth().weight(1f), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            V1100Tile("Live-TV", Modifier.weight(1f).fillMaxHeight().then(target(0)),
                R.drawable.icon_live, onClick = { last = 0; onLive() })
            V1100Tile("Filme", Modifier.weight(1f).fillMaxHeight().then(target(1)),
                R.drawable.icon_movies, onClick = { last = 1; onMovies() })
        }
        Row(Modifier.fillMaxWidth().weight(1f), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            V1100Tile("Serien", Modifier.weight(1f).fillMaxHeight().then(target(2)),
                R.drawable.icon_series, onClick = { last = 2; onSeries() })
            V1100Tile("Favoriten", Modifier.weight(1f).fillMaxHeight().then(target(3)), onClick = { last = 3; onFavorites() })
        }
        V1100Tile("Zuletzt angesehen", Modifier.fillMaxWidth().height(62.dp).then(target(4)), onClick = { last = 4; onContinue() })
    }
}

@Composable
internal fun V1100Browser(vm: MainViewModel, accent: Color, isTv: Boolean) {
    val u by vm.ui.collectAsState()
    val kind = MediaKind.LIVE
    val profile = u.active?.id.orEmpty()
    val categories = remember(u.categories, u.catalogRows, u.hiddenCategoryIds) {
        u.categories.filter { it.id !in u.hiddenCategoryIds && !u.catalogRows[it.id].isNullOrEmpty() }
    }
    var selected by remember(profile) { mutableStateOf(vm.rememberedLibraryCategory(kind)) }
    val category = categories.firstOrNull { it.id == selected } ?: categories.firstOrNull()
    var picker by remember { mutableStateOf(false) }
    BackHandler { if (picker) picker = false else vm.back() }
    if (u.loading || u.catalogRowsLoading) {
        V128LoadingPanel("Sender werden geladen …", "", accent, isTv)
        return
    }
    if (category == null) {
        Column(Modifier.fillMaxSize().background(V1100Bg).padding(24.dp)) {
            Text(u.error.ifBlank { "Keine sichtbaren Sender" }, color = Color.White, fontSize = 24.sp)
            V1100Tile("Zurück", Modifier.padding(top = 16.dp), onClick = vm::back)
        }
        return
    }
    if (picker) {
        AlertDialog(
            onDismissRequest = { picker = false }, containerColor = V1100Bg,
            title = { Text("Sendergruppe wählen", color = Color.White) },
            text = {
                val index = categories.indexOf(category).coerceAtLeast(0)
                val focus = remember { FocusRequester() }
                LazyColumn(state = rememberLazyListState(index), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    itemsIndexed(categories, key = { _, c -> c.id }) { i, c ->
                        V1100Tile(c.name, Modifier.fillMaxWidth().then(
                            if (index == i) Modifier.focusRequester(focus) else Modifier
                        ), onClick = {
                            vm.rememberLibraryCategory(kind, c.id)
                            selected = c.id
                            picker = false
                        })
                    }
                }
                LaunchedEffect(Unit) { runCatching { focus.requestFocus() } }
            }, confirmButton = { TextButton(onClick = { picker = false }) { Text("Zurück") } }
        )
    }
    val entries = u.catalogRows[category.id].orEmpty()
    key(profile, category.id) {
        val lineup by produceState<V1100Lineup?>(null, entries) {
            value = null
            value = withContext(Dispatchers.Default) { V1100Lineup(entries, profile) }
        }
        val book = lineup
        if (book == null) V128LoadingPanel("Sender werden sortiert …", "", accent, isTv)
        else key(book) { V1100SimpleChannelList(vm, book, category.id, category.name) { picker = true } }
    }
}

@Composable
private fun V1100SimpleChannelList(vm: MainViewModel, book: V1100Lineup,
    categoryId: String, categoryName: String, onCategories: () -> Unit) {
    val u by vm.ui.collectAsState()
    val rows = book.stations
    val initial = remember(book) {
        book.position(u.liveBackgroundPlayer?.item?.id ?: vm.browserSelectedId(MediaKind.LIVE, categoryId))
            .coerceAtLeast(0)
    }
    var index by remember(book) { mutableIntStateOf(initial) }
    val active = rows.getOrNull(index)
    val focus = remember { FocusRequester() }
    val list = rememberLazyListState(initial)
    LaunchedEffect(book) {
        if (rows.isNotEmpty()) list.scrollToItem(initial)
        withFrameNanos { }
        runCatching { focus.requestFocus() }
    }
    LaunchedEffect(active) {
        if (active == null) return@LaunchedEffect
        vm.rememberBrowserPosition(MediaKind.LIVE, categoryId, index, active.first.id)
        delay(200L)
        if (!vm.isContentLocked(active.first)) vm.ensureEpg(active.first)
    }
    Column(Modifier.fillMaxSize().background(V1100Bg).padding(18.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            V1100Tile("Zurück", Modifier.height(58.dp), onClick = vm::back)
            V1100Tile("Gruppe: $categoryName  ▾", Modifier.weight(1f).height(58.dp)
                .then(if (rows.isEmpty()) Modifier.focusRequester(focus) else Modifier), onClick = onCategories)
        }
        if (rows.isEmpty()) Text("Keine Sender in dieser Gruppe", color = Color.White, fontSize = 22.sp)
        BoxWithConstraints(Modifier.weight(1f).fillMaxWidth()) {
            val wide = maxWidth >= 660.dp
            val channels: @Composable (Modifier) -> Unit = { modifier ->
                LazyColumn(modifier, state = list, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    itemsIndexed(rows, key = { _, row -> row.key }) { i, row ->
                        V1100Tile("${i + 1}   ${row.name}", Modifier.fillMaxWidth().heightIn(min = 60.dp)
                            .then(if (i == initial) Modifier.focusRequester(focus) else Modifier),
                            onFocus = { index = i }, onClick = {
                                vm.rememberLibraryCategory(MediaKind.LIVE, categoryId)
                                vm.rememberBrowserPosition(MediaKind.LIVE, categoryId, i, row.first.id)
                                vm.v1100Open(book, row)
                            })
                    }
                }
            }
            val guide: @Composable (Modifier) -> Unit = { modifier ->
                if (active != null) {
                    val locked = vm.isContentLocked(active.first)
                    val programmes = if (locked) emptyList() else active.streams.firstNotNullOfOrNull {
                        u.epg[it.id]?.takeIf { data -> data.isNotEmpty() }
                    }.orEmpty()
                    val time = v163EpgClock(active.key, programmes)
                    val favorite = active.streams.firstOrNull { stream -> u.favorites.any { it.resumeKey == stream.resumeKey } }
                    Column(modifier.clip(RoundedCornerShape(14.dp)).background(V1100TileBg).padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(active.name, color = Color.White, fontSize = 26.sp,
                            fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        Text("Jetzt läuft", color = V1100Secondary, fontSize = 18.sp)
                        Text(if (locked) "PIN erforderlich" else V163Epg.current(programmes, time)?.title ?: "Keine Programminfo",
                            color = Color.White, fontSize = 22.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
                        if (wide) {
                            Text("Als Nächstes", color = V1100Secondary, fontSize = 18.sp)
                            Text(V163Epg.next(programmes, time)?.title ?: "Keine Programminfo",
                                color = Color.White, fontSize = 22.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
                        }
                        Spacer(Modifier.weight(1f))
                        if (!locked) V1100Tile(if (favorite == null) "☆ Merken" else "★ Entfernen",
                            Modifier.fillMaxWidth().heightIn(min = 54.dp), onClick = { vm.toggleFavorite(favorite ?: active.first) })
                    }
                }
            }
            if (wide) Row(Modifier.fillMaxSize(), horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                channels(Modifier.weight(1.25f).fillMaxHeight())
                guide(Modifier.weight(1f).fillMaxHeight())
            } else Column(Modifier.fillMaxSize(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                channels(Modifier.weight(1f).fillMaxWidth())
                guide(Modifier.height(212.dp).fillMaxWidth())
            }
        }
    }
}

@Composable
internal fun V1100Collection(vm: MainViewModel, entries: List<MediaEntry>, title: String) {
    val u by vm.ui.collectAsState()
    val profile = u.active?.id.orEmpty()
    val rows = remember(entries, profile) {
        val seen = mutableSetOf<Pair<String, String>>()
        entries.filter {
            it.kind != MediaKind.LIVE || seen.add(it.sourceProfileId.ifBlank { profile } to
                V1100StationGrouping.displayName(it.name).lowercase())
        }
    }
    val focus = remember { FocusRequester() }
    LaunchedEffect(Unit) { runCatching { focus.requestFocus() } }
    Column(Modifier.fillMaxSize().background(V1100Bg).padding(22.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        V1100Tile("Zurück", Modifier.focusRequester(focus), onClick = vm::back)
        Text(title, fontSize = 28.sp, color = Color.White, fontWeight = FontWeight.Bold)
        if (rows.isEmpty()) Text("Hier ist noch nichts gespeichert.", color = V1100Secondary, fontSize = 21.sp)
        LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            itemsIndexed(rows) { _, item ->
                V1100Tile(if (item.kind == MediaKind.LIVE) V1100StationGrouping.displayName(item.name) else item.name,
                    Modifier.fillMaxWidth().heightIn(min = 65.dp), onClick = {
                        if (item.kind == MediaKind.LIVE || item.kind == MediaKind.EPISODE) vm.play(item)
                        else vm.navigate(Screen.Details(item))
                    })
            }
        }
    }
}

/** Intended as a bottom overlay on the retained live video; not a replacement player. */
@Composable
internal fun V1100SimplePlayerControls(
    station: String, now: String, onPrevious: () -> Unit, onNext: () -> Unit,
    onChannels: () -> Unit
) {
    Column(Modifier.fillMaxWidth().background(V1100Bg.copy(alpha = .94f)).padding(18.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Text(station, maxLines = 1, overflow = TextOverflow.Ellipsis, color = Color.White, fontSize = 27.sp, fontWeight = FontWeight.Bold)
        if (now.isNotBlank()) Text(now, maxLines = 1, overflow = TextOverflow.Ellipsis, color = V1100Secondary, fontSize = 19.sp)
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            V1100Tile("◀ Zurück", Modifier.weight(1f).height(62.dp), onClick = onPrevious)
            V1100Tile("Senderliste", Modifier.weight(1f).height(62.dp), onClick = onChannels)
            V1100Tile("Weiter ▶", Modifier.weight(1f).height(62.dp), onClick = onNext)
        }
    }
}
