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
# Restore an exact-title fallback even if the EPG carries a release year
# but the VOD entry does not. Known conflicting years/IDs still block a match.
p=java/"ui/V1104MovieIndex.kt";s=p.read_text()
s=once(s,r'private val country=Regex("""(?i)^\s*(?:\[(DE|GER|IT|ITA|EN|ENG|UK|US|TR|PL|ES|PT|AL|XK|GR)\]|(DE|GER|IT|ITA|EN|ENG|UK|US|TR|PL|ES|PT|AL|XK|GR)\s*[:|])\s*""")',
    r'private val country=Regex("""(?i)^\s*(?:\[(DE|GER|IT|ITA|EN|ENG|UK|US|TR|PL|ES|PT|AL|XK|GR)\]|\|?(DE|GER|IT|ITA|EN|ENG|UK|US|TR|PL|ES|PT|AL|XK|GR)\s*[:|\-])\s*""")')
s=once(s,r'private val yearEnd=Regex("""\s*(?:\((19\d{2}|20\d{2})\)|\[(19\d{2}|20\d{2})\])\s*$""")',
    r'private val yearEnd=Regex("""(?:\s*\((19\d{2}|20\d{2})\)|\s*\[(19\d{2}|20\d{2})\]|(?<=\S)\s+(19\d{2}|20\d{2}))\s*$""")')
s=once(s,r'private val yearText=Regex("""(?i)\b(?:jahr|release|erschienen|anno|year)\s*[: ]\s*(19\d{2}|20\d{2})\b""")',
    r'private val yearText=Regex("""(?i)\b(?:jahr|release|erschienen|anno|year|produktionsjahr)\s*[: ]\s*(19\d{2}|20\d{2})\b""")')
s=once(s,'''        val eligible=matches.filter{targetYear==null || yearOf(it)==targetYear}
        if(eligible.isEmpty())return Result(null,"year_mismatch")''','''        val knownYear=matches.filter{targetYear!=null && yearOf(it)==targetYear}
        val unknownYear=matches.filter{yearOf(it)==null}
        val eligible=when{
            targetYear==null->matches
            knownYear.isNotEmpty()->knownYear
            unknownYear.isNotEmpty()->unknownYear
            else->emptyList()
        }
        if(eligible.isEmpty())return Result(null,"year_mismatch")''')
# Explicit quality variants can be offered with a user confirmation, but don't
# merge arbitrary duplicate titles with no evidence that they are variants.
s=once(s,'''        if(eligible.size>1 && !(ids.size==1 && eligible.all{id(it)==ids[0]}) &&
            !(years.size==1 && eligible.all{yearOf(it)==years[0]}))return Result(null,"ambiguous_variants")''',
    '''        if(eligible.size>1 && !(ids.size==1 && eligible.all{id(it)==ids[0]}) &&
            !(years.size==1 && eligible.all{yearOf(it)==years[0]})){
            // Require distinct, explicit quality markers for metadata-free copies;
            // otherwise the same title might identify unrelated productions.
            val levels=eligible.map{quality(it.name)}
            if(levels.any{it==0} || levels.distinct().size!=levels.size)
                return Result(null,"ambiguous_variants")
        }''')
p.write_text(s)
# Guide refresh changes metadata/expiry without necessarily changing the programme.
# Revalidate the actual programme instead of comparing entire response objects.
p=java/"MainViewModel.kt";s=p.read_text()
s=once(s,'''        return guide.events.singleOrNull{it.start<=now && now<it.end}==offer.programme''',
    '''        return V1106DemandPolicy.sameProgramme(guide.events.singleOrNull{it.start<=now && now<it.end},offer.programme)''')
s=once(s,'''        if(current!=guide)return null
        val now=System.currentTimeMillis()/1000
        val event=guide.events.singleOrNull{it.start<=now && now<it.end}?:return null''',
    '''        val now=System.currentTimeMillis()/1000
        val event=guide.events.singleOrNull{it.start<=now && now<it.end}?:return null
        if(!V1106DemandPolicy.sameProgramme(current.events.singleOrNull{it.start<=now && now<it.end},event))return null''')
s=once(s,'''            if(result==null)V1104DemandDiagnostics.record(key,"no_offer")
            return result?.takeIf{v1102CanOffer(live,it)}''',
    '''            return result?.takeIf{v1102CanOffer(live,it)}.also{
                if(result!=null && it==null)V1104DemandDiagnostics.record(key,"offer_rejected")
            }''')
# A fresh complete current provider guide already visible in the UI is usable
# as a fallback only for an explicitly trusted playlist, and never on conflict.
s=once(s,'''        val direct=v1103DirectGuides[key]
        return safe(direct).also{if(it==null)V1104DemandDiagnostics.record(key,if(direct!=null && direct.expires>now)"boundary" else "guide_missing")}''',
    '''        val direct=v1103DirectGuides[key]
        if(direct!=null && direct.expires>now)
            return safe(direct).also{if(it==null)V1104DemandDiagnostics.record(key,"boundary")}
        val visible=_ui.value.epg[item.id].orEmpty()
        val event=visible.singleOrNull{it.start<=now && now<it.end}
        val fallback=event?.let{V1102Guide("playlist-trusted",visible,minOf(it.end,now+60))}
        return safe(fallback).also{if(it==null)V1104DemandDiagnostics.record(key,if(event!=null)"boundary" else "guide_missing")}''')
p.write_text(s)
p=java/"ui/V1104DemandDiagnostics.kt";s=p.read_text()
s=once(s,'        "no_offer"->"Kein bestätigter Inhalt";','        "offer_rejected"->"Treffer nicht mehr aktuell";')
p.write_text(s)
# Existing tests distinguish the deliberately expanded matching rule from
# arbitrary title duplicates and retain strict remake checks.
p=root/"app/src/test/java/de/epimediahub/app/ui/V1104PolicyTest.kt";s=p.read_text()
s=once(s,'assertEquals("ambiguous_variants",index.match(event("Alien"),"de").reason)',
    'assertEquals("b",index.match(event("Alien"),"de").media?.id)')
p.write_text(s)
shutil.copy2(here/"V1106DemandPolicy.kt",java/"ui")
shutil.copy2(here/"V1106DemandPolicyTest.kt",root/"app/src/test/java/de/epimediahub/app/ui")
p=root/"app/build.gradle.kts";s=p.read_text()
s=once(s,"versionCode = 1105","versionCode = 1106")
s=once(s,'versionName = "1.1.5"','versionName = "1.1.6"')
p.write_text(s)
print("1.1.6 EPG and Demand acquisition repair applied")
