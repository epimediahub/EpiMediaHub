"""Presentation-only locale selection. No changes to permissions, media languages or code values."""
from pathlib import Path
from urllib.parse import urlsplit
from flask import abort, request, redirect, make_response, has_request_context
from . import catalog
from . import routing

OPTIONS=(("de","Deutsch","🇩🇪"),("en","English","🇬🇧"),("it","Italiano","🇮🇹"),("tr","Türkçe","🇹🇷"),("pl","Polski","🇵🇱"))
CODES={c for c,_,_ in OPTIONS}
CATALOG={}
for line in Path(__file__).with_name("translations.tsv").read_text(encoding="utf-8").splitlines():
    if not line or line.startswith("#"):continue
    values=[v.replace(r"\n","\n") for v in line.split("\t")]
    if len(values)!=5 or not all(values) or values[0] in CATALOG:raise RuntimeError("Invalid locale catalog")
    CATALOG[values[0]]=dict(zip(("en","it","tr","pl"),values[1:]))

def language():
    value=request.cookies.get("epi_ui_lang","de") if has_request_context() else "de"
    return value if value in CODES else "de"

def tr(value, code=None):
    if not isinstance(value,str):return value
    return CATALOG.get(value,{}).get(code or language(),value)

def trans_values(value):
    if isinstance(value,dict):return {k:trans_values(v) for k,v in value.items()}
    if isinstance(value,tuple):return tuple(trans_values(v) for v in value)
    if isinstance(value,list):return [trans_values(v) for v in value]
    return tr(value)

class TranslatedCatalog:
    # Preserve IDs and CSS tones; translate only known presentation strings.
    def __getattr__(self,name):
        if name.startswith("_"):raise AttributeError(name)
        return trans_values(getattr(catalog,name))

JS_KEYS=('Betroffene Geräte werden gezählt …', 'Geräte: {devices} · Kunden: {customers}', 'Es ist kein aktives Gerät ausgewählt.', 'Die Zahl der betroffenen Geräte ist gerade nicht verfügbar.', 'Gesamt: ', 'Neue private Nachricht im Dashboard.', 'Empfänger werden geprüft …', 'Vorschau nicht verfügbar.', 'Mitteilung sofort anzeigen und laufende Wiedergaben unterbrechen?', 'Mitteilung ohne Wiedergabeunterbrechung senden?', 'Browser-Hinweise sind an, solange das Dashboard geöffnet ist.', 'Der Browser hat keine Freigabe erteilt.', 'Neuer Hinweis. Bitte die Seite neu laden.', 'Es gibt einen neuen Fall.')

def install_locale(app):
    app.add_template_global(tr,"_")
    @app.context_processor
    def locale_context():
        return {"cc_languages":OPTIONS,"cc_language":language(),"K":TranslatedCatalog(),"K_REASONS":trans_values(routing.REASONS),"cc_js":{key:tr(key) for key in JS_KEYS}}
    def choose(role):
        code=request.form.get("lang")
        if code not in CODES:abort(400)
        target=request.form.get("return_to","")
        # No cross-origin, open redirect, or cross-role transition.
        try:
            u=urlsplit(target)
            valid=(not u.scheme and not u.netloc and "\\" not in target and not any(ord(c)<32 for c in target)
                   and (u.path=="/"+role or u.path.startswith("/"+role+"/")) and u.path!="/"+role+"/sprache")
        except ValueError:valid=False
        response=make_response(redirect(target if valid else "/"+role,303))
        response.set_cookie("epi_ui_lang",code,max_age=365*86400,secure=bool(app.config.get("SESSION_COOKIE_SECURE")),httponly=True,samesite="Lax")
        return response
    for role in ("admin","reseller"):
        app.add_url_rule("/"+role+"/sprache",f"cc_{role}_language",lambda role=role:choose(role),methods=["POST"])
