"""Explicit, confirmed support context. No media URLs, access tokens or account data.
Machine-stable issue/scope/language codes are translated by each UI, not by the API.
"""
import hashlib
import json
import re
import secrets
from . import catalog as K
from .support_store import clean_note, Refused, HEX, dumps

BUILD = 2101
LANGUAGES = {"de","en","it","tr","pl","es","fr","pt","ar","ru","sq","hr","sr","el","nl","other","unknown"}
VOD_ISSUES = {"wrong_language","subtitle","scene_wrong","wrong_metadata","vod_unavailable",
              "picture_stutter","no_picture","no_audio","av_sync","other"}
LIVE_ISSUES = {"live_unavailable","epg_wrong","picture_stutter","no_picture","no_audio","av_sync","subtitle","other"}

def label(value, limit):
    if not isinstance(value,str) or len(value)>limit or any(ord(ch)<32 for ch in value):
        raise Refused("Ungültige Medienangabe.")
    return clean_note(value,limit)

def context(value, issue):
    if not isinstance(value,dict) or not set(value)<= {"kind","scope","title","playlist","season","episode","expected","actual"}:
        raise Refused("Ungültige Medienangabe.")
    kind=value.get("kind")
    if kind not in {"live","movie","series","episode"} or issue not in (LIVE_ISSUES if kind=="live" else VOD_ISSUES):
        raise Refused("Ungültige Fehlerart.")
    scopes={"single","multiple","all","unknown"} if kind in {"live","movie"} else {"single","season","series","multiple","all","unknown"}
    scope=value.get("scope")
    if scope not in scopes:raise Refused("Ungültiger Umfang.")
    result={"kind":kind,"scope":scope}
    for k,n in (("title",160),("playlist",80)):
        if k in value:
            if cleaned:=label(value[k],n):result[k]=cleaned
    for k in ("season","episode"):
        if k in value:
            x=value[k]
            if kind not in {"series","episode"} or type(x) is not int or not 1<=x<=10000:
                raise Refused("Ungültige Folgenangabe.")
            result[k]=x
    if issue=="wrong_language":
        for k in ("expected","actual"):
            x=value.get(k)
            if x not in LANGUAGES:raise Refused("Ungültige Sprachangabe.")
            result[k]=x
    elif set(value)&{"expected","actual"}:raise Refused("Ungültige Sprachangabe.")
    return result

def submit(store,device,customer,aud,payload):
    # Reuse the production diagnostic/identity validation and daily limits.
    from epicare_service.store import validate_diag, encode, MAX_REPORTS_DAY
    if not isinstance(payload,dict) or set(payload)!={"id","issue","confirmed","diagnostic","context"}:
        raise Refused("Ungültige Meldung.")
    rid,issue=payload["id"],payload["issue"]
    if not isinstance(rid,str) or not HEX.fullmatch(rid) or issue not in K.ISSUES or payload["confirmed"] is not True:
        raise Refused("Ungültige Meldung.")
    diag=validate_diag(payload["diagnostic"])
    details=context(payload["context"],issue)
    raw=dumps(details)
    digest=hashlib.sha256(raw.encode()).hexdigest()
    now=store.clock()
    with store.tx() as c:
        state=store._device(c,device,customer)
        store._monitor_audience(c,device,aud)
        if state["build"]<BUILD or not store._flag(c,"support"):
            raise Refused("Support nicht verfügbar.")
        prior=c.execute("SELECT device,customer,status,issue,diag FROM reports WHERE id=?",(rid,)).fetchone()
        if prior:
            saved=c.execute("SELECT details FROM cc_report_context WHERE report=?",(rid,)).fetchone()
            if prior["device"]!=device or prior["customer"]!=customer or prior["issue"]!=issue or prior["diag"]!=encode(diag) or saved is None or saved[0]!=raw:
                raise Refused("Meldung nicht verfügbar.")
            return {"id":rid,"status":prior["status"]}
        if c.execute("SELECT COUNT(*) FROM reports WHERE device=? AND created>?",(device,now-86400)).fetchone()[0]>=MAX_REPORTS_DAY:
            raise Refused("Meldungslimit erreicht.")
        # Context-specific incidents must never resolve unrelated channels/titles.
        # The digest keeps the actual title out of the system-wide incident fingerprint.
        fp=encode([issue,state["build"],state["platform"],diag.get("error","unknown"),digest])
        found=c.execute("SELECT id FROM incidents WHERE fingerprint=? AND status IN ('open','working') AND last_seen>? ORDER BY last_seen DESC LIMIT 1",(fp,now-1800)).fetchone()
        iid=found[0] if found else secrets.token_hex(16)
        if found:c.execute("UPDATE incidents SET last_seen=? WHERE id=?",(now,iid))
        else:
            c.execute("INSERT INTO incidents VALUES(?,?,?,?,?)",(iid,fp,"open",now,now))
            c.execute("INSERT INTO alerts(kind,fingerprint,created) VALUES('report',?,?)",(iid,now))
        c.execute("INSERT INTO reports VALUES(?,?,?,?,?,?,?,?)",(rid,device,customer,issue,now,"open",encode(diag),iid))
        c.execute("INSERT INTO cc_report_context VALUES(?,?,?,?)",(rid,digest,raw,now))
        return {"id":rid,"status":"open"}
