#!/usr/bin/env python3
"""Read-only EPG source comparison for Daniel’s own 4K playlist. No streams or writes."""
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

# The prior counts were per stream_id, not cumulative. Compare the actual
# titles/windows with the public external guide and the exact provider ID.
import hashlib
import html
import unicodedata
from email.utils import parsedate_to_datetime
from dataclasses import dataclass

@dataclass(frozen=True)
class Event:
    start: int
    end: int
    title: str
    key: str
    pos: int = -1
    tag: str = ""

def decode_title(raw):
    s=str(raw or "").strip()
    if not s:return ""
    t=re.sub(r"\s+","",s)
    if len(t)>=4 and len(t)%4!=1 and re.fullmatch(r"[A-Za-z0-9+/]*={0,2}",t):
        try:
            b=base64.b64decode(t+"="*(-len(t)%4),validate=True)
            plain=b.decode("utf-8")
            if base64.b64encode(b).decode().rstrip("=")==t.rstrip("=") and plain.strip() and all(not unicodedata.category(c).startswith("C") or c in "\n\r\t" for c in plain):
                s=plain
        except (ValueError,UnicodeError):pass
    return re.sub(r"\s+"," ",html.unescape(s)).strip()[:300]

def title_key(s):
    s=unicodedata.normalize("NFKC",s).casefold()
    s=re.sub(r"[\[(](?:neu|new|wdh\.?|live|hd|uhd|ut|\d{4})[\])]"," ",s)
    return re.sub(r"[^\w]+"," ",s,flags=re.UNICODE).strip()

def label_time(seconds):
    return dt.datetime.fromtimestamp(seconds,BERLIN).strftime("%d.%m. %H:%M")

def stable_id(s):
    return hashlib.sha256(str(s).encode()).hexdigest()[:10]

def safe_title(s,cfg):
    # Do not let untrusted titles leak credentials or inject terminal escapes.
    s=re.sub(r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]"," ",s)
    s=re.sub(r"(?i)https?://\S+","[URL]",s)
    for k in ("xtream_username","xtream_password","xtream_server"):
        token=str(cfg.get(k) or "")
        if token:s=s.replace(token,"[redacted]")
    return s[:140]

def event_label(e,cfg):
    if e is None:return "—"
    return f"{label_time(e.start)}–{label_time(e.end)} {safe_title(e.title,cfg)}"

def active(rows,now):
    return [e for e in rows if e.start<=now<e.end]

def upcoming(rows,now):
    return min((e for e in rows if e.start>now),key=lambda e:e.start,default=None)

def xmltime_strict(text):
    m=re.fullmatch(r"(\d{12})(\d{2})?\s*(Z|UTC|GMT|[+-]\d{2}:?\d{2})?",str(text or "").strip())
    if not m:return None
    d,s,offset=m.groups()
    try:
        local=dt.datetime.strptime(d+(s or "00"),"%Y%m%d%H%M%S")
        tz=UTC if not offset or offset in ("Z","UTC","GMT") else dt.datetime.strptime(offset,"%z").tzinfo
        return int(local.replace(tzinfo=tz).timestamp())
    except (ValueError,OverflowError):return None

def parse_timestamp(value):
    try:
        s=str(value or "").strip()
        if not re.fullmatch(r"\d+(?:\.0+)?",s):return None
        n=int(s.split(".")[0])
        if n>=100_000_000_000_000:n//=1_000_000
        elif n>=100_000_000_000:n//=1000
        return n if 946684800<=n<=4102444800 else None
    except (TypeError,ValueError,OverflowError):return None

def text_time(value,zone):
    s=str(value or "").strip()
    if not s or parse_timestamp(s) is not None:return None
    try:
        t=dt.datetime.fromisoformat(s.replace("Z","+00:00"))
        return int((t if t.tzinfo else t.replace(tzinfo=zone)).timestamp())
    except (TypeError,ValueError,OverflowError):return xmltime_strict(s)

