#!/usr/bin/env python3
"""Assert packaged default launcher icon pixels, not just asset presence."""
import argparse,hashlib,importlib,io,re,subprocess,zipfile
from pathlib import Path
from PIL import Image,ImageChops
from launcher_entry import verify as verify_launcher_alias
from launcher_assets import verify as verify_launcher_assets
# Hash the decoded pixels of the retired 128px icon, independent of AAPT file names.
OLD_ICON_RGBA = "761cc27066fcdd59cb5e5f1afe0ddcc9b51cedee054959946291b171ca4f388e"

def reject_old_icon(archive):
    for entry in archive.namelist():
        if not entry.startswith("res/") or not entry.endswith((".png", ".webp")):
            continue
        with archive.open(entry) as stream, Image.open(stream) as im:
            if im.size == (128, 128):
                digest = hashlib.sha256(im.convert("RGBA").tobytes()).hexdigest()
                assert digest != OLD_ICON_RGBA, f"Retired transparent launcher icon in {entry}"

p=argparse.ArgumentParser()
p.add_argument("--aapt",required=True)
p.add_argument("--reference",required=True,type=Path)
p.add_argument("--apks",required=True,type=Path)
p.add_argument("--contract", choices=("verify_candidate", "verify_candidate_v2005", "verify_candidate_v2100", "verify_candidate_v2105"), default="verify_candidate", help="Pinned APK identity validator for this release")
a=p.parse_args()
contract=importlib.import_module(a.contract)
identity=(contract.PACKAGE,contract.CODE,contract.VERSION)
print("Launcher identity verification:",identity,flush=True)
with Image.open(a.reference) as im: expected=im.convert("RGB")
assert expected.size==(320,320) and expected.getpixel((0,0))==(255,255,255)
tv_ref=a.reference.parent/"tv_banner.png"
tv_square_ref=a.reference.parent.parent/"drawable-television-nodpi"/a.reference.name
with Image.open(tv_square_ref) as im: tv_square=im.convert("RGB")
assert tv_square.size==(640,640) and tv_square.getpixel((0,0))==(255,255,255)
with Image.open(tv_ref) as im: tv=im.convert("RGB")
assert tv.size==(1280,720) and tv.getpixel((0,0))==(255,255,255)
apks=sorted(a.apks.glob("*.apk"))
assert len(apks)==3
for apk in apks:
    badging=subprocess.check_output([a.aapt,"dump","badging",str(apk)],text=True)
    match=re.search(r"^application:.*?\bicon='([^']+)'",badging,re.M)
    assert match, f"Application icon not reported: {apk.name}"
    paths={match.group(1)}
    paths.update(re.findall(r"^application-icon-\d+:'([^']+)'",badging,re.M))
    with zipfile.ZipFile(apk) as z:
        verify_launcher_alias(z.read("AndroidManifest.xml"), identity=identity)
        reject_old_icon(z)
        verify_launcher_assets(z,expected,tv_square,tv)
        for path in paths:
            with Image.open(io.BytesIO(z.read(path))) as im:
                assert im.convert("RGBA").getchannel("A").getextrema()==(255,255), (apk.name,path)
                got=im.convert("RGB")
                reference=expected if got.size==expected.size else tv_square
                assert got.size==reference.size and ImageChops.difference(got,reference).getbbox() is None, (apk.name,path)
    print(apk.name,"default launcher icon pixel-verified",flush=True)

