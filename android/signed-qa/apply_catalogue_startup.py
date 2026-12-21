#!/usr/bin/env python3
"""Keep daily on-demand metadata indexing independent of opening the library."""
from pathlib import Path
import sys
project=Path(sys.argv[1])
root=project/"app/src/main/java/de/epimediahub/app"
tests=project/"app/src/test/java/de/epimediahub/app"
def edit(path, old, new):
    p=root/path
    s=p.read_text()
    if s.count(old)!=1:
        raise SystemExit(f"Unexpected anchor in {path}: {old[:90]!r} ({s.count(old)})")
    p.write_text(s.replace(old,new,1))

# Keep the existing safety gates but don't reset the scheduler on recomposition,
# playlist sync, transient VPN readiness, or navigation. This is just an
# admission retry; the existing 60-second/24-hour/5-minute guards remain intact.
edit("EpiMediaHubApp.kt",'''    LaunchedEffect(u.playlists,u.active?.id,catalogueAllowed) {
        if(!catalogueAllowed) return@LaunchedEffect
        delay(3000L)
        while(true){
            vm.v1108WarmCatalogue()
            delay(60_000L)
        }
    }''','''    val catalogueGate = V2001CatalogueStartup.gate(
        showIntro,dashboardPaired,v120LicenseState.allowsUse,v134Ready,
        demandCacheEnabled,foreground)
    val latestCatalogueGate by androidx.compose.runtime.rememberUpdatedState(catalogueGate)
    val latestCatalogueAllowed by androidx.compose.runtime.rememberUpdatedState(catalogueAllowed)
    LaunchedEffect(vm) {
        // This loop belongs to the app, not any library screen.
        while(true){
            if(latestCatalogueAllowed) vm.v1108WarmCatalogue()
            else V1110CacheStatus.scheduler(latestCatalogueGate.label)
            delay(V2001CatalogueStartup.ADMISSION_INTERVAL_MS)
        }
    }''')

# Stopping Live TV for an ordinary menu must not cancel an independent index.
# Real foreground data requests, playback, profile/route changes and parental
# actions keep the existing preemption behaviour.
edit("MainViewModel.kt","    private fun v1100Stop() {","    private fun v1100Stop(preserveCatalogue:Boolean=false) {")
edit("MainViewModel.kt",'''        v1100Priority.stop()
        v2000PreemptOptional()''','''        v1100Priority.stop()
        if(preserveCatalogue){
            v1102EpgJob?.cancel()
            v1102RequestedKey=""
        }else v2000PreemptOptional()''')
edit("MainViewModel.kt",'''        if (!allowParentalNavigation(screen, remember)) return
        v1100Stop()''','''        if (!allowParentalNavigation(screen, remember)) return
        v1100Stop(preserveCatalogue=V2001CatalogueStartup.passiveNavigation(screen))''')
edit("MainViewModel.kt",'''        if(force)v1110ForcePending=true
        if(v160LiveWarmJob?.isCompleted==false)return
        // A cancelled blocking request must actually finish before another
        // catalogue request starts. Do not join it on the main/tuning thread.
        if(v1108RefreshJob?.isCompleted==false)return
        if(v1100Priority.hasCurrent()){
            val route=v1100Route?:return
            val playing=(_ui.value.screen as? Screen.Player)?.item?:return
            if(!v2000OptionalReady(route,playing,V1100TunePriority.OptionalWork.CATALOGUE))return
        }''','''        if(force)v1110ForcePending=true
        // Do not open another expensive provider catalogue while a foreground
        // library/search request or the intro Live-TV warmup is still running.
        val foregroundBusy=v160LiveWarmJob?.isCompleted==false ||
            libraryLoadJob?.isCompleted==false || searchJob?.isCompleted==false
        val route=v1100Route
        val playing=(_ui.value.screen as? Screen.Player)?.item
        val liveStable=route!=null && playing!=null &&
            v2000OptionalReady(route,playing,V1100TunePriority.OptionalWork.CATALOGUE)
        val admission=V2001CatalogueStartup.admission(
            foregroundBusy,v1108RefreshJob?.isCompleted==false,
            v1100Priority.hasCurrent(),liveStable)
        V1110CacheStatus.scheduler(admission.label)
        if(admission!=V2001CatalogueStartup.Admission.READY)return''')
