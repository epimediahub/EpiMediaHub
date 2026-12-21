"""Inspect the actual compiled Android resource qualifiers for launcher artwork."""
from struct import unpack_from as u
from launcher_entry import chunks,string_pool

ICON_NAME="epimediahub_white_launcher_v2000"
LAUNCHER_NAMES={ICON_NAME,"app_icon","tv_banner","tv_launcher_banner","tv_white_launcher_banner"}

def launcher_paths(data):
    for tag,h,c in chunks(data[12:]):
        if tag==1:values=string_pool(c)
        if tag!=512:continue
        types=string_pool(c[u("<I",c,268)[0]:])
        keys=string_pool(c[u("<I",c,276)[0]:])
        for kind,hd,typ in chunks(c[h:]):
            if kind!=513:continue
            tid,flags,_,n,off=u("<BBHII",typ,8)
            if types(tid-1) not in ("drawable","mipmap"):continue
            ui=typ[49]&15
            touch=typ[33]
            dpi=u("<H",typ,34)[0]
            for i in range(n):
                if flags&1:
                    eid,e=u("<HH",typ,hd+i*4);e*=4
                elif flags&2:
                    e=u("<H",typ,hd+i*2)[0]
                    if e==0xffff:continue
                    e*=4
                else:
                    e=u("<I",typ,hd+i*4)[0]
                    if e==0xffffffff:continue
                sz,fl,k=u("<HHI",typ,off+e)
                if fl&8:key=keys(sz);vt=fl>>8;value=k
                else:
                    key=keys(k)
                    if fl&1:continue
                    _,_,vt,value=u("<HBBI",typ,off+e+sz)
                if key not in LAUNCHER_NAMES:continue
                assert vt==3,(key,vt)
                yield key,ui,touch,dpi,values(value)

def check_qualifiers(found):
    # The unqualified resource, television UI mode, and non-touch configuration
    # are checked separately, excluding a regression to a square TV bitmap.
    for name in (ICON_NAME,"app_icon"):
        assert found.get(name)=={(0,0,65535),(4,0,65535),(0,1,65535)},(name,found.get(name))
    for name in ("tv_white_launcher_banner","tv_launcher_banner"):
        assert found.get(name)=={(0,0,320),(0,0,480),(0,0,640)},(name,found.get(name))
    assert found.get("tv_banner")=={(0,0,65535)},found.get("tv_banner")

def verify(archive,square,television_square,landscape):
    from PIL import Image,ImageChops
    from io import BytesIO
    found={}
    for name,ui,touch,dpi,path in launcher_paths(archive.read("resources.arsc")):
        found.setdefault(name,set()).add((ui,touch,dpi))
        with Image.open(BytesIO(archive.read(path))) as im:
            if name in (ICON_NAME,"app_icon"):
                expected=square if ui==0 and touch==0 else television_square
            elif name=="tv_banner":
                expected=landscape
            else:
                size={320:(320,180),480:(480,270),640:(640,360)}[dpi]
                expected=landscape.resize(size,Image.Resampling.LANCZOS)
            assert im.size==expected.size,(name,ui,touch,dpi,im.size,expected.size)
            assert im.convert("RGBA").getchannel("A").getextrema()==(255,255),(name,path)
            assert ImageChops.difference(im.convert("RGB"),expected).getbbox() is None,(name,path)
    check_qualifiers(found)
    print("Verified default square icon and undistorted television/non-touch icons, plus every banner density.",flush=True)
