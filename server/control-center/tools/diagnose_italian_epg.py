#!/usr/bin/env python3
"""Read-only, bounded EPG probe using dedicated analysis playlists only.
No customer playlists, credentials, URLs, titles, stream playback or DB writes.
"""
import argparse
import datetime as dt
import json
import re
import sqlite3
import time
from pathlib import Path
from urllib.parse import urlsplit, urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request
from zoneinfo import ZoneInfo
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def api(cfg,action,**kw):
    base=str(cfg.get("xtream_server","")).rstrip("/")
    parts=urlsplit(base)
    if parts.scheme not in ("https","http") or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError("Ungültige Anbieteradresse")
    user,pw=cfg.get("xtream_username"),cfg.get("xtream_password")
    if not isinstance(user,str) or not isinstance(pw,str) or not user or not pw:raise ValueError("Keine Analyse-Zugangsdaten")
    url=base+"/player_api.php?"+urlencode({"username":user,"password":pw,"action":action,**kw})
    try:
        with build_opener(NoRedirect()).open(Request(url,headers={"Accept":"application/json","User-Agent":"EpiMediaHub EPG Diagnostics"}),timeout=15) as response:
            data=response.read(32*1024*1024+1)
            if len(data)>32*1024*1024:raise ValueError("Antwort zu groß")
            return json.loads(data)
    except Exception as e:
        # Never report exception text, which may contain a request URL.
        raise RuntimeError(f"Anbieterabfrage fehlgeschlagen: {type(e).__name__}") from None
def station(value):
    s=str(value).strip().upper()
    s=re.sub(r'^\s*[|\[({]*(?:IT|ITA|ITALY|ITALIA)(?:[|\])}:_-]+\s*|\s+)(?=\D)','',s)
    s=re.sub(r'\b(?:FHD|UHD|HD|SD|4K|8K|HEVC|H\.?26[45]|VIP|RAW|BACKUP)\b','',s)
    # No time-shifted variants or fuzzy names.
    if '+' in s:return None
    s=re.sub(r'[^A-Z0-9]','',s)
    return {"ITALIA1":"Italia 1","CANALE5":"Canale 5","RETE4":"Rete 4"}.get(s)
def epoch(row,keys,zone):
    for k in keys:
        v=row.get(k)
        if v in (None,""):continue
        try:
            n=int(v)
            if n>100000000000:n//=1000
            if 1_000_000_000<n<4_000_000_000:return n
        except (ValueError,TypeError):
            try:
                x=dt.datetime.fromisoformat(str(v).replace("Z","+00:00"))
                return int((x if x.tzinfo else x.replace(tzinfo=zone)).timestamp())
            except (ValueError,OverflowError):pass
    return None
def assess(body,now):
    if not isinstance(body,dict):return "kein Objekt"
    data=body.get("epg_listings")
    if not isinstance(data,list):
        e=body.get("epg")
        data=e.get("epg_listings") if isinstance(e,dict) else None
    if not isinstance(data,list):return "keine EPG-Liste"
    try:zone=ZoneInfo(str((body.get("server_info") or {}).get("timezone","Europe/Rome")))
    except Exception:zone=ZoneInfo("Europe/Rome")
    valid=current=future=0
    for row in data[:100000]:
        if not isinstance(row,dict):continue
        start=epoch(row,("start_timestamp","start_ts","start"),zone)
        end=epoch(row,("stop_timestamp","end_timestamp","stop_ts","end","stop"),zone)
        if start is None or end is None or end<=start:continue
        valid+=1;current+=int(start<=now<end);future+=int(now<start)
    return f"Einträge={len(data)}, gültige Zeitfenster={valid}, aktuell={current}, zukünftig={future}"
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--playlist",help="Exakter Name einer aktiven Analyse-Playlist")
    parser.add_argument("--db",default="/var/lib/epimediahub/provisioning.db")
    args=parser.parse_args()
    con=sqlite3.connect(Path(args.db).resolve().as_uri()+"?mode=ro",uri=True)
    con.execute("PRAGMA query_only=ON")
    rows=con.execute("SELECT name,config_json FROM skip_analysis_playlists WHERE archived=0 AND expires_at>?",(int(time.time()),)).fetchall()
    con.close()
    if not args.playlist:
        print("Aktive Analyse-Playlists (nur Namen):")
        for name,_ in rows:print(str(name).replace("\n"," ")[:80])
        print("Erneut mit --playlist 'NAME' ausführen.")
        return
    matches=[cfg for name,cfg in rows if name.casefold()==args.playlist.casefold()]
    if len(matches)!=1:raise ValueError("Analyse-Playlist fehlt oder Name ist mehrdeutig.")
    cfg=json.loads(matches[0])
    streams=api(cfg,"get_live_streams")
    if not isinstance(streams,list):raise ValueError("Senderliste nicht verfügbar")
    now=int(time.time())
    for name in ("Italia 1","Canale 5","Rete 4"):
        variants=[s for s in streams if isinstance(s,dict) and station(s.get("name"))==name and str(s.get("stream_id","")).isdigit()]
        print(f"\n{name}: {len(variants)} exakte Varianten")
        for i,s in enumerate(variants[:3],1):
            print(f"  Variante {i} | Anbieter-EPG-ID {'vorhanden' if s.get('epg_channel_id') else 'fehlt'}")
            for action,extra in (("get_short_epg",{"limit":12}),("get_simple_data_table",{})):
                try:print("   ",action,assess(api(cfg,action,stream_id=str(s["stream_id"]),**extra),now))
                except RuntimeError as e:print("   ",action,str(e))
    print("\nHinweis: Zeitfenster ohne Zeitzoneninfo werden als Europe/Rome interpretiert; keine Zugangsdaten ausgegeben.")
if __name__=="__main__":
    try:main()
    except Exception as e:
        print("ABBRUCH:",type(e).__name__,str(e) if isinstance(e,(ValueError,RuntimeError)) else "Details nicht ausgegeben")
        raise SystemExit(1)
