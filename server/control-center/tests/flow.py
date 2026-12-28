"""Vollständiger Ablauf im Browser bei 360 px, inklusive Dialoge, Tastatur und Wirkungsvorschau."""
import os, re, sys, threading, time
import isolated as I
from playwright.sync_api import sync_playwright, expect
from werkzeug.serving import make_server

APP = I.boot(os.environ["EPI_HANDOFF"], question_build="2100"); S = APP.extensions["control_center"]; ids = I.seed(APP); dev = APP.test_client()
for f in ("support", "remote"): S.store.set_flag(f, True)
for k in ("A1", "B1", "D1"): I.hello(dev, k)
I.care(dev, "A1", "remote_permission", {"enabled": True}); I.report(dev, "A1")
srv = make_server("127.0.0.1", 8798, APP, threaded=True); threading.Thread(target=srv.serve_forever, daemon=True).start()
U = "http://127.0.0.1:8798"
def ok(text): print("ok  ", text)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get("EPI_CHROMIUM") or None)
    def session(role, w=360):
        page = b.new_context(viewport={"width": w, "height": 740}, locale="de-DE", has_touch=True).new_page()
        page.goto(f"{U}/{'admin' if role=='admin' else 'reseller'}/login")
        if role != "admin": page.fill("[name=username]", "reseller-a")
        page.fill("[name=password]", "test-admin-passwort" if role == "admin" else "passwort-A"); page.press("[name=password]", "Enter"); return page
    def fits(page):
        r = page.evaluate("""() => { const d=document.querySelector('dialog[open]'), r=d.getBoundingClientRect(); return [r.left>=0, r.right<=innerWidth+.5, r.bottom<=innerHeight+.5, d.scrollWidth<=d.clientWidth+1, d.contains(document.activeElement)] }""")
        assert all(r), r
    a, m = session("A"), session("admin")
    a.tap(".bottom a:has-text('Support')"); a.tap(".item:has-text('Sender geht nicht')"); a.tap("text=Fall übernehmen"); expect(a.locator(".head .state")).to_have_text("Übernommen"); ok("Reseller übernimmt mit drei Tippern")
    a.tap("text=Auftrag anlegen"); fits(a); a.tap("#bestaetigen >> text=Abbrechen"); assert not S.detail(S.queue(ids["rA"])[0]["id"], ids["rA"])["commands"]; ok("Abbrechen legt keinen Auftrag an")
    a.tap("text=Auftrag anlegen"); a.tap("#bestaetigen >> text=Ausführen"); expect(a.locator(".flash.success")).to_contain_text("Auftrag angelegt"); ok("Wartungsauftrag mit Bestätigung")
    a.tap("text=Fall eskalieren"); fits(a); a.locator("#eskalation >> text=Eskalieren").last.tap(); assert a.locator("#eskalation[open]").count(); ok("Pflichtfelder verhindern leere Eskalation")
    a.select_option("[name=reason]", "app_bug"); a.check("[name=repeatable][value=yes]"); a.fill("#eskalation [name=note]", "Passwort: 1234"); a.locator("#eskalation button.primary").tap(); expect(a.locator(".flash.error")).to_contain_text("Zugangsdaten"); ok("Zugangsdaten in der Notiz werden abgelehnt")
    a.tap("text=Fall eskalieren"); a.select_option("[name=reason]", "app_bug"); a.check("[name=repeatable][value=yes]"); a.locator("#eskalation button.primary").tap(); expect(a.locator("main")).to_contain_text("Der Admin kümmert sich"); ok("Eskalation")
    m.goto(U + "/admin"); m.tap(".item:has-text('Sender geht nicht')"); expect(m.locator("main")).to_contain_text("Übergabe vom Reseller"); m.tap("text=Fall übernehmen"); m.select_option("[name=solution]", "platform_fix"); m.tap("text=Als gelöst melden"); expect(m.locator(".head .state")).to_have_text("Gelöst"); ok("Admin übernimmt und löst")
    assert I.care(dev, "A1", "reports").get_json()["reports"][0]["status"] == "resolved"; ok("App 2.1.0 sieht den Status Gelöst")
    m.tap(".bottom button"); fits(m); m.tap("#mehr >> text=App-Updates"); m.select_option("[name=scope]", "global"); m.select_option("[name=mode]", "required"); m.fill("[name=target_build]", "2110")
    m.check("[name=confirm]"); m.tap("text=Wirkung prüfen und speichern"); expect(m.locator("[data-confirm-impact]")).to_contain_text("Betrifft 9 Geräte"); ok("Wirkungsvorschau zählt vor einer globalen Pflichtaktion")
    m.tap("#bestaetigen >> text=Abbrechen")
    from app import db
    with db() as con: assert con.execute("SELECT COUNT(*) FROM update_campaigns").fetchone()[0] == 0
    ok("Abbruch startet keine Kampagne")
    m.goto(U + f"/admin/kunden/{ids['cA1']}"); m.tap("text=Playlist hinzufügen"); fits(m); assert m.locator("#playlist-neu .type-M3U").is_visible() and not m.locator("#playlist-neu [name=xtream_server]").is_visible(); m.locator("#playlist-neu select[name=playlist_type]").select_option("XTREAM"); assert m.locator("#playlist-neu [name=xtream_server]").is_visible(); ok("Playlist-Formular schaltet den Typ um")
    d = session("admin", 1280); d.goto(U + "/admin/support"); d.keyboard.press("Tab"); assert d.evaluate("document.activeElement.className") == "skip-link"
    seen = set()
    for _ in range(40):
        d.keyboard.press("Tab"); seen.add(d.evaluate("(document.activeElement.textContent||'').trim().slice(0,20)"))
        assert d.evaluate("(()=>{const e=document.activeElement;if(e===document.body)return true;const s=getComputedStyle(e);return s.boxShadow!=='none'||s.outlineStyle!=='none'})()"), "Fokus unsichtbar"
    assert {"Kunden", "Lizenzen", "System", "Gelöst"} <= seen, seen; ok("Tastatur: Sprunglink, sichtbarer Fokus, alle Bereiche erreichbar")
    d.goto(U + f"/admin/kunden/{ids['cA1']}"); d.focus("text=Umbenennen"); d.keyboard.press("Enter"); assert d.locator("#umbenennen[open]").count(); d.keyboard.press("Escape"); assert d.evaluate("document.activeElement.textContent") == "Umbenennen"; ok("Dialog per Tastatur, Fokus kehrt zurück")
    b.close()
srv.shutdown()
