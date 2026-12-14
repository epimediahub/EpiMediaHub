#!/usr/bin/env python3
"""1.1.4: indexed movie matching, local diagnostics and SmartStream time-shift filter."""
import os,shutil
from pathlib import Path
here=Path(__file__).resolve().parent
root=Path(os.environ["PROJECT_ROOT"]);java=root/"app/src/main/java/de/epimediahub/app"
def once(s,a,b):
    if s.count(a)!=1:raise SystemExit(f"1.1.4 anchor {a[:100]!r}: {s.count(a)}")
    return s.replace(a,b,1)
for name in ("V1104MovieIndex.kt","V1104DemandDiagnostics.kt"):shutil.copy2(here/name,java/"ui")
p=java/"ui/V1100StreamPolicy.kt";s=p.read_text()
s=once(s,"|HDR10|HDR|BACKUP|VIP)","|HDR10|HDR|BACKUP|VIP|RAW)")
s=once(s,"    fun groups(items: List<Variant>): List<Group> {",'''    private val delayed = Regex("""+"\"\"\"(?i)\\\\s*\\\\+\\\\s*1(?:\\\\s*(?:h|hr|hour|std|stunde))?\\\\s*$\"\"\""+''')
    fun isTimeShifted(name:String):Boolean = delayed.containsMatchIn(displayName(name))
    fun groups(items: List<Variant>): List<Group> {''')
p.write_text(s)
p=java/"ui/V1100Lineup.kt";s=p.read_text()
s=once(s,"val profile: String) {","val profile: String, hideDelayed:Boolean = false) {")
s=once(s,"!V191LiveHeaders.isNonPlayableName(it.name)","!V191LiveHeaders.isNonPlayableName(it.name) && (!hideDelayed || !V1100StationGrouping.isTimeShifted(it.name))")
p.write_text(s)
p=java/"ui/V1100SimpleUi.kt";s=p.read_text()
s=once(s,"    val entries = u.catalogRows[category.id].orEmpty()","    val entries = u.catalogRows[category.id].orEmpty()\n    val smart = V1100SimplePreferences.observeSmart()")
s=once(s,"produceState<V1100Lineup?>(null, entries)","produceState<V1100Lineup?>(null, entries, smart)")
s=once(s,"V1100Lineup(entries, profile)","V1100Lineup(entries, profile, hideDelayed=smart)")
p.write_text(s)
p=java/"MainViewModel.kt";s=p.read_text()
s=once(s,"    private var v1101Channels: List<MediaEntry>? = null","    private var v1101Channels: List<MediaEntry>? = null\n    private var v1101HideDelayed = false")
s=once(s,"        fun open(book: V1100Lineup) {","        val hideDelayed=V1100SimplePreferences.smartEnabled(getApplication<Application>())\n        if(hideDelayed && V1100StationGrouping.isTimeShifted(item.name))return\n        fun open(book: V1100Lineup) {")
s=once(s,"cached.profile == profile)","cached.profile == profile && v1101HideDelayed==hideDelayed)")
s=once(s,"V1100Lineup(channels, profile)","V1100Lineup(channels, profile,hideDelayed=hideDelayed)")
s=once(s,"            v1101Channels = channels","            v1101Channels = channels\n            v1101HideDelayed = hideDelayed")
s=once(s,"if (channel.kind != MediaKind.LIVE || V191LiveHeaders.isNonPlayableName(channel.name)) continue","if (channel.kind != MediaKind.LIVE || V191LiveHeaders.isNonPlayableName(channel.name) || (V1100SimplePreferences.smartEnabled(getApplication<Application>()) && V1100StationGrouping.isTimeShifted(channel.name))) continue")
s=once(s,"    private val v1102SeenOffers=linkedSetOf<String>()",'''    private var v1104Index:V1104MovieIndex?=null
    private var v1104IndexKey=""
    private var v1104IndexedAt=0L
    private val v1102SeenOffers=linkedSetOf<String>()''')
s=once(s,"        v1103DirectGuides.clear()","        v1103DirectGuides.clear()\n        v1104Index=null\n        v1104IndexKey=\"\"")
s=once(s,"        if(playing.item !== item || !v1100Current(route))return null","        if(playing.item.resumeKey!=item.resumeKey || playing.item.sourceProfileId!=item.sourceProfileId || !v1100Current(route))return null")
s=once(s,'''        if(external?.status=="conflict")return null
        if(external?.verified(now)==true)return external.takeIf{V1102EpgPolicy.safeForOffer(it,now)}
        if(!V1103PlaylistTrust.enabled(getApplication<Application>(),profile))return null
        if(v1102RequestedKey==key && v1102EpgJob?.isActive==true)return null
        return v1103DirectGuides[key]?.takeIf{V1102EpgPolicy.safeForOffer(it,now)}''','''        fun safe(g:V1102Guide?)=g?.takeIf{V1102EpgPolicy.safeForOffer(it,now)}
        if(external?.status=="conflict"){V1104DemandDiagnostics.record(key,"guide_conflict");return null}
        if(external?.verified(now)==true){
            return safe(external).also{if(it==null)V1104DemandDiagnostics.record(key,"boundary")}
        }
        if(!V1103PlaylistTrust.enabled(getApplication<Application>(),profile)){
            V1104DemandDiagnostics.record(key,"not_trusted");return null
        }
        if(v1102RequestedKey==key && v1102EpgJob?.isActive==true)return null
        val direct=v1103DirectGuides[key]
        return safe(direct).also{if(it==null)V1104DemandDiagnostics.record(key,if(direct!=null && direct.expires>now)"boundary" else "guide_missing")}''')
s=once(s,'''        if(state.parentalSettings.hasPin && state.parentalSettings.lockAdult)return null
        val profile=state.active?:return null''','''        if(state.parentalSettings.hasPin && state.parentalSettings.lockAdult){V1104DemandDiagnostics.record(live.resumeKey,"parental");return null}
        val profile=state.active?:return null''')
s=once(s,"val result=kotlinx.coroutines.withTimeoutOrNull(20_000L){","val result=kotlinx.coroutines.withTimeoutOrNull(45_000L){")
s=once(s,'''                        val movies=if(profile.type==PlaylistType.XTREAM)xtreamLibrary(profile,MediaKind.MOVIE) else xtreamLibraryCache[catalogueKey(profile,MediaKind.MOVIE)].orEmpty()
                        val movie=V1102Match.unique(movies.asSequence(),V1102Match.title(event.title),MediaKind.MOVIE,V1102Match.yearOf(event.title))
                        if(movie!=null && movie.streamUrl.isNotBlank())
                            return@withContext V1102Offer(event,movie.copy(sourceProfileId=profile.id),source="Ihrer Videothek",key=key)''','''                        val indexKey=catalogueKey(profile,MediaKind.MOVIE)
                        val elapsed=android.os.SystemClock.elapsedRealtime()
                        val index=v1104Index?.takeIf{v1104IndexKey==indexKey && elapsed-v1104IndexedAt<600_000L}
                            ?:run{
                                val movies=if(profile.type==PlaylistType.XTREAM)xtreamLibrary(profile,MediaKind.MOVIE)
                                    else xtreamLibraryCache[indexKey].orEmpty()
                                val built=V1104MovieIndex.build(movies)
                                currentCoroutineContext().ensureActive()
                                if(_ui.value.active==profile && built.size>0){
                                    v1104Index=built;v1104IndexKey=indexKey;v1104IndexedAt=elapsed
                                }
                                built
                            }
                        val match=index.match(event,java.util.Locale.getDefault().language)
                        V1104DemandDiagnostics.record(key,match.reason)
                        val movie=match.media
                        if(movie!=null)return@withContext V1102Offer(event,movie.copy(sourceProfileId=profile.id),source="Ihrer Videothek",key=key)''')
s=once(s,'''         catch(_:Exception){return null}
         finally{v1102LookupLock.unlock()}''','''         catch(_:Exception){V1104DemandDiagnostics.record(key,"error");return null}
         finally{v1102LookupLock.unlock()}''')
s=once(s,"        v1102RestartKey=offer.media.resumeKey","        V1104DemandDiagnostics.record(offer.key,\"offer_accepted\")\n        v1102RestartKey=offer.media.resumeKey")
p.write_text(s)
p=java/"ui/V1102Ui.kt";s=p.read_text()
s=once(s,"            if(++stable<5)continue\n            val guide=vm.v1102VerifiedGuide(item)?:continue","            if(++stable<5)continue\n            if(stable==5 || stable%45==0)vm.ensureEpg(item,priority=true)\n            val guide=vm.v1102VerifiedGuide(item)?:continue")
s=once(s,"                offer=candidate","                V1104DemandDiagnostics.record(candidate.key,\"offer_shown\")\n                offer=candidate")
p.write_text(s)
p=java/"ui/Screens.kt";s=p.read_text()
s=once(s,'    val ondemand=V1102Options.observe("ondemand")','    val ondemand=V1102Options.observe("ondemand")\n    val demandDiagnostics=V1104DemandDiagnostics.summary()')
s=once(s,'"Verfügbare bestätigte Inhalte von Anfang an ansehen",R.drawable.icon_live,accent=accent,','demandDiagnostics,R.drawable.icon_live,accent=accent,')
p.write_text(s)
shutil.copy2(here/"V1104PolicyTest.kt",root/"app/src/test/java/de/epimediahub/app/ui")
p=root/"app/build.gradle.kts";s=once(p.read_text(),"versionCode = 1103","versionCode = 1104");p.write_text(once(s,'versionName = "1.1.3"','versionName = "1.1.4"'))
print("1.1.4 smart matching overlay applied")
