#!/usr/bin/env python3
"""Stage the remaining scoped repair adapters and deterministic TV focus on an isolated project."""
from pathlib import Path
import sys
root=Path(sys.argv[1]).resolve(); here=Path(__file__).resolve().parent
main=root/"app/src/main/java/de/epimediahub/app"; data=main/"data"; ui=main/"ui"
staged={}
def edit(p,old,new,count=1):
    s=staged.get(p,p.read_text())
    if s.count(old)!=count:raise RuntimeError(f"Unknown preimage {p.name}: {old[:100]} ({s.count(old)})")
    staged[p]=s.replace(old,new)
p=ui/"V2100CareUi.kt"
edit(p,'import de.epimediahub.app.data.V2130CareAgent','import de.epimediahub.app.data.V2130RepairEngine\nimport de.epimediahub.app.data.V2130CareAgent')
edit(p,'repairProfile:String="", repair:(String,String)->Boolean={_,_->false},','repairProfile:String="", repair:(V2130RepairEngine.Ticket)->Boolean={false}, probe:(String)->Unit={},')
edit(p,'    val latestRepair by rememberUpdatedState(repair)','    val latestRepair by rememberUpdatedState(repair)\n    val latestProbe by rememberUpdatedState(probe)')
edit(p,'                    if(V2130CareAgent.enabled()) {','                    if(V2130CareAgent.enabled()) {\n                        latestProbe(latestRepairProfile)')
# No fallback onto the physical network; a short signed lease permits a reconnect
# attempt while the tunnel is down, even before a successful server poll.
edit(p,'    LaunchedEffect(leaseUntil) {','''    LaunchedEffect(active,token) {
        while(active && token!=null) {
            if(client.token==token && monitorGrant && monitorEnabled && V2130CareAgent.enabled() && latestIdle() && !opened && latestAllowed &&
                selfHealEnabled && android.os.SystemClock.elapsedRealtime()<leaseUntil) {
                latestProbe(latestRepairProfile)
                V2130CareAgent.execute(latestRepairProfile,true,latestRepair)
            }
            delay(2000)
        }
    }
    LaunchedEffect(leaseUntil) {''')
edit(main/"EpiMediaHubApp.kt",'repairProfile=u.active?.id.orEmpty(),repair=vm::v2130RefreshVod,','repairProfile=u.active?.id.orEmpty(),repair=vm::v2130Repair,probe=vm::v2130Probe,')
p=main/"MainViewModel.kt"
edit(p,'    val ui: StateFlow<UiState> = _ui','''    val ui: StateFlow<UiState> = _ui
    private var v2130RepairJob:kotlinx.coroutines.Job?=null
    private val v2130EpgItems=linkedMapOf<String,MediaEntry>()
    private val v2130EpgMisses=linkedMapOf<String,Long>()''')
