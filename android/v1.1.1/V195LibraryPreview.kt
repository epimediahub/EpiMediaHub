package de.epimediahub.app.ui

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.util.Log
import android.widget.Toast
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
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import de.epimediahub.app.MainViewModel
import de.epimediahub.app.model.MediaEntry
import de.epimediahub.app.model.MediaKind
import kotlinx.coroutines.delay
import java.net.URI

internal val LocalV195PosterFocus = staticCompositionLocalOf<(Any, MediaEntry, Boolean) -> Unit> { { _, _, _ -> } }
internal val LocalV195PosterSize = compositionLocalOf { 1 }
internal val LocalV196PosterHeight = compositionLocalOf { 10000.dp }

// Reserve room for the visible shelf heading, compact row padding and focus ring.
// Never shrink the YouTube viewport below its official 200 x 200 CSS-pixel minimum.
internal object V197Layout {
    fun previewHeight(height: Int): Int = if (height >= 420) 200 else (height / 3).coerceIn(0, 136)
    fun posterHeight(height: Int): Int = (height - previewHeight(height) - 76).coerceAtLeast(1)
}

internal fun Modifier.v198TrailerShortcut(enabled: Boolean, open: () -> Unit): Modifier =
    if (!enabled) this else onPreviewKeyEvent {
        val event = it.nativeKeyEvent
        val mediaKey = event.keyCode == android.view.KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE ||
            event.keyCode == android.view.KeyEvent.KEYCODE_MEDIA_PLAY
        if (!mediaKey) false else {
            if (event.action == android.view.KeyEvent.ACTION_DOWN && event.repeatCount == 0) open()
            true
        }
    }

private fun v196FireTv(): Boolean = Build.MANUFACTURER.equals("Amazon", ignoreCase = true) && Build.MODEL.startsWith("AFT", ignoreCase = true)

