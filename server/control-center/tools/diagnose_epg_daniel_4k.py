#!/usr/bin/env python3
"""Read-only, scoped German EPG diagnosis for Daniel's own 4K Fire TV playlist."""
import base64
import collections
import contextlib
import datetime as dt
import gzip
import json
import re
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

UTC=dt.timezone.utc
BERLIN=ZoneInfo("Europe/Berlin")
ROME=BERLIN # shared XML/date helper expects a source timezone
MAX_JSON=32*1024**2
MAX_XML=96*1024**2
DB="file:/var/lib/epimediahub/provisioning.db?mode=ro"
CUSTOMER_ID=4
OWNER="Daniel"
DEVICE="Daniel FireTV"
# Four reported failures plus four comparison stations. No provider-wide API sweep.
STATIONS=("RTL","ZDF","ProSieben","Sat.1","Das Erste","RTLZWEI","VOX","Kabel Eins")
ALIASES={
    "RTL":("rtl","rtldeutschland"),
    "ZDF":("zdf",),
    "ProSieben":("prosieben","pro7"),
    "Sat.1":("sat1","sateins"),
    "Das Erste":("daserste","ard","dasersteard"),
    "RTLZWEI":("rtl2","rtlzwei","rtlii"),
    "VOX":("vox",),
    "Kabel Eins":("kabeleins","kabel1"),
}
EXTERNAL=dict(zip(STATIONS,("de:RTL.de","de:ZDF.de","de:ProSieben.de","de:SAT1.de",
    "de:DasErste.de","de:RTLZWEI.de","de:VOX.de","de:KabelEins.de")))
class DiagnosticError(Exception): pass
class FeedLimit(Exception): pass
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def compact(value): return re.sub(r"[^a-z0-9]","",str(value or "").casefold())
def station(value):
    s=str(value or "").strip().upper()
    s=re.sub(r"\bFULL[ -]*HD\+?\b","",s)
    s=re.sub(r"\b(?:FHD|UHD|HD|SD|4K|8K|HEVC|H\.?26[45]|VIP|RAW|BACKUP|50FPS|60FPS)\+?(?=\W|$)","",s)
    if "+" in s or re.search(r"\b(?:PLUS\s*1|TIMESHIFT)\b",s):return None
    s=re.sub(r"^\s*[|\[({]*(?:DE|DEU|GER|GERMANY|DEUTSCHLAND|GERMAN)(?:[|\])}:_\-]+\s*|\s+)","",s)
    key=compact(s)
    return next((n for n,labels in ALIASES.items() if key in labels),None)

def inventory():
    with contextlib.closing(sqlite3.connect(DB,uri=True,timeout=10)) as db:
        db.execute("PRAGMA query_only=ON")
        rows=db.execute("""SELECT c.id FROM customers c JOIN devices d ON d.customer_id=c.id
            WHERE c.id=? AND c.name=? COLLATE NOCASE AND d.display_name=? COLLATE NOCASE
            AND c.enabled=1 AND d.enabled=1""",(CUSTOMER_ID,OWNER,DEVICE)).fetchall()
        if len(rows)!=1:raise DiagnosticError("Aktiver Kunde/Gerät nicht eindeutig (Kunde 4 / Daniel / Daniel FireTV)")
        playlists=db.execute("SELECT name,config_json FROM customer_playlists WHERE customer_id=? AND enabled=1",(rows[0][0],)).fetchall()
        selected=[raw for name,raw in playlists if str(name).strip().casefold()=="4k iptv"]
        if len(selected)!=1:raise DiagnosticError("Persönliche aktive 4K-Playlist fehlt oder ist mehrdeutig")
        cfg=json.loads(selected[0])
    if not isinstance(cfg,dict) or not all(isinstance(cfg.get(k),str) and cfg[k] for k in ("xtream_server","xtream_username","xtream_password")):
        raise DiagnosticError("Persönliche Xtream-Konfiguration unvollständig")
    print("Nur Kunde 4 / Daniel / Daniel FireTV / persönliche 4K-Playlist. Nur Metadaten; keine Streams, keine Änderungen.",flush=True)
    return cfg

def check_url(url):
    p = urllib.parse.urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password or p.fragment:
        raise DiagnosticError("Anbieter-/EPG-Adresse ungeeignet")
    return url

