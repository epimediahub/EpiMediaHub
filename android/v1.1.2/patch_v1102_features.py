#!/usr/bin/env python3
"""1.1.2 Smart On Demand, independent switches and EpiGuide."""
import os,shutil,re
from pathlib import Path
here=Path(__file__).resolve().parent
root=Path(os.environ["PROJECT_ROOT"])
java=root/"app/src/main/java/de/epimediahub/app"
def once(s,a,b):
    if s.count(a)!=1:raise SystemExit(f"1.1.2 feature anchor {a[:100]!r}: {s.count(a)}")
    return s.replace(a,b,1)
for name in ("V1102Options.kt","V1102Match.kt","V1102Ui.kt"):
    shutil.copy2(here/name,java/"ui"/name)
tests=root/"app/src/test/java/de/epimediahub/app/ui"
shutil.copy2(here/"V1102MatchTest.kt",tests/"V1102MatchTest.kt")
p=java/"MainViewModel.kt"
s=p.read_text()
anchor="    internal fun v1102VerifiedGuide(item: MediaEntry): V1102Guide? {"
s=once(s,anchor,'''    private val v1102SeenOffers=linkedSetOf<String>()
    private var v1102RestartKey:String?=null
    private val v1102LookupLock=kotlinx.coroutines.sync.Mutex()
    internal fun v1102RememberOffer(key:String):Boolean {
        if(!v1102SeenOffers.add(key))return false
        while(v1102SeenOffers.size>128)v1102SeenOffers.remove(v1102SeenOffers.first())
        return true
    }
    internal fun v1102Restarting(item:MediaEntry)=v1102RestartKey==item.resumeKey
    internal fun v1102Resume(item:MediaEntry):Long=if(v1102Restarting(item))0L else resume(item)

    internal fun v1102CanOffer(live:MediaEntry,offer:V1102Offer):Boolean {
        if(!V1102Options.enabled(getApplication<Application>(),"ondemand"))return false
        val state=_ui.value
        if(state.parentalSettings.hasPin && state.parentalSettings.lockAdult)return false
        if(isContentLocked(offer.media))return false
        val guide=v1102VerifiedGuide(live)?:return false
        val now=System.currentTimeMillis()/1000
        return guide.events.singleOrNull{it.start<=now && now<it.end}==offer.programme
    }
    internal suspend fun v1102FindOffer(live:MediaEntry,guide:V1102Guide):V1102Offer? {
        val state=_ui.value
        if(state.parentalSettings.hasPin && state.parentalSettings.lockAdult)return null
        val profile=state.active?:return null
        val current=v1102VerifiedGuide(live)?:return null
        if(current!=guide)return null
        val now=System.currentTimeMillis()/1000
        val event=guide.events.singleOrNull{it.start<=now && now<it.end}?:return null
        val station=V1100StationGrouping.displayName(live.name).lowercase(java.util.Locale.ROOT)
        val key=profile.id+"|"+station+"|"+event.start+"|"+event.title
        if(key in v1102SeenOffers || !v1102LookupLock.tryLock())return null
        try {
            // Existing cached catalogue only; no large cold download during Live-TV.
            val movies=xtreamLibraryCache[catalogueKey(profile,MediaKind.MOVIE)]
            val series=xtreamLibraryCache[catalogueKey(profile,MediaKind.SERIES)]
            val result=kotlinx.coroutines.withTimeoutOrNull(4500L){
                withContext(Dispatchers.IO){
                    val numbers=V1102Match.episodeNumbers(event)
                    if(numbers!=null && profile.type==PlaylistType.XTREAM){
                        val parent=V1102Match.unique(series.orEmpty().asSequence(),V1102Match.seriesTitle(event),MediaKind.SERIES)
                        if(parent!=null){
                            val episodes=XtreamClient(profile).episodes(parent.seriesId.ifBlank{parent.id})
                                .filter{it.season==numbers.first}.take(500).map{it.copy(sourceProfileId=profile.id)}
                            val exact=episodes.singleOrNull{it.episode==numbers.second && it.streamUrl.isNotBlank()}
                            if(exact!=null)return@withContext V1102Offer(event,exact,episodes,"Ihrer Serienbibliothek",key)
                        }
                    } else {
                        val movie=V1102Match.unique(movies.orEmpty().asSequence(),V1102Match.title(event.title),MediaKind.MOVIE,V1102Match.yearOf(event.title))
                        if(movie!=null && movie.streamUrl.isNotBlank())
                            return@withContext V1102Offer(event,movie.copy(sourceProfileId=profile.id),source="Ihrer Videothek",key=key)
                    }
                    val provider=MediathekClient.provider(guide.provider)?.takeIf{it.playable}?:return@withContext null
                    val match=MediathekClient.query(provider,event.title,12).filter{
                        V1102Match.publicMatch(event,it.media,it.timestamp,it.durationSeconds)
                    }.distinctBy{it.media.id}.singleOrNull()?:return@withContext null
                    V1102Offer(event,match.media,source="der Mediathek",key=key)
                }
            }
            return result?.takeIf{v1102CanOffer(live,it)}
        }catch(c:kotlinx.coroutines.CancellationException){throw c}
         catch(_:Exception){return null}
         finally{v1102LookupLock.unlock()}
    }
    internal fun v1102Accept(live:MediaEntry,offer:V1102Offer){
        if(!v1102CanOffer(live,offer))return
        v1102RestartKey=offer.media.resumeKey
        play(offer.media,offer.episodes)
        back.removeAll{it is Screen.Player && it.item.kind==MediaKind.LIVE}
    }

'''+anchor)
s=once(s,"    fun play(item: MediaEntry, episodeList: List<MediaEntry> = emptyList()) {","    fun play(item: MediaEntry, episodeList: List<MediaEntry> = emptyList()) {\n        if(v1102RestartKey!=item.resumeKey)v1102RestartKey=null")
s=once(s,"    fun back() {","    fun back() {\n        v1102RestartKey=null")
s=once(s,"return route.lineup == null && v1100Current(route) &&","return V1102Options.enabled(getApplication<Application>(),\"sport\") && route.lineup == null && v1100Current(route) &&")
s=once(s,"val sports = V188SportContext.confidence(","val sports = V1102Options.enabled(getApplication<Application>(),\"sport\") && V188SportContext.confidence(")
s=once(s,"        v1100Priority.stop()","        v1100Priority.stop()\n        v1102EpgJob?.cancel()\n        v1102RequestedKey=\"\"")
p.write_text(s)
p=java/"ui/PlayerScreen.kt";s=p.read_text()
s=once(s,"    fun switchLiveBy(direction: Int) = vm.v1100Step(item, episodeList, direction)",'''    V1102OfferHost(vm,item,player,covered,v187SportOffer){direction->vm.v1100Step(item,episodeList,direction)}
    fun switchLiveBy(direction: Int) = vm.v1100Step(item, episodeList, direction)''')
