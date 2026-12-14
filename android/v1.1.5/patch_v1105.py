#!/usr/bin/env python3
"""1.1.5: SmartStream grouping and failover independent of the selected skin."""
import os, shutil
from pathlib import Path
here=Path(__file__).resolve().parent
root=Path(os.environ["PROJECT_ROOT"])
java=root/"app/src/main/java/de/epimediahub/app"
def once(s,a,b):
    if s.count(a)!=1: raise SystemExit(f"1.1.5 source drift {a[:110]!r}: {s.count(a)}")
    return s.replace(a,b,1)
p=java/"MainViewModel.kt";s=p.read_text()
s=once(s,"// In normal mode retain the original list and cursor. Only the player session is grouped.","// SmartStream shares the same logical lineup in both skins.")
s=once(s,"private fun v1101Tune(item: MediaEntry, channels: List<MediaEntry>) {","private fun v1101Tune(item: MediaEntry, provided: List<MediaEntry>) {")
s=once(s,"""            v1100Manual(item, channels)
            return
        }
        val hideDelayed=V1100SimplePreferences.smartEnabled(getApplication<Application>())""","""            v1100Manual(item, provided)
            return
        }
        // The visible list contains representatives only; recover original variants
        // from the existing category cache without opening a second connection.
        val channels = v186LiveCandidates(item, provided).ifEmpty { listOf(item) }
        val hideDelayed=V1100SimplePreferences.smartEnabled(getApplication<Application>())""")
s=once(s,"""            else if (V1100SimplePreferences.enabled(getApplication<Application>())) v1100Open(book, station)
            else v1100Manual(item, channels, book, station)""","""            else v1100Open(book, station)""")
s=once(s,"v1100Lineup = book.takeIf { V1100SimplePreferences.enabled(getApplication<Application>()) }","v1100Lineup = book")
# Keep FPS learning active for grouped playback too; Smart Sport still controls
# the preference in v1100Manual, and the legacy probe cannot race a grouped session.
p.write_text(s)
p=java/"ui/PlayerScreen.kt";s=p.read_text()
# Since 1.1.2 FPS measurement is already enabled for grouped live playback.
if "if (item.kind == MediaKind.LIVE && station == null) {" in s:
    raise SystemExit("Unexpected pre-1.1.2 FPS gate")
p.write_text(s)
p=java/"ui/V076LiveTv.kt";s=p.read_text()
s=once(s,"""    val channels = remember(u.catalogRows, selectedCategory?.id) {
        selectedCategory?.let { category ->
            u.catalogRows[category.id].orEmpty().filterNot {
                V191LiveHeaders.isNonPlayableName(it.name)
            }
        }.orEmpty()
    }""","""    val rawChannels = remember(u.catalogRows, selectedCategory?.id) {
        selectedCategory?.let { category ->
            u.catalogRows[category.id].orEmpty().filterNot {
                V191LiveHeaders.isNonPlayableName(it.name)
            }
        }.orEmpty()
    }
    val smartStream = V1100SimplePreferences.observeSmart()
    val smartProfile = u.active?.id.orEmpty()
    // Rebuild only on catalogue/category/setting changes, off the UI thread.
    // Never use the collapsed UI list as the source of backup streams.
    val channels = if (smartStream) androidx.compose.runtime.key(rawChannels, smartProfile) {
        androidx.compose.runtime.produceState(emptyList<de.epimediahub.app.model.MediaEntry>()) {
            value = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) {
                V1100Lineup(rawChannels, smartProfile, hideDelayed = true).channels
            }
        }.value
    } else rawChannels""")
p.write_text(s)
# Smart On Demand is default-on independently of senior skin; explicit user
# choices remain authoritative. Do not change the existing Smart Sport default.
p=java/"ui/V1102Options.kt";s=p.read_text()
s=once(s,'prefs(c).getBoolean(key,V1100SimplePreferences.enabled(c))',
    'prefs(c).getBoolean(key,defaultEnabled(key,V1100SimplePreferences.enabled(c)))')
