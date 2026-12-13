#!/usr/bin/env python3
"""Integrate manual-zap priority into the reconstructed 1.0.98 ViewModel.
Run after patch_v198.py. Does not publish or increment version.
"""
import os
from pathlib import Path

p = Path(os.environ["PROJECT_ROOT"]) / "app/src/main/java/de/epimediahub/app/MainViewModel.kt"
s = p.read_text()
def once(old, new):
    global s
    if s.count(old) != 1:
        raise SystemExit(f"v1100 zap anchor count {s.count(old)}: {old[:100]!r}")
    s = s.replace(old, new, 1)

once("    private var liveZapGeneration = 0L", """    private var liveZapGeneration = 0L
    private var v1100ZapJob: kotlinx.coroutines.Job? = null
    private var v1100RequestedLive: MediaEntry? = null
    private fun v1100CancelZap() {
        liveZapGeneration++
        v1100ZapJob?.cancel()
        v1100ZapJob = null
        v1100RequestedLive = null
        v187SportAttempt = null
    }
    fun v1100ZapCursor(item: MediaEntry): MediaEntry = v1100RequestedLive ?: item
    private fun v1100SportAllowed(item: MediaEntry): Boolean {
        if (v1100RequestedLive != null) return false
        val playing = _ui.value.screen as? Screen.Player ?: return false
        val profile = _ui.value.active?.id.orEmpty()
        return playing.item.id == item.id &&
            playing.item.sourceProfileId.ifBlank { profile } == item.sourceProfileId.ifBlank { profile }
    }""")
once("        if (!allowParentalNavigation(screen, remember)) return\n", "        if (!allowParentalNavigation(screen, remember)) return\n        v1100CancelZap()\n")
once("        v187SportAttempt = null\n        if (item.kind != MediaKind.LIVE || _ui.value.screen !is Screen.Player) return", "        v1100CancelZap()\n        if (item.kind != MediaKind.LIVE || _ui.value.screen !is Screen.Player) return")
once("        val probe = v187SportAttempt ?: return false", "        if (!v1100SportAllowed(item)) return false\n        val probe = v187SportAttempt ?: return false")
once("        if (item.kind != MediaKind.LIVE || v187SportAttempt != null) return false", "        if (item.kind != MediaKind.LIVE || v187SportAttempt != null || !v1100SportAllowed(item)) return false")
once("        if (playing.item.id != item.id || item.kind != MediaKind.LIVE) return", "        if (playing.item.id != item.id || item.kind != MediaKind.LIVE || !v1100SportAllowed(item)) return")
once("        switchLiveChannel(candidates[0], category)", "        v1100SwitchLiveChannel(candidates[0], category, automatic = true)")
once("            switchLiveChannel(previous.candidates[next], previous.channelList)", "            v1100SwitchLiveChannel(previous.candidates[next], previous.channelList, automatic = true)")
once("            switchLiveChannel(previous.original, previous.channelList)", "            v1100SwitchLiveChannel(previous.original, previous.channelList, automatic = true)")
once("        v187SportAttempt = null\n        val v186Candidates", "        v1100CancelZap()\n        val v186Candidates")
once("""            viewModelScope.launch {
                val prepared = runCatching {
                    withContext(Dispatchers.IO) { XtreamClient(profile).preparePlaybackItem(item) }
                }.getOrDefault(item)
                set { it.copy(loading = false) }
                navigate(Screen.Player(prepared.copy(sourceProfileId = profile.id), v186Candidates))
            }""", """            val generation = liveZapGeneration
            v1100ZapJob = viewModelScope.launch {
                val prepared = runCatching {
                    withContext(Dispatchers.IO) { XtreamClient(profile).preparePlaybackItem(item) }
                }.getOrDefault(item)
                if (generation != liveZapGeneration) return@launch
                currentCoroutineContext().ensureActive()
                v1100ZapJob = null
                set { it.copy(loading = false) }
                navigate(Screen.Player(prepared.copy(sourceProfileId = profile.id), v186Candidates))
            }""")
once("""    fun switchLiveChannel(item: MediaEntry, channelList: List<MediaEntry>) {
        if (item.kind != MediaKind.LIVE || channelList.isEmpty()) return
        // A user channel change cancels any previous Sportmode search.
        if (v187SportAttempt != null && !v187SportIsCandidate(item))
            v187SportAttempt = null""", """    fun switchLiveChannel(item: MediaEntry, channelList: List<MediaEntry>) =
        v1100SwitchLiveChannel(item, channelList, automatic = false)

    private fun v1100SwitchLiveChannel(item: MediaEntry, channelList: List<MediaEntry>, automatic: Boolean) {
        if (item.kind != MediaKind.LIVE || channelList.isEmpty() || _ui.value.screen !is Screen.Player) return
        if (!automatic) v1100CancelZap()
        else if (v1100RequestedLive != null) return""")
once("        if (!authorizeContent(item) { switchLiveChannel(item, channelList) }) return", "        if (!authorizeContent(item) { v1100SwitchLiveChannel(item, channelList, automatic) }) return")
once("""        val generation = ++liveZapGeneration
        if (profile.type == PlaylistType.XTREAM) {
            viewModelScope.launch {""", """        val generation = ++liveZapGeneration
        v1100RequestedLive = item
        if (profile.type == PlaylistType.XTREAM) {
            v1100ZapJob?.cancel()
            v1100ZapJob = viewModelScope.launch {""")
once("""                if (generation != liveZapGeneration || _ui.value.screen !is Screen.Player) return@launch
                set {""", """                if (generation != liveZapGeneration || _ui.value.screen !is Screen.Player) return@launch
                currentCoroutineContext().ensureActive()
                v1100RequestedLive = null
                v1100ZapJob = null
                set {""")
once("""        } else {
            if (_ui.value.screen is Screen.Player) {
                set { it.copy(screen = Screen.Player(item.copy(sourceProfileId = profile.id), v186Candidates), error = "") }
            }
        }
    }

    fun playbackUrls""", """        } else {
            v1100RequestedLive = null
            if (_ui.value.screen is Screen.Player) {
                set { it.copy(screen = Screen.Player(item.copy(sourceProfileId = profile.id), v186Candidates), error = "") }
            }
        }
    }

    fun playbackUrls""")
player = p.parent / "ui/PlayerScreen.kt"
t = player.read_text()
old = """        val currentIndex = channels.indexOfFirst { candidate ->
            candidate.id == item.id &&
                (candidate.sourceProfileId == item.sourceProfileId ||
                    candidate.sourceProfileId.isBlank() ||
                    item.sourceProfileId.isBlank())
        }"""
new = """        val cursor = vm.v1100ZapCursor(item)
        val currentIndex = channels.indexOfFirst { candidate ->
            candidate.id == cursor.id &&
                (candidate.sourceProfileId == cursor.sourceProfileId ||
                    candidate.sourceProfileId.isBlank() ||
                    cursor.sourceProfileId.isBlank())
        }"""
if t.count(old) != 2:
    raise SystemExit(f"v1100 expected 2 player zap anchors, got {t.count(old)}")
t = t.replace(old, new)
p.write_text(s)
player.write_text(t)
print("Integrated manual zap cancellation, pending cursor and sport callback guard")
