package de.epimediahub.app.ui

import android.content.Context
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

/** Proposed on-device preference; normal UI is the default for existing installs. */
internal object V1100SimplePreferences {
    private const val FILE = "epimedia_simple_mode"
    fun enabled(context: Context): Boolean =
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).getBoolean("enabled", false)
    fun setEnabled(context: Context, enabled: Boolean) {
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).edit().putBoolean("enabled", enabled).apply()
    }
}

private val V1100Bg = Color(0xFF080F1D)
private val V1100TileBg = Color(0xFF202D43)
private val V1100Focus = Color(0xFF1261BA)
private val V1100Outline = Color(0xFFB8E5FF)
private val V1100Secondary = Color(0xFFDCE6F3)

@Composable
private fun V1100Tile(label: String, modifier: Modifier, icon: Int? = null,
    subtitle: String? = null, onFocus: () -> Unit = {}, onClick: () -> Unit) {
    var focused by remember { mutableStateOf(false) }
    val shape = RoundedCornerShape(14.dp)
    Row(modifier.clip(shape)
        .background(if (focused) V1100Focus else V1100TileBg)
        .border(if (focused) 4.dp else 1.dp, if (focused) V1100Outline else Color(0xFF526783), shape)
        .onFocusChanged { state ->
            focused = state.isFocused
            if (state.isFocused) onFocus()
        }
        .clickable(onClick = onClick)
        .padding(horizontal = 20.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.Center) {
        if (icon != null) {
            Image(painterResource(icon), null, Modifier.size(43.dp), contentScale = ContentScale.Fit)
            Spacer(Modifier.width(14.dp))
        }
        Column(horizontalAlignment = Alignment.Start) {
            Text(label, color = Color.White, fontSize = 25.sp, fontWeight = FontWeight.Bold,
                maxLines = 2, overflow = TextOverflow.Ellipsis)
            if (subtitle != null) Text(subtitle, color = V1100Secondary, fontSize = 17.sp,
                maxLines = 2, overflow = TextOverflow.Ellipsis)
        }
    }
}

/** Callback-based prototype to be wired to the existing home navigation. */
@Composable
internal fun V1100SimpleHome(
    onLive: () -> Unit, onMovies: () -> Unit, onSeries: () -> Unit,
    onFavorites: () -> Unit, onContinue: () -> Unit, onSettings: () -> Unit
) {
    val first = remember { FocusRequester() }
    LaunchedEffect(Unit) { runCatching { first.requestFocus() } }
    Column(Modifier.fillMaxSize().background(V1100Bg).padding(horizontal = 32.dp, vertical = 18.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Image(painterResource(R.drawable.brand_header), "EpiMediaHub",
                Modifier.width(220.dp).height(63.dp), contentScale = ContentScale.Fit)
            Spacer(Modifier.weight(1f))
            V1100Tile("Einstellungen", Modifier.height(54.dp), R.drawable.icon_settings, onClick = onSettings)
        }
        Text("Was möchten Sie heute anschauen?", color = Color.White, fontSize = 27.sp,
            fontWeight = FontWeight.Bold)
        Row(Modifier.fillMaxWidth().weight(1f), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            V1100Tile("Live-TV", Modifier.weight(1f).fillMaxHeight().focusRequester(first),
                R.drawable.icon_live, onClick = onLive)
            V1100Tile("Filme", Modifier.weight(1f).fillMaxHeight(),
                R.drawable.icon_movies, onClick = onMovies)
        }
        Row(Modifier.fillMaxWidth().weight(1f), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            V1100Tile("Serien", Modifier.weight(1f).fillMaxHeight(),
                R.drawable.icon_series, onClick = onSeries)
            V1100Tile("Favoriten", Modifier.weight(1f).fillMaxHeight(), onClick = onFavorites)
        }
        V1100Tile("Zuletzt angesehen", Modifier.fillMaxWidth().height(62.dp), onClick = onContinue)
    }
}

internal data class V1100ChannelRow(
    val key: String, val name: String, val now: String = "", val next: String = ""
)

/** Render logical stations rather than raw stream variants. No hidden variant or technical quality labels. */
@Composable
internal fun V1100SimpleChannelList(
    rows: List<V1100ChannelRow>, onSelect: (String) -> Unit, onBack: () -> Unit
) {
    var focusedKey by remember(rows) { mutableStateOf(rows.firstOrNull()?.key) }
    val active = rows.firstOrNull { it.key == focusedKey }
    val first = remember { FocusRequester() }
    LaunchedEffect(rows.isNotEmpty()) { if (rows.isNotEmpty()) runCatching { first.requestFocus() } }
    Column(Modifier.fillMaxSize().background(V1100Bg).padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Fernsehen · Sender", fontSize = 29.sp, color = Color.White, fontWeight = FontWeight.Bold)
        Row(Modifier.weight(1f).fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(18.dp)) {
            LazyColumn(Modifier.weight(1.25f).fillMaxHeight(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                itemsIndexed(rows, key = { _, row -> row.key }) { index, row ->
                    V1100Tile("${index + 1}   ${row.name}", Modifier.fillMaxWidth().height(67.dp)
                        .then(if (index == 0) Modifier.focusRequester(first) else Modifier),
                        onFocus = { focusedKey = row.key }, onClick = { onSelect(row.key) })
                }
            }
            Column(Modifier.weight(1f).fillMaxHeight().clip(RoundedCornerShape(14.dp))
                .background(V1100TileBg).padding(22.dp), verticalArrangement = Arrangement.spacedBy(18.dp)) {
                Text(active?.name.orEmpty(), color = Color.White, fontSize = 30.sp, fontWeight = FontWeight.Bold)
                Text("Jetzt läuft", color = V1100Secondary, fontSize = 20.sp)
                Text(active?.now?.ifBlank { "Keine Programminformation verfügbar" }.orEmpty(),
                    color = Color.White, fontSize = 24.sp)
                Text("Als Nächstes", color = V1100Secondary, fontSize = 20.sp)
                Text(active?.next?.ifBlank { "Keine Programminformation verfügbar" }.orEmpty(),
                    color = Color.White, fontSize = 24.sp)
            }
        }
        V1100Tile("Zurück", Modifier.width(170.dp).height(54.dp), onClick = onBack)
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
        Text(station, color = Color.White, fontSize = 27.sp, fontWeight = FontWeight.Bold)
        if (now.isNotBlank()) Text(now, color = V1100Secondary, fontSize = 19.sp)
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            V1100Tile("Sender zurück", Modifier.weight(1f).height(62.dp), onClick = onPrevious)
            V1100Tile("Senderliste", Modifier.weight(1f).height(62.dp), onClick = onChannels)
            V1100Tile("Sender vor", Modifier.weight(1f).height(62.dp), onClick = onNext)
        }
    }
}
