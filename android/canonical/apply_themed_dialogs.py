#!/usr/bin/env python3
"""Skin-aware exit dialog and EpiGuide. Preserve guide data and lifecycle."""
from pathlib import Path
import shutil
import sys
project=Path(sys.argv[1])
root=project/"app/src/main/java/de/epimediahub/app"
def once(s,a,b):
    if s.count(a)!=1: raise SystemExit(f"Dialog anchor {a[:90]!r}: {s.count(a)}")
    return s.replace(a,b,1)
p=root/"EpiMediaHubApp.kt"
s=p.read_text()
s=once(s,"u.screen==Screen.AddPlaylist || u.screen==Screen.WebAdmin) && u.pinPrompt==null && !u.parentalChecking,simple)",
    "u.screen==Screen.AddPlaylist || u.screen==Screen.WebAdmin) && u.pinPrompt==null && !u.parentalChecking && !showExitDialog && updateInfo==null && updateError==null,simple,accent)")
a=s.index("        if (showExitDialog) {")
# Exit dialog is the last block in the root composable.
old=s[a:]
assert old.rstrip().endswith("}\n    }\n}")
assert old.count("vm.stopWebAdmin()")==1
assert old.count("AppUpdateManager.cancelScheduled(context.applicationContext)")==1
assert old.count("de.epimediahub.app.radio.RadioPlaybackService.stopForExit()")==1
assert old.count("(context as? Activity)?.finishAndRemoveTask()")==1
s=s[:a]+'''        if (showExitDialog) {
            V2000ExitDialog(simple,accent,onDismiss={showExitDialog=false},onExit={
                showExitDialog=false
                vm.stopWebAdmin()
                AppUpdateManager.cancelScheduled(context.applicationContext)
                de.epimediahub.app.radio.RadioPlaybackService.stopForExit()
                (context as? Activity)?.finishAndRemoveTask()
            })
        }
    }
}
'''
p.write_text(s)
p=root/"ui/V1102Ui.kt"
s=p.read_text()
s=once(s,"V1102GuideHost(eligible:Boolean,senior:Boolean){","V1102GuideHost(eligible:Boolean,senior:Boolean,accent:Color){")
a=s.index("    Dialog(onDismissRequest={finish()},properties=DialogProperties(usePlatformDefaultWidth=false)){",s.index("V1102GuideHost("))
assert s[a:].rstrip().endswith("}")
s=s[:a]+'''    val wide=LocalConfiguration.current.screenWidthDp>=600
    val ink=if(senior)V1100OutlineColor() else androidx.compose.ui.graphics.lerp(accent,Color.White,.45f)
    V2000DialogFrame(senior,accent,"epiguide","EpiGuide · "+(page+1)+" / "+pages.size,{finish()}){
        LinearProgressIndicator(progress=(page+1).toFloat()/pages.size,
            modifier=Modifier.fillMaxWidth().height(if(senior)8.dp else 5.dp),
            color=ink,trackColor=Color(0xFF33445A))
        V2000DialogTitle(pages[page].title,senior)
        V2000DialogBody(pages[page].body,senior)
        V2000DialogAction(if(page==pages.lastIndex)"Los geht’s" else "Weiter",senior,accent,true,
            Modifier.fillMaxWidth().focusRequester(first).testTag("guide-next")){
            if(page==pages.lastIndex)finish() else page++
        }
        if(wide && !senior){
            Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(10.dp)){
                if(page>0)V2000DialogAction("Zurück",senior,accent,false,Modifier.weight(1f).testTag("guide-back")){page--}
                V2000DialogAction("Überspringen",senior,accent,false,Modifier.weight(1f).testTag("guide-skip")){finish()}
            }
        }else{
            if(page>0)V2000DialogAction("Zurück",senior,accent,false,Modifier.fillMaxWidth().testTag("guide-back")){page--}
            V2000DialogAction("Überspringen",senior,accent,false,Modifier.fillMaxWidth().testTag("guide-skip")){finish()}
        }
        LaunchedEffect(Unit){delay(100L);runCatching{first.requestFocus()}}
    }
}
'''
p.write_text(s)
shutil.copy2(Path(__file__).with_name("V2000ThemedDialogs.kt"),root/"ui")
print("2.0 mode-aware guide and exit dialog installed; exit actions preserved.")
