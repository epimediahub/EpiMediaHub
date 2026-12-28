#!/usr/bin/env python3
"""2.0 library performance, based on the verified direct project."""
from pathlib import Path
import shutil
import sys
project=Path(sys.argv[1])
root=project/"app/src/main/java/de/epimediahub/app"
here=Path(__file__).resolve().parent
def once(s,a,b):
    if s.count(a)!=1: raise SystemExit(f"Performance anchor {a[:90]!r}: {s.count(a)}")
    return s.replace(a,b,1)
p=root/"MainViewModel.kt"
s=p.read_text()
# Category and episode loads share a cancellation/generation gate.
a=s.index("    private fun loadItems(kind: MediaKind, cat: String) {")
b=s.index("    private fun loadLiveEpg(entries: List<MediaEntry>) {",a)
s=s[:a]+'''    private fun loadItems(kind: MediaKind, cat: String) {
        val p = _ui.value.active ?: return
        val screen = _ui.value.screen
        val generation = ++libraryLoadGeneration
        libraryLoadJob?.cancel()
        fun current(): Boolean = generation == libraryLoadGeneration &&
            _ui.value.active == p && _ui.value.screen === screen
        set { it.copy(loading = true, items = emptyList(), details = emptyMap(), detailLoading = emptySet(), error = "") }
        libraryLoadJob = viewModelScope.launch {
            val started = android.os.SystemClock.elapsedRealtime()
            try {
                val result = withContext(Dispatchers.IO) {
                    var reused = false
                    val ctx = currentCoroutineContext()
                    val entries = if (p.type == PlaylistType.XTREAM) {
                        if (kind == MediaKind.MOVIE || kind == MediaKind.SERIES) {
                            // The hub already grouped these full, parental-bound rows.
                            // The recent preview contains only 36 items; its detail page still needs 300.
                            val prepared = if (cat != "__recently_added__")
                                libraryCatalogCache[catalogueKey(p, kind)]?.rows?.get(cat) else null
                            if (prepared != null) {
                                reused = true
                                prepared
                            } else {
                                val all = xtreamLibrary(p, kind)
                                when (cat) {
                                    "__recently_added__" -> V158RecentlyAdded.select(all, 300)
                                    "__all__" -> all
                                    else -> all.filter { entry -> entry.categoryId == cat }
                                }
                            }
                        } else {
                            XtreamClient(p).entries(kind, cat, checkActive = { ctx.ensureActive() })
                        }
                    } else {
                        m3uResult(p).entries.filter { it.categoryId == cat }
                    }
                    ctx.ensureActive()
                    // Avoid copying every already bound entry, or allocating another list.
                    val bound = if (entries.all { it.sourceProfileId == p.id }) entries
                        else entries.map { if(it.sourceProfileId == p.id) it else it.copy(sourceProfileId = p.id) }
                    ctx.ensureActive()
                    bound to reused
                }
                if (!current()) return@launch
                val (boundEntries, reused) = result
                set { it.copy(loading = false, items = boundEntries) }
                android.util.Log.i("EpiLibraryPerf", "items kind="+kind.name+" count="+boundEntries.size+
                    " cachedRows="+reused+" elapsedMs="+(android.os.SystemClock.elapsedRealtime()-started))
                if (kind == MediaKind.LIVE) loadLiveEpg(boundEntries)
            } catch (c: kotlinx.coroutines.CancellationException) { throw c }
              catch (e: Exception) {
                if (current()) set { it.copy(loading = false, error = e.message ?: "Fehler beim Laden") }
            }
        }
    }

    private fun loadEpisodes(series: MediaEntry) {
        val p = _ui.value.active ?: return
        val screen = _ui.value.screen
        val generation = ++libraryLoadGeneration
        libraryLoadJob?.cancel()
        fun current(): Boolean = generation == libraryLoadGeneration &&
            _ui.value.active == p && _ui.value.screen === screen
        set { it.copy(loading = true, items = emptyList(), error = "") }
        libraryLoadJob = viewModelScope.launch {
            try {
                val entries = withContext(Dispatchers.IO) {
                    XtreamClient(p).episodes(series.seriesId).map {
                        if (it.sourceProfileId == p.id) it else it.copy(sourceProfileId = p.id)
                    }
                }
                if (current()) set { it.copy(loading = false, items = entries) }
            } catch (c: kotlinx.coroutines.CancellationException) { throw c }
              catch (e: Exception) {
                if (current()) set { it.copy(loading = false, error = e.message ?: "Fehler beim Laden") }
            }
        }
    }

'''+s[b:]
# Category completion must also check entire profile, not merely its ID.
s=once(s,"generation == libraryLoadGeneration && _ui.value.active?.id == profile.id && _ui.value.contentFilterKind == kind",
         "generation == libraryLoadGeneration && _ui.value.active == profile && _ui.value.screen == Screen.Categories(kind) && _ui.value.contentFilterKind == kind")
s=once(s,"if (generation == libraryLoadGeneration && _ui.value.active?.id == profile.id) {",
         "if (generation == libraryLoadGeneration && _ui.value.active == profile && _ui.value.screen == Screen.Categories(kind)) {")
# Cancel category/episode jobs when switching profiles, even if the new profile is the same ID.
s=once(s,"        prefs.activePlaylistId = id\n        v160CancelLiveIntroWarmup()",
         "        prefs.activePlaylistId = id\n        libraryLoadGeneration++; libraryLoadJob?.cancel()\n        v160CancelLiveIntroWarmup()")
# Do not leave an old operation alive when adding/removing a profile.
s=once(s,"    private fun addProfile(p: PlaylistProfile, goHome: Boolean) {\n",
         "    private fun addProfile(p: PlaylistProfile, goHome: Boolean) {\n        libraryLoadGeneration++; libraryLoadJob?.cancel()\n        v160CancelLiveIntroWarmup()\n")
s=once(s,"    fun removePlaylist(id: String) {\n",
         "    fun removePlaylist(id: String) {\n        libraryLoadGeneration++; libraryLoadJob?.cancel()\n        v160CancelLiveIntroWarmup()\n")
# Keep only one additional capped top-K result, not a fully sorted catalogue.
shutil.copy2(here/"V2000RecentlyAdded.kt",root/"data/V158RecentlyAdded.kt")
shutil.copy2(here/"V2000LibraryPerformanceTest.kt",project/"app/src/test/java/de/epimediahub/app/data")
p.write_text(s)
print("Bounded newest ranking, cached VOD rows and cancellation-safe library navigation installed.")
