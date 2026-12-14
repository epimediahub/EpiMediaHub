#!/usr/bin/env python3
"""1.1.6 QA: repair EPG acquisition and On Demand eligibility."""
import os, shutil
from pathlib import Path
here=Path(__file__).resolve().parent
root=Path(os.environ["PROJECT_ROOT"]);java=root/"app/src/main/java/de/epimediahub/app"
def once(s,a,b):
    if s.count(a)!=1:raise SystemExit(f"1.1.6 anchor {a[:110]!r}: {s.count(a)}")
    return s.replace(a,b,1)
p=java/"ui/V1103PlaylistTrust.kt";s=p.read_text()
s=once(s,'p.name.trim().equals("IPTV THE BEST",true)','p.type==de.epimediahub.app.model.PlaylistType.XTREAM')
p.write_text(s)
# Direct same-profile EPG is the fallback only when an external guide is
# unavailable/unverified, NEVER when an external conflict exists.
p=java/"MainViewModel.kt";s=p.read_text()
s=once(s,'''        if(v1102RequestedKey==key && v1102EpgJob?.isActive==true)return null
        val direct=v1103DirectGuides[key]''','''        val direct=v1103DirectGuides[key]''')
# A fresh direct cache remains usable while a subsequent external refresh runs.
s=once(s,'''        val key = v1102GuideKey(profile,item)
        val now = android.os.SystemClock.elapsedRealtime()''','''        val playing = _ui.value.screen as? Screen.Player
        // Browsing/preload requests must never cancel the currently watched
        // station's independent EPG acquisition.
        if(playing?.item?.kind==MediaKind.LIVE && playing.item.id!=item.id){
            v1102PlaylistEpg(item,false)
            return
        }
        val key = v1102GuideKey(profile,item)
        val now = android.os.SystemClock.elapsedRealtime()''')
s=once(s,'''                if(profile.type==PlaylistType.XTREAM && V1103PlaylistTrust.enabled(getApplication<Application>(),profile)){
                    val direct=try {
                        kotlinx.coroutines.withTimeoutOrNull(6000L){withContext(Dispatchers.IO){
                            currentCoroutineContext().ensureActive()
                            XtreamClient(profile).shortEpg(item.id, requireCurrent=true)
                        }}''','''                if(profile.type==PlaylistType.XTREAM){
                    // Display fallback is independent of permission to use provider EPG for offers.
                    // Try a sibling only with the same nonempty EPG identifier and logical station.
                    val station=v1100Route?.station
                    val peerIds=station?.streams.orEmpty().filter{
                        it.id!=item.id && it.epgId.isNotBlank() && item.epgId.isNotBlank() &&
                            it.epgId.equals(item.epgId,true) &&
                            V1100StationGrouping.displayName(it.name).equals(V1100StationGrouping.displayName(item.name),true)
                    }.map{it.id}.distinct().take(2)
                    val direct=try {
                        kotlinx.coroutines.withTimeoutOrNull(18_000L){withContext(Dispatchers.IO){
                            val client=XtreamClient(profile)
                            val instant=System.currentTimeMillis()/1000
                            var rows=client.shortEpg(item.id, requireCurrent=true)
                            if(rows.count{it.start<=instant && instant<it.end}!=1){
                                for(peer in peerIds){
                                    currentCoroutineContext().ensureActive()
                                    val candidate=client.shortEpg(peer, requireCurrent=true)
                                    if(candidate.count{it.start<=instant && instant<it.end}==1){rows=candidate;break}
                                }
                            }
                            rows
                        }}''')
s=once(s,'''                    if(v1102RequestedKey==key && _ui.value.active==profile && direct!=null){''','''                    if(v1102RequestedKey==key && _ui.value.active?.let{catalogueKey(it,MediaKind.LIVE)}==catalogueKey(profile,MediaKind.LIVE) && direct!=null){''')
s=once(s,'''                            v1103DirectGuides[key]=V1102Guide("playlist-trusted",direct,minOf(event.end,instant+300L))''','''                            v1103DirectGuides[key]=V1102Guide("playlist-trusted",direct,minOf(event.end,instant+300L))
                            // Replace possibly stale borrowed programme data with fresh direct rows.
                            set{it.copy(epg=it.epg+(item.id to direct))}''')
s=once(s,'''                        val match=index.match(event,java.util.Locale.getDefault().language)''','''                        val category=state.categories.firstOrNull{it.id==live.categoryId}?.name.orEmpty()
                        val language=V1106DemandPolicy.language(live.name,category,java.util.Locale.getDefault().language)
                        val match=index.match(event,language)''')
s=once(s,'''            return result?.takeIf{v1102CanOffer(live,it)}''','''            if(result==null)V1104DemandDiagnostics.record(key,"no_offer")
            return result?.takeIf{v1102CanOffer(live,it)}''')
p.write_text(s)
p=java/"ui/V1102EpgClient.kt";s=p.read_text()
s=once(s,"        if(!lock.tryLock())return@withContext null","        lock.lock()")
p.write_text(s)
# Retry unavailable guides sooner without restarting the current stream.
p=java/"ui/V1102Ui.kt";s=p.read_text()
s=once(s,'if(attempt==lastAttempt && android.os.SystemClock.elapsedRealtime()-lastAttemptAt<60_000L)continue',
    'if(attempt==lastAttempt && android.os.SystemClock.elapsedRealtime()-lastAttemptAt<30_000L)continue')
s=once(s,'            if(!lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)||!player.isPlaying){',
    '''            if(!lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)||!player.isPlaying){''')
p.write_text(s)
p=java/"ui/V1104DemandDiagnostics.kt";s=p.read_text()
s=once(s,'        "error"->"Abruffehler";','        "no_offer"->"Kein bestätigter Inhalt";"error"->"Abruffehler";')
p.write_text(s)
shutil.copy2(here/"V1106DemandPolicy.kt",java/"ui")
shutil.copy2(here/"V1106DemandPolicyTest.kt",root/"app/src/test/java/de/epimediahub/app/ui")
p=root/"app/build.gradle.kts";s=p.read_text()
s=once(s,"versionCode = 1105","versionCode = 1106")
s=once(s,'versionName = "1.1.5"','versionName = "1.1.6"')
p.write_text(s)
print("1.1.6 EPG and Demand acquisition repair applied")
