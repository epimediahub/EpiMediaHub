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
shutil.copy2(here/"V1105SmartStreamTest.kt",root/"app/src/test/java/de/epimediahub/app/ui")
p=root/"app/build.gradle.kts";s=p.read_text()
s=once(s,"versionCode = 1104","versionCode = 1105")
s=once(s,'versionName = "1.1.4"','versionName = "1.1.5"')
p.write_text(s)
print("1.1.5: common SmartStream lineup, normal browser grouping, full backup variants, FPS learning")
