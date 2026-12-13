#!/usr/bin/env python3
"""Android 1.0.95: TV VOD readability and delayed, single-player trailer preview."""
import os
import re
import shutil
from pathlib import Path

root = Path(os.environ["PROJECT_ROOT"])
here = Path(__file__).resolve().parent
java = root / "app/src/main/java/de/epimediahub/app"
tests = root / "app/src/test/java/de/epimediahub/app/ui"

def once(s, old, new):
    if s.count(old) != 1:
        raise SystemExit(f"v195 expected one anchor: {old[:120]!r}; found {s.count(old)}")
    return s.replace(old, new, 1)

def function(s, signature, transform):
    if signature not in s:
        print(f"v195 missing function: {signature}; available declarations:", flush=True)
        print("\n".join(line for line in s.splitlines() if re.search(r"\bfun\s+", line)), flush=True)
        raise SystemExit(f"v195 missing function: {signature}")
    start = s.index(signature)
    closing = re.search(r"^}\s*$", s[start:], re.M)
    if closing is None:
        raise SystemExit(f"v195 function end missing: {signature}")
    end = start + closing.start() + 1
    try:
        replacement = transform(s[start:end])
    except (SystemExit, ValueError):
        print(f"v195 source diagnostic: {signature}", flush=True)
        print(s[start:end], flush=True)
        raise
    return s[:start] + replacement + s[end:]

def screen(s):
    anchor = "    BackHandler { vm.back() }"
    locals = '''    val v195Preferences = v195RememberLibraryPreferences()
    var v195OptionsOpen by remember { mutableStateOf(false) }
    var v195Focused by remember(kind, u.active?.id) { mutableStateOf<MediaEntry?>(null) }
    var v195Owner by remember(kind, u.active?.id) { mutableStateOf<Any?>(null) }
    val v195ReportFocus: (Any, MediaEntry, Boolean) -> Unit = { owner, item, gained ->
        if (isTv && gained) {
            v195Owner = owner
            v195Focused = item
        } else if (v195Owner === owner) {
            v195Owner = null
            v195Focused = null
        }
    }
'''
    s = once(s, anchor, locals + anchor)
    # Both shelf/category offsets must exclude the former scrolling hero on TV.
    old_offset = "(if (hero != null) 1 else 0)"
    if s.count(old_offset) not in (1, 2):
        raise SystemExit(f"v195 unexpected hero offset count: {s.count(old_offset)}")
    s = s.replace(old_offset, "(if (!isTv && hero != null) 1 else 0)")
    s = once(s, "                    hero?.let { featured ->", "                    if (!isTv) hero?.let { featured ->")
    s = once(s, "    Column(Modifier.fillMaxSize()) {", '''    CompositionLocalProvider(
        LocalV195PosterFocus provides v195ReportFocus,
        LocalV195PosterSize provides v195Preferences.value.size
    ) {
    Column(Modifier.fillMaxSize()) {''')
    s = once(s, '''                LazyColumn(
                    modifier = Modifier.weight(1f).fillMaxHeight(),''', '''                Column(Modifier.weight(1f).fillMaxHeight()) {
                if (isTv) {
                    V195LibraryPreview(vm, if (v195OptionsOpen) null else v195Focused,
                        hero, accent, v195Preferences.value)
                }
                LazyColumn(
                    modifier = Modifier.weight(1f).fillMaxWidth(),''')
    action = '''                            V060Action("Suchen", Icons.Default.Search, accent) { vm.openKindSearch(kind) }'''
    s = once(s, action, action + '''
                            TextButton(onClick = { v195OptionsOpen = true }) {
                                Text("Darstellung & Trailer", color = Color.White, fontSize = if (isTv) 16.sp else 13.sp, fontWeight = FontWeight.Bold)
                            }''')
    # Preserve the existing rail, lazy-list memory, category ordering and all click handlers.
    end = s.rfind("\n}")
    if end < 0:
        raise SystemExit("v195 cinematic screen end missing")
    # Close the new Column immediately after the LazyColumn.
    tail = s[:end]
    pos = tail.rfind("\n                }")
    if pos < 0:
        raise SystemExit("v195 cinematic lazy list end missing")
    pos += len("\n                }")
    s = s[:pos] + "\n                }" + s[pos:]
    end = s.rfind("\n}")
    s = s[:end] + '''
    if (v195OptionsOpen) {
        V195LibraryOptions(v195Preferences.value, { v195Preferences.update(it) }, { v195OptionsOpen = false })
    }
    }''' + s[end:]
    return s

