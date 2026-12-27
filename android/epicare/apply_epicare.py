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
for name in ("V2100CareProtocol.kt","V2100CareClient.kt","V2100CareQueue.kt"):
    shutil.copyfile(here/name,main/"data"/name)
shutil.copyfile(here/"V2100CareUi.kt",main/"ui"/"V2100CareUi.kt")
test=root/"app/src/test/java/de/epimediahub/app/data"
test.mkdir(parents=True,exist_ok=True)
for name in ("V2100CareProtocolTest.kt","V2100CareQueueTest.kt"):
    shutil.copyfile(here/name,test/name)
app("EpiMediaHubApp.kt",
    'MaterialTheme(colorScheme = scheme, shapes = shapes) {\n        if (!dashboardPaired)',
    '''MaterialTheme(colorScheme = scheme, shapes = shapes) {
      V2100CareHost(active=foreground && dashboardPaired && v120LicenseState.allowsUse && !showIntro,
          allowed=dashboardPaired && v120LicenseState.allowsUse && !showIntro && !kidsSessionActive &&
              u.pinPrompt==null && !u.parentalChecking && !showExitDialog && updateInfo==null && updateError==null &&
              !(u.parentalSettings.lockMenu && !u.parentalMenuUnlocked),
          isTv=isTv, senior=simple, playback=u.screen is Screen.Player || u.liveBackgroundPlayer!=null, accent=accent) {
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
    '''        val care=LocalV2100Care.current.report
        Row(Modifier.fillMaxWidth().height(52.dp),horizontalArrangement=Arrangement.spacedBy(11.dp)) {
            V1103HomeTile("Zuletzt angesehen","",Modifier.weight(1f).fillMaxHeight().then(target(4)),glyph="↺",onClick={last=4;onContinue()})
            if(care!=null) V1103HomeTile(v2100HelpLabel(),"",Modifier.weight(1f).fillMaxHeight(),glyph="?",onClick=care)
        }''')
app("ui/V149QuickMenu.kt",'''    val actionFocus = remember { List(4) { FocusRequester() } }''',
    '''    val care=LocalV2100Care.current.report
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
    '''        val count=if(LocalV2100Care.current.report!=null)5 else 4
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
    '''    val care=LocalV2100Care.current.report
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
for name in ("V2100ManualStream.kt","V2100Banner.kt"):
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
print("EpiCare overlay applied; production pin:",bool(pin))