edit("MainViewModel.kt",'''            V1110CacheStatus.retain(emptySet())
            v1108RefreshJob?.cancel()
            return''','''            V1110CacheStatus.retain(emptySet())
            V1110CacheStatus.scheduler("Smart On Demand oder Jugendschutz blockiert den Cache")
            v1108RefreshJob?.cancel()
            return''')
edit("MainViewModel.kt",'''        if(profiles.isEmpty())return
        val key=profiles.map{V1108CatalogueCache.identity(it)}''','''        if(profiles.isEmpty()){
            V1110CacheStatus.scheduler("Wartet auf eine Xtream-Playlist")
            return
        }
        val key=profiles.map{V1108CatalogueCache.identity(it)}''')
# Closing a stale profile cannot keep its in-flight request after its identity
# changes, even when the update came from the periodic dashboard sync.
edit("MainViewModel.kt",'''        if (list != _ui.value.playlists) {
            if (_ui.value.active?.let { it !in list } == true) {''','''        if (list != _ui.value.playlists) {
            v2000PauseCatalogue()
            if (_ui.value.active?.let { it !in list } == true) {''')

edit("ui/V1110CatalogueScope.kt",'''    val rows:StateFlow<Map<Pair<String,MediaKind>,String>> = mutable''','''    val rows:StateFlow<Map<Pair<String,MediaKind>,String>> = mutable
    private val schedulerMutable=MutableStateFlow("Automatik wird gestartet")
    val schedulerStatus:StateFlow<String> = schedulerMutable
    fun scheduler(status:String){schedulerMutable.value=status}''')
edit("ui/V1107SmartFunctionsDialog.kt",'''    val cacheStatus by V1110CacheStatus.rows.collectAsState()''','''    val cacheStatus by V1110CacheStatus.rows.collectAsState()
    val scheduleStatus by V1110CacheStatus.schedulerStatus.collectAsState()''')
edit("ui/V1107SmartFunctionsDialog.kt",'''                if(cacheStatus.isEmpty())Text("Noch kein Katalogstatus"''','''                Text(scheduleStatus,color=Color(0xFFD1DCE8),fontSize=12.sp)
                if(cacheStatus.isEmpty())Text("Noch kein Katalogstatus"''')

