#!/usr/bin/env python3
"""2.0 smart arbitration on the verified direct-source baseline; no legacy reconstruction."""
from pathlib import Path
import sys
import shutil

project=Path(sys.argv[1])
root=project/"app/src/main/java/de/epimediahub/app"
def edit(path, transform):
    p=root/path
    original=p.read_text()
    changed=transform(original)
    if changed==original: raise SystemExit("No change: "+str(p))
    p.write_text(changed)
def once(s,a,b):
    if s.count(a)!=1:
        raise SystemExit(f"Smart arbitration anchor {a[:110]!r}: {s.count(a)}")
    return s.replace(a,b,1)

def priority(s):
    s=once(s,"internal class V1100TunePriority {",'''internal class V1100TunePriority(
    private val clock: () -> Long = { System.nanoTime() / 1_000_000L }
) {
    enum class OptionalWork(val graceMs: Long) {
        SPORT(0L), CATALOGUE(3_000L), DEMAND(7_000L)
    }
    companion object {
        const val MAX_SPORT_TRIALS = 3
    }
    private var stableSince: Long? = null''')
    s=once(s,"        firstFrame = false\n        return Ticket", "        firstFrame = false\n        stableSince = null\n        return Ticket")
    s=once(s,"        firstFrame = true\n        manualPending = false",'''        if (!firstFrame) stableSince = clock()
        firstFrame = true
        manualPending = false''')
    s=once(s,"    /** Startup errors may fall back on the same station even before first frame. */",'''    fun hasCurrent(): Boolean = current != null

    /** True only when the current playing route just lost stability. */
    fun playback(ticket: Ticket, playing: Boolean): Boolean {
        if (!isCurrent(ticket)) return false
        if (!playing) {
            val interrupted = stableSince != null
            stableSince = null
            return interrupted
        }
        if (firstFrame && stableSince == null) stableSince = clock()
        return false
    }

    /** All speculative work is subordinate to remote tuning and failover.
     * A pending sport trial also excludes catalogue work and on-demand offers. */
    fun optional(ticket: Ticket, work: OptionalWork, sportBusy: Boolean = false): Boolean {
        if (!isCurrent(ticket) || manualPending || !firstFrame || sportBusy) return false
        val since = stableSince ?: return false
        val now = clock()
        return now >= since && now - since >= work.graceMs
    }

    /** Startup errors may fall back on the same station even before first frame. */''')
    s=once(s,"if (!isCurrent(ticket) || manualPending || !firstFrame) return null",
        "if (!optional(ticket, OptionalWork.SPORT)) return null")
    return once(s,"        current = null\n        firstFrame = false","        current = null\n        stableSince = null\n        firstFrame = false")
edit("ui/V1100TunePriority.kt",priority)

