#!/usr/bin/env python3
"""1.1.8: prepare one active-profile film index independently of channel changes."""
import os,shutil
from pathlib import Path
here=Path(__file__).resolve().parent
root=Path(os.environ["PROJECT_ROOT"]);java=root/"app/src/main/java/de/epimediahub/app"
def once(s,a,b):
    if s.count(a)!=1:raise SystemExit(f"1.1.8 anchor {a[:100]!r}: {s.count(a)}")
    return s.replace(a,b,1)
p=java/"MainViewModel.kt";s=p.read_text()
s=once(s,'''    private var v1104Index:V1104MovieIndex?=null
    private var v1104IndexKey=""
    private var v1104IndexedAt=0L''','''    private var v1108IndexJob:kotlinx.coroutines.Deferred<V1104MovieIndex?>?=null
    private var v1108IndexKey=""
    private var v1108IndexStarted=0L
    private var v1108IndexReady=0L

    // Main-thread coordinator. The metadata-only load belongs to the ViewModel,
    // not to one channel's Compose effect, so zapping cannot restart it.
    private fun v1108PrepareIndex(profile:PlaylistProfile):kotlinx.coroutines.Deferred<V1104MovieIndex?>? {
        val key=catalogueKey(profile,MediaKind.MOVIE)
        if(_ui.value.active?.let{catalogueKey(it,MediaKind.MOVIE)}!=key ||
            !V1102Options.enabled(getApplication<Application>(),"ondemand"))return null
        val now=android.os.SystemClock.elapsedRealtime()
        val previous=v1108IndexJob
        if(v1108IndexKey==key && previous!=null &&
            V1108DemandPolicy.reuse(previous.isActive,v1108IndexReady, v1108IndexStarted,now))return previous
        previous?.cancel()
        v1108IndexKey=key
        v1108IndexStarted=now
        v1108IndexReady=0L
        V1104DemandDiagnostics.record(profile.id,"index_loading")
        val job=viewModelScope.async(Dispatchers.IO){
            try {
                val built=kotlinx.coroutines.withTimeoutOrNull(90_000L){
                    val movies=if(profile.type==PlaylistType.XTREAM)xtreamLibrary(profile,MediaKind.MOVIE)
                        else xtreamLibraryCache[key].orEmpty()
                    V1104MovieIndex.build(movies)
                }
                currentCoroutineContext().ensureActive()
                withContext(Dispatchers.Main.immediate){
                    if(v1108IndexKey==key && _ui.value.active?.let{catalogueKey(it,MediaKind.MOVIE)}==key){
                        if(built!=null && built.size>0){
                            v1108IndexReady=android.os.SystemClock.elapsedRealtime()
                            V1104DemandDiagnostics.record(profile.id,"index_ready")
                        }else V1104DemandDiagnostics.record(profile.id,if(built==null)"timeout" else "index_empty")
                    }
                }
                built?.takeIf{it.size>0}
            }catch(c:kotlinx.coroutines.CancellationException){throw c}
             catch(_:Exception){V1104DemandDiagnostics.record(profile.id,"error");null}
        }
        v1108IndexJob=job
        return job
    }
    internal fun v1108WarmDemand(live:MediaEntry){
        val profile=_ui.value.active?:return
        val playing=_ui.value.screen as? Screen.Player?:return
        if(live.kind!=MediaKind.LIVE || playing.item.resumeKey!=live.resumeKey ||
            live.sourceProfileId.ifBlank{profile.id}!=profile.id ||
            (_ui.value.parentalSettings.hasPin && _ui.value.parentalSettings.lockAdult))return
        v1108PrepareIndex(profile)
    }''')
s=once(s,'''        v1104Index=null
        v1104IndexKey=""''','''        v1108IndexJob?.cancel()
        v1108IndexJob=null
        v1108IndexKey=""
        v1108IndexReady=0L''')
start=s.index("                        val indexKey=catalogueKey(profile,MediaKind.MOVIE)")
end=s.index("                        val category=state.categories",start)
s=s[:start]+'''                        val pending=withContext(Dispatchers.Main.immediate){v1108PrepareIndex(profile)}
                        val index=pending?.await()?:return@withContext null
'''+s[end:]
# The independent load is retained even if the bounded per-channel wait ends.
# A timed-out lookup can resume from the completed index on the next poll.
s=once(s,'''            return result?.takeIf{v1102CanOffer(live,it)}.also{''','''            return result?.takeIf{v1102CanOffer(live,it)}.also{''')
p.write_text(s)
p=java/"ui/V1102Ui.kt";s=p.read_text()
s=once(s,'''            if(++stable<5)continue
            if(stable==5 || stable%45==0)vm.ensureEpg(item,priority=true)''','''            if(++stable<2)continue
            if(stable==2 || stable%15==0)vm.v1108WarmDemand(item)
            if(stable==2 || stable%10==0)vm.ensureEpg(item,priority=true)''')
s=once(s,'lastAttemptAt<30_000L','lastAttemptAt<5_000L')
# Do not suppress a new programme when the previous search happened to be slow.
s=once(s,'            val candidate=vm.v1102FindOffer(item,guide)','            val candidate=vm.v1102FindOffer(item,guide)\n            lastAttemptAt=android.os.SystemClock.elapsedRealtime()')
p.write_text(s)
p=java/"ui/V1104MovieIndex.kt";s=p.read_text()
# Broadcast classification is stripped only on the EPG side. Real title
# punctuation and sequel numbers stay intact; no broad fuzzy matching.
s=once(s,'        val k=key(event.title)','        val k=V1108DemandPolicy.eventKey(event.title)')
s=once(s,'val sameLanguage=eligible.filter{language(it.name)==wanted}','val sameLanguage=eligible.filter{(language(it.name)?:language(it.categoryName))==wanted}')
s=once(s,'val unknown=eligible.filter{language(it.name)==null}','val unknown=eligible.filter{(language(it.name)?:language(it.categoryName))==null}')
p.write_text(s)
p=java/"ui/V1104DemandDiagnostics.kt";s=p.read_text()
s=once(s,'        "offer_shown"->"Vorschlag angezeigt";','        "index_loading"->"Filmindex wird vorbereitet";"index_ready"->"Filmindex bereit";"index_empty"->"Filmindex leer";\n        "offer_shown"->"Vorschlag angezeigt";')
p.write_text(s)
shutil.copy2(here/"V1108DemandPolicy.kt",java/"ui")
shutil.copy2(here/"V1108DemandPolicyTest.kt",root/"app/src/test/java/de/epimediahub/app/ui")
p=root/"app/build.gradle.kts";s=p.read_text()
s=once(s,"versionCode = 1107","versionCode = 1108")
s=once(s,'versionName = "1.1.7"','versionName = "1.1.8"')
p.write_text(s)
print("1.1.8 demand prewarm, retained index across zaps, faster polling and broadcast title normalization")
