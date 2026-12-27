#!/usr/bin/env python3
"""1.1.10: independent Xtream catalogue imports and source-aware cross-playlist lookup."""
import os, shutil
from pathlib import Path
here=Path(__file__).resolve().parent
root=Path(os.environ["PROJECT_ROOT"]); java=root/"app/src/main/java/de/epimediahub/app"
def once(s,a,b):
    if s.count(a)!=1: raise SystemExit(f"1.1.10 anchor {a[:110]!r}: {s.count(a)}")
    return s.replace(a,b,1)

p=java/"MainViewModel.kt";s=p.read_text()
a=s.index("    private val v1108Cache by lazy")
b=s.index("    private val v1102SeenOffers",a)
s=s[:a]+'''    private val v1108Cache by lazy { V1108CatalogueCache(getApplication<Application>()) }
    private var v1108RefreshJob:kotlinx.coroutines.Job?=null
    private var v1110LastKey=""
    private var v1110LastCheck=0L
    private var v1110ForcePending=false
    // Accessed only by the single IO worker. A failed provider cannot prevent
    // subsequent profiles from being processed or erase its previous snapshot.
    private val v1110Attempts=mutableMapOf<Pair<String,MediaKind>,Long>()

    private fun v1110Compatible(p:PlaylistProfile):Boolean{
        val state=_ui.value
        val active=state.active?:return false
        if(!V1102Options.enabled(getApplication<Application>(),"ondemand") ||
            (state.parentalSettings.hasPin && state.parentalSettings.lockAdult) ||
            p !in state.playlists)return false
        val app=getApplication<Application>()
        val vpn=de.epimediahub.app.vpn.V134VpnSession
        return vpn.usesVpn(app,p.id)==vpn.usesVpn(app,active.id)
    }
    private fun v1110RouteReady(p:PlaylistProfile):Boolean =
        v1110Compatible(p) && de.epimediahub.app.vpn.V134VpnSession.routeReady(
            getApplication<Application>(),p.id,checkExit=false)

    internal fun v1108WarmCatalogue(force:Boolean=false){
        val state=_ui.value
        if(!V1102Options.enabled(getApplication<Application>(),"ondemand") ||
            (state.parentalSettings.hasPin && state.parentalSettings.lockAdult)){
            V1110CacheStatus.retain(emptySet())
            v1108RefreshJob?.cancel()
            return
        }
        if(force)v1110ForcePending=true
        if(v1108RefreshJob?.isActive==true)return
        val profiles=V1110CatalogueScope.ordered(state.playlists,state.active)
            .filter{it.type==PlaylistType.XTREAM}
        V1110CacheStatus.retain(profiles.map{it.id}.toSet())
        if(profiles.isEmpty())return
        val key=profiles.map{V1108CatalogueCache.identity(it)}.sorted().joinToString("|")+
            "|"+state.active?.id.orEmpty()
        val now=android.os.SystemClock.elapsedRealtime()
        if(!v1110ForcePending && v1110LastKey==key && now-v1110LastCheck<60_000L)return
        val refreshAll=v1110ForcePending
        v1110ForcePending=false
        v1110LastKey=key
        v1110LastCheck=now
        v1108RefreshJob=viewModelScope.launch(Dispatchers.IO){
            val valid=profiles.map{V1108CatalogueCache.identity(it)}.toSet()
            v1110Attempts.keys.retainAll(v1110Attempts.keys.filter{it.first in valid}.toSet())
            // Index films for EVERY profile before beginning the series pass.
            // No parallel provider requests and no route switching during Live TV.
            for(kind in listOf(MediaKind.MOVIE,MediaKind.SERIES))for(profile in profiles){
                val ctx=currentCoroutineContext()
                ctx.ensureActive()
                try{
                    if(profile !in _ui.value.playlists)continue
                    val last=v1108Cache.updated(profile,kind)
                    val count=v1108Cache.count(profile,kind)
                    val saved=if(last>0L)" · bisher "+count else ""
                    if(!refreshAll && !V1108CatalogueCache.refreshDue(last,System.currentTimeMillis())){
                        V1110CacheStatus.set(profile,kind,"Bereit · "+count)
                        continue
                    }
                    if(!v1110RouteReady(profile)){
                        V1110CacheStatus.set(profile,kind,"Wartet auf passende Verbindung"+saved)
                        continue
                    }
                    val attempt=V1108CatalogueCache.identity(profile) to kind
                    val elapsed=android.os.SystemClock.elapsedRealtime()
                    if(!refreshAll && v1110Attempts[attempt]?.let{elapsed-it in 0L until 300_000L}==true)continue
                    v1110Attempts[attempt]=elapsed
                    V1110CacheStatus.set(profile,kind,"Wird indexiert"+saved)
                    V1104DemandDiagnostics.record(profile.id+kind.name,"index_loading")
                    val rows=kotlinx.coroutines.withTimeoutOrNull(120_000L){
                        val importContext=currentCoroutineContext()
                        fun checkRoute(){
                            importContext.ensureActive()
                            if(!v1110RouteReady(profile))throw IllegalStateException("Catalogue route changed")
                        }
                        checkRoute()
                        val client=XtreamClient(profile)
                        val cached=if(last==0L && !refreshAll)
                            xtreamLibraryCache[catalogueKey(profile,kind)]?.takeIf{it.isNotEmpty()} else null
                        val entries=cached?:client.entries(kind,checkActive={importContext.ensureActive()})
                        checkRoute()
                        val categories=try{client.categories(kind)}
                            catch(c:kotlinx.coroutines.CancellationException){throw c}
                            catch(_:Exception){emptyList()}
                        checkRoute()
                        val names=categories.associate{it.id to it.name}
                        var checked=0
                        val imported=v1108Cache.replace(profile,kind,entries,names){
                            importContext.ensureActive()
                            if(++checked%256==0 && !v1110Compatible(profile))
                                throw IllegalStateException("Catalogue profile changed")
                        }
                        if(!v1110Compatible(profile))throw IllegalStateException("Catalogue profile changed")
                        imported
                    }
                    ctx.ensureActive()
                    if(rows!=null && rows>0){
                        V1110CacheStatus.set(profile,kind,"Bereit · "+rows)
                        V1104DemandDiagnostics.record(profile.id+kind.name,"index_ready")
                    }else{
                        V1110CacheStatus.set(profile,kind,
                            (if(rows==null)"Zeitlimit" else "Leerer Abruf")+saved)
                        V1104DemandDiagnostics.record(profile.id+kind.name,
                            if(rows==null)"timeout" else "index_empty")
                    }
                }catch(c:kotlinx.coroutines.CancellationException){throw c}
                 catch(_:Exception){
                    V1110CacheStatus.set(profile,kind,"Abruffehler · erneuter Versuch")
                    V1104DemandDiagnostics.record(profile.id+kind.name,"error")
                 }
            }
        }
    }
    internal fun v1108WarmDemand(live:MediaEntry){
        val playing=_ui.value.screen as? Screen.Player?:return
        if(live.kind==MediaKind.LIVE && playing.item.resumeKey==live.resumeKey)
            v1108WarmCatalogue()
    }
'''+s[b:]
# A selection/guide reset must not kill the independent catalogue worker.
s=once(s,'''        v1108RefreshJob?.cancel()
        v1108RefreshJob=null
        v1108RefreshKey=""
        v1108LastCheck=0L''','''        // The global catalogue worker is independent of playlist selection.''')