def endpoint(cfg, path, **params):
    base = str(cfg.get("xtream_server") or "").rstrip("/")
    check_url(base)
    if urllib.parse.urlsplit(base).query:
        raise DiagnosticError("Serveradresse enthält unerwartete Parameter")
    if not all(isinstance(cfg.get(k), str) and cfg[k] for k in ("xtream_username", "xtream_password")):
        raise DiagnosticError("Keine Xtream-Testzugangsdaten")
    return base + path + "?" + urllib.parse.urlencode(dict(username=cfg["xtream_username"], password=cfg["xtream_password"], **params))

def open_url(url, accept):
    return urllib.request.build_opener(NoRedirect()).open(urllib.request.Request(check_url(url), headers={
        "Accept": accept, "User-Agent": "EpiMediaHub EPG Diagnostics",
        "Accept-Encoding": "gzip"
    }), timeout=15)

def report_error(exc):
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    return type(exc).__name__

def stream_reader(response):
    return gzip.GzipFile(fileobj=response) if (str(response.headers.get("Content-Encoding","")).lower()=="gzip" or "application/gzip" in str(response.headers.get("Content-Type","")).lower()) else response

def json_api(cfg, action, **params):
    with open_url(endpoint(cfg, "/player_api.php", action=action, **params), "application/json") as response:
        reader = stream_reader(response)
        payload = reader.read(MAX_JSON + 1)
        if len(payload) > MAX_JSON:
            raise DiagnosticError("JSON-Limit überschritten")
        return json.loads(payload)

def epoch(row, keys, zone):
    for k in keys:
        v = row.get(k)
        if v is None or v == "":
            continue
        try:
            n = int(v)
            if n > 100_000_000_000:
                n //= 1000
            if 1_000_000_000 <= n < 4_000_000_000:
                return n
        except (ValueError,TypeError,OverflowError):
            try:
                x = dt.datetime.fromisoformat(str(v).replace("Z","+00:00"))
                return int((x if x.tzinfo else x.replace(tzinfo=zone)).timestamp())
            except (TypeError, ValueError, OverflowError):
                pass
    return None

START = ("start_timestamp", "start_ts", "start", "start_time", "begin")
END = ("stop_timestamp", "end_timestamp", "stop_ts", "end", "stop", "end_time", "stop_time")

def get_rows(body):
    if isinstance(body, list):
        return "Liste", body
    if isinstance(body, dict):
        for k in ("epg_listings", "listings", "programmes", "programs", "data", "epg"):
            v = body.get(k)
            if isinstance(v, list):
                return k, v
            if isinstance(v, dict):
                for sub in ("epg_listings","listings","programmes","programs"):
                    if isinstance(v.get(sub),list):
                        return k+"."+sub,v[sub]
    return "keine erkennbare Programmliste", []

def xmltime(value):
    text = str(value or "").strip()
    for fmt in ("%Y%m%d%H%M%S %z", "%Y%m%d%H%M %z", "%Y%m%d%H%M%S", "%Y%m%d%H%M"):
        try:
            x = dt.datetime.strptime(text, fmt)
            return int((x if x.tzinfo else x.replace(tzinfo=ROME)).timestamp())
        except ValueError:
            pass
    return None



def clean_title(value):
    s=str(value or "").strip()
    if not s:return ""
    t=re.sub(r"\s+","",s)
    if len(t)>=4 and len(t)%4!=1 and re.fullmatch(r"[A-Za-z0-9+/]*={0,2}",t):
        try:
            raw=base64.b64decode(t+"="*(-len(t)%4),validate=True)
            plain=raw.decode("utf-8")
            if base64.b64encode(raw).decode().rstrip("=")==t.rstrip("=") and all(ord(x)>=32 or x in "\r\n\t" for x in plain):
                s=plain
        except (ValueError,UnicodeError):pass
    return re.sub(r"\s+"," ",s.casefold()).strip()

def guide_stats(body,now):
    shape, rows=get_rows(body)
    valid=0;active=[];future=0
    for row in rows[:100000]:
        if not isinstance(row,dict):continue
        a,b=epoch(row,START,BERLIN),epoch(row,END,BERLIN)
        if a is None or b is None or b<=a:continue
        valid+=1
        if a<=now<b:
            title=clean_title(row.get("title") or row.get("name"))
            if title:active.append((a,b,title))
        elif a>now:future+=1
    return (shape,len(rows),valid,len(active),len({x[2] for x in active}),future,{x[2] for x in active})

