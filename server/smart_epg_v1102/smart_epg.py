#!/usr/bin/env python3
"""Approved independent XMLTV feeds; no playlist credentials, no media downloads."""
import argparse, datetime, gzip, io, json, os, re, tempfile, time
import urllib.parse, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
LIMIT=128*1024*1024
MAX_AGE=9*3600
def key(s): return " ".join(str(s).casefold().split())
def stamp(s):
    if not re.fullmatch(r"\d{14} [+-]\d{4}",s or ""): raise ValueError("Missing timezone")
    return int(datetime.datetime.strptime(s,"%Y%m%d%H%M%S %z").timestamp())
# Accept only a simple XMLTV document type. Remove it before parsing;
# no external DTD is fetched and internal subsets/entities remain forbidden.
XMLTV_DTD=re.compile(rb"""<!DOCTYPE\s+tv(?:\s+SYSTEM\s+(?:"[^"<>\[\]]{1,512}"|'[^'<>\[\]]{1,512}')|\s+PUBLIC\s+(?:"[^"<>\[\]]{1,512}"|'[^'<>\[\]]{1,512}')\s+(?:"[^"<>\[\]]{1,512}"|'[^'<>\[\]]{1,512}'))?\s*>""")
UNSAFE_XML=re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)\b",re.IGNORECASE)
def xmltv_bytes(raw):
    if len(raw)>LIMIT or b"\x00" in raw:raise ValueError("Unsafe XML or size limit")
    declaration=XMLTV_DTD.search(raw,0,min(len(raw),4096))
    if declaration:
        raw=raw[:declaration.start()]+raw[declaration.end():]
    if UNSAFE_XML.search(raw):raise ValueError("Unsafe XML declaration")
    return raw
def parse(raw,channels,now):
    raw=xmltv_bytes(raw)
    rows={c:[] for c in channels}
    parser=ET.iterparse(io.BytesIO(raw),events=("start","end"))
    _,root=next(parser)
    if root.tag!='tv':raise ValueError('Not XMLTV')
    for action,e in parser:
        if action!="end" or e.tag not in ("channel","programme"):continue
        if e.tag=="programme" and e.get("channel") in rows:
            try:
                start,end=stamp(e.get("start")),stamp(e.get("stop"))
                title=(e.findtext("title") or "").strip()[:300]
                if title and start<end and end>now-3600 and start<now+86400:
                    rows[e.get("channel")].append(dict(start=start,end=end,title=title,description=(e.findtext("desc") or "").strip()[:1000]))
            except (ValueError,OverflowError):pass
        try:root.remove(e)
        except ValueError:pass
    return {c:sorted(v,key=lambda e:e["start"])[:64] for c,v in rows.items()}
def fetch(url):
    if urllib.parse.urlsplit(url).scheme!="https":raise ValueError("HTTPS required")
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"EpiSmartEPG/1.1.2"}),timeout=20) as res:
        if urllib.parse.urlsplit(res.geturl()).scheme!="https":raise ValueError("Insecure redirect")
        raw=res.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError("Feed too large")
    if raw.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as z:raw=z.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError('Decompressed feed too large')
    return raw
def current(rows,now):
    hits=[e for e in rows if e["start"]<=now<e["end"]]
    return hits[0] if len(hits)==1 else None
def agrees(a,b):
    return key(a["title"])==key(b["title"]) and abs(a["start"]-b["start"])<=180 and abs(a["end"]-b["end"])<=180
def resolve(snapshot,epg_id,name,now,family_test=False):
    if bool(snapshot.get('family_test',False)) != family_test:return {'status':'unavailable'}
    if not 0<=now-snapshot.get("generated",0)<=MAX_AGE:return {"status":"unavailable"}
    aliases=snapshot.get("aliases",{})
    ids={aliases[key(v)] for v in (epg_id,name) if key(v) in aliases}
    if len(ids)!=1:return {"status":"unmapped"}
    station=snapshot["stations"][ids.pop()]
    candidates=[]
    for source,f in station["feeds"].items():
        if not 0<=now-f["fetched"]<=MAX_AGE:continue
        event=current(f["events"],now)
        if event:candidates.append((source,f,event))
    if not candidates:return {"status":"unavailable"}
    first=candidates[0]
    if any(not agrees(first[2],c[2]) for c in candidates[1:]):return {"status":"conflict"}
    official=next((c for c in candidates if c[1]["authoritative"]),None)
    if family_test:
        # Distinct distributor names are NOT evidence of independent upstream origins.
        # This compatibility status is for restricted functional QA only.
        if len({c[1].get("test_provider") for c in candidates if c[1].get("test_provider")})<2:return {"status":"unverified"}
    elif official is None and len({c[1]["independence"] for c in candidates if c[1]["independence"]})<2:
        if not snapshot.get("provider_agreement") or len({c[1].get("comparison_provider") for c in candidates if c[1].get("comparison_provider")})<2:
            return {"status":"unverified"}
    source,f,event=official or first
    mode="family-test" if family_test else "authoritative" if official else "provider-agreement" if snapshot.get("provider_agreement") else "independent"
    # Bound current event to the intersection; client guard applies to all feeds.
    start=max(c[2]["start"] for c in candidates)
    end=min(c[2]["end"] for c in candidates)
    events=[dict(e,start=start,end=end) if e is event else e for e in f["events"]]
    return dict(status="verified",verification=mode,station=station["id"],source=(mode+":"+source),mediathek_provider=station.get("mediathek_provider",""),expires=min(now+900,end,*(c[1]["fetched"]+MAX_AGE for c in candidates)),events=events)
