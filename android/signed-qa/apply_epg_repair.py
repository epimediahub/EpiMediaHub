#!/usr/bin/env python3
"""Global EPG identity, independent guide scheduling, and one corrected display path."""
from pathlib import Path
import shutil,sys
project=Path(sys.argv[1])
root=project/"app/src/main/java/de/epimediahub/app"
tests=project/"app/src/test/java/de/epimediahub/app/ui"
here=Path(__file__).parent
def edit(path,old,new):
    p=root/path;s=p.read_text()
    if s.count(old)!=1:raise SystemExit(f"Unexpected anchor {path}: {old[:110]!r} ({s.count(old)})")
    p.write_text(s.replace(old,new,1))
def section(path,start,end,new):
    p=root/path;s=p.read_text()
    assert s.count(start)==1 and s.count(end)==1,(path,start,end)
    a=s.index(start);b=s.index(end,a+len(start))
    p.write_text(s[:a]+new+s[b:])
shutil.copy2(here/"V2004EpgIdentity.kt",root/"ui")
shutil.copy2(here/"V2004EpgIdentityTest.kt",tests)
edit("ui/V1102EpgClient.kt",'    val expires:Long=0,val provider:String="") {',
     '    val expires:Long=0,val provider:String="",val station:String="") {')
# Replace the transport/cache only; retain the established offer boundary policy.
section("ui/V1102EpgClient.kt","internal object V1102EpgClient {","internal object V1102EpgPolicy {",'''internal object V1102EpgClient {
    private val lock=Any()
    private data class Cached(val result:V1102Guide,val at:Long)
    private val cache=LinkedHashMap<V2004EpgIdentity.Query,Cached>(32,.75f,true)
    suspend fun lookup(item:MediaEntry,category:String,configured:String):V1102Guide=withContext(Dispatchers.IO){
        V2004EpgIdentity.resolve(item.name,category,configured,item.epgId,{System.currentTimeMillis()/1000}){query->
            kotlinx.coroutines.currentCoroutineContext().ensureActive()
            val now=System.currentTimeMillis()/1000
            val hit=synchronized(lock){cache[query]}
            val elapsed=SystemClock.elapsedRealtime()
            val ttl=when(hit?.result?.status){"unmapped"->300_000L;"unavailable"->15_000L;else->45_000L}
            if(hit!=null && elapsed-hit.at<ttl &&
                (hit.result.status!="verified" || hit.result.verified(now)))hit.result
                else fetch(query).also { result->
                    synchronized(lock){
                        cache[query]=Cached(result,SystemClock.elapsedRealtime())
                        while(cache.size>128)cache.remove(cache.keys.first())
                    }
                }
        }
    }
    private fun fetch(query:V2004EpgIdentity.Query):V1102Guide {
        val url=Uri.parse("https://api.epimediahub.com/v1/smart-epg").buildUpon()
            .appendQueryParameter("name",query.name).build().toString()
        val connection=URL(url).openConnection() as HttpURLConnection
        return try {
            connection.connectTimeout=1600;connection.readTimeout=2200;connection.instanceFollowRedirects=false
            connection.setRequestProperty("User-Agent","EpiMediaHub/2.0")
            connection.setRequestProperty("Accept","application/json")
            if(connection.responseCode!=200)V1102Guide("unavailable")
            else {
                val bytes=connection.inputStream.use{input->
                    val out=java.io.ByteArrayOutputStream();val buf=ByteArray(4096)
                    while(true){val n=input.read(buf);if(n<0)break
                        if(out.size()+n>96*1024)throw java.io.IOException("EPG too large")
                        out.write(buf,0,n)}
                    out.toString("UTF-8")
                }
                val json=JSONObject(bytes);val rows=json.optJSONArray("events")
                val events=buildList {
                    if(rows!=null)for(i in 0 until minOf(rows.length(),64)){
                        val r=rows.optJSONObject(i)?:continue
                        val start=r.optLong("start");val end=r.optLong("end");val title=r.optString("title").take(300)
                        if(start>0 && end>start && title.isNotBlank())
                            add(EpgItem(title,r.optString("description").take(1000),start,end))
                    }
                }.distinct().sortedBy{it.start}
                V1102Guide(json.optString("status"),events,json.optLong("expires"),
                    json.optString("mediathek_provider").take(60),json.optString("station").take(160))
            }
        }catch(_:java.io.IOException){V1102Guide("unavailable")}
         catch(_:org.json.JSONException){V1102Guide("unavailable")}
         finally{connection.disconnect()}
    }
}
''')
edit("ui/V1102EpgClient.kt","import kotlinx.coroutines.sync.Mutex","import kotlinx.coroutines.ensureActive")
edit("ui/V1102EpgClient.kt","internal object V1102EpgPolicy {",'''internal object V2004EpgDisplay {
    fun controls(guide:V1102Guide?)=guide?.status=="verified" || guide?.status=="conflict"
    fun effective(guide:V1102Guide?,fallback:List<EpgItem>,now:Long):List<EpgItem> {
        if(guide==null)return fallback
        if(guide.status=="conflict")return emptyList()
        if(guide.status=="verified") {
            // A previously established station identity must not be overwritten
            // by the provider's wrong EPG during a short refresh interruption.
            // Expired data never qualifies an On Demand offer.
            return if(guide.expires+900L>=now &&
                guide.events.count{it.start<=now && now<it.end}==1)guide.events else emptyList()
        }
        return fallback
    }
}
internal object V1102EpgPolicy {''')
# Use one bounded background correction queue and a separate playing-channel
# job. Raw provider response cannot preempt verified results.
edit("MainViewModel.kt","    private val v163EpgQueue = V163EpgQueue(viewModelScope)",
     """    private val v163EpgQueue = V163EpgQueue(viewModelScope)
    private val v2004EpgQueue = V163EpgQueue(viewModelScope,maxBackground=16,retryAfterMs=45_000L)
    private val v2004EpgChecked = linkedMapOf<String,Long>()""")