private fun v196OpenOfficialTrailer(context: Context, id: String) {
    val intent = Intent(Intent.ACTION_VIEW, Uri.parse("https://www.youtube.com/watch?v=$id")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    if (runCatching { context.startActivity(intent) }.isFailure) {
        Toast.makeText(context, "Kein YouTube-Player oder Browser verfügbar", Toast.LENGTH_LONG).show()
    }
}

internal data class V195LibrarySettings(val size: Int = 1, val autoplay: Boolean = true, val sound: Boolean = true, val fireInline: Boolean = true)

internal class V195LibraryPreferences(context: Context) {
    private val prefs = context.applicationContext.getSharedPreferences("v195_library_display", Context.MODE_PRIVATE)
    var value by mutableStateOf(V195LibrarySettings(prefs.getInt("size", 1).coerceIn(0, 2),
        prefs.getBoolean("autoplay", true), prefs.getBoolean("sound_v197", true), prefs.getBoolean("fire_inline_v197", true)))
        private set
    fun update(next: V195LibrarySettings) {
        value = next.copy(size = next.size.coerceIn(0, 2))
        prefs.edit().putInt("size", value.size).putBoolean("autoplay", value.autoplay)
            .putBoolean("sound_v197", value.sound).putBoolean("fire_inline_v197", value.fireInline).apply()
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
                if (v196FireTv()) {
                    TextButton(onClick = { onChange(settings.copy(fireInline = !settings.fireInline)) }) {
                        Text("Fire TV: automatische Web-Vorschau: " + if (settings.fireInline) "An" else "Aus", fontSize = 16.sp)
                    }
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
internal fun V195LibraryPreview(
    vm: MainViewModel, selected: MediaEntry?, remembered: MediaEntry?, fallback: MediaEntry?,
    accent: Color, settings: V195LibrarySettings, modifier: Modifier = Modifier, fullscreenRequest: Int = 0
) {
    val u by vm.ui.collectAsState()
    val context = LocalContext.current
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    var active by remember(lifecycle) { mutableStateOf(lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)) }
    DisposableEffect(lifecycle) {
        val observer = LifecycleEventObserver { _, _ ->
            active = lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)
        }
        lifecycle.addObserver(observer)
        onDispose { lifecycle.removeObserver(observer) }
    }
    val candidate = (selected ?: remembered)?.takeIf { it.kind == MediaKind.MOVIE || it.kind == MediaKind.SERIES }
    val item = candidate ?: fallback
    val detail = item?.let { u.details[it.resumeKey] ?: it }
    val locked = item?.let { LocalV128ArtworkLocked.current(it) } ?: false
    val detailLocked = detail?.let { LocalV128ArtworkLocked.current(it) } ?: false
    val allowed = active && !locked && !detailLocked && !u.parentalSettings.lockAdult && u.pinPrompt == null
    var fullscreen by remember(candidate?.resumeKey, allowed) { mutableStateOf(false) }
    var armed by remember(selected?.resumeKey, allowed) { mutableStateOf(false) }
    LaunchedEffect(selected?.resumeKey, allowed) {
        if (selected == null || candidate == null || !allowed) return@LaunchedEffect
        delay(2000)
        vm.ensureDetails(candidate)
        armed = true
    }
    val trailer = if (allowed && candidate != null && item?.resumeKey == candidate.resumeKey)
        V195TrailerId.from(detail?.trailer.orEmpty()) else null
    val lastPosition = remember(trailer) { doubleArrayOf(0.0) }
    LaunchedEffect(fullscreenRequest) {
        if (fullscreenRequest > 0 && allowed && trailer != null) fullscreen = true
    }
    val fireTv = v196FireTv()
    val inlineAllowed = settings.autoplay && (!fireTv || settings.fireInline) &&
        armed && selected != null && !fullscreen

    // Do not clip or apply graphics layers to the embedded video: Fire TV
    // hardware surfaces may otherwise fail to composite under the artwork.
    BoxWithConstraints(modifier.background(if (LocalV1101SeniorSkin.current) V1100TileBg else Color(0xFF080B10))) {
        val videoWidth = maxWidth * .50f
        val canPreview = videoWidth >= 200.dp && maxHeight >= 200.dp
        val compact = maxHeight < 180.dp
        if (item != null && detail != null) {
            Row(Modifier.fillMaxSize(), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f).fillMaxHeight().padding(horizontal = 12.dp, vertical = 4.dp),
                    verticalArrangement = Arrangement.Center) {
                    Text(detail.name, color = Color.White, fontSize = 24.sp, lineHeight = 27.sp,
                        maxLines = if (compact) 1 else 2, fontWeight = FontWeight.Black, overflow = TextOverflow.Ellipsis)
                    if (!locked && !detailLocked) {
                        val metadata = listOf(detail.year, detail.genre, detail.rating.takeIf { it.isNotBlank() }?.let { "★ " + it }.orEmpty())
                            .filter { it.isNotBlank() }.joinToString(" · ")
                        if (metadata.isNotBlank()) Text(metadata, color = Color.White.copy(.91f), fontSize = 15.sp,
                            maxLines = 1, overflow = TextOverflow.Ellipsis)
                        if (!compact && detail.plot.isNotBlank()) Text(detail.plot, color = Color.White.copy(.92f), fontSize = 16.sp,
                            lineHeight = 19.sp, maxLines = if (trailer == null) 3 else 2, overflow = TextOverflow.Ellipsis)
                    } else Text("PIN erforderlich", color = Color.White, fontSize = 16.sp)
                    if (trailer != null) {
                        TextButton(onClick = { fullscreen = true }, contentPadding = PaddingValues(horizontal = 6.dp, vertical = 0.dp)) {
                            Text("▶ Trailer im Vollbild · Play/Pause", color = Color.White, fontSize = 16.sp, fontWeight = FontWeight.Bold)
                        }
                    }
                }
                Box(Modifier.width(videoWidth).fillMaxHeight().background(Color.Black), contentAlignment = Alignment.Center) {
                    if (trailer != null && canPreview && inlineAllowed) {
                        key(trailer, settings.sound, candidate?.resumeKey) {
                            V195YouTubePreview(trailer, settings.sound, Modifier.fillMaxSize(),
                                position = lastPosition) {
                                V128MediaArtwork(detail, Modifier.fillMaxSize())
                            }
                        }
                    } else V128MediaArtwork(detail, Modifier.fillMaxSize())
                }
            }
        } else Text("Filme & Serien", color = Color.White, fontSize = 24.sp, modifier = Modifier.align(Alignment.Center))
    }
    if (fullscreen && trailer != null && allowed) {
        Dialog(onDismissRequest = { fullscreen = false }, properties = DialogProperties(usePlatformDefaultWidth = false)) {
            Box(Modifier.fillMaxSize().background(Color.Black)) {
                Column(Modifier.fillMaxSize()) {
                    Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                        TextButton(onClick = { fullscreen = false }) { Text("Zurück", color = Color.White, fontSize = 18.sp) }
                        Spacer(Modifier.weight(1f))
                        TextButton(onClick = { fullscreen = false; v196OpenOfficialTrailer(context, trailer) }) {
                            Text("In YouTube öffnen", color = Color.White, fontSize = 18.sp)
                        }
                    }
                    V195YouTubePreview(trailer, settings.sound, Modifier.weight(1f).fillMaxWidth(), fullScreen = true,
                        position = lastPosition) {
                        Column(Modifier.fillMaxSize(), verticalArrangement = Arrangement.Center, horizontalAlignment = Alignment.CenterHorizontally) {
                            Text("Trailer konnte nicht wiedergegeben werden.", color = Color.White, fontSize = 22.sp)
                            TextButton(onClick = { fullscreen = false; v196OpenOfficialTrailer(context, trailer) }) {
                                Text("In YouTube öffnen", color = Color.White, fontSize = 18.sp)
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun V195YouTubePreview(id: String, sound: Boolean, modifier: Modifier, fullScreen: Boolean = false,
    position: DoubleArray, fallback: @Composable () -> Unit) {
    var attempt by remember(id, fullScreen) { mutableStateOf(0) }
    key(id, attempt) {
        V198YouTubeAttempt(id, sound, modifier, fullScreen, position,
            onRetry = { if (attempt == 0) attempt = 1 }, fallback = fallback)
    }
}

@Composable
private fun V198YouTubeAttempt(id: String, sound: Boolean, modifier: Modifier, fullScreen: Boolean,
    position: DoubleArray, onRetry: () -> Unit, fallback: @Composable () -> Unit) {
    var failed by remember { mutableStateOf(false) }
    var retryable by remember { mutableStateOf(false) }
    val startAt = remember { position[0].coerceAtLeast(0.0).toInt() }
    LaunchedEffect(failed, retryable) {
        if (failed && retryable) {
            delay(1000)
            onRetry()
        }
    }
    var started by remember { mutableStateOf(false) }
    var visible by remember { mutableStateOf(false) }
    var visualRequested by remember { mutableStateOf(false) }
    var web by remember { mutableStateOf<WebView?>(null) }
    if (failed) {
        Box(modifier, contentAlignment = Alignment.Center) { fallback() }
        return
    }
    Box(modifier, contentAlignment = Alignment.Center) {
    AndroidView(
        modifier = Modifier.fillMaxSize(),
        factory = { context ->
            FrameLayout(context).apply {
                try {
                    clipChildren = false
                    clipToPadding = false
                    val view = WebView(context)
                    view.setLayerType(android.view.View.LAYER_TYPE_NONE, null)
                    addView(view, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
                    view.post { Log.i("EpiTrailer", "Hardware accelerated=" + view.isHardwareAccelerated) }
                    view.isFocusable = fullScreen
                    view.isFocusableInTouchMode = fullScreen
                    if (Build.VERSION.SDK_INT >= 26) {
                        Log.i("EpiTrailer", "WebView=" + WebView.getCurrentWebViewPackage()?.versionName + " FireTV=" + v196FireTv())
                    }
                    view.setBackgroundColor(android.graphics.Color.BLACK)
                    view.alpha = 0f
                    view.settings.javaScriptEnabled = true
                    view.settings.domStorageEnabled = true
                    view.settings.mediaPlaybackRequiresUserGesture = false
                    view.settings.allowFileAccess = false
                    view.settings.allowContentAccess = false
                    view.settings.mixedContentMode = android.webkit.WebSettings.MIXED_CONTENT_NEVER_ALLOW
                    val origin = "https://" + context.packageName.lowercase()
                    view.webViewClient = object : WebViewClient() {
                        override fun onReceivedError(v: WebView, request: WebResourceRequest, error: WebResourceError) {
                            if (request.isForMainFrame) { retryable = true; failed = true }
                        }
                    }
                    val volume = if (sound) "e.target.unMute();" else "e.target.mute();"
                    val controls = if (fullScreen) 1 else 0
                    val html = """
                      <!doctype html><html><head><meta name="viewport" content="width=device-width, initial-scale=1">
                      <meta name="referrer" content="strict-origin-when-cross-origin">
                      <style>html,body,#p{width:100%;height:100%;margin:0;background:#000;overflow:hidden}</style></head>
                      <body><div id="p"></div><script>
                      window.previewState=-1;
                      window.previewPlayer=null;
                      function onYouTubeIframeAPIReady(){window.previewPlayer=new YT.Player('p',{width:'100%',height:'100%',
                      videoId:'$id',playerVars:{autoplay:0,playsinline:1,controls:$controls,fs:0,start:$startAt,origin:'$origin'},
                      events:{onReady:function(e){$volume e.target.playVideo();},
                      onStateChange:function(e){window.previewState=e.data;},
                      onError:function(){window.previewState=-99;},
                      onAutoplayBlocked:function(){window.previewState=-99;}}});}
                      </script><script async src="https://www.youtube.com/iframe_api"></script></body></html>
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
        update = { holder -> holder.getChildAt(0)?.alpha = if (visible) 1f else 0f }
    )
    if (!visible) {
        if (fullScreen) Text("Trailer wird geladen …", color = Color.White, fontSize = 20.sp)
        else fallback()
    }
    }
    LaunchedEffect(web) {
        val view = web ?: return@LaunchedEffect
        var checks = 0
        var bufferingChecks = 0
        var lastPosition = -1.0
        var stalledChecks = 0
        while (!failed) {
            delay(500)
            view.evaluateJavascript("window.previewState") { state ->
                if (state == "1") { started = true; bufferingChecks = 0 }
                if (state == "3" && started) bufferingChecks++
                if (bufferingChecks >= 20) { retryable = true; failed = true }
                if (state == "-99") failed = true
                if (state == "0" && started) { position[0] = 0.0; failed = true }
                if (state == "1" && !failed) {
                    view.evaluateJavascript("window.previewPlayer ? window.previewPlayer.getCurrentTime() : -1") { raw ->
                        val current = raw.toDoubleOrNull() ?: -1.0
                        if (current >= 0.0 && current.isFinite()) {
                            if (current > lastPosition && lastPosition >= startAt && current > startAt + 0.25 && !visualRequested) {
                                visualRequested = true
                                if (Build.VERSION.SDK_INT >= 23) view.postVisualStateCallback(1L, object : WebView.VisualStateCallback() {
                                    override fun onComplete(requestId: Long) { if (!failed) visible = true }
                                }) else visible = true
                            }
                            stalledChecks = if (current <= lastPosition) stalledChecks + 1 else 0
                            lastPosition = current
                            position[0] = current
                            if (stalledChecks >= 20) { retryable = true; failed = true }
                        }
                    }
                }
            }
            checks++
            if (checks >= 24 && !visible) { retryable = true; failed = true }
        }
    }
}