def decode_rows(body,now,zone):
    shape,raw=get_rows(body)
    events=[]; offsets=collections.Counter(); bad=0
    for pos,row in enumerate(raw[:100_000]):
        if not isinstance(row,dict):bad+=1;continue
        # The epoch is authoritative when available. Compare text separately.
        a=next((x for k in START if (x:=parse_timestamp(row.get(k))) is not None),None)
        b=next((x for k in END if (x:=parse_timestamp(row.get(k))) is not None),None)
        ta=next((x for k in ("start","start_time","begin") if (x:=text_time(row.get(k),zone)) is not None),None)
        tb=next((x for k in ("end","stop","end_time","stop_time") if (x:=text_time(row.get(k),zone)) is not None),None)
        if a is not None and ta is not None:offsets[("start",a-ta)]+=1
        if b is not None and tb is not None:offsets[("end",b-tb)]+=1
        a=a if a is not None else ta;b=b if b is not None else tb
        s=decode_title(row.get("title") or row.get("name"))
        if a is None or b is None or not 0<b-a<=7*86400 or not s:
            bad+=1;continue
        tag=str(row.get("epg_id") or row.get("channel_id") or "")
        events.append(Event(a,b,s,title_key(s),pos,stable_id(tag) if tag else "—"))
    return shape,len(raw),sorted(events,key=lambda e:(e.start,e.end,e.key)),offsets,bad

def json_meta(cfg,action=None,**params):
    args=dict(params)
    if action:args["action"]=action
    with open_url(endpoint(cfg,"/player_api.php",**args),"application/json") as response:
        payload=stream_reader(response).read(MAX_JSON+1)
        if len(payload)>MAX_JSON:raise DiagnosticError("JSON-Limit überschritten")
        clock=None
        try:clock=round(parsedate_to_datetime(response.headers.get("Date")).timestamp()-time.time())
        except (ValueError,TypeError,AttributeError,OverflowError):pass
        return json.loads(payload),clock

def server_time(cfg):
    zone=BERLIN
    try:
        body,date_delta=json_meta(cfg)
        info=body.get("server_info",{}) if isinstance(body,dict) else {}
        timezone=str(info.get("timezone") or "")
        declared=False
        try:
            if timezone:
                zone=ZoneInfo(timezone)
                declared=True
        except (ValueError,KeyError):pass
        epoch_server=parse_timestamp(info.get("timestamp_now"))
        print("Anbieter-Zeit:",zone.key if declared else "nicht deklariert (Vergleich Berlin)",
              "| HTTP-Date-Abweichung (s):",date_delta,"| server_info.timestamp_now minus UTC (s):",
              round(epoch_server-time.time()) if epoch_server is not None else "—",flush=True)
    except Exception as e:print("Anbieter-Zeit:",report_error(e),flush=True)
    return zone

def report_rows(label,body,now,zone,cfg):
    shape,total,rows,offsets,bad=decode_rows(body,now,zone)
    current=active(rows,now)
    after=upcoming(rows,now)
    print(f"  {label}: {total} Zeilen, {len(rows)} gültig, {len(current)} aktuell, {bad} ungültig; erste 256: {sum(e.pos<256 for e in current)} aktuell.",flush=True)
    for e in current[:5]:
        print(f"    JETZT [{e.pos+1}, G={e.tag}] {event_label(e,cfg)}",flush=True)
    if len(current)>5:print("    Weitere aktuelle Zeilen:",len(current)-5,flush=True)
    print("    DANACH:",event_label(after,cfg),flush=True)
    if offsets:print("    Zeitfelder Text/Epoch delta(s):",", ".join(f"{k} {delta:+d}×{n}" for ((k,delta),n) in offsets.most_common(5)),flush=True)
    return rows

def epgid(s):
    k=str(s.get("epg_channel_id") or "").strip()
    return k if k.lower() not in ("","null","none") else ""

def xml_events(reader,wanted,now,max_seconds=105):
    """Streaming parse: exact provider IDs; bounded input, no raw files."""
    root=None;read=0;tail=b"";started=time.monotonic();complete=True
    parser=ET.XMLPullParser(events=("start","end"))
    out=collections.defaultdict(list);names=collections.defaultdict(set)
    try:
        while True:
            if time.monotonic()-started>max_seconds:raise FeedLimit()
            chunk=reader.read(65536)
            if not chunk:break
            read+=len(chunk)
            if read>MAX_XML:raise FeedLimit()
            probe=(tail+chunk).upper()
            if b"<!ENTITY" in probe:raise DiagnosticError("XML-Entitäten abgelehnt")
            for decl in re.finditer(rb"<!DOCTYPE[^>]*>",probe):
                if not re.fullmatch(rb'<!DOCTYPE\s+TV(?:\s+SYSTEM\s+["\']XMLTV\.DTD["\'])?\s*>',decl.group(0)):
                    raise DiagnosticError("Unbekannte XML-DTD abgelehnt")
            tail=probe[-256:]
            parser.feed(chunk)
            for ev,elem in parser.read_events():
                tag=elem.tag.rsplit("}",1)[-1]
                if root is None and ev=="start":
                    root=elem
                    if tag!="tv":raise DiagnosticError("Kein XMLTV")
                if ev!="end":continue
                if tag=="channel":
                    k=elem.attrib.get("id","")
                    if k in wanted:
                        for child in elem:
                            if child.tag.rsplit("}",1)[-1]=="display-name":
                                if n:=station(child.text):names[k].add(n)
                    if root is not None:root.clear()
                elif tag=="programme":
                    k=elem.attrib.get("channel","")
                    if k in wanted:
                        a,b=xmltime_strict(elem.attrib.get("start")),xmltime_strict(elem.attrib.get("stop"))
                        if a is not None and b is not None and a<b and b>=now-2*86400 and a<=now+2*86400:
                            title=next((re.sub(r"\s+"," ",str(c.text or "")).strip()[:300] for c in elem if c.tag.rsplit("}",1)[-1]=="title" and str(c.text or "").strip()),"")
                            if title:
                                if len(out[k])>=2000:raise FeedLimit()
                                out[k].append(Event(a,b,title,title_key(title)))
                    if root is not None:root.clear()
        parser.close()
    except FeedLimit:complete=False
    return complete,{k:sorted(set(rows),key=lambda e:(e.start,e.end,e.key)) for k,rows in out.items()},names

