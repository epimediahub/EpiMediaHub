#!/usr/bin/env python3
"""Read-only, bounded EPG diagnosis for a dedicated or explicitly selected owner test line."""
import argparse
import datetime as dt
import getpass
import gzip
import json
from pathlib import Path
import re
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from zoneinfo import ZoneInfo

STATIONS = ("Italia 1", "Canale 5", "Rete 4")
UTC = dt.timezone.utc
ROME = ZoneInfo("Europe/Rome")
MAX_JSON = 32 * 1024**2
MAX_XML = 64 * 1024**2

class DiagnosticError(Exception):
    pass

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def station(value):
    s = str(value or "").strip().upper()
    if "+" in s or re.search(r"\b(?:PLUS\s*1|TIMESHIFT)\b", s):
        return None
    s = re.sub(r"^\s*[|\[({]*(?:IT|ITA|ITALY|ITALIA)(?:[|\])}:_\-]+\s*|\s+)(?=\D)", "", s)
    # Italia 1 is the station, not an IT country prefix.
    s = re.sub(r"\b(?:FHD|UHD|HD|SD|4K|8K|HEVC|H\.?26[45]|VIP|RAW|BACKUP|50FPS|60FPS)\b", "", s)
    return {"ITALIA1": STATIONS[0], "CANALE5": STATIONS[1], "RETE4": STATIONS[2]}.get(re.sub(r"[^A-Z0-9]", "", s))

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

def inventory(playlist):
    with sqlite3.connect("file:/var/lib/epimediahub/provisioning.db?mode=ro", uri=True, timeout=10) as c:
        c.execute("PRAGMA query_only=ON")
        rows = c.execute("SELECT config_json FROM skip_analysis_playlists WHERE archived=0 AND expires_at>? AND name=? COLLATE NOCASE", (int(time.time()), playlist)).fetchall()
        if len(rows) == 1:
            print("Verwende ausschließlich die passende dedizierte Analyse-Playlist.", flush=True)
            return json.loads(rows[0][0])
        if len(rows) > 1:
            raise DiagnosticError("Analyse-Playlist mehrdeutig; keine automatische Auswahl")
        print("Keine gültige dedizierte Analyse-Playlist vorhanden.", flush=True)
        print("Nur dein eigenes persönliches Testkonto verwenden, niemals einen fremden Kunden.", flush=True)
        if input("Ist dies dein eigenes Testkonto? [JA]: ").strip() != "JA":
            raise DiagnosticError("Kein eigenes Testkonto bestätigt")
        owner = getpass.getpass("Exakter Name DEINES Testkunden im Dashboard (verdeckt): ").strip()
        if not owner:
            raise DiagnosticError("Name fehlt")
        rows = c.execute("""SELECT p.config_json FROM customer_playlists p JOIN customers c ON c.id=p.customer_id
          WHERE c.name=? COLLATE NOCASE AND p.name=? COLLATE NOCASE AND c.enabled=1 AND p.enabled=1""", (owner, playlist)).fetchall()
        if len(rows) != 1:
            raise DiagnosticError("Eigene aktive Playlist nicht eindeutig gefunden; kein Zugriff durchgeführt")
        print("Verwende ausschließlich die bestätigte persönliche Test-Playlist.", flush=True)
        return json.loads(rows[0][0])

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

def assess(body, now):
    shape, rows = get_rows(body)
    out = []
    for zone, tag in ((ROME,"Rom"),(UTC,"UTC")):
        valid = current = titles = future = 0
        for row in rows[:100000]:
            if not isinstance(row, dict):
                continue
            start, end = epoch(row, START, zone), epoch(row, END, zone)
            if start is None or end is None or end <= start:
                continue
            valid += 1
            if now < start: future += 1
            if start <= now < end:
                current += 1
                titles += bool(row.get("title") or row.get("name"))
        out.append(f"{tag}: gültig={valid}, jetzt={current}, Titel={titles}, Zukunft={future}")
    return f"{shape}, Zeilen={len(rows)} | " + " | ".join(out)

def xmltime(value):
    text = str(value or "").strip()
    for fmt in ("%Y%m%d%H%M%S %z", "%Y%m%d%H%M %z", "%Y%m%d%H%M%S", "%Y%m%d%H%M"):
        try:
            x = dt.datetime.strptime(text, fmt)
            return int((x if x.tzinfo else x.replace(tzinfo=ROME)).timestamp())
        except ValueError:
            pass
    return None

class FeedLimit(Exception):
    pass

