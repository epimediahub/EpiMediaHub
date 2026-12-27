#!/usr/bin/env python3
"""Build TV launcher images using the exact existing brand artwork, not a redrawn logo."""
from pathlib import Path
import hashlib
import sys
from PIL import Image, ImageFilter

def build(project: Path):
    main = project / 'app/src/main'
    res = main / 'res'
    source = res / 'drawable-nodpi/brand_header.png'
    assert hashlib.sha256(source.read_bytes()).hexdigest() == 'e9b05e0d37f646d6c2bcaab0c11a7f9219c1271768626d5e32a7bdbab66ef38b', 'Unexpected logo source'
    original = Image.open(source).convert('RGBA')
    w, h = original.size
    alpha = original.getchannel('A')
    remaining = {(x,y) for y in range(h) for x in range(w) if alpha.getpixel((x,y)) > 5}
    groups = []
    while remaining:
        seed = remaining.pop()
        stack = [seed]
        group = [seed]
        while stack:
            x,y = stack.pop()
            for p in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                if p in remaining:
                    remaining.remove(p)
                    stack.append(p)
                    group.append(p)
        if len(group) > 100:
            groups.append(group)
    assert len(groups) == 2, 'Expected separated original icon and wordmark'
    groups.sort(key=lambda g:min(x for x,y in g))
    marks = []
    from PIL import ImageChops
    for group in groups:
        mask = Image.new('L', original.size)
        for p in group:
            mask.putpixel(p,255)
        mark = original.copy()
        mark.putalpha(ImageChops.multiply(alpha, mask.filter(ImageFilter.MaxFilter(3))))
        marks.append(mark.crop(mark.getbbox()))
    icon, wordmark = marks
    def canvas(width,height):
        out = Image.new('RGBA',(width,height),'white')
        for mark, maxw, maxh, y in ((icon, 300, 204, 24), (wordmark, 440, 76, 254)):
            mark = mark.copy()
            scale = min(maxw/mark.width, maxh/mark.height)
            mark = mark.resize((round(mark.width*scale),round(mark.height*scale)), Image.Resampling.LANCZOS)
            out.alpha_composite(mark, ((width-mark.width)//2,(height-360)//2+y+(maxh-mark.height)//2))
        return out.convert('RGB')
    banner = canvas(640,360)
    square = canvas(640,640)
    outputs = {
        'drawable-xhdpi/tv_white_launcher_banner.png': banner.resize((320,180), Image.Resampling.LANCZOS),
        'drawable-xxhdpi/tv_white_launcher_banner.png': banner.resize((480,270), Image.Resampling.LANCZOS),
        'drawable-xxxhdpi/tv_white_launcher_banner.png': banner,
        'drawable-television-nodpi/app_icon.png': square.resize((320,320), Image.Resampling.LANCZOS),
    }
    for rel, im in outputs.items():
        p = res / rel
        p.parent.mkdir(parents=True,exist_ok=True)
        im.save(p, optimize=True)
        assert im.getpixel((0,0)) == (255,255,255)
    manifest = main / 'AndroidManifest.xml'
    s = manifest.read_text()
    old = 'android:banner="@drawable/tv_launcher_banner"'
    new = 'android:banner="@drawable/tv_white_launcher_banner"'
    if old in s:
        assert s.count(old)==1
        manifest.write_text(s.replace(old,new))
    else:
        assert s.count(new)==1
    assert 'android:icon="@drawable/app_icon"' in manifest.read_text()
    print('White TV banner and TV-only fallback icon created; mobile icon unchanged.')

if __name__ == '__main__':
    build(Path(sys.argv[1]))
