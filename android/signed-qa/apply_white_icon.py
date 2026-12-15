#!/usr/bin/env python3
"""Use already approved white brand artwork as the default Android/TV icon."""
from pathlib import Path
import shutil
import sys
from PIL import Image
project=Path(sys.argv[1])
res=project/"app/src/main/res"
approved=res/"drawable-television-nodpi/app_icon.png"
with Image.open(approved) as im:
    assert im.size==(320,320)
    assert im.convert("RGB").getpixel((0,0))==(255,255,255)
dest=res/"drawable-nodpi/epimediahub_white_launcher_v2000.png"
assert not dest.exists()
shutil.copy2(approved,dest)
manifest=project/"app/src/main/AndroidManifest.xml"
s=manifest.read_text()
old='android:icon="@drawable/app_icon"'
new='android:icon="@drawable/epimediahub_white_launcher_v2000"'
assert s.count(old)==1
s=s.replace(old,new,1)
a='            android:name=".MainActivity"\n'
assert s.count(a)==1
s=s.replace(a,a+'            '+new+'\n',1)
assert 'android:banner="@drawable/tv_white_launcher_banner"' in s
manifest.write_text(s)
print("White icon is explicit for both the application and launcher activity; original branding and TV banner retained.")