edit(p,'    private var v2130ForceVod:Pair<String,String>?=null','''    private var v2130ForceVod:Pair<String,String>?=null
    private fun v2130EpgEvidence(p:PlaylistProfile,item:MediaEntry,rows:List<EpgItem>){
        if(!V2130CareAgent.enabled() || _ui.value.active!=p || item.epgId.isBlank())return
        val component="epg:"+item.id
        val current=V2102ProviderEpg.current(rows,System.currentTimeMillis()/1000L)!=null
        if(current){
            v2130EpgMisses.remove(component)
            V2130CareAgent.observation(p.id,component,true)
        } else {
            val now=android.os.SystemClock.elapsedRealtime()
            val old=v2130EpgMisses[component]
            if(old==null){v2130EpgMisses[component]=now}
            else if(now-old>=10_000L){
                v2130EpgItems[component]=item
                V2130CareAgent.failure(p.id,component,"epg")
                V2130CareAgent.observation(p.id,component,false)
            }
            while(v2130EpgMisses.size>32)v2130EpgMisses.remove(v2130EpgMisses.keys.first())
            while(v2130EpgItems.size>32)v2130EpgItems.remove(v2130EpgItems.keys.first())
        }
    }
    private fun v2130LowMemory():Boolean {
        val app=getApplication<Application>()
        val am=app.getSystemService(android.content.Context.ACTIVITY_SERVICE) as android.app.ActivityManager
        return android.app.ActivityManager.MemoryInfo().also{am.getMemoryInfo(it)}.lowMemory
    }
    internal fun v2130Probe(profile:String){
        if(!v2100MaintenanceReady() || _ui.value.active?.id!=profile || profile.isBlank())return
        if(v2130LowMemory())V2130CareAgent.failure(profile,"memory","memory")
        val vpn=de.epimediahub.app.vpn.V134VpnSession
        if(vpn.careLost(getApplication<Application>(),profile))V2130CareAgent.failure(profile,"vpn","vpn")
    }
    internal fun v2130Repair(t:V2130RepairEngine.Ticket):Boolean {
        val p=_ui.value.active?.takeIf{it.id==t.scope.profile}?:return false
        if(!v2100MaintenanceReady() || v2130RepairJob?.isActive==true)return false
        val app=getApplication<Application>()
        val vpn=de.epimediahub.app.vpn.V134VpnSession
        when(t.action){
            "refresh_vod" -> return v1110Compatible(p) && v2130RefreshVod(p.id,t.scope.component)
            "refresh_epg" -> {
                val item=v2130EpgItems[t.scope.component]?:return false
                val key=v1102GuideKey(p,item)
                if(V2102ProviderEpg.current(_ui.value.epg[item.id].orEmpty(),System.currentTimeMillis()/1000L)!=null)return false
                v2113Selections.remove(key);v2004EpgChecked.remove(key)
                v1103DirectGuides.remove(key);v2102ProviderGuides.remove(key)
                ensureEpg(item,true)
                return true
            }
            "restore_good" -> return V2100RemoteState.hasCareRecovery() && V2100RemoteState.restore()
            "reduce_cache" -> {
                if(!v2130LowMemory())return false
                // Only regenerable RAM caches, never credentials, playback history,
                // disk catalogues, or the user's persistent configuration.
                val before=m3uCache.keys.size+xtreamLibraryCache.keys.size+libraryCatalogCache.keys.size
                if(before==0)return false
                m3uCache.clear();xtreamLibraryCache.clear();libraryCatalogCache.clear()
                val after=m3uCache.keys.size+xtreamLibraryCache.keys.size+libraryCatalogCache.keys.size
                v2130RepairJob=viewModelScope.launch {
                    kotlinx.coroutines.delay(1000)
                    if(_ui.value.active==p && v2100MaintenanceReady())
                        V2130CareAgent.complete(t,after<before && !v2130LowMemory())
                }
                return true
            }
            "vpn_reconnect" -> {
                if(!vpn.careLost(app,p.id))return false
                v2130RepairJob=viewModelScope.launch {
                    kotlinx.coroutines.yield()
                    val ok=withContext(Dispatchers.IO){vpn.reconnectForCare(app,p.id)}
                    if(_ui.value.active==p)V2130CareAgent.complete(t,ok)
                }
                return true
            }
            "refresh_playlist","retry_network" -> {
                val kind=MediaKind.values().firstOrNull{t.scope.component=="catalogue:"+it.name}?:return false
                if(kind==MediaKind.EPISODE)return false
                v2130RepairJob=viewModelScope.launch {
                    kotlinx.coroutines.yield()
                    val fresh=try{
                        withContext(Dispatchers.IO){
                            if(!vpn.routeReady(app,p.id,checkExit=false))return@withContext false
                            val ctx=currentCoroutineContext()
                            if(p.type==PlaylistType.XTREAM){
                                val cats=XtreamClient(p).categories(kind)
                                val entries=XtreamClient(p).entries(kind,checkActive={ctx.ensureActive()})
                                cats.isNotEmpty() && entries.isNotEmpty()
                            } else kind==MediaKind.LIVE && M3uParser.download(p.originalUrl).entries.isNotEmpty()
                        }
                    }catch(c:kotlinx.coroutines.CancellationException){throw c}
                    catch(_:Exception){false}
                    if(_ui.value.active==p && v2100MaintenanceReady()){
                        if(fresh){
                            // Force the next real catalogue load; the previous disk snapshot remains.
                            m3uCache.keys.removeAll{it.startsWith(p.id+"|")}
                            xtreamLibraryCache.remove(catalogueKey(p,kind))
                            libraryCatalogCache.remove(catalogueKey(p,kind))
                        }
                        V2130CareAgent.complete(t,fresh)
                    }
                }
                return true
            }
            else -> return false
        }
    }''')