edit("MainViewModel.kt","""            v163EpgRevision++
            v163EpgQueue.clear()
        }
        val refresh""","""            v163EpgRevision++
            v163EpgQueue.clear()
            v2004EpgQueue.clear()
            v2004EpgChecked.clear()
        }
        val refresh""")
edit("MainViewModel.kt","""            v163EpgRevision++
            v163EpgQueue.clear()
            set{it.copy(epg=emptyMap())}""","""            v163EpgRevision++
            v163EpgQueue.clear()
            v2004EpgQueue.clear()
            v2004EpgChecked.clear()
            set{it.copy(epg=emptyMap())}""")
edit("MainViewModel.kt","""        v1102VerifiedGuides.clear()
        v1103DirectGuides.clear()
        // The global""","""        v1102VerifiedGuides.clear()
        v1103DirectGuides.clear()
        v2004EpgQueue.clear()
        v2004EpgChecked.clear()
        // The global""")
# Hold the independent station identity through a refresh failure, without
# converting stale guide data into an On Demand confirmation.
edit("MainViewModel.kt",'''if(key.startsWith(prefix) && (guide.verified(now) || guide.status=="conflict")){
                        val id=key.removePrefix(prefix)
                        filtered[id]=V1102EpgPolicy.effective(guide,emptyList(),now)''','''if(key.startsWith(prefix) && V2004EpgDisplay.controls(guide)){
                        val id=key.removePrefix(prefix)
                        filtered[id]=V2004EpgDisplay.effective(guide,emptyList(),now)''')
edit("MainViewModel.kt",'''if(key.startsWith(prefix) && (guide.verified(now) || guide.status=="conflict")){
                    val id=key.removePrefix(prefix)
                    val effective=V1102EpgPolicy.effective(guide,emptyList(),now)''','''if(key.startsWith(prefix) && V2004EpgDisplay.controls(guide)){
                    val id=key.removePrefix(prefix)
                    val effective=V2004EpgDisplay.effective(guide,emptyList(),now)''')
edit("MainViewModel.kt",'''        if(external?.verified(now)==true){
            return safe(external).also{if(it==null)V1104DemandDiagnostics.record(key,"boundary")}
        }''','''        if(external?.status=="verified"){
            if(!external.verified(now))return null
            return safe(external).also{if(it==null)V1104DemandDiagnostics.record(key,"boundary")}
        }''')
# Update the initial batch window as well as focused and playing channels,
# independent of whether the raw provider supplies existing NOW rows.
edit("MainViewModel.kt","""        if (entries.isEmpty()) return
        set { it.copy(epgLoading = true) }""","""        if (entries.isEmpty()) return
        entries.take(4).forEach { ensureEpg(it) }
        val revision=v163EpgRevision
        set { it.copy(epgLoading = true) }""")
edit("MainViewModel.kt","""                if (_ui.value.active?.id != p.id) return@onSuccess
                set { state -> state.copy(epgLoading = false,""","""                if (revision!=v163EpgRevision || _ui.value.active!=p) return@onSuccess
                set { state -> state.copy(epgLoading = false,""")
