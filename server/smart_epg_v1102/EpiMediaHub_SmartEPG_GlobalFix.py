#!/usr/bin/env python3
"""EpiSmart EPG production repair. Read-only by default; --apply is explicit.
Preserves existing source permissions, mappings, snapshot, systemd/Caddy and customer app data.
"""
import argparse
import ast
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request

MARKER = "# EPIMEDIAHUB-EGP-IDENTITY-V2004"
TARGET = Path("/opt/epimediahub/smart-epg/smart_epg.py")
SNAPSHOT = Path("/var/lib/epimediahub-smart-epg/snapshot.json")
SERVICE = "epimediahub-smart-epg.service"
OLD_AGREES = '''def agrees(a,b):
    return key(a["title"])==key(b["title"]) and abs(a["start"]-b["start"])<=180 and abs(a["end"]-b["end"])<=180
'''
NEW_CODE = r'''
# EPIMEDIAHUB-EGP-IDENTITY-V2004
# Compare typography, not arbitrary title substrings; preserve numbers and words.
import html, unicodedata
_PUNCT = str.maketrans({"–":"-","—":"-","−":"-","‐":"-","‑":"-","‘":"'","’":"'","“":"\"","”":"\""})
def title_key(value):
    s=unicodedata.normalize("NFKC",html.unescape(str(value))).translate(_PUNCT).casefold()
    return re.sub(r"\s*-\s*","-",key(s))
def optional_episode(value):
    # A single unconfirmed short numeric suffix may be metadata, not a second
    # programme. Do NOT discard film years or competing episode numbers.
    m=re.fullmatch(r"(.+?)\s+\(([1-9]\d{0,2})\)",value.strip())
    return m.group(1).strip() if m else None
def common_title(a,b):
    ta,tb=a["title"],b["title"]
    if title_key(ta)==title_key(tb):return ta
    # The entire base title and virtually identical interval must agree.
    if abs(a["start"]-b["start"])>60 or abs(a["end"]-b["end"])>60:return None
    aa,bb=optional_episode(ta),optional_episode(tb)
    if aa and not bb and title_key(aa)==title_key(tb):return tb
    if bb and not aa and title_key(bb)==title_key(ta):return ta
    return None
def agrees(a,b):
    return (common_title(a,b) is not None and abs(a["start"]-b["start"])<=180
            and abs(a["end"]-b["end"])<=180)
def agreed_current_title(chosen,candidates,official):
    if official:return chosen["title"]
    title=chosen["title"]
    for _,_,other in candidates:
        shared=common_title(dict(chosen,title=title),other)
        if shared is None:return chosen["title"] # original agreement gate remains
        if optional_episode(title) and not optional_episode(shared):title=shared
    return title

# Resolve only exact registered aliases or unique country-qualified identities.
# The identifier never loses regional/channel numbers or time-shift suffixes.
_EPG_COUNTRIES={"de","it","tr","pl","es","pt","al","xk","gr","gb","us","en"}
_EPG_SYNONYMS={
    ("de","rtl2"):"rtlzwei",("de","rtlii"):"rtlzwei",
    ("de","pro7"):"prosieben",("de","pro7maxx"):"prosiebenmaxx",
    ("de","kabel1"):"kabeleins",("de","ard"):"daserste",
    ("it","raiuno"):"rai1",
}
def compact_channel(value):
    return "".join(c for c in unicodedata.normalize("NFKC",value).casefold() if c.isalnum() or c=="+")
def qualified_parts(value):
    raw=key(value).strip()
    match=re.fullmatch(r"([a-z]{2}):(.+)\.([a-z]{2})",raw)
    if match:
        if match.group(1)!=match.group(3):return None
        country,name=match.group(1),match.group(2)
    else:
        suffix=re.fullmatch(r"(.+)\.([a-z]{2})",raw)
        prefix=re.fullmatch(r"(?:[|\[(])?([a-z]{2})(?:[|\])\s:_-]+)(.+)",raw)
        if suffix:country,name=suffix.group(2),suffix.group(1)
        elif prefix:country,name=prefix.group(1),prefix.group(2)
        else:return None
    if country not in _EPG_COUNTRIES:return None
    name=re.sub(r"(?:\s+|[-|])(?:raw|vip|4k|8k|uhd|fhd|hd|sd|hevc)$","",name)
    if country=="de":name=re.sub(r"^wow\s+(?=sky\s)","",name)
    normalized=compact_channel(name)
    if not normalized:return None
    return country,_EPG_SYNONYMS.get((country,normalized),normalized)
def qualified_alias(snapshot,value):
    aliases=snapshot.get("aliases",{})
    exact=aliases.get(key(value))
    if exact:return exact
    requested=qualified_parts(value)
    if not requested:return None
    index=snapshot.get("_v2004_qualified")
    if index is None:
        evidence={}
        for alias,sid in aliases.items():
            parsed=qualified_parts(sid)
            if not parsed:continue
            for candidate in (parsed,qualified_parts(alias)):
                if candidate and candidate[0]==parsed[0]:
                    evidence.setdefault(candidate,set()).add(sid)
        index={k:next(iter(v)) for k,v in evidence.items() if len(v)==1}
        snapshot["_v2004_qualified"]=index
    return index.get(requested)
'''
OLD_IDS = '''    ids={aliases[key(v)] for v in (epg_id,name) if key(v) in aliases}
'''
NEW_IDS = '''    ids={sid for v in (epg_id,name) if (sid:=qualified_alias(snapshot,v)) is not None}
'''
OLD_EVENTS = '''    events=[dict(e,start=start,end=end) if e is event else e for e in f["events"]]
'''
NEW_EVENTS = '''    title=agreed_current_title(event,candidates,official)
    events=[dict(e,start=start,end=end,title=title) if e is event else e for e in f["events"]]
'''

