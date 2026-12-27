"""Overlay only the explicitly reviewed EpiCare additions onto the exact 2.0.5 source."""
from pathlib import Path
import re, shutil, sys, os
root=Path(sys.argv[1])
here=Path(__file__).parent
main=root/"app/src/main/java/de/epimediahub/app"
def edit(path, old, new):
    p=root/path
    s=p.read_text()
    if s.count(old)!=1:
        raise RuntimeError(f"Expected one anchor in {p}: {old[:100]!r}")
    p.write_text(s.replace(old,new,1))
def app(path, old, new):
    edit(main.relative_to(root)/path,old,new)

# No production key in source; a release must have a provisioned key.
gradle=root/"app/build.gradle.kts"
pin=os.environ.get("EPICARE_PUBLIC_KEY_DER","")
if pin and not re.fullmatch(r"[A-Za-z0-9_-]{500,4096}",pin):
    raise RuntimeError("Invalid public key encoding")
edit("app/build.gradle.kts",'versionCode = 2010\n        versionName = "2.0.5"',
     f'versionCode = 2100\n        versionName = "2.1.0"\n        buildConfigField("String", "EPICARE_KEY_DER_B64", "\\"{pin}\\"")')
for name in ("V2100CareProtocol.kt","V2100CareClient.kt","V2100CareQueue.kt","V2100Remote.kt","V2100Telemetry.kt"):
    shutil.copyfile(here/name,main/"data"/name)
shutil.copyfile(here/"V2100CareUi.kt",main/"ui"/"V2100CareUi.kt")
test=root/"app/src/test/java/de/epimediahub/app/data"
test.mkdir(parents=True,exist_ok=True)
for name in ("V2100CareProtocolTest.kt","V2100CareQueueTest.kt","V2100RemoteTest.kt"):
    shutil.copyfile(here/name,test/name)
app("EpiMediaHubApp.kt",
    'MaterialTheme(colorScheme = scheme, shapes = shapes) {\n        if (!dashboardPaired)',
    '''MaterialTheme(colorScheme = scheme, shapes = shapes) {
      V2100CareHost(active=foreground && dashboardPaired && v120LicenseState.allowsUse && !showIntro,
          allowed=dashboardPaired && v120LicenseState.allowsUse && !showIntro && !kidsSessionActive &&
              u.pinPrompt==null && !u.parentalChecking && !showExitDialog && updateInfo==null && updateError==null &&
              !(u.parentalSettings.lockMenu && !u.parentalMenuUnlocked),
          isTv=isTv, senior=simple, playback=u.screen is Screen.Player || u.liveBackgroundPlayer!=null, accent=accent,
          idleState=foreground && dashboardPaired && v120LicenseState.allowsUse && !showIntro && !kidsSessionActive &&
              !radioBusy && !showExitDialog && updateInfo==null && updateError==null && !updateBusy &&
              u.screen==Screen.Home && u.liveBackgroundPlayer==null && u.pinPrompt==null && !u.parentalChecking,
          idle={ lifecycleOwner.lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED) &&
              dashboardPaired && v120LicenseState.allowsUse && !showIntro && !kidsSessionActive &&
              !de.epimediahub.app.radio.RadioPlaybackService.activeForManagedUpdate() && !showExitDialog &&
              updateInfo==null && updateError==null && !updateBusy && vm.v2100MaintenanceReady() },
          execute=vm::v2100ExecuteMaintenance) {
        if (!dashboardPaired)''')
app("EpiMediaHubApp.kt",'''                (context as? Activity)?.finishAndRemoveTask()
            })
        }
    }
}''','''                (context as? Activity)?.finishAndRemoveTask()
            })
        }
      }
    }
}''')
app("ui/V1100SimpleUi.kt",'''        V1103HomeTile("Zuletzt angesehen","",Modifier.fillMaxWidth().height(52.dp).then(target(4)),glyph="↺",onClick={last=4;onContinue()})''',
    '''        val care=LocalV2100Care.current.panel
        Row(Modifier.fillMaxWidth().height(52.dp),horizontalArrangement=Arrangement.spacedBy(11.dp)) {
            V1103HomeTile("Zuletzt angesehen","",Modifier.weight(1f).fillMaxHeight().then(target(4)),glyph="↺",onClick={last=4;onContinue()})
            if(care!=null) V1103HomeTile(v2100HelpLabel(),"",Modifier.weight(1f).fillMaxHeight(),glyph="?",onClick=care)
        }''')
app("ui/V149QuickMenu.kt",'''    val actionFocus = remember { List(4) { FocusRequester() } }''',
    '''    val care=LocalV2100Care.current.panel
    val actionFocus = remember { List(5) { FocusRequester() } }''')
