#!/usr/bin/env python3
"""Read only local snapshot; publish aggregate counts, never programme data or credentials."""
import json,os,sys,time,tempfile
from pathlib import Path
from collections import Counter,defaultdict
sys.path.insert(0,"/opt/epimediahub/smart-epg")
from smart_epg import resolve,MAX_AGE
def summarize(snapshot,config,now):
    counts=Counter()
    countries=defaultdict(Counter)
    feeds=set()
    for sid,s in snapshot.get("stations",{}).items():
        status=resolve(snapshot,sid,"",now)["status"]
        counts[status]+=1
        countries[sid.split(":",1)[0]][status]+=1
        feeds.update(name for name,f in s.get("feeds",{}).items() if 0<=now-f.get("fetched",0)<=MAX_AGE)
    return dict(generated=snapshot.get("generated",0),updated=now,total=sum(counts.values()),verified=counts["verified"],conflict=counts["conflict"],other=sum(counts.values())-counts["verified"]-counts["conflict"],feeds=len(feeds),configured=sum(bool(s.get("enabled") or s.get("approved")) for s in config.get("sources",{}).values()),countries={k:dict(v) for k,v in sorted(countries.items())})
def main():
    s=json.loads(Path("/var/lib/epimediahub-smart-epg/snapshot.json").read_text())
    c=json.loads(Path("/etc/epimediahub-smart-epg/config.json").read_text())
    out=Path("/var/lib/epimediahub-epg-health/status.json")
    fd,name=tempfile.mkstemp(dir=out.parent)
    try:
        with os.fdopen(fd,"w") as f:json.dump(summarize(s,c,int(time.time())),f);f.flush();os.fsync(f.fileno())
        os.chmod(name,0o644);os.replace(name,out)
    finally:
        if os.path.exists(name):os.unlink(name)
if __name__=="__main__":main()