def patch(source):
    if MARKER in source:
        for anchor in (NEW_IDS,NEW_EVENTS):
            if anchor not in source:raise RuntimeError("Unvollständige ältere Reparatur; nichts geändert.")
        return source
    for old,new in ((OLD_AGREES,NEW_CODE),(OLD_IDS,NEW_IDS),(OLD_EVENTS,NEW_EVENTS)):
        if source.count(old)!=1:
            raise RuntimeError("Servercode weicht von der geprüften Version ab; nichts geändert.")
        source=source.replace(old,new,1)
    ast.parse(source)
    return source

def module(source):
    namespace={"__name__":"epg_candidate"}
    exec(compile(source,"<epg_candidate>","exec"),namespace)
    return namespace

def verify(candidate):
    ns=module(candidate)
    agree=ns["agrees"];common=ns["common_title"];resolve=ns["resolve"]
    now=1797409750
    def event(title,start=1797408300,end=1797413400):
        return dict(title=title,start=start,end=end,description="")
    # Current real source audit, not fabricated schedules: punctuation and
    # an optional episode number differed at identical times.
    assert agree(event("Volle Kanne - Service täglich"),event("Volle Kanne – Service täglich"))
    assert common(event("Watzmann ermittelt (28)",1797408300,1797411300),
                  event("Watzmann ermittelt",1797408300,1797411300))=="Watzmann ermittelt"
    assert not agree(event("Watzmann ermittelt (28)"),event("Watzmann ermittelt (29)"))
    assert not agree(event("Film (2024)"),event("Film"))
    assert not agree(event("WWE NXT"),event("Alien: Romulus"))
    assert not agree(event("Volle Kanne - Service täglich"),event("Volle Kanne – Service täglich",1797408000))
    def station(sid,a,b):
        return dict(id=sid,feeds={
            "one":dict(fetched=now,events=[a],authoritative=False,independence="",comparison_provider="one"),
            "two":dict(fetched=now,events=[b],authoritative=False,independence="",comparison_provider="two")})
    a="de:ZDF.de";b="de:DasErste.de";c="de:RTLZWEI.de";i="it:RTLZWEI.it";d="de:ProSiebenMAXX.de"
    snapshot={"generated":now,"family_test":False,"provider_agreement":True,
        "aliases":{s.casefold():s for s in (a,b,c,i,d)},
        "stations":{
            a:station(a,event("Volle Kanne - Service täglich"),event("Volle Kanne – Service täglich")),
            b:station(b,event("Watzmann ermittelt (28)",1797408300,1797411300),event("Watzmann ermittelt",1797408300,1797411300)),
            c:station(c,event("Der Trödeltrupp - Das Geld liegt im Keller"),event("Der Trödeltrupp – Das Geld liegt im Keller")),
            i:station(i,event("Notiziario"),event("Notiziario")),
            d:station(d,event("WWE NXT"),event("Alien: Romulus")),
        }}
    assert resolve(snapshot,"","DE ZDF HD",now)["station"]==a
    result=resolve(snapshot,"","DE Das Erste",now)
    assert result["status"]=="verified" and result["events"][0]["title"]=="Watzmann ermittelt"
    assert resolve(snapshot,"","RTL2.de",now)["station"]==c
    assert resolve(snapshot,"","IT RTLZWEI",now)["station"]==i
    assert resolve(snapshot,"","DE RTL2 +1",now)["status"]=="unmapped"
    assert resolve(snapshot,"","DE Pro7 MAXX",now)["status"]=="conflict"
    # A contradictory exact provider ID stays blocked on legacy calls.
    assert resolve(snapshot,c,"DE ZDF",now)["status"]=="unmapped"
    assert resolve(snapshot,"","RTLZWEI",now)["status"]=="unmapped"
    print("Regressionstests: echte Titelvarianten korrigiert; Nummern, Länder und echte Konflikte geschützt.")