app("ui/V149QuickMenu.kt",'''                                right = actionFocus[3]
                            }, onWeather)
                    }''',
    '''                                right = if(care!=null) actionFocus[4] else actionFocus[3]
                            }, onWeather)
                        if(care!=null) V149QuickAction("?",v2100HelpLabel(),"quick-care",accent,isTv,
                            Modifier.focusRequester(actionFocus[4]).focusProperties {
                                left=actionFocus[3];right=actionFocus[4]
                            }) { onDismiss();care() }
                    }''')
app("ui/V149QuickMenu.kt",'''                                Modifier, onWeather)
                        }
                    }''',
    '''                                Modifier, onWeather)
                        }
                        if(care!=null) V149QuickAction("?",v2100HelpLabel(),"quick-care",accent,isTv,Modifier) { onDismiss();care() }
                    }''')
app("ui/V149QuickMenu.kt",'''        minOf(135.dp, (available / 4).dp)''',
    '''        val count=if(LocalV2100Care.current.panel!=null)5 else 4
        minOf(135.dp, (available / count).dp)''')
app("ui/Screens.kt",'''            item {
                V163BootSettingsCard(accent)
            }''',
    '''            val care=LocalV2100Care.current.report
            if(care!=null) item {
                FocusCard("EpiCare · "+v2100HelpLabel(),v2100ReportLabel(),R.drawable.icon_settings,
                    accent=accent,onClick=care)
            }
            item {
                V163BootSettingsCard(accent)
            }''')
# Local read cannot happen from inside the non-composable LazyListScope; capture before.
app("ui/Screens.kt",'''    val memoryKey = "settings-1.1.7"''',
    '''    val care=LocalV2100Care.current.panel
    val memoryKey = "settings-1.1.7"''')
app("ui/Screens.kt",'''            val care=LocalV2100Care.current.report
            if(care!=null) item {''','''            if(care!=null) item {''')
app("ui/V122PlaybackInfo.kt",'''    val close = remember { FocusRequester() }''',
    '''    val care=LocalV2100Care.current.report
    val close = remember { FocusRequester() }''')
app("ui/V122PlaybackInfo.kt",'''                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    TextButton(onClick = onDismiss, modifier = Modifier.focusRequester(close).v114FocusRing().testTag("playback-info-close")) {''',
    '''                if(care!=null) TextButton(onClick={onDismiss();care()},modifier=Modifier.fillMaxWidth().v114FocusRing()) {
                    Text(v2100ReportLabel(),color=MaterialTheme.colorScheme.primary,fontSize=18.sp)
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    TextButton(onClick = onDismiss, modifier = Modifier.focusRequester(close).v114FocusRing().testTag("playback-info-close")) {''')

# Manual alternative uses the already grouped profile/channel and existing tune arbitration.
for name in ("V2100ManualStream.kt","V2100Banner.kt","V2100SelfHeal.kt"):
    shutil.copyfile(here/name,main/"ui"/name)
uitest=root/"app/src/test/java/de/epimediahub/app/ui"
for name in ("V2100ManualStreamTest.kt","V2100CareUiTest.kt"):
    shutil.copyfile(here/name,uitest/name)
app("ui/V1100StreamSession.kt",'''    preferred: Set<String> = emptySet()
) {''','''    preferred: Set<String> = emptySet(),
    manualOrder: List<String> = emptyList()
) {''')
app("ui/V1100StreamSession.kt",'''    private val order = V1100StreamHealth.rank(station, variants, runCatching { readHealth(station, variants) }.getOrDefault(emptyList()), wallTime(), preferred)''',
    '''    private val order = if (manualOrder.isNotEmpty()) {
        require(manualOrder.distinct()==manualOrder && manualOrder.all { it in variants } && manualOrder.size in 2..4)
        manualOrder.toList()
    } else V1100StreamHealth.rank(station, variants, runCatching { readHealth(station, variants) }.getOrDefault(emptyList()), wallTime(), preferred)''')
