#!/usr/bin/env python3
"""Build a non-active candidate configuration from existing local audit outputs."""
import argparse,json,os,tempfile
from pathlib import Path
from collections import defaultdict
def norm(s):return " ".join(s.casefold().split())
def build(first,extra):
    sources={}
    stations={}
    proposed=defaultdict(set)
    for country,feed,rows in [(c,c.upper()+"1",r) for c,r in first.items() if c in ("de","it","tr","pl","es","pt","al","gr")]+[(f[:2].lower(),f,r) for f,r in extra.items() if f in ("ES1","AL1","TR3")]:
        if not isinstance(rows,list):raise ValueError("Invalid audit rows")
        if not rows:continue
        a="freeepg_"+country
        z="epgshare_"+feed.lower()
        sources[a]=dict(url="https://free-epg.de/api/epg/"+country+".xml.gz",approved=False,authoritative=False,independence="")
        sources[z]=dict(url="https://epgshare01.online/epgshare01/epg_ripper_"+feed+".xml.gz",approved=False,authoritative=False,independence="")
        for row in rows:
            x,y=row["freeepg"],row["epgshare"]
            if not isinstance(x,str) or not isinstance(y,str) or not x.strip() or not y.strip():raise ValueError("Invalid channel ID")
            sid=country+":"+x
            s=stations.setdefault(sid,dict(aliases=[],channels={}))
            for source,cid in ((a,x),(z,y)):
                if source in s["channels"] and s["channels"][source]!=cid:raise ValueError("Conflicting channel mapping: "+sid)
                s["channels"][source]=cid
            for alias in (sid,x,y):proposed[norm(alias)].add(sid)
    known={"RTL.de":("RTL",),"ProSiebenMAXX.de":("ProSieben MAXX","Pro7 MAXX"),"DasErste.de":("Das Erste",),"ZDF.de":("ZDF",)}
    for cid,names in known.items():
        sid="de:"+cid
        if sid in stations:
            for name in names:proposed[norm(name)].add(sid)
    collisions=0
    for alias,sids in proposed.items():
        if len(sids)==1:
            sid=next(iter(sids))
            if alias!=norm(sid):stations[sid]["aliases"].append(alias)
        else:collisions+=1
    # The resolver always registers station IDs themselves.
    if any(len(proposed[norm(sid)])!=1 for sid in stations):raise ValueError("Ambiguous canonical station")
    return dict(sources=sources,stations=stations),collisions
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--first",type=Path,default=Path("/root/epg-mapping-test.json"))
    p.add_argument("--extra",type=Path)
    p.add_argument("--output",type=Path,default=Path("/root/epg-config-candidate.json"))
    a=p.parse_args()
    extra=a.extra
    if extra is None:
        candidates=sorted(Path("/tmp").glob("tmp.*/epg-mapping-extra-test.json"),key=lambda x:x.stat().st_mtime,reverse=True)
        if not candidates:raise SystemExit("Extra-Audit fehlt; --extra mit Dateipfad angeben")
        extra=candidates[0]
    if a.output.resolve()!=Path("/root/epg-config-candidate.json"):raise SystemExit("Nur separaten Entwurf schreiben")
    cfg,collisions=build(json.loads(a.first.read_text()),json.loads(extra.read_text()))
    if not cfg["stations"]:raise SystemExit("Keine Zuordnungen")
    fd,name=tempfile.mkstemp(prefix=".epg-candidate-",dir=a.output.parent)
    with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump(cfg,f,ensure_ascii=False,indent=2)
    os.replace(name,a.output)
    print("Vorlaeufige Sender:",len(cfg["stations"]))
    print("Mehrdeutige Aliase ausgeschlossen:",collisions)
    print("Quellen:",len(cfg["sources"]),"davon aktiv: 0")
    print("Entwurf:",a.output)
    print("Keine Aenderung am laufenden Dienst.")
if __name__=="__main__":main()