def refresh(config,now=None,family_test=False):
    if bool(config.get('family_test',False)) != family_test:raise ValueError('Wrong configuration scope')
    now=int(time.time()) if now is None else now
    stations,aliases={},{}
    sources=config.get("sources",{})
    for sid,spec in config.get("stations",{}).items():
        stations[sid]=dict(id=sid,mediathek_provider=spec.get("mediathek_provider",""),feeds={})
        for alias in [sid]+spec.get("aliases",[]):
            a=key(alias)
            if not a or a in aliases and aliases[a]!=sid:raise ValueError("Ambiguous alias")
            aliases[a]=sid
        if any(s not in sources for s in spec.get("channels",{})):raise ValueError("Undefined feed")
    blocked=set()
    for source,spec in sources.items():
        host=urllib.parse.urlsplit(spec["url"]).hostname
        if host in blocked:continue
        if family_test:
            if not spec.get("private_test") or not spec.get("test_provider"):continue
        elif not (spec.get("approved") and spec.get("independence")):
            if not (config.get("provider_agreement") and spec.get("enabled") and spec.get("comparison_provider")):continue
        wanted={sid:s["channels"][source] for sid,s in config["stations"].items() if source in s.get("channels",{})}
        if not wanted:continue
        try:
            rows=parse(fetch(spec["url"]),set(wanted.values()),now)
            for sid,c in wanted.items():
                if rows.get(c):stations[sid]["feeds"][source]=dict(fetched=now,authoritative=bool(spec.get("authoritative")) and bool(spec.get("approved")) and not family_test,independence=spec.get("independence","") if spec.get("approved") else "",test_provider=spec.get("test_provider",""),comparison_provider=spec.get("comparison_provider",""),events=rows[c])
        except Exception as e:
            print("Feed error",source,type(e).__name__,flush=True)
            if getattr(e,"code",None) in (403,429):blocked.add(host)
        if config.get("provider_agreement"):time.sleep(2)
    return dict(generated=now,aliases=aliases,stations=stations,family_test=family_test,provider_agreement=bool(config.get("provider_agreement")))
def atomic(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",dir=path.parent,delete=False,encoding="utf-8") as f:
        name=f.name;json.dump(value,f,ensure_ascii=False,separators=(",",":"));f.flush();os.fsync(f.fileno())
    os.chmod(name,0o640);os.replace(name,path)
def serve(path,port,family_test=False):
    if family_test and port!=8794:raise ValueError("Family test requires isolated port 8794")
    cached=None
    signature=None
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*_):pass
        def do_GET(self):
            self.connection.settimeout(3)
            u=urllib.parse.urlsplit(self.path)
            if u.path!="/v1/smart-epg" or len(self.path)>2048:self.send_error(404);return
            q=urllib.parse.parse_qs(u.query)
            nonlocal cached,signature
            try:
                st=path.stat()
                marker=(st.st_ino,st.st_mtime_ns,st.st_size)
                if marker!=signature:
                    cached=json.loads(path.read_text(encoding="utf-8"))
                    signature=marker
                snapshot=cached or {}
            except (OSError,ValueError):snapshot={}
            payload=resolve(snapshot,q.get("epg_id",[""])[0],q.get("name",[""])[0],int(time.time()),family_test)
            data=json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode()
            self.send_response(200);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Cache-Control","private, max-age=60");self.send_header("Content-Length",str(len(data)));self.end_headers();self.wfile.write(data)
    HTTPServer(("127.0.0.1",port),Handler).serve_forever()
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("command",choices=["refresh","serve"])
    p.add_argument("--config",type=Path,default=Path("/etc/epimediahub-smart-epg/config.json"))
    p.add_argument("--snapshot",type=Path,default=Path("/var/lib/epimediahub-smart-epg/snapshot.json"))
    p.add_argument("--port",type=int,default=8793)
    p.add_argument("--family-test",action="store_true")
    a=p.parse_args()
    if a.family_test:
        if a.snapshot!=Path("/var/lib/epimediahub-smart-epg-family/snapshot.json"):p.error("Family test requires isolated snapshot")
        if a.command=="refresh" and a.config!=Path("/etc/epimediahub-smart-epg/family-test.json"):p.error("Family test requires isolated config")
    if a.command=="refresh":atomic(a.snapshot,refresh(json.loads(a.config.read_text()),family_test=a.family_test))
    else:serve(a.snapshot,a.port,a.family_test)