app("MainViewModel.kt",'''    internal fun v1100Failover(route: V1100Route, next: V1100StreamSession.Attempt): Boolean {''',
    '''    internal fun v2100CanSwitch(item: MediaEntry): Boolean {
        val route=v1100Route ?: return false
        val station=route.station ?: return false
        val book=route.lineup ?: return false
        val state=_ui.value
        return route.session!=null && v1100Current(route) && state.active?.id==book.profile &&
            (state.screen as? Screen.Player)?.item===item &&
            V1100SimplePreferences.smartEnabled(getApplication<Application>()) &&
            station.streams.any { it.id==item.id } &&
            station.streams.any { it.id!=item.id && !V1100StationGrouping.isTimeShifted(it.name) && !isContentLocked(it) }
    }

    internal fun v2100SwitchAlternative(item: MediaEntry): Boolean {
        if(!v2100CanSwitch(item))return false
        val route=v1100Route ?: return false
        val station=route.station ?: return false
        val book=route.lineup ?: return false
        val state=_ui.value
        val profile=state.active?.takeIf{it.id==book.profile} ?: return false
        val channels=(state.screen as? Screen.Player)?.episodeList ?: return false
        val variants=station.streams.filter{it.sourceProfileId.ifBlank{profile.id}==profile.id &&
            !isContentLocked(it) && (it.id==item.id || !V1100StationGrouping.isTimeShifted(it.name))}
        val ids=variants.map{it.id}
        // Existing health and VIP priority determine the cycling order. No network
        // or player work here; the existing commit disposes the previous attempt.
        val ranked=V1100StreamHealth.rank(station.key,ids,runCatching{v1100History.read(station.key,ids)}.getOrDefault(emptyList()),
            System.currentTimeMillis(),variants.filter{V1100StationGrouping.isVip(it.name)}.map{it.id}.toSet())
        val order=V2100ManualStream.order(item.id,ranked,ids.toSet())
        if(order.isEmpty())return false
        val target=variants.firstOrNull{it.id==order.first()} ?: return false
        if(!v1100Current(route) || isContentLocked(target))return false
        v1100Job?.cancel()
        v187SportAttempt=null
        val ticket=v1100Priority.manual(station.key)
        val session=V1100StreamSession(station.key,ids,System::currentTimeMillis,v1100History::read,v1100History::record,manualOrder=order)
        val attempt=session.pendingAttempt() ?: return false
        v1100Cursor=target
        v1100Commit(V1100Route(ticket,book,station,session,attempt),target,channels,profile)
        return true
    }

    internal fun v1100Failover(route: V1100Route, next: V1100StreamSession.Attempt): Boolean {''')
# Existing banner's senior layout has an optional row slot; no new player overlay.
app("ui/V1100SimpleUi.kt",'''    onChannels: () -> Unit, entry: MediaEntry? = null, events: List<EpgItem> = emptyList(), onResync: (() -> Unit)? = null
) {''',
    '''    onChannels: () -> Unit, entry: MediaEntry? = null, events: List<EpgItem> = emptyList(), onResync: (() -> Unit)? = null,
    careActions: (@Composable () -> Unit)? = null
) {''')
app("ui/V1100SimpleUi.kt",'''            if(onResync!=null)V1100Tile("Neu verbinden",Modifier.weight(1f).height(54.dp),onClick=onResync)
        }
    }
}''',
    '''            if(onResync!=null)V1100Tile("Neu verbinden",Modifier.weight(1f).height(54.dp),onClick=onResync)
        }
        careActions?.invoke()
    }
}''')
# Each player has its own explicit action-focus mode. MENU enters it, INFO
# retains its existing behavior, and CHANNEL / UP / DOWN always zap.
app("ui/PlayerScreen.kt",'''    val route = remember { vm.v1100Route }
    fun switchLiveBy(direction: Int) = vm.v1100Step(item, channelList, direction)''',
    '''    val route = remember { vm.v1100Route }
    val care=LocalV2100Care.current
    val manual=care.manualStream && vm.v2100CanSwitch(item)
    val careAvailable=manual || care.report!=null
    var careMode by remember(item.resumeKey) { mutableStateOf(false) }
    val careFocus=remember { FocusRequester() }
    fun closeCare() { careMode=false;controls=false;runCatching{focusRequester.requestFocus()} }
    fun switchLiveBy(direction: Int):Boolean { if(careMode)closeCare();return vm.v1100Step(item,channelList,direction) }
    LaunchedEffect(careMode,covered,careAvailable) {
        if(careMode && !covered && careAvailable) {
            withFrameNanos{};runCatching{careFocus.requestFocus()}
        } else if(careMode)closeCare()
    }
    val careSwitch:(()->Unit)?=if(manual){{closeCare();vm.v2100SwitchAlternative(item);Unit}}else null
    val careReport:(()->Unit)?=care.report?.let{report -> {closeCare();report()}}
    val careRow:@Composable ()->Unit={V2100BannerActions(careSwitch,careReport,{closeCare();showPlaybackInfo=true},careFocus,careMode,isTv,V1100SimplePreferences.observe().enabled,accent)}
''')
app("ui/PlayerScreen.kt",'''    BackHandler(enabled = !covered) { vm.back() }''','''    BackHandler(enabled = !covered) { if(careMode)closeCare() else vm.back() }''')
app("ui/PlayerScreen.kt",'''    LaunchedEffect(item.resumeKey, controls, nowProgramme, covered) {
        if (controls && !covered) {
            delay(4500)
            controls = false
        }
    }''',
    '''    LaunchedEffect(item.resumeKey, controls, nowProgramme, covered,careMode) {
        if (controls && !covered) {
            delay(if(careMode)15000 else 4500)
            if(careMode)closeCare() else controls=false
        }
    }''')