# Preserve the existing verified current-programme, cancellation, and PIN gates.
a=s.index("                    val numbers=V1102Match.episodeNumbers(event)",s.index("internal suspend fun v1102FindOffer"))
b=s.index("                    val provider=MediathekClient.provider(guide.provider)",a)
s=s[:a]+'''                    val numbers=V1102Match.episodeNumbers(event)
                    val category=state.categories.firstOrNull{it.id==live.categoryId}?.name.orEmpty()
                    val language=V1106DemandPolicy.language(live.name,category,java.util.Locale.getDefault().language)
                    val sources=V1110CatalogueScope.ordered(state.playlists,profile)
                    val diagnostics=mutableListOf<String>()
                    var pending=false
                    var tentative:V1102Offer?=null
                    for(source in sources){
                        currentCoroutineContext().ensureActive()
                        if(!v1110RouteReady(source)){
                            diagnostics.add(source.name+": Verbindung")
                            continue
                        }
                        try{
                            if(numbers!=null){
                                if(source.type!=PlaylistType.XTREAM)continue
                                val target=V1104MovieIndex.key(V1102Match.seriesTitle(event))
                                if(target.length<4)continue
                                val parents=v1108Cache.find(source,MediaKind.SERIES,target)
                                if(parents==null){pending=true;diagnostics.add(source.name+": Serienindex fehlt");continue}
                                val same=parents.filter{(V1104MovieIndex.language(it.name)?:V1104MovieIndex.language(it.categoryName))==language}
                                val unknown=parents.filter{(V1104MovieIndex.language(it.name)?:V1104MovieIndex.language(it.categoryName))==null}
                                val parent=(if(same.isNotEmpty())same else unknown).singleOrNull()?:continue
                                if(!v1110RouteReady(source))continue
                                val episodes=XtreamClient(source).episodes(parent.seriesId.ifBlank{parent.id})
                                    .filter{it.season==numbers.first}.take(500).map{it.copy(sourceProfileId=source.id)}
                                if(!v1110RouteReady(source))continue
                                val exact=episodes.singleOrNull{it.episode==numbers.second && it.streamUrl.isNotBlank()}
                                if(exact!=null){
                                    V1104DemandDiagnostics.detail(live.name,event.title,"Serien-Treffer · "+source.name)
                                    return@withContext V1102Offer(event,exact,episodes,"Serienbibliothek: "+source.name,key)
                                }
                            }else{
                                val movies=if(source.type==PlaylistType.XTREAM){
                                    val rows=v1108Cache.find(source,MediaKind.MOVIE,V1108DemandPolicy.eventKey(event.title))
                                    if(rows==null){pending=true;diagnostics.add(source.name+": Filmindex fehlt");continue}
                                    val client=XtreamClient(source)
                                    rows.map{client.v1108CachedMovie(it)}
                                }else xtreamLibraryCache[catalogueKey(source,MediaKind.MOVIE)].orEmpty()
                                val match=V1104MovieIndex.build(movies).match(event,language)
                                diagnostics.add(source.name+": "+movies.size+" · "+match.reason)
                                V1104DemandDiagnostics.record(key,match.reason)
                                val movie=match.media
                                if(movie!=null && movie.streamUrl.isNotBlank() && v1110RouteReady(source)){
                                    val offer=V1102Offer(event,movie.copy(sourceProfileId=source.id),
                                        source="Videothek: "+source.name+
                                            (if(match.reason=="match_candidate")" · möglicher Titel-Treffer" else ""),key=key)
                                    if(match.reason=="match_candidate"){
                                        if(tentative==null)tentative=offer
                                    }else{
                                        V1104DemandDiagnostics.detail(live.name,event.title,
                                            "Treffer · "+source.name+" · VOD: "+movie.name)
                                        return@withContext offer
                                    }
                                }
                            }
                        }catch(c:kotlinx.coroutines.CancellationException){throw c}
                         catch(_:Exception){diagnostics.add(source.name+": Abruffehler")}
                    }
                    if(pending)withContext(Dispatchers.Main.immediate){v1108WarmCatalogue()}
                    V1104DemandDiagnostics.detail(live.name,event.title,
                        diagnostics.joinToString(" | ").ifBlank{"Kein verfügbarer Playlist-Cache"})
                    tentative?.let{return@withContext it}
'''+s[b:]
s=once(s,'''        if(isContentLocked(offer.media))return false''','''        if(isContentLocked(offer.media))return false
        // A removed source or changed connection must never be played using a
        // different account. Public Mediathek offers keep their original path.
        if(offer.media.sourceProfileId.isNotBlank()){
            val source=state.playlists.firstOrNull{it.id==offer.media.sourceProfileId}?:return false
            if(!v1110Compatible(source))return false
        }''')