s=once(s,'    fun enabled(c:Context,key:String)=',
    '    internal fun defaultEnabled(key:String,senior:Boolean)=key=="ondemand" || senior\n    fun enabled(c:Context,key:String)=')
s=once(s,'        return override?:senior','        return override?:defaultEnabled(key,senior)')
p.write_text(s)
# The normal player can have a Smart Sport offer open. Do not cancel the
# On Demand lookup or mark the programme seen until its own dialog is eligible.
p=java/"ui/V1102Ui.kt";s=p.read_text()
s=once(s,'    val enabled=V1102Options.observe("ondemand")',
    '    val enabled=V1102Options.observe("ondemand")\n    val sportVisible by rememberUpdatedState(sportOffer)')
s=once(s,'LaunchedEffect(player,item.resumeKey,covered,sportOffer,enabled)',
    'LaunchedEffect(player,item.resumeKey,covered,enabled)')
s=once(s,'        if(!enabled || covered || sportOffer || item.kind!=MediaKind.LIVE)return@LaunchedEffect',
    '''        if(covered || item.kind!=MediaKind.LIVE)return@LaunchedEffect
        if(!enabled){
            V1104DemandDiagnostics.record(item.resumeKey,"disabled")
            return@LaunchedEffect
        }''')
s=once(s,'''            if(candidate!=null && player.isPlaying && vm.v1102CanOffer(item,candidate) && vm.v1102RememberOffer(candidate.key)){
                V1104DemandDiagnostics.record(candidate.key,"offer_shown")''',
    '''            if(candidate!=null && sportVisible){
                V1104DemandDiagnostics.record(candidate.key,"sport_pending")
                while(sportVisible && player.isPlaying && vm.v1102CanOffer(item,candidate)){
                    delay(500L)
                }
            }
            if(candidate!=null && !sportVisible && player.isPlaying &&
                lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED) &&
                vm.v1102CanOffer(item,candidate) && vm.v1102RememberOffer(candidate.key)){
                V1104DemandDiagnostics.record(candidate.key,"offer_shown")''')
p.write_text(s)
p=java/"ui/V1104DemandDiagnostics.kt";s=p.read_text()
s=once(s,'        "error"->"Abruffehler";','        "disabled"->"Smart On Demand aus";"sport_pending"->"Sportdialog aktiv";\n        "error"->"Abruffehler";')
p.write_text(s)
p=java/"MainViewModel.kt";s=p.read_text()
s=once(s,'''        val playing = _ui.value.screen as? Screen.Player ?: return null
        val route = v1100Route ?: return null
        if(playing.item.resumeKey!=item.resumeKey || playing.item.sourceProfileId!=item.sourceProfileId || !v1100Current(route))return null''',
    '''        val playing = _ui.value.screen as? Screen.Player ?: return null
        val route = v1100Route
        if(route==null || playing.item.resumeKey!=item.resumeKey ||
            playing.item.sourceProfileId!=item.sourceProfileId || !v1100Current(route)){
            V1104DemandDiagnostics.record(item.resumeKey,"route_pending")
            return null
        }''')
p.write_text(s)
p=java/"ui/V1104DemandDiagnostics.kt";s=p.read_text()
s=once(s,'        "disabled"->"Smart On Demand aus";','        "route_pending"->"Wiedergabe noch nicht bestätigt";"disabled"->"Smart On Demand aus";')
p.write_text(s)
shutil.copy2(here/"V1105SmartStreamTest.kt",root/"app/src/test/java/de/epimediahub/app/ui")
p=root/"app/build.gradle.kts";s=p.read_text()
s=once(s,"versionCode = 1104","versionCode = 1105")
s=once(s,'versionName = "1.1.4"','versionName = "1.1.5"')
p.write_text(s)
print("1.1.5: common SmartStream lineup, normal browser grouping, full backup variants, FPS learning")