app("ui/PlayerScreen.kt",'''                    KeyEvent.KEYCODE_DPAD_LEFT -> switchLiveBy(-1)
                    KeyEvent.KEYCODE_DPAD_RIGHT -> switchLiveBy(1)
                    KeyEvent.KEYCODE_MENU, KeyEvent.KEYCODE_INFO -> {
                        if (it.nativeKeyEvent.repeatCount == 0) showPlaybackInfo = true
                        true
                    }''',
    '''                    KeyEvent.KEYCODE_DPAD_LEFT -> if(careMode)false else switchLiveBy(-1)
                    KeyEvent.KEYCODE_DPAD_RIGHT -> if(careMode)false else switchLiveBy(1)
                    KeyEvent.KEYCODE_MENU, KeyEvent.KEYCODE_INFO -> {
                        if (it.nativeKeyEvent.repeatCount == 0) {
                            if(it.nativeKeyEvent.keyCode==KeyEvent.KEYCODE_MENU && careAvailable && !careMode) {
                                controls=true;careMode=true
                            } else { if(careMode)closeCare();showPlaybackInfo=true }
                        }
                        true
                    }''')
app("ui/PlayerScreen.kt",'''                        if (it.nativeKeyEvent.repeatCount == 0 && !showPlaybackInfo) vm.openLiveChannels(item, channelList)
                        true''',
    '''                        if(careMode)false else {
                            if (it.nativeKeyEvent.repeatCount == 0 && !showPlaybackInfo) vm.openLiveChannels(item, channelList)
                            true
                        }''')
app("ui/PlayerScreen.kt",'''                    { switchLiveBy(1) }, { vm.openLiveChannels(item, channelList) }, item, u.epg[item.id].orEmpty())''',
    '''                    { switchLiveBy(1) }, { vm.openLiveChannels(item, channelList) }, item, u.epg[item.id].orEmpty(),careActions=if(careAvailable)careRow else null)''')
app("ui/PlayerScreen.kt",'''    val v164PlayerFocus = remember(item.resumeKey) { FocusRequester() }
    var controls by remember(item.resumeKey) { mutableStateOf(true) }''',
    '''    val v164PlayerFocus = remember(item.resumeKey) { FocusRequester() }
    var controls by remember(item.resumeKey) { mutableStateOf(true) }
    val care=LocalV2100Care.current
    val manual=care.manualStream && vm.v2100CanSwitch(item)
    val careAvailable=item.kind==MediaKind.LIVE && (manual || care.report!=null)
    var careMode by remember(item.resumeKey){mutableStateOf(false)}
    val careFocus=remember{FocusRequester()}
    fun closeCare(){careMode=false;controls=false;runCatching{v164PlayerFocus.requestFocus()}}
    LaunchedEffect(careMode,covered,careAvailable){
        if(careMode && !covered && careAvailable){withFrameNanos{};runCatching{careFocus.requestFocus()}}
        else if(careMode)closeCare()
    }''')
app("ui/PlayerScreen.kt",'''    LaunchedEffect(item.resumeKey, controls, nowProgramme, covered) {
        if (controls && !covered) {
            delay(if (item.kind == MediaKind.LIVE) 4500 else 3500)
            controls = false
        }
    }''',
    '''    LaunchedEffect(item.resumeKey, controls, nowProgramme, covered,careMode) {
        if (controls && !covered) {
            delay(if(careMode)15000 else if (item.kind == MediaKind.LIVE) 4500 else 3500)
            if(careMode)closeCare() else controls=false
        }
    }''')
app("ui/PlayerScreen.kt",'''    fun switchLiveBy(direction: Int) = vm.v1100Step(item, episodeList, direction)''',
    '''    fun switchLiveBy(direction: Int):Boolean {if(careMode)closeCare();return vm.v1100Step(item,episodeList,direction)}
    val careSwitch:(()->Unit)?=if(manual){{closeCare();vm.v2100SwitchAlternative(item);Unit}}else null
    val careReport:(()->Unit)?=care.report?.let{report->{closeCare();report()}}
    val careRow:@Composable ()->Unit={V2100BannerActions(careSwitch,careReport,{closeCare();showPlaybackInfo=true},careFocus,careMode,isTv,V1100SimplePreferences.observe().enabled,accent)}''')
