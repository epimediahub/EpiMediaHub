#!/usr/bin/env python3
"""Install the original, native visual EpiGuide; preserve host API and other dialogs."""
from pathlib import Path
import shutil,sys
project=Path(sys.argv[1]);here=Path(__file__).parent
root=project/'app/src/main/java/de/epimediahub/app/ui';tests=project/'app/src/test/java/de/epimediahub/app/ui'
for name in ('V2006GuideContent.kt','V2006VisualGuide.kt'):shutil.copy2(here/name,root/name)
shutil.copy2(here/'V2006GuideContentTest.kt',tests/'V2006GuideContentTest.kt')
p=root/'V1102Ui.kt';s=p.read_text();start='private data class GuidePage(val title:String,val body:String)';assert s.count(start)==1
assert s[s.index(start):].strip().endswith('}')
p.write_text(s[:s.index(start)]+'''@Composable internal fun V1102GuideHost(eligible:Boolean,senior:Boolean,accent:Color){
    V2006VisualGuideHost(eligible,senior,accent)
}
''')
p=root/'Screens.kt';s=p.read_text();old='FocusCard("EpiGuide","Kurzanleitung und Bedienung"';assert s.count(old)==1;p.write_text(s.replace(old,'FocusCard("EpiGuide","Interaktive Anleitung · Bedienung und Funktionen"',1))
print('Native visual EpiGuide: 12 feature chapters, practice simulations, topic navigation and responsive normal/senior layout')
