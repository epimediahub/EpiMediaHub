#!/usr/bin/env python3
"""Assert packaged default launcher icon pixels, not just asset presence."""
import argparse,io,re,subprocess,zipfile
from pathlib import Path
from PIL import Image,ImageChops
p=argparse.ArgumentParser()
p.add_argument("--aapt",required=True)
p.add_argument("--reference",required=True,type=Path)
p.add_argument("--apks",required=True,type=Path)
a=p.parse_args()
with Image.open(a.reference) as im: expected=im.convert("RGB")
assert expected.size==(320,320) and expected.getpixel((0,0))==(255,255,255)
apks=sorted(a.apks.glob("*.apk"))
assert len(apks)==3
for apk in apks:
    badging=subprocess.check_output([a.aapt,"dump","badging",str(apk)],text=True)
    match=re.search(r"^application:.*?\bicon='([^']+)'",badging,re.M)
    assert match, f"Application icon not reported: {apk.name}"
    paths={match.group(1)}
    paths.update(re.findall(r"^application-icon-\d+:'([^']+)'",badging,re.M))
    with zipfile.ZipFile(apk) as z:
        for path in paths:
            with Image.open(io.BytesIO(z.read(path))) as im:
                got=im.convert("RGB")
                assert got.size==expected.size and ImageChops.difference(got,expected).getbbox() is None, (apk.name,path)
    print(apk.name,"default launcher icon pixel-verified",flush=True)