app("ui/PlayerScreen.kt",'''    BackHandler(enabled = !covered) { leave() }''','''    BackHandler(enabled = !covered) { if(careMode)closeCare() else leave() }''')
app("ui/PlayerScreen.kt",'''                    KeyEvent.KEYCODE_DPAD_LEFT -> if (item.kind == MediaKind.LIVE) switchLiveBy(-1) else { seekBy(-10_000L); true }
                    KeyEvent.KEYCODE_DPAD_RIGHT -> if (item.kind == MediaKind.LIVE) switchLiveBy(1) else { seekBy(10_000L); true }''',
    '''                    KeyEvent.KEYCODE_DPAD_LEFT -> if(careMode)false else if (item.kind == MediaKind.LIVE) switchLiveBy(-1) else { seekBy(-10_000L); true }
                    KeyEvent.KEYCODE_DPAD_RIGHT -> if(careMode)false else if (item.kind == MediaKind.LIVE) switchLiveBy(1) else { seekBy(10_000L); true }''')
app("ui/PlayerScreen.kt",'''                            if(e.nativeKeyEvent.keyCode==KeyEvent.KEYCODE_MENU && demandAvailable)showSmartActions=true
                            else showPlaybackInfo = true''',
    '''                            if(e.nativeKeyEvent.keyCode==KeyEvent.KEYCODE_MENU && careAvailable && !careMode) {
                                controls=true;careMode=true
                            } else {
                                if(careMode)closeCare()
                                if(e.nativeKeyEvent.keyCode==KeyEvent.KEYCODE_MENU && demandAvailable)showSmartActions=true
                                else showPlaybackInfo=true
                            }''')
app("ui/PlayerScreen.kt",'''                        if (e.nativeKeyEvent.repeatCount == 0 && !showPlaybackInfo) vm.openLiveChannels(item, episodeList)
                        true''',
    '''                        if(careMode)false else {
                            if (e.nativeKeyEvent.repeatCount == 0 && !showPlaybackInfo) vm.openLiveChannels(item, episodeList)
                            true
                        }''')
app("ui/PlayerScreen.kt",'''                    { switchLiveBy(1) }, { vm.openLiveChannels(item, episodeList) }, item, u.epg[item.id].orEmpty(), { player.stop(); player.prepare(); player.play() })''',
    '''                    { switchLiveBy(1) }, { vm.openLiveChannels(item, episodeList) }, item, u.epg[item.id].orEmpty(), { player.stop(); player.prepare(); player.play() },careActions=if(careAvailable)careRow else null)''')
# Wrap each normal skin banner row inside its own Surface with a second
# optional row. Use indexed matches only if exactly two identical locations.
p=main/"ui/PlayerScreen.kt";s=p.read_text()
anchor='''            ) {
                Row(
                    modifier = Modifier.fillMaxWidth().height(92.dp).padding(horizontal = 18.dp, vertical = 12.dp),'''
assert s.count(anchor)==2
s=s.replace(anchor,'''            ) {
              Column(Modifier.fillMaxWidth()) {
                Row(
                    modifier = Modifier.fillMaxWidth().height(92.dp).padding(horizontal = 18.dp, vertical = 12.dp),''')
anchor='''                        V161VpnBanner(u.active?.id?.toString())
                    }
                }
            }
        }'''
assert s.count(anchor)==2
s=s.replace(anchor,'''                        V161VpnBanner(u.active?.id?.toString())
                    }
                }
                if(careAvailable)careRow()
              }
            }
        }''')
p.write_text(s)

# Keep the customer's local preferences untouched: apply a remote read-only overlay
# only after the signed snapshot is admitted at the idle home screen.
app("ui/V1100SimplePreferences.kt",'''    fun enabled(context: Context) = read(prefs(context)).enabled''',
    '''    fun legacyManaged(context:Context)=read(prefs(context)).managed
    private fun effective(p:SharedPreferences):V1100Mode {
        val base=read(p)
        val remote=de.epimediahub.app.data.V2100RemoteState.current.senior
        return if(base.managed || remote==null)base else base.copy(policy=if(remote)"on" else "off")
    }
    fun enabled(context: Context) = effective(prefs(context)).enabled''')