def external(name,now):
    # Local service on the owner's existing Hetzner host. No provider credentials.
    key=EXTERNAL[name]
    url="http://127.0.0.1:8787/v1/smart-epg?"+urllib.parse.urlencode({"name":key})
    req=urllib.request.Request(url,headers={"Host":"api.epimediahub.com","Accept":"application/json"})
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=5) as r:
            raw=r.read(128*1024+1)
        if len(raw)>128*1024:return "Limit",set()
        body=json.loads(raw)
        if not isinstance(body,dict):return "Format",set()
        rows=body.get("events") if isinstance(body.get("events"),list) else []
        titles=set()
        for row in rows:
            if not isinstance(row,dict):continue
            try:
                if int(row.get("start",0))<=now<int(row.get("end",0)) and (title:=clean_title(row.get("title"))):titles.add(title)
            except (TypeError,ValueError):pass
        status=str(body.get("status","unknown"))
        # Only known statuses; do not emit untrusted bodies or URLs.
        if status not in {"verified","conflict","single-source","unmapped","unavailable","unverified"}:status="sonstiges"
        expiry=body.get("expires")
        fresh=isinstance(expiry,(int,float)) and expiry>now
        same=str(body.get("station","")).casefold()==key.casefold()
        return f"{status}, aktuell={len(titles)}, gültig={int(fresh)}, ID={int(same)}",titles
    except Exception as exc:return report_error(exc),set()

def analyze_xml(reader,all_ids,named_ids,now,max_bytes=MAX_XML,max_seconds=105):
    # Bound input; exact playlist EPG IDs are never printed.
    ids_seen=set();now_ids=set();current=collections.defaultdict(set)
    mapping=collections.defaultdict(set)
    for name,keys in named_ids.items():
        for key in keys:mapping[key].add(name)
    channels_named=collections.defaultdict(set)
    wrong_ids=collections.defaultdict(set)
    titles_named=collections.defaultdict(set)
    root=None;read=0;tail=b"";started=time.monotonic();complete=True
    parser=ET.XMLPullParser(events=("start","end"))
    try:
        while True:
            if time.monotonic()-started>max_seconds:raise FeedLimit()
            chunk=reader.read(65536)
            if not chunk:break
            read+=len(chunk)
            if read>max_bytes:raise FeedLimit()
            probe=(tail+chunk).upper()
            if b"<!ENTITY" in probe:raise DiagnosticError("XML-Entitäten abgelehnt")
            for decl in re.finditer(rb"<!DOCTYPE[^>]*>",probe):
                if not re.fullmatch(rb'<!DOCTYPE\s+TV(?:\s+SYSTEM\s+["\']XMLTV\.DTD["\'])?\s*>',decl.group(0)):
                    raise DiagnosticError("Unbekannte XML-DTD abgelehnt")
            tail=probe[-128:];parser.feed(chunk)
            for event,elem in parser.read_events():
                if root is None and event=="start":
                    root=elem
                    if root.tag.rsplit("}",1)[-1]!="tv":raise DiagnosticError("Kein XMLTV")
                if event!="end":continue
                tag=elem.tag.rsplit("}",1)[-1]
                if tag=="channel":
                    key=elem.attrib.get("id","").strip().casefold()
                    if key in all_ids:ids_seen.add(key)
                    names={n for child in elem if child.tag.rsplit("}",1)[-1]=="display-name" and (n:=station(child.text))}
                    for n in mapping.get(key,()):
                        if names and n not in names and key in named_ids[n]:wrong_ids[n].add(key)
                    for n in names:
                        if key:mapping[key].add(n)
                    for n in names:channels_named[n].add(key)
                    if root is not None:root.clear()
                elif tag=="programme":
                    key=elem.attrib.get("channel","").strip().casefold()
                    if key in all_ids or key in mapping:
                        a,b=xmltime(elem.attrib.get("start")),xmltime(elem.attrib.get("stop"))
                        if a is not None and b is not None and a<=now<b:
                            title=next((x for child in elem if child.tag.rsplit("}",1)[-1]=="title" and (x:=clean_title(child.text))),"")
                            if title:
                                if key in all_ids:now_ids.add(key)
                                for n in mapping.get(key,()):
                                    titles_named[n].add(title)
                                    if key in named_ids[n]:current[n].add(title)
                    if root is not None:root.clear()
        parser.close()
    except FeedLimit:complete=False
    return complete,ids_seen,now_ids,current,channels_named,titles_named,wrong_ids