def offsets(a,b):
    # Only compare exact normalized titles and one vote per distinct
    # (title,start). Report evidence; never correct either feed here.
    ax=list({(e.key,e.start):e for e in a if e.key}.values())
    bx=list({(e.key,e.start):e for e in b if e.key}.values())
    if not ax or not bx:return None
    lo=min(e.start for e in bx);hi=max(e.start for e in bx)
    index=collections.defaultdict(list)
    for e in bx:index[e.key].append(e.start)
    rates=[]
    for shift in range(-720,721,15):
        delta=shift*60
        window=[e for e in ax if lo<=e.start+delta<=hi]
        if len(window)<12:continue
        hits=sum(any(abs(t-(e.start+delta))<=180 for t in index.get(e.key,())) for e in window)
        rates.append((hits/len(window),hits,len(window),shift))
    if not rates:return None
    ranked=sorted(rates,key=lambda x:(-x[0],-x[2],abs(x[3]),x[3]))
    best=ranked[0];zero=next((x[0] for x in rates if x[3]==0),None)
    runner=ranked[1][0] if len(ranked)>1 else None
    proven=best[3]!=0 and best[0]>=.7 and zero is not None and zero<=.3 and runner is not None and best[0]-runner>=.3
    return best,zero,runner,proven

def duplicate_offsets(rows):
    by=collections.defaultdict(list);votes=collections.Counter()
    for e in set(rows):
        if e.key:by[(e.key,e.end-e.start)].append(e.start)
    for times in by.values():
        times=sorted(set(times))
        for i,a in enumerate(times):
            for b in times[i+1:]:
                d=b-a
                if d>43200:break
                if d>=900 and d%900==0:votes[d//60]+=1
    return votes.most_common(3)

def external_compare(name,now,cfg):
    key=EXTERNAL[name]
    qs=urllib.parse.urlencode({"name":key})
    for label,base in (("öffentlich","https://api.epimediahub.com"),("lokal","http://127.0.0.1:8787")):
        try:
            req=urllib.request.Request(base+"/v1/smart-epg?"+qs,headers={"Host":"api.epimediahub.com","Accept":"application/json"})
            with urllib.request.build_opener(NoRedirect()).open(req,timeout=5) as r:
                body=json.loads(r.read(128*1024+1))
            status=body.get("status")
            if status not in {"verified","conflict","single-source","unmapped","unavailable","unverified"}:status="sonstiges"
            station_ok=str(body.get("station","")).casefold()==key.casefold()
            fresh=isinstance(body.get("expires"),(int,float)) and body["expires"]>now
            titles=[]
            for e in body.get("events",[]):
                if not isinstance(e,dict):continue
                try:a=int(e["start"]);b=int(e["end"])
                except (KeyError,TypeError,ValueError):continue
                if a<=now<b:titles.append(safe_title(str(e.get("title") or ""),cfg))
            print(f"  EpiSmart {label}: HTTP 200 / {status} / richtige ID={station_ok} / frisch={fresh} / aktuell: {' | '.join(titles[:3]) or '—'}",flush=True)
        except Exception as e:print(f"  EpiSmart {label}: {report_error(e)}",flush=True)

def main():
    cfg=inventory()
    zone=server_time(cfg)
    streams=json_api(cfg,"get_live_streams")
    if not isinstance(streams,list):raise DiagnosticError("Anbieter-Senderliste nicht als Liste")
    streams=[s for s in streams if isinstance(s,dict)]
    targets={n:[s for s in streams if station(s.get("name"))==n and str(s.get("stream_id","")).isdigit()] for n in STATIONS}
    ids={n:{epgid(s) for s in rows if epgid(s)} for n,rows in targets.items()}
    wanted=set().union(*ids.values())
    # Freeze UTC time for comparisons; show local time in all output.
    now=int(time.time())
    print("\nMesszeit Berlin:",label_time(now),"| UTC",dt.datetime.fromtimestamp(now,UTC).isoformat(),flush=True)
    full_by_station={}
    for i,n in enumerate(STATIONS):
        rows=targets[n]
        present=[s for s in rows if epgid(s)]
        missing=[s for s in rows if not epgid(s)]
        picked=(present or missing)[:1]
        if i<4 and picked:
            other=next((s for s in rows if s is not picked[0] and epgid(s)!=epgid(picked[0])),None)
            if other is None:other=next((s for s in rows if s is not picked[0]),None)
            if other is not None:picked.append(other)
        print(f"\n{n}: {len(rows)} Varianten, {len(present)} mit ID, {len(missing)} ohne ID,",flush=True)
        for j,s in enumerate(picked):
            ref=str(s["stream_id"])
            print(f" Variante {j+1} {safe_title(str(s.get('name') or ''),cfg)} / EPG-ID {'vorhanden' if epgid(s) else 'FEHLT'}",flush=True)
            for action,ext,label in (("get_short_epg",{"limit":12},"Kurz"),("get_simple_data_table",{},"Voll")):
                try:
                    body,_=json_meta(cfg,action,stream_id=ref,**ext)
                    parsed=report_rows(label,body,now,zone,cfg)
                    if label=="Voll":
                        print("    Interner Abstand (Min. × gleiche Titel/Länge):",duplicate_offsets(parsed),flush=True)
                        if j==0 and epgid(s):full_by_station[n]=(epgid(s),parsed)
                except Exception as e:print(f"  {label}: {report_error(e)}",flush=True)
                time.sleep(.2)
        external_compare(n,now,cfg)
    print("\nAnbieter-XMLTV, einmalig (exakte IDs, keine Namensersetzung):",flush=True)
    if wanted:
        try:
            with open_url(endpoint(cfg,"/xmltv.php"),"application/xml,text/xml,*/*") as response:
                complete,xml,names=xml_events(stream_reader(response),wanted,now)
            print("XMLTV vollständig" if complete else "XMLTV teilweise (Limit, Vergleich nicht abschließend)",flush=True)
            for n in STATIONS:
                print(f" {n}:",flush=True)
                for k in sorted(ids[n]):
                    rows=xml.get(k,[])
                    print(f"  ID {stable_id(k)}, {len(rows)} Ereignisse, Name passt: {n in names.get(k,set()) if names.get(k) else 'unbekannt'}",flush=True)
                    for e in active(rows,now)[:5]:print("   JETZT",event_label(e,cfg),flush=True)
                    if not active(rows,now):print("   JETZT —",flush=True)
                    print("   DANACH",event_label(upcoming(rows,now),cfg),flush=True)
                    direct=full_by_station.get(n)
                    if direct and direct[0]==k:
                        ev=offsets(direct[1],rows)
                        if ev:
                            best,zero,runner,proven=ev
                            print(f"   Voll → XMLTV: bester Versatz {best[3]:+d} min, Treffer {best[1]}/{best[2]} ({best[0]:.0%}), Null={zero if zero is not None else '—'}, Zweiter={runner if runner is not None else '—'}, starkes Indiz={proven}",flush=True)
                        else:print("   Voll → XMLTV: nicht genug vergleichbare Titel",flush=True)
        except Exception as e:print("XMLTV:",report_error(e),flush=True)
    print("\nMessung fertig. Keine Streams gestartet, keine DB-Änderung, keine Zugangsdaten ausgegeben.",flush=True)
    print("Ein Versatz zeigt einen Unterschied, beweist nicht, welche Quelle richtig ist. Bitte JETZT-Titel mit IBO oder offiziellem Programm vergleichen.",flush=True)

if __name__=="__main__":
    try:main()
    except (Exception,KeyboardInterrupt) as e:
        print("ABBRUCH:",str(e) if isinstance(e,DiagnosticError) else type(e).__name__,"(keine Daten geändert)",flush=True)
        raise SystemExit(1)