app("ui/V1100SimplePreferences.kt",'''    fun smartEnabled(context: Context): Boolean = prefs(context).getBoolean("smart_stream", enabled(context))
    fun setSmartEnabled(context: Context, enabled: Boolean) {
        prefs(context).edit().putBoolean("smart_stream", enabled).apply()
    }''',
    '''    fun smartEnabled(context: Context): Boolean = de.epimediahub.app.data.V2100RemoteState.current.smartStream
        ?: prefs(context).getBoolean("smart_stream", enabled(context))
    fun setSmartEnabled(context: Context, enabled: Boolean) {
        val remote=de.epimediahub.app.data.V2100RemoteState.current
        if(remote.smartStream!=null || remote.technicalLock==true)return
        prefs(context).edit().putBoolean("smart_stream", enabled).apply()
    }''')
app("ui/V1100SimplePreferences.kt",'''        var active by remember(p) { mutableStateOf(smartEnabled(context)) }
        DisposableEffect(p) {
            val listener = SharedPreferences.OnSharedPreferenceChangeListener { _, _ -> active = smartEnabled(context) }
            p.registerOnSharedPreferenceChangeListener(listener)
            active = smartEnabled(context)
            onDispose { p.unregisterOnSharedPreferenceChangeListener(listener) }
        }
        return active''',
    '''        val remote by de.epimediahub.app.data.V2100RemoteState.settings.collectAsState()
        val mode=observe()
        var local by remember(p){mutableStateOf(p.getBoolean("smart_stream",false).takeIf{p.contains("smart_stream")})}
        DisposableEffect(p) {
            val listener=SharedPreferences.OnSharedPreferenceChangeListener{_,_->local=p.getBoolean("smart_stream",false).takeIf{p.contains("smart_stream")}}
            p.registerOnSharedPreferenceChangeListener(listener)
            onDispose{p.unregisterOnSharedPreferenceChangeListener(listener)}
        }
        return remote.smartStream ?: local ?: mode.enabled''')
app("ui/V1100SimplePreferences.kt",'''        if (!read(p).managed) p.edit().putBoolean("enabled", enabled).apply()''',
    '''        if (!effective(p).managed && de.epimediahub.app.data.V2100RemoteState.current.technicalLock!=true)
            p.edit().putBoolean("enabled", enabled).apply()''')
app("ui/V1100SimplePreferences.kt",'''        return mode
    }
}''','''        val remote by de.epimediahub.app.data.V2100RemoteState.settings.collectAsState()
        return if(mode.managed || remote.senior==null)mode else mode.copy(policy=if(remote.senior==true)"on" else "off")
    }
}''')
app("ui/V1102Options.kt",'''    fun enabled(c:Context,key:String)=prefs(c).getBoolean(key,defaultEnabled(key,V1100SimplePreferences.enabled(c)))
    fun set(c:Context,key:String,value:Boolean){prefs(c).edit().putBoolean(key,value).apply()}''',
    '''    fun enabled(c:Context,key:String):Boolean {
        val remote=de.epimediahub.app.data.V2100RemoteState.current
        return (if(key=="ondemand")remote.smartOnDemand else null) ?: prefs(c).getBoolean(key,defaultEnabled(key,V1100SimplePreferences.enabled(c)))
    }
    fun set(c:Context,key:String,value:Boolean){
        val remote=de.epimediahub.app.data.V2100RemoteState.current
        if(remote.technicalLock==true || (key=="ondemand" && remote.smartOnDemand!=null))return
        prefs(c).edit().putBoolean(key,value).apply()
    }''')
app("ui/V1102Options.kt",'''        return override?:defaultEnabled(key,senior)''',
    '''        val remote by de.epimediahub.app.data.V2100RemoteState.settings.collectAsState()
        return (if(key=="ondemand")remote.smartOnDemand else null) ?: override ?: defaultEnabled(key,senior)''')
