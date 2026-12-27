#!/usr/bin/env python3
"""Replace the transient index with a per-playlist persistent title index."""
import os,shutil
from pathlib import Path
here=Path(__file__).resolve().parent
root=Path(os.environ["PROJECT_ROOT"]);java=root/"app/src/main/java/de/epimediahub/app"
def once(s,a,b):
    if s.count(a)!=1:raise SystemExit(f"1.1.8 cache anchor {a[:100]!r}: {s.count(a)}")
    return s.replace(a,b,1)
p=java/"MainViewModel.kt";s=p.read_text()
a=s.index("    private var v1108IndexJob:")
b=s.index("    private val v1102SeenOffers",a)
s=s[:a]+'''    private val v1108Cache by lazy { V1108CatalogueCache(getApplication<Application>()) }
    private var v1108RefreshJob:kotlinx.coroutines.Job?=null
    private var v1108RefreshKey=""
    private var v1108LastCheck=0L

    // Independent of the selected channel; reads never wait for the full import.
    internal fun v1108WarmCatalogue(force:Boolean=false){
        val state=_ui.value
        val profile=state.active?:return
        if(profile.type!=PlaylistType.XTREAM ||
            !V1102Options.enabled(getApplication<Application>(),"ondemand") ||
            (state.parentalSettings.hasPin && state.parentalSettings.lockAdult))return
        val key=V1108CatalogueCache.identity(profile)
        val now=android.os.SystemClock.elapsedRealtime()
        if(v1108RefreshKey==key && (v1108RefreshJob?.isActive==true ||
            (!force && now-v1108LastCheck<60_000L)))return
        v1108RefreshJob?.cancel()
        v1108RefreshKey=key
        v1108LastCheck=now
        v1108RefreshJob=viewModelScope.launch(Dispatchers.IO){
            for(kind in listOf(MediaKind.MOVIE,MediaKind.SERIES)){
                currentCoroutineContext().ensureActive()
                try{
                    val last=v1108Cache.updated(profile,kind)
                    if(!force && !V1108CatalogueCache.refreshDue(last,System.currentTimeMillis()))continue
                    V1104DemandDiagnostics.record(profile.id+kind.name,"index_loading")
                    val rows=kotlinx.coroutines.withTimeoutOrNull(120_000L){
                        val ctx=currentCoroutineContext()
                        // Reuse loaded catalogue if available on the initial import.
                        // Fetch metadata only, without holding the browsing mutex.
                        val cached=if(last==0L && !force)xtreamLibraryCache[catalogueKey(profile,kind)] else null
                        val client=XtreamClient(profile)
                        val entries=cached?:client.entries(kind,checkActive={ctx.ensureActive()})
                        val categories=try{client.categories(kind)}
                            catch(c:kotlinx.coroutines.CancellationException){throw c}
                            catch(_:Exception){emptyList()}
                        val names=categories.associate{it.id to it.name}
                        v1108Cache.replace(profile,kind,entries,names){ctx.ensureActive()}
                    }
                    currentCoroutineContext().ensureActive()
                    V1104DemandDiagnostics.record(profile.id+kind.name,
                        if(rows==null)"timeout" else if(rows>0)"index_ready" else "index_empty")
                }catch(c:kotlinx.coroutines.CancellationException){throw c}
                 catch(_:Exception){V1104DemandDiagnostics.record(profile.id+kind.name,"error")}
            }
        }
    }
    internal fun v1108WarmDemand(live:MediaEntry){
        val playing=_ui.value.screen as? Screen.Player?:return
        if(live.kind==MediaKind.LIVE && playing.item.resumeKey==live.resumeKey)
            v1108WarmCatalogue()
    }
'''+s[b:]
s=once(s,'''        v1108IndexJob?.cancel()
        v1108IndexJob=null
        v1108IndexKey=""
        v1108IndexReady=0L''','''        v1108RefreshJob?.cancel()
        v1108RefreshJob=null
        v1108RefreshKey=""
        v1108LastCheck=0L''')
