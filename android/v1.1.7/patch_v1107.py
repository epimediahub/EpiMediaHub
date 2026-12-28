#!/usr/bin/env python3
"""1.1.7: CRT audio, readable updater and one Smart Features submenu."""
import os, re, shutil
from pathlib import Path
p=Path(os.environ["PROJECT_ROOT"])/"app/build.gradle.kts"
s=p.read_text()
for old,new in (("versionCode = 1106","versionCode = 1107"),('versionName = "1.1.6"','versionName = "1.1.7"')):
    if s.count(old)!=1: raise SystemExit("Unexpected version anchor: "+old)
    s=s.replace(old,new,1)
p.write_text(s)

root=Path(os.environ["PROJECT_ROOT"])
here=Path(__file__).resolve().parent
ui=root/"app/src/main/java/de/epimediahub/app/ui"
def once(s,a,b):
    if s.count(a)!=1: raise SystemExit("1.1.7 UI anchor drift: "+repr(a[:100])+" count="+str(s.count(a)))
    return s.replace(a,b,1)
p=ui/"Screens.kt"
s=p.read_text()
a=s.index("fun SettingsScreen(")
b=s.index("\n}",a)
part=s[a:b]
part=once(part,'    val demandDiagnostics=V1104DemandDiagnostics.summary()','    var smartMenu by remember { mutableStateOf(false) }')
part=once(part,'val memoryKey = "settings-1.1.2"','val memoryKey = "settings-1.1.7"')
part=once(part,'List(14) { FocusRequester() }','List(12) { FocusRequester() }')
part=once(part,'coerceIn(0, 13)','coerceIn(0, 11)')
start=part.index('            item {\n                FocusCard(\n                    "EpiSmartStream')
end=part.index('            item {\n                FocusCard("EpiGuide"',start)
part=part[:start]+'''            item {
                FocusCard(
                    "EpiMediaHub Smart-Funktionen",
                    "${listOf(smart,sport,ondemand).count{it}} von 3 aktiv · Einstellungen öffnen",
                    R.drawable.icon_settings, accent = accent,
                    modifier = rememberedModifier(1),
                    onClick = { smartMenu = true }
                )
            }
'''+part[end:]
part=re.sub(r"rememberedModifier\((1[0-3]|[4-9])\)",lambda m:"rememberedModifier("+str(int(m[1])-2)+")",part)
part=once(part,'    BackHandler { vm.back() }','''    BackHandler { vm.back() }
    if (smartMenu) V1107SmartFunctionsDialog(
        smart = smart, sport = sport, demand = ondemand,
        onStream = { V1100SimplePreferences.setSmartEnabled(modeContext,!smart) },
        onSport = { V1102Options.set(modeContext,"sport",!sport) },
        onDemand = { V1102Options.set(modeContext,"ondemand",!ondemand) },
        onClose = { smartMenu = false }
    )''')
# Keep the existing theme visible, but add a dark backing only to settings.
# Explicitly qualify the extension import if not already imported.
if "Column(Modifier.fillMaxSize())" in part:
    part=once(part,"Column(Modifier.fillMaxSize())","Column(Modifier.fillMaxSize().background(Color(0xB30B1421)))")
    if "import androidx.compose.foundation.background" not in s and "import androidx.compose.foundation.*" not in s:
        s=s.replace("import ", "import androidx.compose.foundation.background\nimport ",1)
        a=s.index("fun SettingsScreen(");b=s.index("\n}",a)
s=s[:a]+part+s[b:]
p.write_text(s)
shutil.copy2(here/"V1107SmartFunctionsDialog.kt",ui)
# Updater: replace the translucent panel and explicitly choose text colors;
# the same updater state, button handlers, version checking and download logic remain.
p=ui/"UpdateScreen.kt";s=p.read_text()
s=once(s,'Text("EpiMediaHub aktualisieren",','Text("EpiMediaHub aktualisieren", color = Color.White,')
s=once(s,'GlassPanel(Modifier.fillMaxWidth().widthIn(max = 900.dp)) {',
    'Surface(modifier = Modifier.fillMaxWidth().widthIn(max = 900.dp), color = Color(0xF20B1421), contentColor = Color.White, shape = MaterialTheme.shapes.large) {')
s=s.replace("ButtonDefaults.buttonColors(containerColor = accent)",
    "ButtonDefaults.buttonColors(containerColor = Color(0xFF17466D), contentColor = Color.White, disabledContainerColor = Color(0xFF303E4C), disabledContentColor = Color(0xFFDCE4EC))")
s=s.replace('Text("Version ${info.version} verfügbar", color = accent,','Text("Version ${info.version} verfügbar", color = Color.White,')
s=s.replace("color = Color.White.copy(.5f)","color = Color(0xFFD1DCE8)")
p.write_text(s)
print("1.1.7: smart settings submenu, separate senior mode, readable updater")
