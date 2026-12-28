package de.epimediahub.app.ui

import android.content.Context
import android.view.ViewGroup
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import de.epimediahub.app.MainViewModel
import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind
import kotlinx.coroutines.delay
import java.net.URI

internal val LocalV195PosterFocus = staticCompositionLocalOf<(Any, MediaEntry, Boolean) -> Unit> { { _, _, _ -> } }
internal val LocalV195PosterSize = compositionLocalOf { 1 }

internal data class V195LibrarySettings(val size: Int = 1, val autoplay: Boolean = true, val sound: Boolean = false)

internal class V195LibraryPreferences(context: Context) {
    private val prefs = context.applicationContext.getSharedPreferences("v195_library_display", Context.MODE_PRIVATE)
    var value by mutableStateOf(V195LibrarySettings(prefs.getInt("size", 1).coerceIn(0, 2),
        prefs.getBoolean("autoplay", true), prefs.getBoolean("sound", false)))
        private set
    fun update(next: V195LibrarySettings) {
        value = next.copy(size = next.size.coerceIn(0, 2))
        prefs.edit().putInt("size", value.size).putBoolean("autoplay", value.autoplay)
            .putBoolean("sound", value.sound).apply()
    }
}

@Composable
internal fun v195RememberLibraryPreferences(): V195LibraryPreferences {
    val context = LocalContext.current
    return remember(context) { V195LibraryPreferences(context) }
}

@Composable
internal fun V195LibraryOptions(settings: V195LibrarySettings, onChange: (V195LibrarySettings) -> Unit, onClose: () -> Unit) {
    AlertDialog(
        onDismissRequest = onClose,
        title = { Text("Videothek – Darstellung") },
        text = {
            Column {
                listOf("Standard", "Groß (empfohlen)", "Extra groß").forEachIndexed { index, label ->
                    TextButton(onClick = { onChange(settings.copy(size = index)) }) {
                        Text((if (settings.size == index) "● " else "○ ") + label, fontSize = 18.sp)
                    }
                }
                TextButton(onClick = { onChange(settings.copy(autoplay = !settings.autoplay)) }) {
                    Text("Automatische YouTube-Trailer: " + if (settings.autoplay) "An" else "Aus", fontSize = 16.sp)
                }
                TextButton(onClick = { onChange(settings.copy(sound = !settings.sound)) }) {
                    Text("Trailerton: " + if (settings.sound) "An" else "Aus", fontSize = 16.sp)
                }
                Text("Trailer werden von YouTube geladen; dabei werden Daten an YouTube übertragen.", fontSize = 13.sp)
            }
        },
        confirmButton = { TextButton(onClick = onClose) { Text("Fertig", fontSize = 18.sp) } }
    )
}

internal object V195TrailerId {
    private val id = Regex("[A-Za-z0-9_-]{11}")
    fun from(raw: String): String? {
        val value = raw.trim()
        if (id.matches(value)) return value
        val uri = runCatching { URI(value) }.getOrNull() ?: return null
        if (uri.scheme?.lowercase() !in setOf("https", "http") || uri.userInfo != null) return null
        val host = uri.host?.lowercase() ?: return null
        val path = uri.path.orEmpty().trim('/').split('/')
        val candidate = when {
            host == "youtu.be" && path.size == 1 -> path[0]
            host in setOf("youtube.com", "www.youtube.com", "m.youtube.com") -> when {
                path == listOf("watch") -> uri.rawQuery.orEmpty().split('&').firstOrNull { it.startsWith("v=") }?.substringAfter('=')
                path.size == 2 && path[0] in setOf("embed", "shorts", "live") -> path[1]
                else -> null
            }
            else -> null
        }
        return candidate?.takeIf(id::matches)
    }
}

