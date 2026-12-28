#!/usr/bin/env python3
"""Install the approved native TV episode layouts and persistent completion markers."""
from pathlib import Path
import shutil, sys
project = Path(sys.argv[1])
root = project / "app/src/main/java/de/epimediahub/app"
tests = project / "app/src/test/java/de/epimediahub/app/ui"
here = Path(__file__).parent

def edit(p, old, new):
    s=p.read_text()
    assert s.count(old)==1, f"Unexpected series overlay anchor: {p.name}: {old[:80]}"
    p.write_text(s.replace(old,new,1))

# Preserve the existing screen host, skin wrapper, active accent, and navigation.
app=root/"EpiMediaHubApp.kt"
edit(app, "EpisodesScreen(vm, s.series, if (simple) V1100OutlineColor() else accent, isTv)",
     "V2003SeriesScreen(vm, s.series, if (simple) V1100OutlineColor() else accent, isTv, simple)")
# Keep old history semantics; newly completed episodes can now be distinguished
# from previously launched episodes. No change to resume threshold or saved URLs.
prefs=root/"data/PrefsRepository.kt"
edit(prefs, '    fun getResume(key:String)=p.getLong("resume_$key",0L)',
     '    fun getResume(key:String)=p.getLong("resume_$key",0L)\n\n    fun v2003EpisodeCompleted(item: MediaEntry): Boolean = item.kind == MediaKind.EPISODE &&\n        p.getBoolean("v2003_episode_completed_${item.resumeKey}", false)')
edit(prefs, '        val done=duration>0 && safe >= (duration*.93).toLong()',
     '        val done=duration>0 && safe >= (duration*.93).toLong()\n        if (done && item.kind == MediaKind.EPISODE && !v2003EpisodeCompleted(item))\n            p.edit().putBoolean("v2003_episode_completed_${item.resumeKey}", true).apply()')
edit(prefs, '        p.all.keys.filter { it.startsWith("resume_${profileId}:") }.forEach { edit.remove(it) }',
     '        p.all.keys.filter { it.startsWith("resume_${profileId}:") || it.startsWith("v2003_episode_completed_${profileId}:") }.forEach { edit.remove(it) }')
vm=root/"MainViewModel.kt"
edit(vm, '    fun resume(item: MediaEntry) = prefs.getResume(item.resumeKey)',
     '    fun resume(item: MediaEntry) = prefs.getResume(item.resumeKey)\n\n    fun v2003EpisodeCompleted(item: MediaEntry) = prefs.v2003EpisodeCompleted(item)')
for name in ("V2003SeriesPolicy.kt", "V2003SeriesBrowser.kt"):
    dest=root/"ui"/name; assert not dest.exists(); shutil.copy2(here/name,dest)
for name in ("V2003SeriesPolicyTest.kt", "V2003SeriesBrowserUiTest.kt", "V2003EpisodeCompletionTest.kt"):
    dest=tests/name; assert not dest.exists(); shutil.copy2(here/name,dest)
print("2.0.3 skin-aware series browser applied: standard grid + senior rail/list, history, tests")