edit("MainViewModel.kt","""                if (_ui.value.active?.id != p.id) return@onFailure
                set { it.copy(epgLoading = false) }""","""                if (revision!=v163EpgRevision || _ui.value.active!=p) return@onFailure
                set { it.copy(epgLoading = false) }""")
section("MainViewModel.kt","    fun ensureEpg(item: MediaEntry, priority: Boolean = false) {","    private fun v1102PlaylistEpg(item: MediaEntry, priority: Boolean = false) {",'''    fun ensureEpg(item: MediaEntry, priority: Boolean = false) {
        val state=_ui.value
        val profile=state.active?:return
        if(item.kind!=MediaKind.LIVE || item.sourceProfileId.ifBlank{profile.id}!=profile.id)return
        val playing=state.screen as? Screen.Player
        val primary=priority && (playing?.item?.kind!=MediaKind.LIVE || playing?.item?.id==item.id)
        val key=v1102GuideKey(profile,item)
        val now=android.os.SystemClock.elapsedRealtime()
        val instant=System.currentTimeMillis()/1000
        val cached=v1102VerifiedGuides[key]
        if(!V2004EpgDisplay.controls(cached))v1102PlaylistEpg(item,primary)
        if(cached?.verified(instant)==true &&
           now-(v2004EpgChecked[key]?:0L)<45_000L)return
        val last=v2004EpgChecked[key]
        if(last!=null && now-last<45_000L && cached?.status!="verified")return
        val revision=v163EpgRevision
        val category=state.categories.firstOrNull{it.id==item.categoryId}?.name?:item.categoryName
        val configured=V2003EpgCountry.get(getApplication<Application>(),profile)
        if(primary) {
            if(v1102RequestedKey==key && v1102EpgJob?.isActive==true)return
            v1102EpgJob?.cancel()
            v1102RequestedKey=key
            v1102LastRequest=now
            v1102EpgJob=viewModelScope.launch {
                kotlinx.coroutines.delay(250L)
                v2004CheckExternal(profile,item,key,revision,category,configured)
            }
        } else {
            // Background requests never cancel or block the current player lookup.
            v2004EpgQueue.submit(key,false) {
                if(v1102RequestedKey==key && v1102EpgJob?.isActive==true)return@submit true
                v2004CheckExternal(profile,item,key,revision,category,configured)
                true
            }
        }
    }

    private suspend fun v2004CheckExternal(profile:PlaylistProfile,item:MediaEntry,key:String,revision:Long,
        category:String,configured:String) {
        fun current()=revision==v163EpgRevision &&
            _ui.value.active?.let{catalogueKey(it,MediaKind.LIVE)}==catalogueKey(profile,MediaKind.LIVE)
        if(!current())return
        val time=System.currentTimeMillis()/1000
        val old=v1102VerifiedGuides[key]
        val elapsed=android.os.SystemClock.elapsedRealtime()
        if(v2004EpgChecked[key]?.let{elapsed-it<45_000L}==true &&
            (old?.status!="verified" || old?.verified(time)==true))return
        val result=try {
            kotlinx.coroutines.withTimeoutOrNull(7_500L){V1102EpgClient.lookup(item,category,configured)}
        }catch(c:kotlinx.coroutines.CancellationException){throw c}
         catch(_:Exception){null}
        currentCoroutineContext().ensureActive()
        if(!current())return
        v2004EpgChecked.remove(key)
        v2004EpgChecked[key]=android.os.SystemClock.elapsedRealtime()
        while(v2004EpgChecked.size>256)v2004EpgChecked.remove(v2004EpgChecked.keys.first())
        val instant=System.currentTimeMillis()/1000
        val previous=v1102VerifiedGuides[key]
        if(result!=null && (result.verified(instant) || result.status=="conflict")) {
            if(previous==null)v1102FallbackGuides[key]=_ui.value.epg[item.id].orEmpty()
            v1102VerifiedGuides[key]=result
            val removed=mutableListOf<String>()
            while(v1102VerifiedGuides.size>96){
                val oldest=v1102VerifiedGuides.keys.firstOrNull{it!=key}?:break
                v1102VerifiedGuides.remove(oldest);v1102FallbackGuides.remove(oldest)
                v2004EpgChecked.remove(oldest)
                removed.add(oldest.substringAfterLast("|"))
            }
            val effective=V2004EpgDisplay.effective(result,v1102FallbackGuides[key].orEmpty(),instant)
            set{it.copy(epg=(it.epg-removed.toSet())+(item.id to effective))}
        } else if(V2004EpgDisplay.controls(previous)) {
            val display=V2004EpgDisplay.effective(previous,emptyList(),instant)
            set{it.copy(epg=it.epg+(item.id to display))}
        } else v1102PlaylistEpg(item,false)
    }

    // Grid, normal and senior modes all share the resolved current/future guide.
    // Provider archive dates may be used only when the current identity agrees.
    internal fun v2004GridGuide(item:MediaEntry,provider:List<EpgItem>):List<EpgItem> {
        val state=_ui.value
        val p=state.active?:return emptyList()
        if(item.sourceProfileId.ifBlank{p.id}!=p.id)return emptyList()
        val guide=v1102VerifiedGuides[v1102GuideKey(p,item)]
        val now=System.currentTimeMillis()/1000
        if(V2004EpgDisplay.controls(guide)) {
            val external=V2004EpgDisplay.effective(guide,emptyList(),now)
            val correct=external.singleOrNull{it.start<=now && now<it.end}?:return emptyList()
            val direct=provider.singleOrNull{it.start<=now && now<it.end}
            val past=if(direct!=null && direct.title.equals(correct.title,true) &&
                kotlin.math.abs(direct.start-correct.start)<=180L && kotlin.math.abs(direct.end-correct.end)<=180L)
                provider.filter{it.end<=correct.start} else emptyList()
            return (past+external.filter{it.end>now}).distinctBy{it.start to it.title}.sortedBy{it.start}
        }
        return provider.ifEmpty{state.epg[item.id].orEmpty()}
    }

''')
# Store only direct-provider data for previously explicit playlist trust;
# never treat a copied guide as independent confirmation.
edit("MainViewModel.kt","""                val guideKey = v1102GuideKey(p,item)
                val guide = v1102VerifiedGuides[guideKey]""","""                val guideKey = v1102GuideKey(p,item)
                val instant=System.currentTimeMillis()/1000
                list.singleOrNull{it.start<=instant && instant<it.end}?.let{event->
                    v1103DirectGuides[guideKey]=V1102Guide("playlist-trusted",list,minOf(event.end,instant+300L))
                    while(v1103DirectGuides.size>32)v1103DirectGuides.remove(v1103DirectGuides.keys.first())
                }
                val guide = v1102VerifiedGuides[guideKey]""")
