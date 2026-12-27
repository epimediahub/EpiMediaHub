#!/usr/bin/env python3
"""Independent primary EPG integration; no extra playback connection."""
import os,shutil
from pathlib import Path
here=Path(__file__).resolve().parent
root=Path(os.environ["PROJECT_ROOT"])
java=root/"app/src/main/java/de/epimediahub/app"
def once(s,a,b):
    if s.count(a)!=1:raise SystemExit(f"1.1.2 missing/ambiguous {a[:90]!r}: {s.count(a)}")
    return s.replace(a,b,1)
p=java/"MainViewModel.kt"
s=p.read_text()
anchor="    fun ensureEpg(item: MediaEntry, priority: Boolean = false) {"
addition='''    private val v1102VerifiedGuides = java.util.concurrent.ConcurrentHashMap<String, V1102Guide>()
    private val v1102FallbackGuides = linkedMapOf<String, List<EpgItem>>()
    private var v1102EpgJob: kotlinx.coroutines.Job? = null
    private var v1102RequestedKey = ""
    private var v1102LastRequest = 0L
    private fun v1102GuideKey(profile: PlaylistProfile, item: MediaEntry) =
        catalogueKey(profile, MediaKind.LIVE) + "|" + item.id

    internal fun v1102VerifiedGuide(item: MediaEntry): V1102Guide? {
        val profile = _ui.value.active ?: return null
        val playing = _ui.value.screen as? Screen.Player ?: return null
        val route = v1100Route ?: return null
        if(playing.item !== item || !v1100Current(route))return null
        return v1102VerifiedGuides[v1102GuideKey(profile,item)]?.takeIf {
            V1102EpgPolicy.safeForOffer(it,System.currentTimeMillis()/1000)
        }
    }

    fun ensureEpg(item: MediaEntry, priority: Boolean = false) {
        val profile = _ui.value.active ?: return
        if(item.kind != MediaKind.LIVE || item.sourceProfileId.ifBlank{profile.id} != profile.id)return
        val key = v1102GuideKey(profile,item)
        val now = android.os.SystemClock.elapsedRealtime()
        val cached = v1102VerifiedGuides[key]
        val valid = cached?.verified(System.currentTimeMillis()/1000)==true
        if(!valid && cached?.status!="conflict")v1102PlaylistEpg(item,priority)
        // External verification runs even when the provider already has a current programme.
        if(v1102RequestedKey==key && (v1102EpgJob?.isActive==true || now-v1102LastRequest<45_000L))return
        if(v1102EpgJob?.isActive==true && !priority)return
        v1102EpgJob?.cancel()
        v1102RequestedKey=key
        v1102LastRequest=now
        v1102EpgJob=viewModelScope.launch {
            kotlinx.coroutines.delay(if(priority)350L else 700L)
            val result=try {
                kotlinx.coroutines.withTimeoutOrNull(4500L){ V1102EpgClient.lookup(item) }
            }catch(c:kotlinx.coroutines.CancellationException){throw c}
             catch(_:Exception){null}
            if(v1102RequestedKey!=key || _ui.value.active?.let{catalogueKey(it,MediaKind.LIVE)}!=catalogueKey(profile,MediaKind.LIVE))return@launch
            val time=System.currentTimeMillis()/1000
            if(result!=null && (result.verified(time) || result.status=="conflict")){
                if(!v1102VerifiedGuides.containsKey(key))v1102FallbackGuides[key]=_ui.value.epg[item.id].orEmpty()
                v1102VerifiedGuides[key]=result
                while(v1102VerifiedGuides.size>64){
                    val oldest=v1102VerifiedGuides.keys.first()
                    v1102VerifiedGuides.remove(oldest);v1102FallbackGuides.remove(oldest)
                }
                val effective=V1102EpgPolicy.effective(result,v1102FallbackGuides[key].orEmpty(),time)
                set{it.copy(epg=it.epg+(item.id to effective))}
            } else if(v1102VerifiedGuides[key]?.verified(time)!=true){
                val old=v1102VerifiedGuides.remove(key)
                val fallback=v1102FallbackGuides.remove(key).orEmpty()
                if(old!=null)set{it.copy(epg=it.epg+(item.id to fallback))}
                v1102PlaylistEpg(item,priority)
            }
        }
    }

    private fun v1102PlaylistEpg(item: MediaEntry, priority: Boolean = false) {'''