def audit(old,new,snapshot_file):
    if not snapshot_file.exists():
        print("Snapshot nicht vorhanden; nur Regressionstests ausgeführt.")
        return
    snapshot=json.loads(snapshot_file.read_text())
    old_resolve=module(old)["resolve"];new_resolve=module(new)["resolve"]
    now=int(time.time())
    before={};after={};improved=[];lost=[]
    for sid in snapshot.get("stations",{}):
        a=old_resolve(snapshot,"",sid,now);b=new_resolve(snapshot,"",sid,now)
        before[a["status"]]=before.get(a["status"],0)+1
        after[b["status"]]=after.get(b["status"],0)+1
        if a["status"]=="verified" and (b["status"]!="verified" or a.get("station")!=b.get("station")):lost.append(sid)
        if a["status"]!="verified" and b["status"]=="verified":improved.append(sid)
    print("Aktueller Snapshot vorher:",before)
    print("Aktueller Snapshot nachher:",after)
    print("Neu bestätigt:",len(improved),", ".join(improved[:25]))
    if lost:raise RuntimeError("Bereits verifizierte Sender würden verloren gehen; Abbruch.")

def atomic_write(path,source,original_stat):
    fd,tmp=tempfile.mkstemp(prefix=".epg-v2004-",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as out:
            out.write(source);out.flush();os.fsync(out.fileno())
        os.chmod(tmp,stat.S_IMODE(original_stat.st_mode))
        os.chown(tmp,original_stat.st_uid,original_stat.st_gid)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def health():
    subprocess.run(["systemctl","is-active","--quiet",SERVICE],check=True)
    for _ in range(10):
        try:
            url="http://127.0.0.1:8793/v1/smart-epg?"+urllib.parse.urlencode({"name":"DE ZDF"})
            with urllib.request.urlopen(url,timeout=2) as f:
                data=json.loads(f.read(98304))
            assert data["status"] in {"verified","conflict","unavailable","unverified","unmapped"}
            return
        except Exception:time.sleep(1)
    raise RuntimeError("Loopback-EPG nach Neustart nicht erreichbar.")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply",action="store_true",help="Nach Tests atomar installieren; Dienst erneut starten")
    parser.add_argument("--check-file",type=Path,help="Nur lokalen Quellcode prüfen, keine Installation")
    args=parser.parse_args()
    path=args.check_file or TARGET
    if args.check_file and args.apply:parser.error("--check-file ist rein lesend")
    source=path.read_text()
    candidate=patch(source)
    verify(candidate)
    if not args.check_file:audit(source,candidate,SNAPSHOT)
    if not args.apply:
        print("Nur geprüft. Keine produktive Änderung. Für Installation: sudo python3 <Datei> --apply")
        return
    if candidate==source:
        print("Reparatur ist bereits installiert.");return
    if os.geteuid()!=0:raise PermissionError("Installation erfordert sudo/root")
    st=path.stat()
    backup=path.with_name(path.name+".backup-v2004-"+datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    if backup.exists():raise RuntimeError("Sicherungsdatei existiert bereits; Abbruch.")
    shutil.copy2(path,backup)
    os.chown(backup,st.st_uid,st.st_gid)
    print("Backup:",backup)
    try:
        atomic_write(path,candidate,st)
        subprocess.run(["systemctl","restart",SERVICE],check=True)
        health()
    except Exception:
        atomic_write(path,source,st)
        subprocess.run(["systemctl","restart",SERVICE],check=True)
        raise
    print("EpiSmart EPG aktualisiert; Dienst und HTTP-Endpunkt OK. Keine weitere Dienst- oder Updater-Änderung.")
if __name__=="__main__":
    main()
