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
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.ui.platform.LocalContext
import de.epimediahub.app.data.V070WeatherClient
import de.epimediahub.app.data.V070WeatherSnapshot
import de.epimediahub.app.model.EpgItem
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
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

internal val V1100Bg = Color(0xFF0B2039)
internal val V1100TileBg = Color(0xFF183D60)
internal val V1100Focus = Color(0xFF125D91)
private val V1100Outline = Color(0xFFB8E5FF)
private val V1100Secondary = Color(0xFFDCE6F3)

@Composable
private fun V1100Tile(label: String, modifier: Modifier, icon: Int? = null,
    subtitle: String? = null, entry: MediaEntry? = null, onFocus: () -> Unit = {}, onClick: () -> Unit) {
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
        horizontalArrangement = if (entry != null) Arrangement.Start else Arrangement.Center) {
        if (entry != null) {
            V1101Picon(entry, Modifier.width(64.dp).height(42.dp))
            Spacer(Modifier.width(10.dp))
        }
        if (icon != null && !compact) {
            Image(painterResource(icon), null, Modifier.size(43.dp), contentScale = ContentScale.Fit)
            Spacer(Modifier.width(14.dp))
        }
        Column(horizontalAlignment = if (entry != null) Alignment.Start else Alignment.CenterHorizontally) {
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
    val context = LocalContext.current
    var weather by remember { mutableStateOf<V070WeatherSnapshot?>(V070WeatherClient.cached(context)) }
    LaunchedEffect(context) {
        while (true) {
            weather = V070WeatherClient.refresh(context)
            delay(15 * 60 * 1000L)
        }
    }
    val now = v1101Clock()
    Column(Modifier.fillMaxSize().background(V1100Bg).padding(horizontal = if (compact) 12.dp else 32.dp, vertical = 14.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.weight(1f), contentAlignment = Alignment.CenterStart) {
                Image(painterResource(R.drawable.brand_header), "EpiMediaHub",
                    Modifier.widthIn(max = 210.dp).height(52.dp), contentScale = ContentScale.Fit)
            }
            if (!compact) {
                V1101HomeStatus(now, weather)
                Spacer(Modifier.width(18.dp))
            }
            V1100Tile("Einstellungen", Modifier.height(54.dp).then(target(5)), R.drawable.icon_settings, onClick = { last = 5; onSettings() })
        }
        if (compact) V1101HomeStatus(now, weather)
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
    val screenWidth = androidx.compose.ui.platform.LocalConfiguration.current.screenWidthDp
    val wide = isTv || screenWidth >= 850
    if (picker && !wide) {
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
    val content: @Composable (Modifier) -> Unit = { modifier ->
    Box(modifier) {
    val entries = u.catalogRows[category.id].orEmpty()
    key(profile, category.id) {
        val lineup by produceState<V1100Lineup?>(null, entries) {
            value = null
            value = withContext(Dispatchers.Default) { V1100Lineup(entries, profile) }
        }
        val book = lineup
        if (book == null) V128LoadingPanel("Sender werden sortiert …", "", accent, isTv)
        else key(book) { V1100SimpleChannelList(vm, book, category.id, category.name, wide) { picker = true } }
    }
    }
    }
    if (wide) Row(Modifier.fillMaxSize().background(V1100Bg).padding(10.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Column(Modifier.width(if (screenWidth >= 850) 200.dp else 156.dp).fillMaxHeight().background(V1100TileBg, RoundedCornerShape(14.dp)).padding(10.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Kategorien", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 23.sp)
            LazyColumn(Modifier.weight(1f), state = rememberLazyListState(categories.indexOf(category).coerceAtLeast(0)),
                verticalArrangement = Arrangement.spacedBy(7.dp)) {
                itemsIndexed(categories, key = { _, c -> c.id }) { _, c ->
                    V1100Tile(if (c.id == category.id) "• ${c.name}" else c.name,
                        Modifier.fillMaxWidth().heightIn(min = 52.dp), onClick = {
                            vm.rememberLibraryCategory(kind, c.id)
                            selected = c.id
                        })
                }
            }
        }
        content(Modifier.weight(1f).fillMaxHeight())
    } else content(Modifier.fillMaxSize())
}

@Composable
private fun V1100SimpleChannelList(vm: MainViewModel, book: V1100Lineup,
    categoryId: String, categoryName: String, categoriesVisible: Boolean, onCategories: () -> Unit) {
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
            if (categoriesVisible) Text(categoryName, Modifier.weight(1f).align(Alignment.CenterVertically),
                color = Color.White, fontSize = 25.sp, fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
            else V1100Tile("Kategorien: $categoryName  ▾", Modifier.weight(1f).height(58.dp)
                .then(if (rows.isEmpty()) Modifier.focusRequester(focus) else Modifier), onClick = onCategories)
        }
        if (rows.isEmpty()) Text("Keine Sender in dieser Gruppe", color = Color.White, fontSize = 22.sp)
        BoxWithConstraints(Modifier.weight(1f).fillMaxWidth()) {
            val wide = maxWidth >= 560.dp
            val channels: @Composable (Modifier) -> Unit = { modifier ->
                LazyColumn(modifier, state = list, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    itemsIndexed(rows, key = { _, row -> row.key }) { i, row ->
                        V1100Tile("${i + 1}   ${row.name}", Modifier.fillMaxWidth().heightIn(min = 60.dp)
                            .then(if (i == initial) Modifier.focusRequester(focus) else Modifier),
                            entry = row.streams.firstOrNull { it.image.isNotBlank() && !vm.isContentLocked(it) },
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
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                            if (!locked) V1101Picon(active.first, Modifier.width(82.dp).height(54.dp))
                            Text(active.name, Modifier.weight(1f), color = Color.White, fontSize = 24.sp,
                                fontWeight = FontWeight.Bold, maxLines = 2, overflow = TextOverflow.Ellipsis)
                        }
                        if (locked) Text("PIN erforderlich", color = Color.White, fontSize = 22.sp)
                        else V1101Programme(programmes, time, wide)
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

/** Local presentation only; never owns playback or changes tune priority. */
@Composable
internal fun V1100SimplePlayerControls(
    station: String, now: String, onPrevious: () -> Unit, onNext: () -> Unit,
    onChannels: () -> Unit, entry: MediaEntry? = null, events: List<EpgItem> = emptyList()
) {
    val clock = v163EpgClock(entry?.resumeKey ?: station, events)
    Column(Modifier.fillMaxWidth().padding(horizontal = 24.dp, vertical = 16.dp)
        .background(V1100Bg.copy(alpha = .96f), RoundedCornerShape(18.dp))
        .border(1.dp, V1100Outline.copy(.45f), RoundedCornerShape(18.dp)).padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(9.dp)) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            if (entry != null) V1101Picon(entry, Modifier.width(100.dp).height(60.dp))
            Column(Modifier.weight(1f)) {
                Text(station, maxLines = 1, overflow = TextOverflow.Ellipsis, color = Color.White, fontSize = 26.sp, fontWeight = FontWeight.Bold)
                if (events.isEmpty() && now.isNotBlank()) Text(now, color = V1100Secondary, fontSize = 19.sp, maxLines = 1)
            }
            Text(v1101Time(clock), color = Color.White, fontSize = 23.sp, fontWeight = FontWeight.Bold)
        }
        if (events.isNotEmpty()) V1101Programme(events, clock, true)
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            V1100Tile("◀ Zurück", Modifier.weight(1f).height(54.dp), onClick = onPrevious)
            V1100Tile("Senderliste", Modifier.weight(1f).height(54.dp), onClick = onChannels)
            V1100Tile("Weiter ▶", Modifier.weight(1f).height(54.dp), onClick = onNext)
        }
    }
}

private fun v1101Time(seconds: Long) = SimpleDateFormat("HH:mm", Locale.getDefault()).format(Date(seconds * 1000))
@Composable private fun v1101Clock(): Long {
    var now by remember { mutableLongStateOf(System.currentTimeMillis() / 1000) }
    LaunchedEffect(Unit) { while (true) { delay(1000L); now = System.currentTimeMillis() / 1000 } }
    return now
}
@Composable private fun V1101HomeStatus(now: Long, weather: V070WeatherSnapshot?) {
    Row(horizontalArrangement = Arrangement.spacedBy(15.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text(v1101Time(now), fontSize = 26.sp, color = Color.White, fontWeight = FontWeight.Bold)
            Text(SimpleDateFormat("EEE, dd.MM.", Locale.getDefault()).format(Date(now * 1000)), fontSize = 15.sp, color = V1100Secondary)
        }
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text(weather?.let { "${it.temperatureC} °C" } ?: "Wetter", color = Color.White, fontSize = 21.sp, fontWeight = FontWeight.Bold)
            Text(weather?.description ?: "Nicht verfügbar", color = V1100Secondary, fontSize = 14.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
    }
}
@Composable private fun V1101Picon(entry: MediaEntry, modifier: Modifier) {
    Box(modifier.clip(RoundedCornerShape(8.dp)).background(Color(0xFFF4F7FA)).padding(5.dp),
        contentAlignment = Alignment.Center) {
        if (entry.image.isNotBlank()) V128MediaArtwork(entry, Modifier.fillMaxSize(), ContentScale.Fit)
        else Text("TV", color = V1100Focus, fontSize = 19.sp, fontWeight = FontWeight.Bold)
    }
}
@Composable private fun V1101Programme(events: List<EpgItem>, now: Long, showNext: Boolean) {
    val current = V163Epg.current(events, now)
    val next = V163Epg.next(events, now)
    Text(current?.let { "Jetzt · ${v1101Time(it.start)} – ${v1101Time(it.end)}" } ?: "Jetzt läuft",
        color = V1100Secondary, fontSize = 16.sp)
    Text(current?.title ?: "Keine Programminfo", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 21.sp,
        maxLines = 2, overflow = TextOverflow.Ellipsis)
    if (current != null) LinearProgressIndicator(
        progress = { ((now - current.start).toFloat() / (current.end - current.start).coerceAtLeast(1L)).coerceIn(0f,1f) },
        modifier = Modifier.fillMaxWidth().height(5.dp), color = V1100Outline, trackColor = V1100TileBg)
    if (showNext) Text(next?.let { "Danach · ${v1101Time(it.start)}  ${it.title}" } ?: "Danach · Keine Programminfo",
        color = V1100Secondary, fontSize = 17.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
}
internal val LocalV1101SeniorSkin = compositionLocalOf { false }
@Composable internal fun V1101VodSkin(enabled: Boolean, content: @Composable () -> Unit) {
    if (!enabled) content()
    else CompositionLocalProvider(LocalV1101SeniorSkin provides true) {
        MaterialTheme(colorScheme = darkColorScheme(primary = V1100Outline, background = V1100Bg,
            surface = V1100TileBg, onSurface = Color.White, onBackground = Color.White)) {
            Box(Modifier.fillMaxSize().background(V1100Bg)) { content() }
        }
    }
}

internal fun V1100OutlineColor() = V1100Outline