def poster(s):
    s = once(s, "    var focused by remember { mutableStateOf(false) }", '''    var focused by remember { mutableStateOf(false) }
    val v195Size = LocalV195PosterSize.current
    val v195Token = remember { Any() }
    val v195Focus by rememberUpdatedState(LocalV195PosterFocus.current)
    DisposableEffect(v195Token, item.resumeKey) {
        onDispose { v195Focus(v195Token, item, false) }
    }''')
    s = once(s, ".onFocusChanged { focused = it.isFocused }", ".onFocusChanged { focused = it.isFocused; v195Focus(v195Token, item, focused) }")
    s = once(s, "val width = if (isTv) 172.dp else 126.dp", "val width = if (isTv) listOf(172.dp, 214.dp, 250.dp)[v195Size] else 126.dp")
    s = once(s, "val height = if (isTv) 250.dp else 190.dp", "val height = if (isTv) listOf(250.dp, 278.dp, 318.dp)[v195Size] else 190.dp")
    # v127 uses a draw-phase stroke instead of a separate border animation.
    s = once(s, "val line = (1f + progress).dp.toPx()", "val line = (1f + 2f * progress).dp.toPx()")
    s = once(s, "fontSize = if (isTv) 14.sp else 12.sp, lineHeight = if (isTv) 17.sp else 15.sp",
             "fontSize = if (isTv) listOf(14.sp, 18.sp, 21.sp)[v195Size] else 12.sp, lineHeight = if (isTv) listOf(18.sp, 22.sp, 25.sp)[v195Size] else 15.sp")
    s = once(s, "Column(Modifier.align(Alignment.BottomStart).padding(10.dp))",
             "Column(Modifier.align(Alignment.BottomStart).fillMaxWidth().background(Color(0xEE080B10)).padding(10.dp))")
    s = s.replace("fontSize = if (isTv) 11.sp else 9.sp", "fontSize = if (isTv) 14.sp else 9.sp")
    return s

hub = java / "ui/V060CinematicHub.kt"
source = hub.read_text()
source = function(source, "fun V060CinematicHubScreen(", screen)
source = function(source, "internal fun V060Poster(", poster)
source = function(source, "private fun V060PosterRow(", lambda s: once(s, "fontSize = if (isTv) 20.sp else 16.sp", "fontSize = if (isTv) 24.sp else 16.sp"))
source = source.replace("GridCells.Adaptive(if (isTv) 170.dp else 124.dp)", "GridCells.Adaptive(if (isTv) 214.dp else 124.dp)")
hub.write_text(source)
# Since v127 the VOD rail is in its own shared file. Only edit the VOD function.
rail = java / "ui/V127CategoryRows.kt"
rail.write_text(function(rail.read_text(), "internal fun V071CategoryRailItem(",
    lambda s: once(s, "fontSize = 13.sp", "fontSize = 17.sp")))
detail = java / "ui/V114DetailLayout.kt"
s = detail.read_text()
s = once(s, "fontSize = if (isTv) 28.sp else 22.sp", "fontSize = if (isTv) 32.sp else 22.sp")
s = once(s, "fontSize = if (isTv) 15.sp else 12.sp", "fontSize = if (isTv) 18.sp else 12.sp")
detail.write_text(s)
shutil.copyfile(here / "V195LibraryPreview.kt", java / "ui/V195LibraryPreview.kt")
tests.mkdir(parents=True, exist_ok=True)
shutil.copyfile(here / "V195TrailerIdTest.kt", tests / "V195TrailerIdTest.kt")
gradle = root / "app/build.gradle.kts"
s = gradle.read_text()
s = once(s, "versionCode = 1094", "versionCode = 1095")
s = once(s, 'versionName = "1.0.94"', 'versionName = "1.0.95"')
gradle.write_text(s)
print("Android 1.0.95: TV catalogue layout, persistent options and single delayed trailer preview")