edit(p,'    fun selectPlaylist(id: String) {','    fun selectPlaylist(id: String) {\n        v2130RepairJob?.cancel();v2130EpgItems.clear();v2130EpgMisses.clear()')
edit(p,'    fun navigate(screen: Screen, remember: Boolean = true) {','    fun navigate(screen: Screen, remember: Boolean = true) {\n        v2130RepairJob?.cancel()')
edit(p,'        if (!v1100Priority.isCurrent(route.ticket)) return\n        v2000PreemptOptional()','        if (!v1100Priority.isCurrent(route.ticket)) return\n        v2130RepairJob?.cancel()\n        v2000PreemptOptional()')
edit(p,'    override fun onCleared() {','    override fun onCleared() {\n        v2130RepairJob?.cancel()')
edit(p,'                    set { it.copy(loading = false, catalogRowsLoading = false, error = failure.message ?: "Katalog konnte nicht geladen werden.") }','''                    V2130Faults.catalogue(failure)?.let{fault->
                        V2130CareAgent.failure(profile.id,"catalogue:"+kind.name,fault)
                        V2130CareAgent.observation(profile.id,"catalogue:"+kind.name,false)
                    }
                    set { it.copy(loading = false, catalogRowsLoading = false, error = failure.message ?: "Katalog konnte nicht geladen werden.") }''')
edit(p,'                    set{it.copy(epg=it.epg+(item.id to result.rows))}','                    set{it.copy(epg=it.epg+(item.id to result.rows))}\n                    v2130EpgEvidence(p,item,result.rows)')
edit(p,'            V2102ProviderEpg.current(list,System.currentTimeMillis()/1000L)!=null','            v2130EpgEvidence(p,item,list)\n            V2102ProviderEpg.current(list,System.currentTimeMillis()/1000L)!=null')
edit(p,'            set{it.copy(epg=(it.epg-removed.toSet())+(item.id to effective))}','            set{it.copy(epg=(it.epg-removed.toSet())+(item.id to effective))}\n            if(V2102ProviderEpg.current(effective,instant)!=null)v2130EpgEvidence(profile,item,effective)')
p=data/"V129JsonRows.kt"
edit(p,'check(code in 200..299) { "Katalog HTTP $code" }','if(code !in 200..299)throw V2130HttpFailure(code)')
staged[data/"V2130Faults.kt"]=(here/"V2130Faults.kt").read_text()
# Reconnect only a previously verified VPN route and not a different playlist.
p=main/"vpn/V134VpnSession.kt"
edit(p,'    @Volatile private var route = Route.BLOCKED','    @Volatile private var route = Route.BLOCKED\n    @Volatile private var careRoute:String?=null')
for method in ('storeProfile(context: Context, value: String)','eraseProfile(context: Context)','setMode(context: Context, playlistId: String, enabled: Boolean)','allowDirectOnce(context: Context, playlistId: String)','block()','disconnectAndVerify(context: Context)','routeTo(context: Context, playlistId: String)'):
    # Return types differ.
    s=staged.get(p,p.read_text()); import re
    pattern=r'(fun '+re.escape(method)+r'(?:\s*:\s*\w+)?\s*\{)'
    s,n=re.subn(pattern,r'\1\n        careRoute=null',s)
    if n!=1:raise RuntimeError("VPN anchor "+method)
    staged[p]=s
edit(p,'            routeReady(context, playlistId)','            routeReady(context, playlistId).also{if(it && usesVpn(context,playlistId))careRoute=playlistId}')
edit(p,'    fun needsDirectFallbackPrompt(context: Context, playlistId: String): Boolean =','''    fun careLost(context:Context,playlistId:String):Boolean =
        careRoute==playlistId && route==Route.BLOCKED && usesVpn(context,playlistId)
    @Synchronized fun reconnectForCare(context:Context,playlistId:String):Boolean {
        if(!careLost(context,playlistId) || VpnService.prepare(context)!=null)return false
        return runCatching {
            connectAndVerify(context)
            verifiedFinlandActive(context,playlistId)
        }.getOrDefault(false)
    }

    fun needsDirectFallbackPrompt(context: Context, playlistId: String): Boolean =''')
# Report real existing failover, not a second player.
p=ui/"V1100Monitor.kt"
edit(p,'            de.epimediahub.app.data.V2100Telemetry.record("smart_switch","none")','''            de.epimediahub.app.data.V2100Telemetry.record("smart_switch","none")
            de.epimediahub.app.data.V2130CareAgent.existing(route.lineup?.profile.orEmpty(),
                "stream:"+route.station?.key.orEmpty(),"stream",true)''')
edit(p,'        player.stop()\n        exhausted','''        de.epimediahub.app.data.V2130CareAgent.playerFailure(route.lineup?.profile.orEmpty(),
            "stream:"+route.station?.key.orEmpty(),"stream")
        player.stop()
        exhausted''')