def vm(s):
    s=once(s,"        v1100Priority.manual(item.resumeKey)\n        v1100Cursor = item",
        "        v1100Priority.manual(item.resumeKey)\n        v2000PreemptOptional()\n        v1100Cursor = item")
    s=once(s,'''        v1100Priority.stop()
        v1102EpgJob?.cancel()
        v1102RequestedKey=""''','''        v1100Priority.stop()
        v2000PreemptOptional()''')
    s=once(s,"    private fun v1100SportAllowed(item: MediaEntry): Boolean {",'''    // Main-thread arbitration; cancelling a metadata job never waits for its
    // blocking HTTP read or database cleanup on the tune path.
    private fun v2000PauseCatalogue() {
        if (v1108RefreshJob?.isActive == true) {
            v1108RefreshJob?.cancel()
            v1110LastKey = ""
            v1110LastCheck = 0L
        }
    }

    private fun v2000PreemptOptional() {
        v2000PauseCatalogue()
        v1102EpgJob?.cancel()
        v1102RequestedKey = ""
    }

    internal fun v2000PlaybackState(route: V1100Route, playing: Boolean) {
        if (v1100Current(route) && v1100Priority.playback(route.ticket, playing))
            v2000PauseCatalogue()
    }

    internal fun v2000OptionalReady(route: V1100Route, item: MediaEntry,
        work: V1100TunePriority.OptionalWork): Boolean =
        v1100Current(route) && (_ui.value.screen as? Screen.Player)?.item === item &&
            v1100Priority.optional(route.ticket, work, v187SportAttempt?.confirmed50 == false)

    private fun v1100SportAllowed(item: MediaEntry): Boolean {''')
    s=once(s,'''        if (!v1100Priority.isCurrent(route.ticket)) return
        if (!authorizeContent(item) { v1100Commit(route, item, channels, profile) }) return''',
        '''        if (!v1100Priority.isCurrent(route.ticket)) return
        v2000PreemptOptional()
        if (!authorizeContent(item) { v1100Commit(route, item, channels, profile) }) return''')
    s=once(s,'''        if(force)v1110ForcePending=true
        if(v1108RefreshJob?.isActive==true)return''','''        if(force)v1110ForcePending=true
        // A cancelled blocking request must actually finish before another
        // catalogue request starts. Do not join it on the main/tuning thread.
        if(v1108RefreshJob?.isCompleted==false)return
        if(v1100Priority.hasCurrent()){
            val route=v1100Route?:return
            val playing=(_ui.value.screen as? Screen.Player)?.item?:return
            if(!v2000OptionalReady(route,playing,V1100TunePriority.OptionalWork.CATALOGUE))return
        }''')
    s=once(s,'''                val ctx=currentCoroutineContext()
                ctx.ensureActive()
                try{''','''                val ctx=currentCoroutineContext()
                ctx.ensureActive()
                var startedAttempt:Pair<String,MediaKind>?=null
                try{''')
    s=once(s,"                    v1110Attempts[attempt]=elapsed","                    v1110Attempts[attempt]=elapsed\n                    startedAttempt=attempt")
    s=once(s,'''                }catch(c:kotlinx.coroutines.CancellationException){throw c}
                 catch(_:Exception){
                    V1110CacheStatus.set(profile,kind,"Abruffehler · erneuter Versuch")''','''                }catch(c:kotlinx.coroutines.CancellationException){
                    // User zapping is not a provider failure; allow a new
                    // attempt once the new route is stable. Keep old snapshot.
                    startedAttempt?.let{v1110Attempts.remove(it)}
                    if(startedAttempt!=null && profile in _ui.value.playlists)
                        V1110CacheStatus.set(profile,kind,"Pausiert · Wiedergabe hat Vorrang")
                    throw c
                 }catch(_:Exception){
                    V1110CacheStatus.set(profile,kind,"Abruffehler · erneuter Versuch")''')
    s=once(s,'''    internal fun v1102CanOffer(live:MediaEntry,offer:V1102Offer):Boolean {
        if(!V1102Options.enabled''','''    internal fun v1102CanOffer(route:V1100Route,live:MediaEntry,offer:V1102Offer):Boolean {
        if(!v2000OptionalReady(route,live,V1100TunePriority.OptionalWork.DEMAND))return false
        if(!V1102Options.enabled''')
    s=once(s,'''    internal suspend fun v1102FindOffer(live:MediaEntry,guide:V1102Guide):V1102Offer? {
        val state=_ui.value''','''    internal suspend fun v1102FindOffer(route:V1100Route,live:MediaEntry,guide:V1102Guide):V1102Offer? {
        if(!v2000OptionalReady(route,live,V1100TunePriority.OptionalWork.DEMAND))return null
        val state=_ui.value''')
    s=once(s,"result?.takeIf{v1102CanOffer(live,it)}","result?.takeIf{v1102CanOffer(route,live,it)}")
    s=once(s,'''    internal fun v1102Accept(live:MediaEntry,offer:V1102Offer){
        if(!v1102CanOffer(live,offer))return''','''    internal fun v1102Accept(route:V1100Route,live:MediaEntry,offer:V1102Offer){
        if(!v1102CanOffer(route,live,offer))return''')
    s=once(s,'''        if (!v1100SportAllowed(item) || v187SportAttempt != null ||
            item.sourceProfileId''','''        if (!v1100SportAllowed(item) || !v2000OptionalReady(route,item,V1100TunePriority.OptionalWork.SPORT) ||
            v187SportAttempt != null || item.sourceProfileId''')
    s=once(s,'''                item, category, profile.id, V188VerifiedFps::rememberedRate)
            val best''','''                item, category, profile.id, V188VerifiedFps::rememberedRate)
                .take(V1100TunePriority.MAX_SPORT_TRIALS)
            val best''')
    s=once(s,'''        if (!v1100Current(route) || v187SportAttempt != null ||
            V187SportPromptMemory.wasDeclined''','''        if (!v2000OptionalReady(route,item,V1100TunePriority.OptionalWork.SPORT) || v187SportAttempt != null ||
            V187SportPromptMemory.wasDeclined''')
    s=once(s,'''        if (playing.item.id != item.id || item.kind != MediaKind.LIVE || !v1100SportAllowed(item)) return
        v187SportDecline(item)''','''        val route=v1100Route?:return
        if (playing.item !== item || item.kind != MediaKind.LIVE || !v1100SportAllowed(item) ||
            !v2000OptionalReady(route,item,V1100TunePriority.OptionalWork.SPORT)) return
        v187SportDecline(item)''')
    return s
edit("MainViewModel.kt",vm)

