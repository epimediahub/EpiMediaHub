"""Startet die isolierte Instanz im echten Browser, misst alle Ansichten und legt Screenshots ab.
Aufruf: EPI_HANDOFF=... python browser.py AUSGABEORDNER [--schnell]"""
import json
import os
import sys
import threading
from pathlib import Path

import isolated as I
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
QUICK = "--schnell" in sys.argv
APP = I.boot(os.environ["EPI_HANDOFF"], question_build="2100")
S = APP.extensions["control_center"]
ids = I.seed(APP, bulk=60)
dev = APP.test_client()
for f in ("support", "remote", "monitor"):
    S.store.set_flag(f, True)
for k in ("A1", "A2", "B1", "D1", "K1", "T1", "J1", "X1", "Z0000", "Z0001", "Z0003", "Z0004"):
    I.hello(dev, k)
I.care(dev, "A1", "remote_permission", {"enabled": True}); I.care(dev, "D1", "remote_permission", {"enabled": True})
for k, issue, err in (("A1", "live_unavailable", "http_unavailable"), ("B1", "live_unavailable", "http_unavailable"), ("Z0003", "live_unavailable", "http_unavailable"),
                      ("D1", "picture_stutter", "buffering"), ("T1", "setup", "none"), ("K1", "vpn", "timeout"), ("A2", "epg_wrong", "none"), ("Z0000", "app_error", "unknown")):
    I.report(dev, k, issue, err)
S.set_permission(ids["rA"], ("diagnose", "refresh_epg", "clear_owned_cache"), 2110)
S.store.set_config("device", ids["dD1"], {"senior": True, "player_profile": "low_memory"})


def find(issue, reseller=None, view="todo"):
    return next(c for c in S.queue(reseller, view) if c["issue"] == issue)


esc = find("app_error", ids["rA"]); S.act(esc["id"], esc["version"], "accept", ids["rA"])
esc = find("app_error", ids["rA"]); S.act(esc["id"], esc["version"], "escalate", ids["rA"], reason="after_update", repeatable="yes", wish="fix", note="Tritt nach dem Update bei jedem Start der Videothek auf")
own = find("live_unavailable", ids["rA"]); S.command(own["id"], "diagnose", ids["rA"]); own = find("live_unavailable", ids["rA"])
S.act(own["id"], own["version"], "accept", ids["rA"]); esc = find("app_error"); direct = find("picture_stutter"); triage = find("setup")
PAGES = {
    "admin": {"uebersicht": "/admin", "support": "/admin/support", "vorfaelle": "/admin/support/vorfaelle", "fall-eskaliert": f"/admin/support/{esc['id']}", "fall-direkt": f"/admin/support/{direct['id']}",
              "fall-klaerung": f"/admin/support/{triage['id']}", "kunden": "/admin/kunden", "kunde": f"/admin/kunden/{ids['cA1']}", "geraete": "/admin/geraete", "geraet": f"/admin/geraete/{ids['dD1']}",
              "geraet-ohne-kunde": f"/admin/geraete/{ids['dU']}", "reseller": "/admin/reseller", "reseller-detail": f"/admin/reseller/{ids['rA']}", "lizenzen": "/admin/credits", "vpn": "/admin/vpn", "updates": "/admin/app-updates",
              "fernwartung": "/admin/epicare", "episcene": "/admin/skip", "episcene-bericht": "/admin/skip/reports", "episcene-woche": "/admin/skip/reports/zeitraum/week", "system": "/admin/system", "diagnose": "/admin/diagnostics", "leer": "/admin/kunden?q=gibtesnicht"},
    "A": {"uebersicht": "/reseller", "support": "/reseller/support", "fall": f"/reseller/support/{own['id']}", "support-leer": "/reseller/support?ansicht=resolved", "kunden": "/reseller/kunden", "kunde": f"/reseller/kunden/{ids['cA2']}",
          "geraet": f"/reseller/geraete/{ids['dA2']}", "lizenzen": "/reseller/credits", "vpn": "/reseller/vpn"},
    None: {"admin-login": "/admin/login", "reseller-login": "/reseller/login"},
}
PAGES["admin"].update({"domainwechsel":"/admin/domainwechsel","nachrichten":"/admin/nachrichten","chat":f"/admin/nachrichten/{ids['rA']}","mitteilungen":"/admin/mitteilungen"})
PAGES["A"].update({"nachrichten":"/reseller/nachrichten/dialog","mitteilungen":"/reseller/mitteilungen"})
M=APP.extensions["control_center_messages"]
M.send(ids["rA"],None,"Ein Test der privaten Nachrichten mit einem besonders langen Satz für kleine Smartphone-Bildschirme.")
M.send(ids["rA"],ids["rA"],"Vielen Dank für die Unterstützung.")
M.notice(None,"all",0,"Wartungsinformation","Am Nachmittag sind kurzzeitig Wartungsarbeiten geplant.","normal",24,"yes")
SIZES = [(320, 640), (360, 740), (390, 844), (430, 932), (768, 1024), (1280, 800), (1440, 900), (1920, 1080), (844, 390), (640, 450)]   # letzter Wert = 1280x900 bei 200 % Zoom
KEEP = {(320, 640), (390, 844), (768, 1024), (1440, 900)}
MEASURE = """() => {
 const vis = e => { const r=e.getBoundingClientRect(), s=getComputedStyle(e); return r.width>0&&r.height>0&&s.visibility!=='hidden'&&!e.closest('.sr,.sprite,.skip-link'); };
 const vw = document.documentElement.clientWidth, out = {overflow: document.documentElement.scrollWidth - vw, outside: [], small: [], clipped: [], unlabeled: [], contrast: []};
 const name = e => (e.tagName+'.'+(e.className.baseVal??e.className)+' '+(e.textContent||e.name||'').trim()).slice(0,70);
 for (const e of document.querySelectorAll('main *, header *, nav *')) { if (!vis(e)||e.closest('dialog:not([open])')) continue; const r=e.getBoundingClientRect(); if ((r.right>vw+1||r.left<-1)&&!e.closest('.scroll')) out.outside.push(name(e)); }
 for (const e of document.querySelectorAll('button,.button,input:not([type=hidden]):not([type=checkbox]):not([type=radio]),select,summary,.tabs a,.bottom a,.item[href],.side nav a')) { if(!vis(e))continue; const r=e.getBoundingClientRect(); if (r.height<43.5&&!e.matches('.link')||r.width<43.5) out.small.push(name(e)+' '+r.width.toFixed()+'x'+r.height.toFixed()); if (e.scrollWidth>e.clientWidth+2&&!e.matches('input,select')) out.clipped.push(name(e)); }
 for (const e of document.querySelectorAll('input:not([type=hidden]),select,textarea')) if (!(e.labels&&e.labels.length)&&!e.getAttribute('aria-label')) out.unlabeled.push(name(e));
 const lum=c=>{const a=c.map(v=>{v/=255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4});return .2126*a[0]+.7152*a[1]+.0722*a[2]}, rgb=s=>{const m=s.match(/[\\d.]+/g).map(Number);return m.length<4||m[3]>0?m:null};
 const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT); let n; const seen=new Set();
 while(n=w.nextNode()){ const e=n.parentElement; if(!n.data.trim()||!vis(e)||seen.has(e)||e.closest('option,script,style,:disabled'))continue; seen.add(e); let b=e,bg; while(b&&!(bg=rgb(getComputedStyle(b).backgroundColor)))b=b.parentElement; bg=bg||[5,8,13]; const s=getComputedStyle(e),f=rgb(s.color); if(!f)continue; const a=lum(f),c=lum(bg),k=(Math.max(a,c)+.05)/(Math.min(a,c)+.05); const big=parseFloat(s.fontSize)>=24||parseFloat(s.fontSize)>=18.66&&s.fontWeight>=700; if(k<(big?3:4.5)) out.contrast.push(name(e)+' '+k.toFixed(2)); }
 return out; }"""