app("MainViewModel.kt",'''    internal fun v2100CanSwitch(item: MediaEntry): Boolean {''',
    '''    internal fun v2100MaintenanceReady():Boolean {
        val s=_ui.value
        return s.screen==Screen.Home && s.liveBackgroundPlayer==null && !s.loading && !s.catalogRowsLoading &&
            !s.parentalChecking && s.pinPrompt==null && !s.webAdminRunning &&
            !(s.parentalSettings.lockMenu && !s.parentalMenuUnlocked) &&
            libraryLoadJob?.isActive!=true && searchJob?.isActive!=true &&
            v1100Job?.isActive!=true && v160LiveWarmJob?.isActive!=true && v1108RefreshJob?.isActive!=true &&
            !de.epimediahub.app.radio.RadioPlaybackService.activeForManagedUpdate()
    }

    /** Invalidate only regenerable metadata; never delete provider credentials,
     * favorites, VPN profiles, licenses, media, or the last good disk cache. */
    internal fun v2100ExecuteMaintenance(cmd:de.epimediahub.app.data.V2100Command):Boolean {
        if(!v2100MaintenanceReady())return false
        val s=_ui.value
        when(cmd.action){
            "restore_good" -> return de.epimediahub.app.data.V2100RemoteState.restore()
            "set_player_profile" -> return de.epimediahub.app.data.V2100RemoteState.profile(cmd.profile ?: return false)
            "refresh_playlist","refresh_epg","refresh_vod","clear_owned_cache" -> Unit
            else -> return false
        }
        val p=s.active ?: return false
        if(cmd.action=="refresh_playlist" || cmd.action=="clear_owned_cache"){
            m3uCache.keys.removeAll{it.startsWith(p.id+"|")}
            xtreamLibraryCache.keys.removeAll{it.startsWith(p.id+"|")}
            libraryCatalogCache.keys.removeAll{it.startsWith(p.id+"|")}
            v160CancelLiveIntroWarmup()
        }
        if(cmd.action=="refresh_epg" || cmd.action=="clear_owned_cache" || cmd.action=="refresh_playlist"){
            v1102EpgJob?.cancel()
            v1102RequestedKey="";v1102LastRequest=0
            v1102VerifiedGuides.clear();v1103DirectGuides.clear();v1102FallbackGuides.clear()
            v163EpgRevision++;v163EpgQueue.clear();v2004EpgQueue.clear();v2004EpgChecked.clear()
            set{it.copy(epg=emptyMap(),epgLoading=false)}
        }
        if(cmd.action=="refresh_vod" || cmd.action=="clear_owned_cache"){
            for(kind in listOf(MediaKind.MOVIE,MediaKind.SERIES)){
                val key=catalogueKey(p,kind)
                xtreamLibraryCache.keys.removeAll{it==key};libraryCatalogCache.keys.removeAll{it==key}
            }
            // Preserve disk snapshot; normal background worker will rebuild atomically.
            v1110ForcePending=true
            v1110LastKey="";v1110LastCheck=0
        }
        return true
    }

    internal fun v2100CanSwitch(item: MediaEntry): Boolean {''')
app("MainViewModel.kt",'''        if(profile !in _ui.value.playlists)return
        val app=getApplication<Application>()''',
    '''        if(profile !in _ui.value.playlists || de.epimediahub.app.data.V2100RemoteState.current.technicalLock==true)return
        val app=getApplication<Application>()''')
# show controlled smart settings, don't pretend a blocked EPG selection was saved
app("ui/Screens.kt",'''        onEpgCountry={
            epgProfile?.let{profile->''','''        onEpgCountry={
            epgProfile?.takeIf{de.epimediahub.app.data.V2100RemoteState.current.technicalLock!=true}?.let{profile->''')
app("ui/Screens.kt",'''                    "${listOf(smart,sport,ondemand).count{it}} von 3 aktiv · Einstellungen öffnen",''',
    '''                    if(de.epimediahub.app.data.V2100RemoteState.current.technicalLock==true) "Vom Support verwaltet"
                    else "${listOf(smart,sport,ondemand).count{it}} von 3 aktiv · Einstellungen öffnen",''')
# Apply player profile to future sessions only; the user can still select the other engine.
app("ui/PlayerScreen.kt",'''    var useVlc by remember(item.resumeKey, item.streamUrl) { mutableStateOf(false) }''',
    '''    val carePlayerProfile=remember(item.resumeKey,item.streamUrl){de.epimediahub.app.data.V2100RemoteState.current.playerProfile}
    var useVlc by remember(item.resumeKey, item.streamUrl) { mutableStateOf(item.kind==MediaKind.LIVE && carePlayerProfile=="compatibility") }''')
app("ui/PlayerScreen.kt",'''            exoBuilder.setLoadControl(liveLoadControl)
        }
        val exo''',
    '''            exoBuilder.setLoadControl(liveLoadControl)
        } else if(carePlayerProfile=="low_memory") {
            exoBuilder.setLoadControl(DefaultLoadControl.Builder().setBufferDurationsMs(15_000,30_000,1_500,3_000)
                .setTargetBufferBytes(16*1024*1024).build())
        }
        val exo''')
app("ui/PlayerScreen.kt",'''    LaunchedEffect(item.resumeKey) {
        val skipRepository = de.epimediahub.app.data.V116SkipRepository(v116Context)''',
    '''    val careEpiScene=remember(item.resumeKey){de.epimediahub.app.data.V2100RemoteState.current.episcene!=false}
    LaunchedEffect(item.resumeKey) {
        if(!careEpiScene)return@LaunchedEffect
        val skipRepository = de.epimediahub.app.data.V116SkipRepository(v116Context)''')