s=once(s,"        val resume = vm.resume(item)","        val resume = vm.v1102Resume(item)")
s=once(s,"        if (controls && !covered && station != null && V1100SimplePreferences.observe().enabled)","        if(item.kind!=MediaKind.LIVE)V1102TransitionCover(vm,item,player)\n        if (controls && !covered && station != null && V1100SimplePreferences.observe().enabled)")
s=once(s,"if (item.kind == MediaKind.LIVE && station == null) {","if (item.kind == MediaKind.LIVE) {")
p.write_text(s)
p=java/"ui/V168VlcVodPlayer.kt"
if p.is_file():
    s=p.read_text();p.write_text(once(s,"val resume = vm.resume(item)","val resume = vm.v1102Resume(item)"))
p=java/"EpiMediaHubApp.kt";s=p.read_text()
anchor="            V164PlayerHost(u.screen, u.liveBackgroundPlayer,"
s=once(s,anchor,'''            V1102GuideHost((u.screen==Screen.Home || u.screen==Screen.Settings ||
                u.screen==Screen.AddPlaylist || u.screen==Screen.WebAdmin) && u.pinPrompt==null && !u.parentalChecking,simple)
'''+anchor)
p.write_text(s)
p=java/"ui/Screens.kt";s=p.read_text()
a=s.index("fun SettingsScreen(");b=s.index("\n}",a)
part=s[a:b]
part=once(part,"    val smart = V1100SimplePreferences.observeSmart()","    val smart = V1100SimplePreferences.observeSmart()\n    val sport=V1102Options.observe(\"sport\")\n    val ondemand=V1102Options.observe(\"ondemand\")")
part=once(part,'val memoryKey = "settings-1.1.1"','val memoryKey = "settings-1.1.2"')
part=once(part,"List(11) { FocusRequester() }","List(14) { FocusRequester() }")
part=once(part,"coerceIn(0, 10)","coerceIn(0, 13)")
part=re.sub(r"rememberedModifier\((10|[2-9])\)",lambda m:"rememberedModifier("+str(int(m[1])+3)+")",part)
anchor='            item {\n                FocusCard(\n                    "Skin / Design",'
part=once(part,anchor,'''            item {
                FocusCard("Smart Sport · "+if(sport)"Ein" else "Aus",
                    "Geeignete flüssige 50-FPS-Streams bevorzugen",R.drawable.icon_live,accent=accent,
                    modifier=rememberedModifier(2),onClick={V1102Options.set(modeContext,"sport",!sport)})
            }
            item {
                FocusCard("Smart On Demand · "+if(ondemand)"Ein" else "Aus",
                    "Verfügbare bestätigte Inhalte von Anfang an ansehen",R.drawable.icon_live,accent=accent,
                    modifier=rememberedModifier(3),onClick={V1102Options.set(modeContext,"ondemand",!ondemand)})
            }
            item {
                FocusCard("EpiGuide","Kurzanleitung und Bedienung",R.drawable.icon_live,accent=accent,
                    modifier=rememberedModifier(4),onClick={V1102Options.request(modeContext)})
            }
'''+anchor)
s=s[:a]+part+s[b:];p.write_text(s)
print("Smart On Demand, EpiGuide and independent preferences installed")
