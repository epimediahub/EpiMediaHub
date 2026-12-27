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
shutil.copyfile(here/"V2100CareProtocolTest.kt",test/"V2100CareProtocolTest.kt")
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
print("EpiCare overlay applied; production pin:",bool(pin))