edit(p,'                de.epimediahub.app.data.V2100RemoteState.markGood()','''                de.epimediahub.app.data.V2100RemoteState.markGood()
                de.epimediahub.app.data.V2130CareAgent.observation(route.lineup?.profile.orEmpty(),
                    "stream:"+route.station?.key.orEmpty(),true)
                de.epimediahub.app.data.V2130CareAgent.observation(route.lineup?.profile.orEmpty(),
                    "configuration:"+route.station?.key.orEmpty(),true)''')
# Config rollback only when a previously proven settings snapshot actually differs.
p=data/"V2100Remote.kt"
edit(p,'    fun restore():Boolean {','''    fun hasCareRecovery():Boolean = active && prefs?.getString("good",null)!=null &&
        state.value.playerProfile!=lastGood.playerProfile
    fun restore():Boolean {''')
# Detect decoder-related error only, not an ordinary network failure.
p=ui/"V1100Monitor.kt"
edit(p,'    fun error(code: Int? = null) {','    fun error(code: Int? = null, decoder:Boolean=false) {')
edit(p,'        waitingError = true','''        if(decoder && de.epimediahub.app.data.V2100RemoteState.hasCareRecovery())
            de.epimediahub.app.data.V2130CareAgent.failure(route.lineup?.profile.orEmpty(),
                "configuration:"+route.station?.key.orEmpty(),"configuration")
        waitingError = true''')
p=ui/"PlayerScreen.kt"
edit(p,'                    monitor.error(http)','''                    monitor.error(http,error.errorCode in setOf(PlaybackException.ERROR_CODE_DECODER_INIT_FAILED,
                        PlaybackException.ERROR_CODE_DECODING_FAILED,PlaybackException.ERROR_CODE_DECODING_FORMAT_UNSUPPORTED))''')
edit(p,'                    if (monitor != null) monitor.error() else useVlc = true','''                    if (monitor != null) monitor.error(decoder=true) else {
                        de.epimediahub.app.data.V2130CareAgent.existing(item.sourceProfileId.ifBlank{u.active?.id.orEmpty()},
                            "decoder:"+item.resumeKey,"decoder",true)
                        useVlc = true
                    }''')
edit(p,'                    useVlc = true\n                    return\n                }\n                var cause: Throwable? = error','''                    de.epimediahub.app.data.V2130CareAgent.existing(item.sourceProfileId.ifBlank{u.active?.id.orEmpty()},
                        "decoder:"+item.resumeKey,"decoder",true)
                    useVlc = true
                    return
                }
                var cause: Throwable? = error''')
edit(p,'            onError = { playbackError = it;de.epimediahub.app.data.V2100Telemetry.record("playback_error","unknown") }','''            onStable = {
                de.epimediahub.app.data.V2130CareAgent.observation(item.sourceProfileId.ifBlank{u.active?.id.orEmpty()},
                    "decoder:"+item.resumeKey,true)
            },
            onError = {
                playbackError = it
                if(it.isNotBlank())de.epimediahub.app.data.V2100Telemetry.record("playback_error","unknown")
                if(it.isNotBlank())de.epimediahub.app.data.V2130CareAgent.observation(
                    item.sourceProfileId.ifBlank{u.active?.id.orEmpty()},"decoder:"+item.resumeKey,false)
            }''')
p=ui/"V088VlcVideo.kt"
edit(p,'    onError: (String) -> Unit','    onStable: (() -> Unit)? = null,\n    onError: (String) -> Unit')
edit(p,'        val reportError = rememberUpdatedState(onError)','        val reportError = rememberUpdatedState(onError)\n        val reportStable=rememberUpdatedState(onStable)')
edit(p,'            var closed = false','''            var closed = false
            var hasVideo=false
            var lastTime=-1L
            var healthySince=0L
            var lastSample=0L
            var verified=false''')
edit(p,'                if (event.type == MediaPlayer.Event.EncounteredError) {','''                val type=event.type
                val vout=if(type==MediaPlayer.Event.Vout)event.voutCount else 0
                handler.post {
                    if(!closed){
                        val now=android.os.SystemClock.elapsedRealtime()
                        if(type==MediaPlayer.Event.Vout){hasVideo=vout>0;if(!hasVideo)healthySince=0L}
                        if(type in setOf(MediaPlayer.Event.Buffering,MediaPlayer.Event.Stopped,MediaPlayer.Event.EncounteredError))healthySince=0L
                        if(type==MediaPlayer.Event.TimeChanged){
                            val time=player.time
                            if(hasVideo && player.isPlaying && time>lastTime && now-lastSample<=3000L){
                                if(healthySince==0L)healthySince=now
                                if(!verified && now-healthySince>=30000L){verified=true;reportStable.value?.invoke()}
                            }else healthySince=0L
                            lastTime=time;lastSample=now
                        }
                    }
                }
                if (event.type == MediaPlayer.Event.EncounteredError) {''')