edit("MainViewModel.kt",'''if(guide?.verified(now)==true || guide?.status=="conflict")
                        state.copy(epg=merged+(item.id to V1102EpgPolicy.effective(guide,list,now)))''','''if(V2004EpgDisplay.controls(guide))
                        state.copy(epg=merged+(item.id to V2004EpgDisplay.effective(guide,list,now)))''')
# Legacy UI must not skip checking an already populated, but wrong EPG.
edit("ui/V075LiveTv.kt","if (u.epg[channel.id].orEmpty().isEmpty()) vm.ensureEpg(channel)","vm.ensureEpg(channel, priority=true)")
edit("ui/V076LiveTv.kt","selectedChannel?.let { channel -> vm.ensureEpg(channel) }",
    "selectedChannel?.let { channel -> vm.ensureEpg(channel, priority=true) }")
edit("ui/V1100SimpleUi.kt","if (!vm.isContentLocked(active.first)) vm.ensureEpg(active.first)",
    "if (!vm.isContentLocked(active.first)) vm.ensureEpg(active.first, priority=true)")
edit("ui/Screens.kt","val epg=u.epg[m.id].orEmpty();if(epg.isEmpty())vm.ensureEpg(m);",
     "val epg=u.epg[m.id].orEmpty();LaunchedEffect(u.active?.id,m.id){vm.ensureEpg(m)};")
edit("ui/ParityScreens.kt","""                    if (profile?.type == PlaylistType.XTREAM) {
                        val list""","""                    while(true) {
                        vm.ensureEpg(channel)
                        kotlinx.coroutines.delay(60_000L)
                    }
                }
                LaunchedEffect(profile?.id,channel.id) {
                    if (profile?.type == PlaylistType.XTREAM) {
                        val list""")
edit("ui/ParityScreens.kt","""                    } else if (u.epg[channel.id].isNullOrEmpty()) {
                        vm.ensureEpg(channel)
                    }
                }
                val all = fullEpg[channel.id] ?: u.epg[channel.id].orEmpty()""","""                    }
                }
                val all = vm.v2004GridGuide(channel,fullEpg[channel.id].orEmpty())""")
print("Playlist-independent canonical EPG, bounded lookups, conflict protection and unified grid installed.")
