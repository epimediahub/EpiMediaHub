"""Install and verify a single launcher alias pointing to the existing MainActivity."""
from pathlib import Path
from struct import unpack_from
import xml.etree.ElementTree as ET
import re
import sys

# Share the exact version/package contract with the signed APK validator.
from verify_candidate import PACKAGE, CODE, VERSION
ALIAS=".EpiMediaHubLauncher"
TARGET=".MainActivity"
NS="{http://schemas.android.com/apk/res/android}"
CATEGORIES={"android.intent.category.LAUNCHER","android.intent.category.LEANBACK_LAUNCHER"}
MAIN="android.intent.action.MAIN"

def apply(path):
    s=path.read_text()
    name='android:name=".MainActivity"'
    assert s.count(name)==1
    pos=s.index(name)
    start=s.rfind("<activity",0,pos)
    end=s.index("</activity>",pos)+len("</activity>")
    block=s[start:end]
    assert block.startswith("<activity") and 'android:exported="true"' in block
    filters=list(re.finditer(r"(?m)^[ \t]*<intent-filter>\s*<action android:name=\"android.intent.action.MAIN\"\s*/>\s*<category android:name=\"android.intent.category.(?:LEANBACK_LAUNCHER|LAUNCHER)\"\s*/>\s*</intent-filter>\s*\n",block))
    assert len(filters)==2,"Expected original TV and mobile launcher filters"
    filter_xml=''.join(m.group(0) for m in filters)
    for m in reversed(filters):
        block=block[:m.start()]+block[m.end():]
    alias='''

        <activity-alias
            android:name=".EpiMediaHubLauncher"
            android:targetActivity=".MainActivity"
            android:enabled="true"
            android:exported="true"
            android:label="EpiMediaHub"
            android:icon="@drawable/epimediahub_white_launcher_v2000">
'''+filter_xml+'        </activity-alias>'
    new=s[:start]+block+alias+s[end:]
    app=ET.fromstring(new).find("application")
    assert app is not None
    target,=[a for a in app.findall("activity") if a.get(NS+"name")==TARGET]
    launcher,=[a for a in app.findall("activity-alias") if a.get(NS+"name")==ALIAS]
    assert launcher.get(NS+"targetActivity")==TARGET
    assert launcher.get(NS+"icon")==target.get(NS+"icon")==app.get(NS+"icon")
    assert target.get(NS+"banner")==app.get(NS+"banner")
    assert target.get(NS+"exported")=="true"
    for cat in CATEGORIES:
        components=[a.get(NS+"name") for a in (*app.findall("activity"),*app.findall("activity-alias")) if any(
            MAIN in [b.get(NS+"name") for b in f.findall("action")] and cat in [b.get(NS+"name") for b in f.findall("category")] for f in a.findall("intent-filter"))]
        assert components==[ALIAS],(cat,components)
    path.write_text(new)
    print("Both launcher intent filters are routed to the new EpiMediaHubLauncher alias, using the existing activity and data.",flush=True)

def chunks(b):
    pos=0
    while pos<len(b):
        tag,header,size=unpack_from("<HHI",b,pos)
        assert 8<=header<=size and pos+size<=len(b)
        yield tag,header,b[pos:pos+size]
        pos+=size

def string_pool(b):
    tag,h,_,n,_,flags,start,_=unpack_from("<HHIIIIII",b)
    assert tag==1
    def read_at(i):
        if i==0xffffffff:return None
        assert i<n
        off=start+unpack_from("<I",b,h+i*4)[0]
        if flags&0x100:
            off+=2 if b[off]&128 else 1
            q=b[off];off+=1
            if q&128:q=((q&127)<<8)+b[off];off+=1
            return b[off:off+q].decode("utf-8")
        q=unpack_from("<H",b,off)[0];off+=2
        if q&0x8000:q=((q&0x7fff)<<16)+unpack_from("<H",b,off)[0];off+=2
        return b[off:off+2*q].decode("utf-16le")
    return read_at

def parse_manifest(data):
    stack=[]
    root=None
    for tag,h,c in chunks(data[8:]):
        if tag==1: strings=string_pool(c)
        elif tag==0x102:
            _,name,off,sz,count=unpack_from("<IIHHH",c,h)
            attrs={}
            for i in range(count):
                _,key,_,_,_,typ,val=unpack_from("<IIIHBBI",c,h+off+i*sz)
                attrs[strings(key)]=strings(val) if typ==3 else val
            node=(strings(name),attrs,[])
            if stack:stack[-1][2].append(node)
            else:root=node
            stack.append(node)
        elif tag==0x103:
            assert stack
            stack.pop()
    assert root and not stack
    return root

def verify(data, *, identity=(PACKAGE, CODE, VERSION)):
    package, code, version = identity
    root=parse_manifest(data)
    assert root[0]=="manifest"
    assert (root[1]["package"],root[1]["versionCode"],root[1]["versionName"])==(package,code,version), "Unexpected launcher manifest package/version"
    app,=[node for node in root[2] if node[0]=="application"]
    target,=[node for node in app[2] if node[0]=="activity" and node[1].get("name")==package+TARGET]
    alias,=[node for node in app[2] if node[0]=="activity-alias" and node[1].get("name")==package+ALIAS]
    assert alias[1]["targetActivity"]==package+TARGET
    assert bool(alias[1]["enabled"]) and bool(alias[1]["exported"])
    assert alias[1]["label"]=="EpiMediaHub"
    assert alias[1]["icon"]==target[1]["icon"]==app[1]["icon"]
    assert target[1]["banner"]==app[1]["banner"]
    for category in CATEGORIES:
        components=[]
        for typ,attr,children in app[2]:
            if typ not in ("activity","activity-alias"):continue
            for name,_,parts in children:
                if name!="intent-filter":continue
                if any(k=="action" and a.get("name")==MAIN for k,a,_ in parts) and any(k=="category" and a.get("name")==category for k,a,_ in parts):
                    components.append(attr["name"])
        assert components==[package+ALIAS],(category,components)
    print("Verified the single compiled TV/mobile launcher alias, unchanged target activity, icon and banner.",flush=True)

if __name__=="__main__":
    apply(Path(sys.argv[1])/"app/src/main/AndroidManifest.xml")