app("ui/PlayerScreen.kt",'''        if (captureRepository.canCapture(item))''','''        if (careEpiScene && captureRepository.canCapture(item))''')
app("ui/V116VodPlayer.kt",'''    val repository = remember(context.applicationContext) { V116SkipRepository(context) }''',
    '''    val repository = remember(context.applicationContext) { V116SkipRepository(context) }
    val careEpiScene=remember(item.resumeKey){V2100RemoteState.current.episcene!=false}''')
app("ui/V116VodPlayer.kt",'''{ repository.merge(item, state.durationMs, automatic + chapters, disabled) }''',
    '''{ if(careEpiScene)repository.merge(item, state.durationMs, automatic + chapters, disabled)else emptyList() }''')
app("ui/V116VodPlayer.kt",'''        automatic = emptyList(); disabled = emptySet()
        if (state.durationMs > 0)''','''        automatic = emptyList(); disabled = emptySet()
        if (careEpiScene && state.durationMs > 0)''')
app("ui/V116VodPlayer.kt",'''        skipTools = { close ->''','''        skipTools = if(careEpiScene) { close ->''')
app("ui/V116VodPlayer.kt",'''                onDismiss = close)
        }
    ) { modifier ->''','''                onDismiss = close)
        } else null
    ) { modifier ->''')
# Consent-filtered event counters, not logs or actual content identity.
app("ui/PlayerScreen.kt",'''            onError = { playbackError = it }''','''            onError = { playbackError = it;de.epimediahub.app.data.V2100Telemetry.record("playback_error","unknown") }''')
app("ui/PlayerScreen.kt",'''            override fun onPlayerError(error: PlaybackException) {
                cancelWatchdog()''',
    '''            override fun onPlayerError(error: PlaybackException) {
                val status=generateSequence<Throwable>(error){it.cause}.filterIsInstance<InvalidResponseCodeException>().firstOrNull()?.responseCode
                val category=when{
                    status==401 -> "http_auth"
                    status==403 -> "http_forbidden"
                    status!=null && status>=500 -> "http_unavailable"
                    error.errorCode in listOf(PlaybackException.ERROR_CODE_DECODING_FAILED,PlaybackException.ERROR_CODE_DECODER_INIT_FAILED,PlaybackException.ERROR_CODE_DECODING_FORMAT_UNSUPPORTED) -> "decoder"
                    else -> "unknown"
                }
                de.epimediahub.app.data.V2100Telemetry.record("playback_error",category)
                cancelWatchdog()''')
app("MainViewModel.kt",'''        v1100Commit(V1100Route(ticket,book,station,session,attempt),target,channels,profile)
        return true''',
    '''        v1100Commit(V1100Route(ticket,book,station,session,attempt),target,channels,profile)
        de.epimediahub.app.data.V2100Telemetry.record("smart_switch","none")
        return true''')
app("ui/V1100Monitor.kt",'''    private var waitingError = false''',
    '''    private var waitingError = false
    private var healthySince=0L
    private var goodRecorded=false''')
app("ui/V1100Monitor.kt",'''            session.suspend(token)
            windowMs = 0L''','''            session.suspend(token)
            healthySince=0L
            windowMs = 0L''')
app("ui/V1100Monitor.kt",'''        if (decision.next != null && vm.v1100Failover(route, decision.next)) return''',
    '''        de.epimediahub.app.data.V2100Telemetry.record("playback_error",if(decision.reason==V1100Failover.Reason.BUFFERING || decision.reason==V1100Failover.Reason.STALL) "buffering" else "unknown")
        if (decision.next != null && vm.v1100Failover(route, decision.next)) {
            de.epimediahub.app.data.V2100Telemetry.record("smart_switch","none")
            return
        }''')
app("ui/V1100Monitor.kt",'''        if (!buffering && (out > previous || audioOnly)) session.frame(token, now)
        previous = out''',
    '''        if (!buffering && (out > previous || audioOnly)) {
            session.frame(token,now)
            if(healthySince==0L)healthySince=now
            if(!goodRecorded && now-healthySince>=30000){
                goodRecorded=true
                de.epimediahub.app.data.V2100RemoteState.markGood()
            }
        } else healthySince=0L
        previous = out''')
# Only local SQLite metadata failures trigger an automatic refresh request;
# ordinary provider/network/auth failures remain under the existing scheduler.
app("MainViewModel.kt",'''                 }catch(_:Exception){
                    V1110CacheStatus.set(profile,kind,"Abruffehler · erneuter Versuch")''',
    '''                 }catch(error:Exception){
                    if(error is android.database.sqlite.SQLiteException)V2100SelfHeal.failure("refresh_vod")
                    V1110CacheStatus.set(profile,kind,"Abruffehler · erneuter Versuch")''')
print("EpiCare overlay applied; production pin:",bool(pin))