p.write_text(s)

p=java/"ui/V1108CatalogueCache.kt";s=p.read_text()
s=once(s,"    /** null: no snapshot; empty list: no matching title. */",'''    fun count(p:PlaylistProfile,kind:MediaKind):Int =
        db.rawQuery("SELECT COUNT(*) FROM catalog WHERE p=? AND k=?",
            arrayOf(identity(p),kind.name)).use{if(it.moveToFirst())it.getInt(0) else 0}
    /** null: no snapshot; empty list: no matching title. */''')
p.write_text(s)

p=java/"EpiMediaHubApp.kt";s=p.read_text()
s=once(s,"LaunchedEffect(u.active?.id,demandCacheEnabled)","LaunchedEffect(u.playlists,u.active?.id,demandCacheEnabled)")
p.write_text(s)
p=java/"ui/V1107SmartFunctionsDialog.kt";s=p.read_text()
s=once(s,"    val diagnostic=V1104DemandDiagnostics.summary()","    val diagnostic=V1104DemandDiagnostics.summary()\\n    val cacheStatus by V1110CacheStatus.rows.collectAsState()".replace("\\n","\n"))
s=once(s,'                Text(diagnostic,color=Color(0xFFD1DCE8),fontSize=12.sp)', '''                Text(diagnostic,color=Color(0xFFD1DCE8),fontSize=12.sp)
                Text("Videothek-Cache je Playlist",color=Color.White,fontWeight=FontWeight.SemiBold,fontSize=14.sp)
                if(cacheStatus.isEmpty())Text("Noch kein Katalogstatus",color=Color(0xFFD1DCE8),fontSize=12.sp)
                cacheStatus.values.forEach{row->Text(row,color=Color(0xFFD1DCE8),fontSize=12.sp)}''')
s=once(s,"Filme und Serien · automatisch alle 24 Stunden","Alle Xtream-Playlisten · Filme und Serien · alle 24 Stunden")
p.write_text(s)
shutil.copy2(here/"V1110CatalogueScope.kt",java/"ui")
shutil.copy2(here/"V1110CatalogueScopeTest.kt",root/"app/src/test/java/de/epimediahub/app/ui")
p=root/"app/build.gradle.kts";s=p.read_text()
s=once(s,"versionCode = 1109","versionCode = 1110")
s=once(s,'versionName = "1.1.9"','versionName = "1.1.10"')
p.write_text(s)
print("1.1.10 independent multi-playlist index, cross-profile offers, route guards and local catalogue status")
