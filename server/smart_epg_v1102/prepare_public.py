#!/usr/bin/env python3
"""Enable operator-authorized provider comparison without claiming independent origins or licenses."""
import json,re
from pathlib import Path
from smart_epg import key
from collections import defaultdict
def build(cfg):
    cfg["family_test"]=False
    cfg["provider_agreement"]=True
    for name,s in cfg["sources"].items():
        if name.startswith("freeepg_"):provider="freeepg";host="https://free-epg.de/api/epg/"
        elif name.startswith("epgshare_"):provider="epgshare";host="https://epgshare01.online/epgshare01/"
        else:raise ValueError("Unexpected provider")
        if not s["url"].startswith(host):raise ValueError("Unexpected feed URL")
        s.update(approved=False,authoritative=False,independence="",enabled=True,comparison_provider=provider)
    aliases=defaultdict(set)
    for sid,s in cfg["stations"].items():
        for a in [sid]+s["aliases"]:aliases[key(a)].add(sid)
    known=[("de","rtl",["RTL","RTL HD","RTL UHD"],""),("de","prosiebenmaxx",["ProSieben MAXX","ProSieben MAXX HD","Pro7 MAXX"],""),("de","daserste",["Das Erste","Das Erste HD","ARD"],"ard"),("de","zdf",["ZDF","ZDF HD"],"zdf"),("it","rai1",["Rai 1","Rai 1 HD","Rai Uno"],"rai")]
    for country,canonical,names,provider in known:
        hits=[sid for sid in cfg["stations"] if sid.startswith(country+":") and re.sub(r"[^a-z0-9]","",sid.split(":",1)[1].casefold().removesuffix("."+country))==canonical]
        if len(hits)!=1:
            print("Manuell pruefen:",country,canonical,file=__import__("sys").stderr);continue
        sid=hits[0];s=cfg["stations"][sid]
        for a in names:
            if aliases[key(a)]<= {sid}:
                if key(a) not in {key(x) for x in s["aliases"]}:s["aliases"].append(a)
                aliases[key(a)].add(sid)
        if provider:s["mediathek_provider"]=provider
    return cfg
if __name__=="__main__":
    cfg=build(json.loads(Path("/root/epg-config-candidate.json").read_text()))
    print(json.dumps(cfg,ensure_ascii=False),file=__import__("sys").stdout)
