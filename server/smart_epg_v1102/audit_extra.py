#!/usr/bin/env python3
"""Read-only test of missing-country mappings. Never activate candidate sources."""
import io,json,re,time
import xml.etree.ElementTree as ET
from collections import defaultdict
from smart_epg import fetch,xmltv_bytes,stamp,agrees
def load(url,now):
    raw=xmltv_bytes(fetch(url))
    p=ET.iterparse(io.BytesIO(raw),events=("start","end"))
    _,root=next(p)
    if root.tag!="tv":raise ValueError("Not XMLTV")
    data=defaultdict(list)
    for action,e in p:
        if action!="end":continue
        if e.tag=="programme":
            try:
                a,b=stamp(e.get("start")),stamp(e.get("stop"))
                if a<=now<b:
                    cid=e.get("channel","")
                    k=re.sub(r"\.[a-z]{2}$","",cid.casefold())
                    k=re.sub(r"[\W_]+","",k)
                    title=(e.findtext("title") or "").strip()
                    if k and title:data[k].append(dict(id=cid,start=a,end=b,title=title))
            except (ValueError,TypeError):pass
        if e.tag in ("channel","programme"):root.remove(e)
    return data
def main():
    result={}
    blocked=set()
    for country,feed in (("es","ES1"),("al","AL1"),("tr","TR3")):
        try:
            now=int(time.time())
            a=load("https://free-epg.de/api/epg/"+country+".xml.gz",now)
            b=load("https://epgshare01.online/epgshare01/epg_ripper_"+feed+".xml.gz",now)
            matches=[]
            for k in sorted(a.keys()&b.keys()):
                if len(a[k])==len(b[k])==1:
                    p,q=a[k][0],b[k][0]
                    matches.append(dict(freeepg=p["id"],epgshare=q["id"],agreement=agrees(p,q)))
            result[feed]=matches
            print(feed,"Zuordnungen:",len(matches),"Uebereinstimmung:",sum(m["agreement"] for m in matches),flush=True)
            if country=="al":
                for m in matches:
                    if re.search(r"kosov|rtk|dukagjin|rtv21|^t7",m["epgshare"],re.I):
                        print("Kosovo:",m["epgshare"],"Vergleich:",m["agreement"],flush=True)
        except Exception as e:
            print(feed,"FEHLER",type(e).__name__,str(e),flush=True)
            if getattr(e,"code",None) in (403,429):break
    with open("epg-mapping-extra-test.json","w",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print("Test gespeichert; keine Quellen aktiviert.",flush=True)
if __name__=="__main__":main()