server = make_server("127.0.0.1", 8799, APP, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
problems, checked = [], 0
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("EPI_CHROMIUM") or None)
    for role, pages in PAGES.items():
        context = browser.new_context(locale="de-DE", timezone_id="Europe/Berlin")
        page = context.new_page()
        page.on("pageerror", lambda e: problems.append(["js", str(e)]))
        if role:
            page.goto(f"http://127.0.0.1:8799/{'admin' if role == 'admin' else 'reseller'}/login")
            if role != "admin":
                page.fill("[name=username]", "reseller-a")
            page.fill("[name=password]", "test-admin-passwort" if role == "admin" else "passwort-A")
            page.click("main button")
        for size in ([(390, 844), (1440, 900)] if QUICK else SIZES):
            page.set_viewport_size({"width": size[0], "height": size[1]})
            for name, path in pages.items():
                r = page.goto("http://127.0.0.1:8799" + path)
                checked += 1
                if r.status != 200:
                    problems.append([name, size, "status", r.status])
                for kind, value in page.evaluate(MEASURE).items():
                    if (value > 0 if kind == "overflow" else value):
                        problems.append([role, name, size[0], kind, value if kind == "overflow" else value[:4]])
                if size in KEEP:
                    page.screenshot(path=OUT / f"{'reseller' if role == 'A' else role or 'login'}_{name}_{size[0]}.png", full_page=size[0] != 1440 and name in ("fall", "fall-eskaliert", "geraet", "uebersicht", "kunde", "updates", "fernwartung"))
        context.close()
    browser.close()
server.shutdown()
(OUT / "pruefung.json").write_text(json.dumps({"ansichten_geprueft": checked, "auffaelligkeiten": problems}, ensure_ascii=False, indent=1))
print(checked, "Ansichten geprüft,", len(problems), "Auffälligkeiten")
for x in problems[:60]:
    print(x)