# Focus requester used by memory and explicit left navigation must be the same.
p=ui/"V111MenuMemory.kt"
edit(p,'    scopeKey: String = menuKey\n): Modifier {\n    val requester = remember(menuKey, itemId) { FocusRequester() }','    scopeKey: String = menuKey,\n    suppliedRequester:FocusRequester?=null\n): Modifier {\n    val defaultRequester = remember(menuKey, itemId) { FocusRequester() }\n    val requester=suppliedRequester?:defaultRequester')
p=ui/"V060CinematicHub.kt"
edit(p,'    val rowState = v111RememberLazyListState(rowKey)','''    val rowState = v111RememberLazyListState(rowKey)
    val posterFocus=remember(rowKey,entries.map{it.resumeKey}){List(entries.size){androidx.compose.ui.focus.FocusRequester()}}
    val posterNav=remember(rowKey){V2130PosterNavigator()}
    V2130RestorePoster(posterNav,rowState,posterFocus)''')
edit(p,'else item.kind.name))\n                        .then(if(index==0)Modifier.v2114Left(railReturn,categoryId) else Modifier)','''else item.kind.name),suppliedRequester=posterFocus[index])
                        .then(if(isTv)Modifier.onFocusChanged{posterNav.focus(index,it.isFocused)} else Modifier)''')
edit(p,'Column(Modifier.fillMaxWidth().testTag("v2005-shelf-row-$title").then(', 'Column(Modifier.fillMaxWidth().testTag("v2005-shelf-row-$title").then(if(isTv)Modifier.v2130PosterKeys(posterNav,railReturn,categoryId) else Modifier).then(')
staged[ui/"V2130PosterNavigation.kt"]=(here/"V2130PosterNavigation.kt").read_text()
# Preserve and strengthen all existing navigation assertions; assert that the
# selected card actually obtained focus before sending the D-pad event.
test=root/"app/src/test/java/de/epimediahub/app/ui/V2114NavigationTest.kt"
edit(test,'        compose.onNodeWithTag("poster-"+items[1].resumeKey)\n            .performSemanticsAction(SemanticsActions.RequestFocus){it()}',
'''        // Drain the rail's initial focus-restoration delay before requesting
        // a content card; assert the starting focus rather than assuming it.
        compose.mainClock.advanceTimeBy(300)
        compose.waitForIdle()
        compose.onNodeWithTag("poster-"+items[1].resumeKey)
            .performSemanticsAction(SemanticsActions.RequestFocus){assertTrue(it())}''')
edit(test,'        compose.waitForIdle()\n        compose.onNodeWithTag("poster-"+items[1].resumeKey)\n            .performKeyInput',
'''        compose.waitForIdle()
        compose.onNodeWithTag("poster-"+items[1].resumeKey).assertIsFocused()
        compose.onNodeWithTag("poster-"+items[1].resumeKey)
            .performKeyInput''')

# Independently exercise the identical row behavior for series. Distinct test
# memory keys avoid sharing a remembered category between the two Compose trees.
edit(test,'    @Test fun movieAndSeriesReturnToActiveShelfOnlyAtLeftEdge(){','''    @Test fun movieAndSeriesReturnToActiveShelfOnlyAtLeftEdge(){verifyVodReturn(MediaKind.MOVIE)}
    @Test fun seriesReturnToActiveShelfOnlyAtLeftEdge(){verifyVodReturn(MediaKind.SERIES)}
    private fun verifyVodReturn(kind:MediaKind){''')
edit(test,'val items=(0..3).map{MediaEntry("movie$it","Title $it",MediaKind.MOVIE)}','val items=(0..3).map{MediaEntry(kind.name+"$it","Title $it",kind)}')
edit(test,'memoryKey="test-vod-rail",focusScope="test-vod"','memoryKey="test-vod-rail:"+kind.name,focusScope="test-vod:"+kind.name')
edit(test,'V060PosterRow("Category 16",items,','V060PosterRow("Category 16 "+kind.name,items,')
for p,s in staged.items():p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s)
print("Staged",len(staged),"complete-repair Android files")