s=once(s,'''                        val pending=withContext(Dispatchers.Main.immediate){v1108PrepareIndex(profile)}
                        val index=pending?.await()?:return@withContext null''','''                        val movies=if(profile.type==PlaylistType.XTREAM){
                            val cached=v1108Cache.find(profile,MediaKind.MOVIE,V1108DemandPolicy.eventKey(event.title))
                            if(cached==null){
                                withContext(Dispatchers.Main.immediate){v1108WarmCatalogue()}
                                V1104DemandDiagnostics.record(key,"index_loading")
                                return@withContext null
                            }
                            val client=XtreamClient(profile)
                            cached.map{client.v1108CachedMovie(it)}
                        }else xtreamLibraryCache[catalogueKey(profile,MediaKind.MOVIE)].orEmpty()
                        val index=V1104MovieIndex.build(movies)''')
s=once(s,'''                        val series=xtreamLibrary(profile,MediaKind.SERIES)
                        val parent=V1102Match.unique(series.asSequence(),''','''                        val series=v1108Cache.find(profile,MediaKind.SERIES,
                            V1104MovieIndex.key(V1102Match.seriesTitle(event)))
                        if(series==null){
                            withContext(Dispatchers.Main.immediate){v1108WarmCatalogue()}
                            V1104DemandDiagnostics.record(key,"index_loading")
                            return@withContext null
                        }
                        val parent=V1102Match.unique(series.asSequence(),''')
p.write_text(s)
# Rebuild the canonical movie address using existing provider routing.
p=java/"data/XtreamClient.kt";s=p.read_text()
s=once(s,"    fun prepareLiveNow(item: MediaEntry): MediaEntry {",'''    internal fun v1108CachedMovie(item:MediaEntry):MediaEntry {
        val ext=item.extension.takeIf{it.matches(Regex("[A-Za-z0-9]{1,8}"))}?:"mp4"
        val base=cachedStreamServer().trimEnd('/')
        val url="$base/movie/${enc(p.username)}/${enc(p.password)}/${enc(item.id)}.$ext"
        return item.copy(streamUrl=url,sourceProfileId=p.id)
    }

    fun prepareLiveNow(item: MediaEntry): MediaEntry {''')
p.write_text(s)
# First import on startup; check age every minute while app is in use.
p=java/"EpiMediaHubApp.kt";s=p.read_text()
s=once(s,"    val simple = V1100SimplePreferences.observe().enabled",'''    val simple = V1100SimplePreferences.observe().enabled
    val demandCacheEnabled=V1102Options.observe("ondemand")
    androidx.compose.runtime.LaunchedEffect(u.active?.id,demandCacheEnabled){
        if(!demandCacheEnabled)return@LaunchedEffect
        kotlinx.coroutines.delay(3000L)
        while(true){
            vm.v1108WarmCatalogue()
            kotlinx.coroutines.delay(60_000L)
        }
    }''')
p.write_text(s)
p=java/"ui/Screens.kt";s=p.read_text()
s=once(s,"        onClose = { smartMenu = false }","        onRefresh = { vm.v1108WarmCatalogue(force=true) },\n        onClose = { smartMenu = false }")
p.write_text(s)
p=java/"ui/V1107SmartFunctionsDialog.kt";s=p.read_text()
s=once(s,"onStream:()->Unit,onSport:()->Unit,onDemand:()->Unit,onClose:()->Unit","onStream:()->Unit,onSport:()->Unit,onDemand:()->Unit,onRefresh:()->Unit,onClose:()->Unit")
s=once(s,'                V1107SmartRow("Zurück"', '''                V1107SmartRow("Videothek-Cache aktualisieren","Filme und Serien · automatisch alle 24 Stunden",null,onRefresh)
                V1107SmartRow("Zurück"''')
p.write_text(s)
shutil.copy2(here/"V1108CatalogueCache.kt",java/"ui")
shutil.copy2(here/"V1108CatalogueCacheTest.kt",root/"app/src/test/java/de/epimediahub/app/ui")
print("Persistent SQLite film and series lookup enabled")
