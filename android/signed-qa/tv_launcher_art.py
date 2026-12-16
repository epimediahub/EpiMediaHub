"""Generate TV and non-touch artwork from the approved original brand lockup."""
from pathlib import Path
import hashlib
from PIL import Image,ImageChops,ImageFilter

BRAND_SHA="e9b05e0d37f646d6c2bcaab0c11a7f9219c1271768626d5e32a7bdbab66ef38b"
ICON="epimediahub_white_launcher_v2000.png"

def landscape(source):
    assert hashlib.sha256(source.read_bytes()).hexdigest()==BRAND_SHA
    src=Image.open(source).convert("RGBA")
    alpha=src.getchannel("A")
    remaining={(x,y) for y in range(src.height) for x in range(src.width) if alpha.getpixel((x,y))>5}
    groups=[]
    while remaining:
        seed=remaining.pop();stack=[seed];group=[seed]
        while stack:
            x,y=stack.pop()
            for p in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                if p in remaining:
                    remaining.remove(p);stack.append(p);group.append(p)
        if len(group)>100:groups.append(group)
    assert len(groups)==2,"Expected original icon and wordmark"
    groups.sort(key=lambda g:min(x for x,y in g))
    marks=[]
    for group in groups:
        mask=Image.new("L",src.size)
        for p in group:mask.putpixel(p,255)
        layer=src.copy()
        layer.putalpha(ImageChops.multiply(alpha,mask.filter(ImageFilter.MaxFilter(3))))
        marks.append(layer.crop(layer.getbbox()))
    icon,word=marks
    out=Image.new("RGBA",(1280,720),"white")
    for mark,max_width,max_height,center_y in ((icon,660,390,225),(word,1120,210,546)):
        factor=min(max_width/mark.width,max_height/mark.height)
        im=mark.resize((round(mark.width*factor),round(mark.height*factor)),Image.Resampling.LANCZOS)
        out.alpha_composite(im,((out.width-im.width)//2,center_y-im.height//2))
    return out.convert("RGB")

def write_variant(im,path):
    path.parent.mkdir(parents=True,exist_ok=True)
    im.save(path,optimize=True)

def apply(res):
    tv=landscape(res/"drawable-nodpi/brand_header.png")
    assert tv.size==(1280,720) and tv.getpixel((0,0))==(255,255,255)
    # Fire TV's sideloaded-app tile loads the standard app icon. A television
    # or non-touch configuration must resolve the landscape version of that icon.
    # Touchscreen phones keep the unchanged square drawable in the default folder.
    for directory in ("drawable-television-nodpi","drawable-nodpi-notouch"):
        for name in (ICON,"app_icon.png"):
            write_variant(tv,res/directory/name)
    # Keep both the previous banner names and the primary TV banner in sync.
    for density,size in (("xhdpi",(320,180)),("xxhdpi",(480,270)),("xxxhdpi",(640,360))):
        scaled=tv.resize(size,Image.Resampling.LANCZOS)
        for name in ("tv_white_launcher_banner.png","tv_launcher_banner.png"):
            write_variant(scaled,res/f"drawable-{density}"/name)
    write_variant(tv,res/"drawable-nodpi/tv_banner.png")
    print("Approved white landscape art set on television and non-touch icon configurations; default handset icon preserved.",flush=True)
