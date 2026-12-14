#!/usr/bin/env python3
"""Internal source-quality audit: no production changes and no approval flags."""
import json, time, os, tempfile, re, io
from pathlib import Path
from collections import Counter, defaultdict
from smart_epg import fetch, xmltv_bytes, stamp, agrees, ET
CANDIDATE=Path("/root/epg-config-candidate.json")
REPORT=Path("/root/epg-quality-report.json")
def atomic_report(report):
    fd,name=tempfile.mkstemp(prefix=".epg-quality-",dir=REPORT.parent)
    with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
    os.replace(name,REPORT)
def audit(cfg,now):
    wanted=defaultdict(set)
    for s in cfg["stations"].values():
        for source,cid in s["channels"].items():wanted[source].add(cid)
    feeds={}
    errors={}
    blocked=set()
    for source,s in cfg["sources"].items():
        host=s["url"].split("/")[2]
        if host in blocked:
            errors[source]="Skipped after access restriction"
            continue
        try:
            raw=xmltv_bytes(fetch(s["url"]))
            rows=defaultdict(list)
            parser=ET.iterparse(io.BytesIO(raw),events=("start","end"))
            _,root=next(parser)
            if root.tag!="tv":raise ValueError("Not XMLTV")
            for action,e in parser:
                if action!="end":continue
                if e.tag=="programme":
                    cid=e.get("channel")
                    if cid in wanted[source]:
                        try:
                            a,b=stamp(e.get("start")),stamp(e.get("stop"))
                            title=(e.findtext("title") or "").strip()[:300]
                            if title and a<b and b>now and a<now+21600:
                                rows[cid].append(dict(start=a,end=b,title=title))
                        except (ValueError,OverflowError):pass
                if e.tag in ("channel","programme"):root.remove(e)
            feeds[source]=rows
            print(source,"OK",len(rows),"Sender mit Daten",flush=True)
        except Exception as e:
            errors[source]=str(e)
            print(source,"FEHLER",type(e).__name__,flush=True)
            if getattr(e,"code",None) in (403,429):blocked.add(host)
        time.sleep(2)
    counts=defaultdict(Counter)
    details={}
    for sid,s in cfg["stations"].items():
        country=sid.split(":",1)[0]
        groups=defaultdict(list)
        for source,cid in s["channels"].items():
            rows=feeds.get(source,{}).get(cid,[])
            if rows:groups[source.split("_",1)[0]].append((source,rows))
        left=groups["freeepg"];right=groups["epgshare"]
        n=0;ok=0;current_ok=False
        for _,a in left:
            for _,b in right:
                for p in a:
                    hits=[q for q in b if abs(q["start"]-p["start"])<=180]
                    n+=1
                    if len(hits)==1 and agrees(p,hits[0]):
                        ok+=1
                        if p["start"]<=now<p["end"] and hits[0]["start"]<=now<hits[0]["end"]:current_ok=True
        status=("missing" if not n else "consistent" if n>=3 and n==ok and current_ok else "review")
        counts[country][status]+=1
        details[sid]=dict(status=status,comparisons=n,agree=ok,current_agreement=current_ok)
    return dict(generated=now,countries={k:dict(v) for k,v in counts.items()},errors=errors,stations=details,notice="Agreement is not independence or licensing approval.")
if __name__=="__main__":
    cfg=json.loads(CANDIDATE.read_text())
    if any(s.get("approved") for s in cfg["sources"].values()):raise SystemExit("Expected inactive candidate")
    report=audit(cfg,int(time.time()))
    atomic_report(report)
    for c,stats in sorted(report["countries"].items()):
        print(c.upper(),"konsistent",stats.get("consistent",0),"pruefen",stats.get("review",0),"fehlend",stats.get("missing",0))
    print("Bericht:",REPORT,"; keine produktive Aenderung.")
