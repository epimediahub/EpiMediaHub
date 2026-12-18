#!/usr/bin/env python3
"""1.1.1 overlay, applied only after the verified 1.1.0 source."""
import os, re, shutil
from pathlib import Path
here = Path(__file__).resolve().parent
root = Path(os.environ["PROJECT_ROOT"])
java = root / "app/src/main/java/de/epimediahub/app"
def once(s, old, new):
    assert s.count(old) == 1, (old[:120], s.count(old))
    return s.replace(old, new, 1)
def edit(path, transform):
    p = java / path
    p.write_text(transform(p.read_text()))
def model(s):
    s = once(s, "    private var v1100Lineup: V1100Lineup? = null", """    private var v1100Lineup: V1100Lineup? = null
    private var v1101Book: V1100Lineup? = null
    private var v1101Channels: List<MediaEntry>? = null

    // In normal mode retain the original list and cursor. Only the player session is grouped.
    private fun v1101Tune(item: MediaEntry, channels: List<MediaEntry>) {
        val profile = _ui.value.active?.id.orEmpty()
        if ((!V1100SimplePreferences.enabled(getApplication<Application>()) && !V1100SimplePreferences.smartEnabled(getApplication<Application>())) ||
            profile.isBlank() || item.sourceProfileId.ifBlank { profile } != profile) {
            v1100Manual(item, channels)
            return
        }
        fun open(book: V1100Lineup) {
            val station = book.stations.getOrNull(book.position(item.id))
            if (station == null) v1100Manual(item, channels)
            else if (V1100SimplePreferences.enabled(getApplication<Application>())) v1100Open(book, station)
            else v1100Manual(item, channels, book, station)
        }
        val cached = v1101Book
        if (v1101Channels === channels && cached != null && cached.profile == profile) {
            open(cached)
            return
        }
        v1100Job?.cancel()
        v1100Priority.manual(item.resumeKey)
        v1100Cursor = item
        v1100Job = viewModelScope.launch {
            val book = withContext(Dispatchers.Default) { V1100Lineup(channels, profile) }
            if (_ui.value.active?.id != profile) return@launch
            v1101Book = book
            v1101Channels = channels
            open(book)
        }
    }""")
    s = once(s, "        v1100Lineup = null\n        v1100Cursor = null", "        v1100Lineup = null\n        v1101Book = null\n        v1101Channels = null\n        v1100Cursor = null")
    s = once(s, "        v1100Lineup = book", "        v1100Lineup = book.takeIf { V1100SimplePreferences.enabled(getApplication<Application>()) }")
    s = once(s, "val session = station?.takeIf { it.streams.size > 1 }", "val session = station?.takeIf { V1100SimplePreferences.smartEnabled(getApplication<Application>()) && it.streams.size > 1 }")
    s = once(s, "V1100StreamSession(it.key, it.streams.map { entry -> entry.id }, System::currentTimeMillis,", """val current = V163Epg.current(state.epg[item.id].orEmpty(), System.currentTimeMillis() / 1000L)
            val category = state.categories.firstOrNull { c -> c.id == item.categoryId }?.name.orEmpty()
            val sports = V188SportContext.confidence(item.name, category, current?.title.orEmpty(), current?.description.orEmpty()) !=
                V188SportContext.Confidence.NONE
            V188VerifiedFps.initialize(getApplication<Application>())
            // Health ranking still wins. A measured 50-fps sports stream breaks equal-health ties.
            val preferred = it.streams.sortedWith(compareByDescending<MediaEntry> { entry ->
                sports && V188VerifiedFps.rememberedRate(profile.id, entry.categoryId, entry.id) == 50
            }.thenByDescending { entry -> entry.id == item.id })
            V1100StreamSession(it.key, preferred.map { entry -> entry.id }, System::currentTimeMillis,""")
    s = once(s, "        v1100Commit(V1100Route(ticket, book, station, route.session, next), item, book.channels, profile)", """        val channels = (_ui.value.screen as? Screen.Player)?.episodeList ?: return false
        v1100Commit(V1100Route(ticket, book, station, route.session, next), item, channels, profile)""")
    s = once(s, "            v1100Manual(channel, channels)\n            break", "            v1101Tune(channel, channels)\n            break")
    start = s.index("            if (V1100SimplePreferences.enabled(getApplication<Application>()) &&")
    end = s.index("            return\n", start)
    s = s[:start] + "            v1101Tune(item, channels)\n" + s[end:]
    s = once(s, "        else v1100Manual(item, channelList)\n", "        else v1101Tune(item, channelList)\n")
    return s