policy=root/"ui/V2001CatalogueStartup.kt"
assert not policy.exists()
policy.write_text('''package de.epimediahub.app.ui

import de.epimediahub.app.Screen

/** Pure admission policy for the independent, daily SQLite metadata index. */
internal object V2001CatalogueStartup {
    const val ADMISSION_INTERVAL_MS=5_000L
    enum class Gate(val label:String) {
        READY("Automatik aktiv"), INTRO("Wartet auf App-Start"),
        ACCOUNT("Wartet auf Dashboard-Verbindung"), LICENSE("Wartet auf Lizenz"),
        ROUTE("Wartet auf passende Netzwerkverbindung"),
        DISABLED("Smart On Demand ausgeschaltet"), BACKGROUND("App nicht im Vordergrund")
    }
    fun gate(intro:Boolean,paired:Boolean,licensed:Boolean,routeReady:Boolean,
             enabled:Boolean,foreground:Boolean):Gate = when {
        !enabled -> Gate.DISABLED
        !foreground -> Gate.BACKGROUND
        intro -> Gate.INTRO
        !paired -> Gate.ACCOUNT
        !licensed -> Gate.LICENSE
        !routeReady -> Gate.ROUTE
        else -> Gate.READY
    }
    enum class Admission(val label:String) {
        READY("Automatik aktiv · täglicher Katalog"),
        FOREGROUND("Wartet auf laufenden Vordergrundabruf"),
        RUNNING("Videothek-Cache läuft im Hintergrund"),
        TUNING("Wartet auf stabile Live-TV-Wiedergabe")
    }
    fun admission(foregroundBusy:Boolean,alreadyRunning:Boolean,hasTune:Boolean,
                  liveStable:Boolean):Admission = when {
        alreadyRunning -> Admission.RUNNING
        foregroundBusy -> Admission.FOREGROUND
        hasTune && !liveStable -> Admission.TUNING
        else -> Admission.READY
    }
    // Mere screen navigation never starts a provider stream or consumes a
    // large catalogue; preserve the already running index on these screens.
    fun passiveNavigation(screen:Screen):Boolean = when(screen) {
        Screen.Home,Screen.Settings,Screen.Playlists,Screen.Themes,
        Screen.Updates,Screen.Favorites,Screen.ContinueWatching,
        Screen.RecentlyWatched -> true
        else -> false
    }
}
''')
t=tests/"ui/V2001CatalogueStartupTest.kt"
assert not t.exists()
t.write_text('''package de.epimediahub.app.ui

import de.epimediahub.app.Screen
import de.epimediahub.app.data.V2000ResourcePolicy
import de.epimediahub.app.model.MediaKind
import org.junit.Assert.*
import org.junit.Test

class V2001CatalogueStartupTest {
    @Test fun startupGateMatchesExistingSafetyPolicy() {
        for(bits in 0 until 64){
            fun f(n:Int)=bits and (1 shl n)!=0
            assertEquals(V2000ResourcePolicy.catalogueAllowed(
                f(0),f(1),f(2),f(3),f(4),f(5)),
                V2001CatalogueStartup.gate(f(0),f(1),f(2),f(3),f(4),f(5))==
                    V2001CatalogueStartup.Gate.READY)
        }
    }
    @Test fun homeStartsIndexWithoutLibraryOrTune() {
        assertTrue(V2001CatalogueStartup.passiveNavigation(Screen.Home))
        assertEquals(V2001CatalogueStartup.Admission.READY,
            V2001CatalogueStartup.admission(false,false,false,false))
        assertTrue(V2001CatalogueStartup.ADMISSION_INTERVAL_MS<=5_000L)
    }
    @Test fun openingSettingsDoesNotPreemptIndex() {
        assertTrue(V2001CatalogueStartup.passiveNavigation(Screen.Settings))
        assertTrue(V2001CatalogueStartup.passiveNavigation(Screen.Playlists))
        assertFalse(V2001CatalogueStartup.passiveNavigation(Screen.Categories(MediaKind.MOVIE)))
        assertFalse(V2001CatalogueStartup.passiveNavigation(Screen.Search))
    }
    @Test fun priorityAndSingleFlightRemainIntact() {
        assertEquals(V2001CatalogueStartup.Admission.RUNNING,
            V2001CatalogueStartup.admission(false,true,false,false))
        assertEquals(V2001CatalogueStartup.Admission.FOREGROUND,
            V2001CatalogueStartup.admission(true,false,false,false))
        assertEquals(V2001CatalogueStartup.Admission.TUNING,
            V2001CatalogueStartup.admission(false,false,true,false))
        assertEquals(V2001CatalogueStartup.Admission.READY,
            V2001CatalogueStartup.admission(false,false,true,true))
    }
    @Test fun independentDailySnapshotsKeepOriginalRefreshWindow() {
        assertFalse(V1108CatalogueCache.refreshDue(100L,100L+V1108CatalogueCache.DAY_MS-1))
        assertTrue(V1108CatalogueCache.refreshDue(100L,100L+V1108CatalogueCache.DAY_MS))
        assertTrue(V1108CatalogueCache.refreshDue(0L,100L))
    }
}
''')
print("Independent background catalogue startup and visible scheduling diagnostics installed")
