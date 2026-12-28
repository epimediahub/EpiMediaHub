#!/usr/bin/env python3
"""Use already approved white brand artwork as the default Android/TV icon."""
from pathlib import Path
import shutil
import sys
from PIL import Image
from launcher_entry import apply as apply_launcher_alias
from tv_launcher_art import apply as apply_tv_art
project=Path(sys.argv[1])
res=project/"app/src/main/res"
approved=res/"drawable-television-nodpi/app_icon.png"
with Image.open(approved) as im:
    assert im.size==(320,320)
    assert im.mode=="RGB" and im.getpixel((0,0))==(255,255,255)
dest=res/"drawable-nodpi/epimediahub_white_launcher_v2000.png"
assert not dest.exists()
shutil.copy2(approved,dest)
# Earlier installs used @drawable/app_icon. Keep that ID valid even when
# the launcher looks it up without a television configuration.
legacy=res/"drawable-nodpi/app_icon.png"
assert legacy.is_file()
shutil.copy2(approved,legacy)
for icon in res.glob("drawable*/app_icon.*"):
    assert icon.read_bytes()==approved.read_bytes(), f"Unexpected launcher variant: {icon}"
# Keep the two previous banner names in sync as well. brand_header is
# separate and remains untouched inside the app.
old_banner=res/"drawable/tv_launcher_banner.xml"
assert old_banner.is_file() and "@drawable/brand_header" in old_banner.read_text()
for density in ("xhdpi", "xxhdpi", "xxxhdpi"):
    source=res/f"drawable-{density}/tv_white_launcher_banner.png"
    shutil.copy2(source,source.with_name("tv_launcher_banner.png"))
old_banner.unlink()
shutil.copy2(res/"drawable-xhdpi/tv_white_launcher_banner.png",res/"drawable-nodpi/tv_banner.png")
apply_tv_art(res)
manifest=project/"app/src/main/AndroidManifest.xml"
s=manifest.read_text()
old='android:icon="@drawable/app_icon"'
new='android:icon="@drawable/epimediahub_white_launcher_v2000"'
assert s.count(old)==1
s=s.replace(old,new,1)
a='            android:name=".MainActivity"\n'
assert s.count(a)==1
banner='android:banner="@drawable/tv_white_launcher_banner"'
assert s.count(banner)==1
s=s.replace(a,a+'            '+new+'\n            '+banner+'\n',1)
assert s.count(new)==2 and s.count(banner)==2
manifest.write_text(s)
apply_launcher_alias(manifest)
print("White icon and TV banner set on app and activity, including legacy icon resources.")