edit("MainViewModel.kt", model)
def player(s):
    s = once(s, "if (controls && !covered && route?.station != null)", "if (controls && !covered && route?.station != null && V1100SimplePreferences.observe().enabled)")
    s = once(s, "if (controls && !covered && station != null)", "if (controls && !covered && station != null && V1100SimplePreferences.observe().enabled)")
    s = once(s, "{ switchLiveBy(1) }, { vm.openLiveChannels(item, channelList) })", "{ switchLiveBy(1) }, { vm.openLiveChannels(item, channelList) }, item, u.epg[item.id].orEmpty())")
    s = once(s, "{ switchLiveBy(1) }, { vm.openLiveChannels(item, episodeList) })", "{ switchLiveBy(1) }, { vm.openLiveChannels(item, episodeList) }, item, u.epg[item.id].orEmpty())")
    return s
edit("ui/PlayerScreen.kt", player)
def settings(s):
    a = s.index("fun SettingsScreen(")
    b = s.index("\n}", a)
    part = s[a:b]
    part = once(part, "    val mode = V1100SimplePreferences.observe()", "    val mode = V1100SimplePreferences.observe()\n    val smart = V1100SimplePreferences.observeSmart()")
    part = once(part, 'val memoryKey = "settings-1.1"', 'val memoryKey = "settings-1.1.1"')
    part = once(part, "List(10) { FocusRequester() }", "List(11) { FocusRequester() }")
    part = once(part, "coerceIn(0, 9)", "coerceIn(0, 10)")
    part = re.sub(r"rememberedModifier\(([1-9])\)", lambda m: "rememberedModifier(" + str(int(m[1])+1) + ")", part)
    anchor = '            item {\n                FocusCard(\n                    "Skin / Design",'
    part = once(part, anchor, '''            item {
                FocusCard(
                    "EpiSmartStream · " + if (smart) "Ein" else "Aus",
                    "Automatisch auf stabilere Streams desselben Senders wechseln",
                    R.drawable.icon_live, accent = accent, modifier = rememberedModifier(1),
                    onClick = { V1100SimplePreferences.setSmartEnabled(modeContext, !smart) }
                )
            }
''' + anchor)
    return s[:a]+part+s[b:]
edit("ui/Screens.kt", settings)
def app(s):
    s = once(s, "-> V060CinematicHubScreen(vm, s.kind, accent, isTv);", "-> V1101VodSkin(simple) { V060CinematicHubScreen(vm, s.kind, if (simple) V1100OutlineColor() else accent, isTv) };")
    for screen in ("Items", "Episodes", "Details"):
        pattern = r"(?m)^([ \t]*is Screen\." + screen + r" -> )([^\n]*\(vm, [^\n]+)$"
        s, n = re.subn(pattern, lambda m: m[1]+"V1101VodSkin(simple) { "+m[2].replace(", accent,", ", if (simple) V1100OutlineColor() else accent,")+" }", s)
        assert n == 1, (screen,n)
    return s
# Root app imports ui.*; use an ordinary Color helper rather than adding imports to generated source.
edit("EpiMediaHubApp.kt", app)
def hub(s):
    s = once(s, "    Column(Modifier.fillMaxSize().v198TrailerShortcut", "    Column(Modifier.fillMaxSize().background(if (LocalV1101SeniorSkin.current) V1100Bg else Color.Transparent).v198TrailerShortcut")
    s = once(s, "LocalV195PosterSize provides v195Preferences.value.size", "LocalV195PosterSize provides (if (LocalV1101SeniorSkin.current) maxOf(1, v195Preferences.value.size) else v195Preferences.value.size)")
    s = once(s, "if (isTv) Modifier.background(Color(0xE6080B10)) else Modifier", "if (isTv) Modifier.background(if (LocalV1101SeniorSkin.current) V1100Bg else Color(0xE6080B10)) else Modifier")
    return s
edit("ui/V060CinematicHub.kt", hub)
def details(s):
    s = once(s, ".background(Color(0xFC0C131D), RoundedCornerShape(18.dp))", ".background(if (LocalV1101SeniorSkin.current) V1100TileBg else Color(0xFC0C131D), RoundedCornerShape(18.dp))")
    s = once(s, "modifier.background(Color(0xFF111E2E), RoundedCornerShape(12.dp))", "modifier.background(if (LocalV1101SeniorSkin.current) V1100Bg else Color(0xFF111E2E), RoundedCornerShape(12.dp))")
    return s
edit("ui/V114DetailLayout.kt", details)
shutil.copy2(here / "V195LibraryPreview.kt", java / "ui/V195LibraryPreview.kt")
gradle = root / "app/build.gradle.kts"
s = once(gradle.read_text(), "versionCode = 1100", "versionCode = 1101")
gradle.write_text(once(s, 'versionName = "1.1.0"', 'versionName = "1.1.1"'))
print("1.1.1 overlay applied: senior layout, independent SmartStream and trailer visual gate")