s=once(s,anchor,addition)
# A late playlist HTTP response must not overwrite independently verified data.
anchor="""if (list.isNotEmpty()) set { state -> state.copy(
                epg = V166EpgMerge.merge(state.epg, mapOf(item.id to list),
                    System.currentTimeMillis() / 1000L)) }"""
s=once(s,anchor,'''if (list.isNotEmpty()) {
                val guideKey = v1102GuideKey(p,item)
                val guide = v1102VerifiedGuides[guideKey]
                if(guide!=null)v1102FallbackGuides[guideKey]=list
                val now=System.currentTimeMillis()/1000
                set { state ->
                    val merged=V166EpgMerge.merge(state.epg,mapOf(item.id to list),now)
                    if(guide?.verified(now)==true || guide?.status=="conflict")
                        state.copy(epg=merged+(item.id to V1102EpgPolicy.effective(guide,list,now)))
                    else state.copy(epg=merged)
                }
            }''')
# Existing borrowed-EPG worker must not reintroduce a conflicting guide.
anchor="else _ui.compareAndSet(current, current.copy(epg = guides))"
s=once(s,anchor,'''else {
                val filtered = guides.toMutableMap()
                val now=System.currentTimeMillis()/1000
                val prefix=catalogueKey(profile,MediaKind.LIVE)+"|"
                v1102VerifiedGuides.forEach{(key,guide)->
                    if(key.startsWith(prefix) && (guide.verified(now) || guide.status=="conflict")){
                        val id=key.removePrefix(prefix)
                        filtered[id]=V1102EpgPolicy.effective(guide,emptyList(),now)
                    }
                }
                _ui.compareAndSet(current,current.copy(epg=filtered))
            }''')
# Protect external priority also from the older bulk provider warm-up.
anchor="        val state = de.epimediahub.app.ui.V164LiveNavigation.retain(old, block(old))"
s=once(s,anchor,'''        val proposed = de.epimediahub.app.ui.V164LiveNavigation.retain(old, block(old))
        val guideProfile = proposed.active
        val state = if(guideProfile != null && proposed.epg !== old.epg && v1102VerifiedGuides.isNotEmpty()) {
            val prefix=catalogueKey(guideProfile,MediaKind.LIVE)+"|"
            val now=System.currentTimeMillis()/1000
            var corrected=proposed.epg
            v1102VerifiedGuides.forEach { (key,guide) ->
                if(key.startsWith(prefix) && (guide.verified(now) || guide.status=="conflict")){
                    val id=key.removePrefix(prefix)
                    val effective=V1102EpgPolicy.effective(guide,emptyList(),now)
                    if(corrected[id]!=effective)corrected=corrected+(id to effective)
                }
            }
            if(corrected===proposed.epg)proposed else proposed.copy(epg=corrected)
        } else proposed''')
# Cancel outstanding external request at playlist changes, leaving other settings untouched.
anchor="    fun selectPlaylist(id: String) {\n        v1100Stop()"
s=once(s,anchor,'''    fun selectPlaylist(id: String) {
        v1102EpgJob?.cancel()
        v1102RequestedKey=""
        v1102VerifiedGuides.clear()
        v1102FallbackGuides.clear()
        v1100Stop()''')
p.write_text(s)
shutil.copy2(here/"V1102EpgClient.kt",java/"ui/V1102EpgClient.kt")
tests=root/"app/src/test/java/de/epimediahub/app/ui"
tests.mkdir(parents=True,exist_ok=True)
shutil.copy2(here/"V1102EpgPolicyTest.kt",tests/"V1102EpgPolicyTest.kt")
gradle=root/"app/build.gradle.kts"
s=once(gradle.read_text(),"versionCode = 1101","versionCode = 1102")
gradle.write_text(once(s,'versionName = "1.1.1"','versionName = "1.1.2"'))
print("Smart EPG 1.1.2 primary replacement and safe-offer gate installed")