def analyze_xml(reader, ids, now, max_bytes=MAX_XML, max_seconds=65):
    # No DTD/external entity support, bounded decompressed size and wall time.
    counts = {name:[0,0,0] for name in STATIONS} # channels/current/current with title
    mapping = defaultdict(set)
    for name, keys in ids.items():
        for key in keys:
            if key:
                mapping[str(key).casefold()].add(name)
    parser = ET.XMLPullParser(events=("start","end"))
    root = None
    read = 0; tail = b""; started = time.monotonic(); complete = True
    try:
        while True:
            if time.monotonic()-started>max_seconds: raise FeedLimit()
            chunk = reader.read(65536)
            if not chunk: break
            read += len(chunk)
            if read>max_bytes: raise FeedLimit()
            probe = (tail + chunk).upper()
            if b"<!ENTITY" in probe:
                raise DiagnosticError("XML-Entitäten abgelehnt")
            # XMLTV commonly declares its standard DTD; ElementTree does not fetch it.
            # Reject internal subsets and all other declarations.
            for decl in re.finditer(rb"<!DOCTYPE[^>]*>", probe):
                if not re.fullmatch(rb'<!DOCTYPE\s+TV(?:\s+SYSTEM\s+["\']XMLTV\.DTD["\'])?\s*>', decl.group(0)):
                    raise DiagnosticError("Unbekannte XML-DTD abgelehnt")
            tail = probe[-128:]
            parser.feed(chunk)
            for event, elem in parser.read_events():
                if root is None and event=="start":
                    root=elem
                    if root.tag.rsplit("}",1)[-1] != "tv":
                        raise DiagnosticError("Kein XMLTV")
                if event!="end": continue
                tag=elem.tag.rsplit("}",1)[-1]
                if tag=="channel":
                    key=elem.attrib.get("id","").casefold()
                    for child in elem:
                        if child.tag.rsplit("}",1)[-1]=="display-name":
                            n=station(child.text)
                            if n and key: mapping[key].add(n)
                    for n in mapping.get(key,()): counts[n][0]+=1
                    if root is not None: root.clear()
                elif tag=="programme":
                    key=elem.attrib.get("channel","").casefold()
                    names=mapping.get(key,())
                    if names:
                        start,end=xmltime(elem.attrib.get("start")),xmltime(elem.attrib.get("stop"))
                        if start is not None and end is not None and start<=now<end:
                            has_title=any(c.tag.rsplit("}",1)[-1]=="title" and bool((c.text or "").strip()) for c in elem)
                            for n in names:
                                counts[n][1]+=1; counts[n][2]+=has_title
                    if root is not None: root.clear()
        parser.close()
    except FeedLimit:
        complete=False
    return counts, complete

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--playlist",default="THE BEST")
    args=p.parse_args()
    cfg=inventory(args.playlist)
    streams=json_api(cfg,"get_live_streams")
    if not isinstance(streams,list):
        raise DiagnosticError("Anbieter-Senderliste nicht als Liste geliefert")
    now=int(time.time())
    ids={n:set() for n in STATIONS}
    print("EPG-Metadaten, keine Streams gestartet. UTC:",dt.datetime.now(UTC).strftime("%Y-%m-%d %H:%M"),flush=True)
    for n in STATIONS:
        variants=[s for s in streams if isinstance(s,dict) and station(s.get("name"))==n and str(s.get("stream_id","")).isdigit()]
        print(f"\n{n}: {len(variants)} direkte Varianten",flush=True)
        for s in variants:
            if s.get("epg_channel_id"): ids[n].add(str(s["epg_channel_id"]))
        for i,s in enumerate(variants[:3],1):
            print(f" Variante {i} | EPG-ID {'vorhanden' if s.get('epg_channel_id') else 'fehlt'}",flush=True)
            for action,extra in (("get_short_epg",{"limit":12}),("get_simple_data_table",{})):
                try: print("  "+action+" | "+assess(json_api(cfg,action,stream_id=str(s["stream_id"]),**extra),now),flush=True)
                except Exception as e: print("  "+action+" | "+report_error(e),flush=True)
                time.sleep(.15)
    # Only the selected account's configured metadata feed; use Xtream XMLTV if none configured.
    configured=str(cfg.get("epg_url") or "").strip()
    url=check_url(configured) if configured else endpoint(cfg,"/xmltv.php")
    print("\nXMLTV-Abfrage ("+("konfigurierter Feed" if configured else "Anbieter-Standardfeed")+")",flush=True)
    try:
        with open_url(url,"application/xml,text/xml,*/*") as response:
            counts,complete=analyze_xml(stream_reader(response),ids,now)
        print("XMLTV vollständig gelesen" if complete else "XMLTV teilweise gelesen (Zeit-/Größenlimit); Nullwerte nicht abschließend",flush=True)
        for n in STATIONS:
            c,j,t=counts[n];print(f" {n}: EPG-Kanäle={c}, jetzt={j}, Titel={t}",flush=True)
    except Exception as e:
        print("XMLTV | "+report_error(e),flush=True)
    print("Diagnose abgeschlossen. Keine Zugangsdaten ausgegeben.",flush=True)

if __name__=="__main__":
    try: main()
    except (Exception,KeyboardInterrupt) as e:
        # Never output exception details; URL/userinfo could be embedded.
        print("ABBRUCH:",str(e) if isinstance(e,DiagnosticError) else type(e).__name__, "(keine Daten geändert)",flush=True)
        raise SystemExit(1)