def host(s):
    s=once(s,"V1102OfferHost(vm:MainViewModel,item:MediaEntry,player:Player,covered:Boolean,",
        "V1102OfferHost(vm:MainViewModel,item:MediaEntry,route:V1100Route?,player:Player,covered:Boolean,")
    s=once(s,"    val sportVisible by rememberUpdatedState(sportOffer)\n","")
    s=once(s,"var offer by remember(player,item.resumeKey)","var offer by remember(player,item.resumeKey,route)")
    s=once(s,'''    LaunchedEffect(player,item.resumeKey,covered,enabled){
        offer=null
        if(covered || item.kind!=MediaKind.LIVE)return@LaunchedEffect''','''    LaunchedEffect(player,item.resumeKey,route,covered,enabled,sportOffer){
        offer=null
        if(covered || sportOffer || route==null || item.kind!=MediaKind.LIVE)return@LaunchedEffect''')
    s=once(s,"if(stable==2 || stable%15==0)vm.v1108WarmDemand(item)","if(stable==2 || stable%3==0)vm.v1108WarmDemand(item)")
    s=once(s,"            val guide=vm.v1102VerifiedGuide(item)?:continue",
        "            if(!vm.v2000OptionalReady(route,item,V1100TunePriority.OptionalWork.DEMAND))continue\n            val guide=vm.v1102VerifiedGuide(item)?:continue")
    s=once(s,'''            val candidate=vm.v1102FindOffer(item,guide)
            lastAttemptAt=android.os.SystemClock.elapsedRealtime()
            if(candidate!=null && sportVisible){
                V1104DemandDiagnostics.record(candidate.key,"sport_pending")
                while(sportVisible && player.isPlaying && vm.v1102CanOffer(item,candidate)){
                    delay(500L)
                }
            }
            if(candidate!=null && !sportVisible && player.isPlaying &&''','''            val candidate=vm.v1102FindOffer(route,item,guide)
            lastAttemptAt=android.os.SystemClock.elapsedRealtime()
            if(candidate!=null && player.isPlaying &&''')
    s=once(s,"vm.v1102CanOffer(item,candidate)","vm.v1102CanOffer(route,item,candidate)")
    s=once(s,"if(shown!=null && !covered && !sportOffer && enabled)","if(shown!=null && route!=null && !covered && !sportOffer && enabled)")
    s=once(s,"vm.v1102CanOffer(item,shown)","vm.v1102CanOffer(route,item,shown)")
    return once(s,"vm.v1102Accept(item,shown)","vm.v1102Accept(route,item,shown)")
edit("ui/V1102Ui.kt",host)

def player(s):
    s=once(s,"var v187SportOffer by remember(item.resumeKey) { mutableStateOf(false) }",
        '''var v187SportOffer by remember(player,item.resumeKey) { mutableStateOf(false) }
    var smartPlaying by remember(player) { mutableStateOf(player.isPlaying) }''')
    s=once(s,"LaunchedEffect(player, v185MeasuredFps, u.v191SportsRevision, covered) {",
        "LaunchedEffect(player, v185MeasuredFps, u.v191SportsRevision, covered, smartPlaying) {")
    s=once(s,"if (covered || route == null || station != null || v185MeasuredFps != 25) {",
        "if (covered || !smartPlaying || route == null || station != null || v185MeasuredFps != 25) {")
    s=once(s,"if (!vm.v1100Current(route) || tier == V193SportOptions.Tier.NONE) return@LaunchedEffect",
        '''if (!vm.v2000OptionalReady(route,item,V1100TunePriority.OptionalWork.SPORT) ||
            tier == V193SportOptions.Tier.NONE) {
            sportTier = V193SportOptions.Tier.NONE
            v187SportOffer = false
            return@LaunchedEffect
        }''')
    s=once(s,"if (vm.v1100Current(route) && !V187SportPromptMemory.wasDeclined(item.sourceProfileId, item.id)) {",
        "if (vm.v2000OptionalReady(route,item,V1100TunePriority.OptionalWork.SPORT) && !V187SportPromptMemory.wasDeclined(item.sourceProfileId, item.id)) {")
    s=once(s,"if (v187SportOffer && !covered && route != null && vm.v1100Current(route)) V187SportModeOffer(",
        "if (v187SportOffer && smartPlaying && !covered && route != null && vm.v2000OptionalReady(route,item,V1100TunePriority.OptionalWork.SPORT)) V187SportModeOffer(")
    s=once(s,"V1102OfferHost(vm,item,player,covered,v187SportOffer,accent)",
        "V1102OfferHost(vm,item,route,player,covered,v187SportOffer,accent)")
    s=once(s,'''            activeUrl = index
            firstFrameRendered = false
            cancelWatchdog()''','''            activeUrl = index
            firstFrameRendered = false
            route?.let { vm.v2000PlaybackState(it, false) }
            cancelWatchdog()''')
    s=once(s,'''            override fun onRenderedFirstFrame() {
                route?.let { vm.v1100Rendered(it) }''','''            override fun onIsPlayingChanged(isPlaying: Boolean) {
                smartPlaying = isPlaying
                route?.let { vm.v2000PlaybackState(it, isPlaying) }
            }
            override fun onRenderedFirstFrame() {
                route?.let {
                    vm.v1100Rendered(it)
                    vm.v2000PlaybackState(it,player.isPlaying)
                }''')
    return s
edit("ui/PlayerScreen.kt",player)
shutil.copy2(Path(__file__).with_name("V2000SmartPriorityTest.kt"),project/"app/src/test/java/de/epimediahub/app/ui")
print("2.0 smart arbitration installed: current route, stable playback, cache preemption, bounded sport trials.")
