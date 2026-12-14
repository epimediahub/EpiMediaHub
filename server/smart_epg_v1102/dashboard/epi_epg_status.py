"""Read-only EPG status card for authenticated admin dashboard."""
import json,time
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from flask import request,session
STATUS=Path("/var/lib/epimediahub-epg-health/status.json")
def load_status():
    try:
        if STATUS.stat().st_size>65536:return None
        d=json.loads(STATUS.read_text())
        now=int(time.time())
        if not 0<=now-int(d["updated"])<=180 or not 0<=now-int(d["generated"])<=32400:return None
        for k in ("total","verified","conflict","other","feeds","configured"):
            if type(d[k]) is not int or d[k]<0:return None
        if d["verified"]+d["conflict"]+d["other"]!=d["total"]:return None
        d["last_refresh"]=datetime.fromtimestamp(d["generated"],ZoneInfo("Europe/Berlin")).strftime("%d.%m.%Y %H:%M")
        return d
    except (OSError,ValueError,TypeError,KeyError,OverflowError):return None
def install(app):
    if app.extensions.get("epi_epg_status"):return
    app.extensions["epi_epg_status"]=True
    @app.context_processor
    def epg_status():
        if request.endpoint!="dashboard" or not session.get("admin"):return {}
        return {"epi_epg_status":load_status()}