def main():
    cfg=inventory()
    streams=json_api(cfg,"get_live_streams")
    if not isinstance(streams,list):raise DiagnosticError("Anbieter-Senderliste nicht als Liste")
    streams=[s for s in streams if isinstance(s,dict)]
    def epgid(s):
        value=str(s.get("epg_channel_id") or "").strip().casefold()
        return value if value not in ("","null","none") else ""
    all_ids={value for s in streams if (value:=epgid(s))}
    ids={n:set() for n in STATIONS}
    titles={n:set() for n in STATIONS}
    ext_titles={}
    now=int(time.time())
    print("Live-Katalog:",len(streams),"Varianten |",len(all_ids),"verschiedene EPG-IDs |",
          sum(not epgid(s) for s in streams),"ohne ID",flush=True)
    for index,name in enumerate(STATIONS):
        variants=[s for s in streams if station(s.get("name"))==name and str(s.get("stream_id","")).isdigit()]
        ids[name]={value for s in variants if (value:=epgid(s))}
        print(f"\n{name}: {len(variants)} Varianten | EPG-ID {sum(bool(epgid(s)) for s in variants)}/{len(variants)} ({len(ids[name])} verschiedene)",flush=True)
        picked=[]
        for s in variants:
            if not picked or epgid(s)!=epgid(picked[0]):
                picked.append(s)
            if len(picked)>=(2 if index<4 else 1):break
        if index<4 and len(picked)==1 and len(variants)>1:picked.append(variants[1])
        for number,s in enumerate(picked,1):
            values=[]
            for action,extra,tag in (("get_short_epg",{"limit":12},"Kurz"),("get_simple_data_table",{},"Voll")):
                try:
                    shape,total,valid,active,unique,future,seen=guide_stats(json_api(cfg,action,stream_id=str(s["stream_id"]),**extra),now)
                    titles[name].update(seen)
                    app_shape="A" if shape in ("epg_listings","epg.epg_listings") else "?"
                    values.append(f"{tag} {total}/{valid}/{active}/{unique}/{future}[{app_shape}]")
                except Exception as e:values.append(f"{tag} {report_error(e)}")
                time.sleep(.15)
            print(f" V{number}: "+" | ".join(values),flush=True)
        info,ext=external(name,now);ext_titles[name]=ext
        print(" EpiSmart:",info,"| Titelabgleich Anbieter:",("ja" if ext & titles[name] else "nein") if ext and titles[name] else "-",flush=True)
    print("\nXMLTV Anbieter-Standardfeed (ein Durchlauf):",flush=True)
    try:
        with open_url(endpoint(cfg,"/xmltv.php"),"application/xml,text/xml,*/*") as response:
            complete,matched,active,current,channels,names,wrong=analyze_xml(stream_reader(response),all_ids,ids,now)
        print("Vollständig" if complete else "Teilweise (Limit, Nullwerte nicht abschließend)",flush=True)
        print(f"Gesamte Playlist: {len(matched)}/{len(all_ids)} IDs im XMLTV, davon {len(active)} mit aktueller Sendung.",flush=True)
        for n in STATIONS:
            exact=ids[n]&matched
            now_exact=ids[n]&active
            compare="-" if not titles[n] or not current[n] else ("ja" if titles[n]&current[n] else "nein")
            print(f" {n}: ID {len(exact)}/{len(ids[n])}, jetzt {len(now_exact)}, Namenskandidaten {len(channels[n])}, falsche ID {len(wrong[n])}, Titelabgleich {compare}",flush=True)
    except Exception as e:print(" XMLTV:",report_error(e),flush=True)
    print("Kurz/Voll: Zeilen/gültig/jetzt mit Titel/versch. Titel/Zukunft; [A]=App-kompatibles Listenformat.",flush=True)
    print("Fertig. Keine Zugangsdaten ausgegeben oder Streams gestartet.",flush=True)

if __name__=="__main__":
    try:main()
    except (Exception,KeyboardInterrupt) as e:
        print("ABBRUCH:",str(e) if isinstance(e,DiagnosticError) else type(e).__name__,"(keine Daten geändert)",flush=True)
        raise SystemExit(1)