@Composable
internal fun V195LibraryPreview(vm: MainViewModel, selected: MediaEntry?, fallback: MediaEntry?, accent: Color, settings: V195LibrarySettings) {
    val u by vm.ui.collectAsState()
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    var active by remember(lifecycle) { mutableStateOf(lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)) }
    DisposableEffect(lifecycle) {
        val observer = LifecycleEventObserver { _, _ ->
            active = lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)
        }
        lifecycle.addObserver(observer)
        onDispose { lifecycle.removeObserver(observer) }
    }
    val candidate = selected?.takeIf { it.kind == MediaKind.MOVIE || it.kind == MediaKind.SERIES }
    val item = selected ?: fallback
    val detail = item?.let { u.details[it.resumeKey] ?: it }
    val locked = item?.let { LocalV128ArtworkLocked.current(it) } ?: false
    val detailLocked = detail?.let { LocalV128ArtworkLocked.current(it) } ?: false
    // Do not fetch or autoplay any preview under an active adult PIN policy:
    // catalogue age metadata can be incomplete until explicit navigation.
    val allowed = active && !locked && !detailLocked && !u.parentalSettings.lockAdult && u.pinPrompt == null
    var armed by remember(candidate?.resumeKey, settings.autoplay, allowed) { mutableStateOf(false) }
    LaunchedEffect(candidate?.resumeKey, settings.autoplay, allowed) {
        if (candidate == null || !settings.autoplay || !allowed) return@LaunchedEffect
        delay(2000)
        vm.ensureDetails(candidate)
        armed = true
    }
    val trailer = if (armed && allowed && candidate != null && item?.resumeKey == candidate.resumeKey)
        V195TrailerId.from(detail?.trailer.orEmpty()) else null

    BoxWithConstraints(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 5.dp).height(204.dp)
        .clip(RoundedCornerShape(14.dp)).background(Color(0xFF0C131C))) {
        val canPreview = maxWidth >= 480.dp
        if (item != null && detail != null) {
            Row(Modifier.fillMaxSize(), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(.45f).padding(14.dp)) {
                    Text(if (selected != null) "AUSGEWÄHLT" else "VIDEOTHEK", color = accent, fontSize = 13.sp, fontWeight = FontWeight.Bold)
                    Text(detail.name, color = Color.White, fontSize = 26.sp, lineHeight = 29.sp, maxLines = 2,
                        fontWeight = FontWeight.Black, overflow = TextOverflow.Ellipsis)
                    if (!locked && !detailLocked) {
                        val metadata = listOf(detail.year, detail.genre, detail.rating.takeIf { it.isNotBlank() }?.let { "★ " + it }.orEmpty())
                            .filter { it.isNotBlank() }.joinToString(" · ")
                        if (metadata.isNotBlank()) Text(metadata, color = Color.White.copy(.91f), fontSize = 15.sp,
                            maxLines = 1, overflow = TextOverflow.Ellipsis)
                        if (detail.plot.isNotBlank()) Text(detail.plot, color = Color.White.copy(.92f), fontSize = 16.sp,
                            lineHeight = 20.sp, maxLines = 3, overflow = TextOverflow.Ellipsis)
                    } else Text("PIN erforderlich", color = Color.White, fontSize = 16.sp)
                }
                Box(Modifier.weight(.55f).fillMaxHeight().background(Color.Black), contentAlignment = Alignment.Center) {
                    if (trailer != null && canPreview) {
                        key(trailer, settings.sound, candidate?.resumeKey) {
                            V195YouTubePreview(trailer, settings.sound, Modifier.fillMaxSize()) {
                                V128MediaArtwork(detail, Modifier.fillMaxSize())
                            }
                        }
                    } else V128MediaArtwork(detail, Modifier.fillMaxSize())
                }
            }
        } else Text("Filme & Serien", color = Color.White, fontSize = 24.sp, modifier = Modifier.align(Alignment.Center))
    }
}

@Composable
private fun V195YouTubePreview(id: String, sound: Boolean, modifier: Modifier, fallback: @Composable () -> Unit) {
    var failed by remember { mutableStateOf(false) }
    var started by remember { mutableStateOf(false) }
    var web by remember { mutableStateOf<WebView?>(null) }
    if (failed) {
        fallback()
        return
    }
    AndroidView(
        modifier = modifier,
        factory = { context ->
            FrameLayout(context).apply {
                try {
                    val view = WebView(context)
                    addView(view, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
                    view.isFocusable = false
                    view.isFocusableInTouchMode = false
                    view.setBackgroundColor(android.graphics.Color.BLACK)
                    view.settings.javaScriptEnabled = true
                    view.settings.domStorageEnabled = true
                    view.settings.mediaPlaybackRequiresUserGesture = false
                    view.settings.allowFileAccess = false
                    view.settings.allowContentAccess = false
                    view.settings.mixedContentMode = android.webkit.WebSettings.MIXED_CONTENT_NEVER_ALLOW
                    val origin = "https://" + context.packageName.lowercase()
                    view.webViewClient = object : WebViewClient() {
                        override fun onReceivedError(v: WebView, request: WebResourceRequest, error: WebResourceError) {
                            if (request.isForMainFrame) failed = true
                        }
                    }
                    val volume = if (sound) "e.target.unMute();" else "e.target.mute();"
                    val html = """
                      <!doctype html><html><head><meta name="viewport" content="width=device-width, initial-scale=1">
                      <meta name="referrer" content="strict-origin-when-cross-origin">
                      <style>html,body,#p{width:100%;height:100%;margin:0;background:#000;overflow:hidden}</style></head>
                      <body><div id="p"></div><script src="https://www.youtube.com/iframe_api"></script><script>
                      window.previewState=-1;
                      function onYouTubeIframeAPIReady(){new YT.Player('p',{width:'100%',height:'100%',
                      videoId:'$id',playerVars:{autoplay:0,playsinline:1,origin:'$origin'},
                      events:{onReady:function(e){$volume e.target.playVideo();},
                      onStateChange:function(e){window.previewState=e.data;},
                      onError:function(){window.previewState=-99;},
                      onAutoplayBlocked:function(){window.previewState=-99;}}});}
                      </script></body></html>
                    """.trimIndent()
                    view.loadDataWithBaseURL(origin + "/", html, "text/html", "UTF-8", null)
                    web = view
                } catch (_: Exception) { failed = true }
            }
        },
        onReset = null,
        onRelease = { holder ->
            val view = holder.getChildAt(0) as? WebView
            if (view != null) {
                holder.removeView(view)
                view.stopLoading()
                view.onPause()
                view.destroy()
            }
        },
        update = {}
    )
    LaunchedEffect(web) {
        val view = web ?: return@LaunchedEffect
        var checks = 0
        while (!failed) {
            delay(500)
            view.evaluateJavascript("window.previewState") { state ->
                if (state == "1") started = true
                if (state == "-99" || (state == "0" && started)) failed = true
            }
            checks++
            if (checks >= 24 && !started) failed = true
        }
    }
}
