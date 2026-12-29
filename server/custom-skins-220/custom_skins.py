"""Eigene Kunden-Skins, Stufe 1: Akzentfarbe, Hintergrund-Preset, Kachelform, Schriftstufe.

Additiv und unabhaengig von den privaten Skins. Besitz folgt allein aus der Geraetesitzung: Ein Design
gehoert genau einer Zeile in devices und dem Kunden, dem dieses Geraet beim Anlegen gehoerte. Kennungen
vergibt der Server. Keine Pfade, URLs, Bilder oder Skripte.

Standardmaessig AUS. Einschalten: EPIMEDIAHUB_CUSTOM_SKINS=1 und Dienst neu starten.

    python3 custom_skins.py export  --db provisioning.db > sicherung.json
    python3 custom_skins.py entfernen --db provisioning.db --bestaetigt
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
import uuid

SCHEMA_VERSION = 1
MAX_SKINS, MAX_BODY, MAX_TEXT, MAX_WRITES_PER_HOUR = 8, 2048, 24, 60
PRESETS = ('epi_blue', 'midnight', 'aurora', 'royal_gold', 'epi_glass', 'epi_light')
TILES, TEXT_SCALES = ('square', 'soft', 'rounded'), ('normal', 'large', 'xlarge')
DESIGN_KEYS = {'schema_version', 'label', 'base_skin', 'accent', 'background', 'tile_shape', 'text_scale', 'display_name'}
SKIN_ID = re.compile(r'custom_[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}')
REQUEST_ID = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}')

# REFERENCES mit CASCADE haengt an der neuen Tabelle; bestehende Tabellen bleiben unveraendert.
SCHEMA = '''
CREATE TABLE IF NOT EXISTS custom_skins(
  skin_id TEXT PRIMARY KEY, device INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE, customer INTEGER NOT NULL,
  request_id TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision>0), label TEXT NOT NULL, base_skin TEXT NOT NULL, accent TEXT NOT NULL,
  background TEXT NOT NULL, tile_shape TEXT NOT NULL, text_scale TEXT NOT NULL, display_name TEXT NOT NULL,
  created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL, UNIQUE(device,customer,request_id));
CREATE INDEX IF NOT EXISTS custom_skins_owner ON custom_skins(device,customer,created_at);
CREATE TABLE IF NOT EXISTS custom_skin_writes(device INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE, hour INTEGER NOT NULL, count INTEGER NOT NULL, PRIMARY KEY(device,hour));
'''
COLUMNS = ('label', 'base_skin', 'accent', 'background', 'tile_shape', 'text_scale', 'display_name')


class Invalid(ValueError):
    pass


def clean_text(value):
    """NFC, sichtbare Zeichen, einfache Leerzeichen. Steuer- und Richtungszeichen fallen weg."""
    value = ''.join(' ' if unicodedata.category(c) == 'Zs' else c for c in unicodedata.normalize('NFC', value))
    value = ''.join(c for c in value if unicodedata.category(c) not in ('Cc', 'Cf', 'Cs', 'Co', 'Zl', 'Zp'))
    return re.sub(' +', ' ', value).strip(' ')


def _text(raw, key, *, required):
    value = raw[key]
    if type(value) is not str or len(value) > 200:
        raise Invalid(key)
    if value != clean_text(value) or len(value) > MAX_TEXT or required and not value:
        raise Invalid(key)
    return value


def _choice(value, allowed, key):
    if type(value) is not str or value not in allowed:
        raise Invalid(key)
    return value


def validate_design(raw):
    """Prueft ein Design vollstaendig. Unbekannte oder fehlende Felder sind Fehler, nichts wird erraten."""
    if type(raw) is not dict or set(raw) != DESIGN_KEYS:
        raise Invalid('fields')
    if type(raw['schema_version']) is not int or raw['schema_version'] != SCHEMA_VERSION:
        raise Invalid('schema_version')
    background = raw['background']
    if type(background) is not dict or set(background) != {'type', 'preset'} or background['type'] != 'preset':
        raise Invalid('background')
    if type(raw['accent']) is not str or not re.fullmatch(r'#[0-9A-F]{6}', raw['accent']):
        raise Invalid('accent')
    return dict(label=_text(raw, 'label', required=True), base_skin=_choice(raw['base_skin'], PRESETS, 'base_skin'), accent=raw['accent'],
                background=_choice(background['preset'], PRESETS, 'background'), tile_shape=_choice(raw['tile_shape'], TILES, 'tile_shape'),
                text_scale=_choice(raw['text_scale'], TEXT_SCALES, 'text_scale'), display_name=_text(raw, 'display_name', required=False))


def manifest(row):
    return dict(schema_version=SCHEMA_VERSION, skin_id=row['skin_id'], revision=row['revision'], label=row['label'], base_skin=row['base_skin'], accent=row['accent'],
                background=dict(type='preset', preset=row['background']), tile_shape=row['tile_shape'], text_scale=row['text_scale'], display_name=row['display_name'])


def _unique_keys(pairs):
    out = dict(pairs)
    if len(out) != len(pairs):
        raise Invalid('duplicate_key')
    return out


def migrate(con):
    for statement in SCHEMA.split(';'):
        if statement.strip():
            con.execute(statement)


def install_custom_skins(app, db, enabled=None, clock=time.time):
    from flask import jsonify, request
    if enabled is None:
        enabled = os.environ.get('EPIMEDIAHUB_CUSTOM_SKINS', '0') == '1'
    with db() as con:
        migrate(con)

    def secure(response, status=200):
        response.status_code = status
        response.headers['Cache-Control'] = 'private, no-store, max-age=0'
        response.headers['Vary'] = 'Authorization'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response

    def error(code, status):
        return secure(jsonify(error=code), status)

    def device_row(con):
        # Gleiche Pruefung wie bei den privaten Skins: aktives Geraet, aktiver Kunde, aktuelle Sitzung.
        auth = request.headers.get('Authorization', '')
        token = auth[7:].strip() if auth.startswith('Bearer ') else ''
        if not token:
            return None
        return con.execute('''SELECT d.id,d.customer_id FROM devices d JOIN customers c ON c.id=d.customer_id
            WHERE d.session_token_hash=? AND d.enabled=1 AND c.enabled=1''', (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()

    def owned(con, me):
        return [manifest(r) for r in con.execute('SELECT * FROM custom_skins WHERE device=? AND customer=? ORDER BY created_at,skin_id', (me['id'], me['customer_id']))]

    def listing(con, me, status=200, **extra):
        skins = owned(con, me)
        state = dict(enabled=True, schema_version=SCHEMA_VERSION, limit=MAX_SKINS, skins=skins)
        tag = '"cs1-' + hashlib.sha256(json.dumps(state, sort_keys=True, ensure_ascii=True).encode()).hexdigest()[:32] + '"'
        if status == 200 and not extra and request.method == 'GET' and request.headers.get('If-None-Match') == tag:
            response = secure(app.response_class(), 304)
        else:
            response = secure(jsonify(**state, **extra), status)
        response.headers['ETag'] = tag
        return response

    def body():
        if (request.content_length or 0) > MAX_BODY:
            raise Invalid('too_large')
        if not request.is_json:
            raise Invalid('body')
        data = request.stream.read(MAX_BODY + 1)
        if len(data) > MAX_BODY:
            raise Invalid('too_large')
        try:
            return json.loads(data.decode('utf-8'), object_pairs_hook=_unique_keys)
        except Invalid:
            raise
        except (ValueError, RecursionError):
            raise Invalid('json') from None

    def guarded(handler):
        """Sitzung zuerst, bei Aenderungen noch einmal unter der Schreibsperre."""
        with db() as con:
            me = device_row(con)
            if me is not None and enabled and request.method != 'GET':
                con.execute('BEGIN IMMEDIATE')              # Unbefugte bekommen nie eine Schreibsperre
                me = device_row(con)
            if me is None:
                return error('not_authorized', 401)
            if not enabled:
                return secure(jsonify(enabled=False)) if request.method == 'GET' else error('disabled', 403)
            if request.method != 'GET':
                hour = int(clock()) // 3600
                con.execute('DELETE FROM custom_skin_writes WHERE device=? AND hour<?', (me['id'], hour))
                con.execute('INSERT INTO custom_skin_writes VALUES(?,?,1) ON CONFLICT(device,hour) DO UPDATE SET count=count+1', (me['id'], hour))
                if con.execute('SELECT count FROM custom_skin_writes WHERE device=? AND hour=?', (me['id'], hour)).fetchone()[0] > MAX_WRITES_PER_HOUR:
                    return error('rate_limited', 429)
                # Reste eines frueheren Kunden dieses Geraets verschwinden, sobald der neue etwas speichert.
                con.execute('DELETE FROM custom_skins WHERE device=? AND customer<>?', (me['id'], me['customer_id']))
            try:
                return handler(con, me)
            except Invalid as problem:
                return error('invalid_' + str(problem), 400)

    def mine(con, me, skin_id):
        if not SKIN_ID.fullmatch(skin_id):
            return None
        return con.execute('SELECT * FROM custom_skins WHERE skin_id=? AND device=? AND customer=?', (skin_id, me['id'], me['customer_id'])).fetchone()

    @app.get('/v1/device/custom-skins')
    def custom_skins_list():
        return guarded(listing)

    @app.post('/v1/device/custom-skins')
    def custom_skins_create():
        def handler(con, me):
            request_id = request.headers.get('Idempotency-Key', '')
            if not REQUEST_ID.fullmatch(request_id):
                raise Invalid('idempotency_key')
            design = validate_design(body())
            known = con.execute('SELECT skin_id FROM custom_skins WHERE device=? AND customer=? AND request_id=?', (me['id'], me['customer_id'], request_id)).fetchone()
            if known:                                   # wiederholte Anfrage nach Verbindungsabbruch
                return listing(con, me, 200, skin_id=known['skin_id'])
            if con.execute('SELECT COUNT(*) FROM custom_skins WHERE device=? AND customer=?', (me['id'], me['customer_id'])).fetchone()[0] >= MAX_SKINS:
                return error('limit_reached', 409)
            skin_id, stamp = 'custom_' + str(uuid.uuid4()), int(clock())
            con.execute(f"INSERT INTO custom_skins(skin_id,device,customer,request_id,revision,{','.join(COLUMNS)},created_at,updated_at) VALUES(?,?,?,?,1,{','.join('?' * len(COLUMNS))},?,?)",
                        (skin_id, me['id'], me['customer_id'], request_id, *(design[c] for c in COLUMNS), stamp, stamp))
            return listing(con, me, 201, skin_id=skin_id)
        return guarded(handler)

    @app.put('/v1/device/custom-skins/<skin_id>')
    def custom_skins_update(skin_id):
        def handler(con, me):
            raw = body()
            if type(raw) is not dict or type(raw.get('revision')) is not int:
                raise Invalid('revision')
            expected = raw.pop('revision')
            design = validate_design(raw)
            row = mine(con, me, skin_id)
            if row is None:
                return error('not_found', 404)          # fremd und unbekannt sind nicht unterscheidbar
            if row['revision'] != expected:
                same = row['revision'] == expected + 1 and all(row[c] == design[c] for c in COLUMNS)
                return listing(con, me, 200, skin_id=skin_id) if same else error('conflict', 409)
            con.execute(f"UPDATE custom_skins SET revision=revision+1,{','.join(c + '=?' for c in COLUMNS)},updated_at=? WHERE skin_id=?", (*(design[c] for c in COLUMNS), int(clock()), skin_id))
            return listing(con, me, 200, skin_id=skin_id)
        return guarded(handler)

    @app.delete('/v1/device/custom-skins/<skin_id>')
    def custom_skins_delete(skin_id):
        def handler(con, me):
            if mine(con, me, skin_id) is not None:
                con.execute('DELETE FROM custom_skins WHERE skin_id=?', (skin_id,))
            return listing(con, me, 200, skin_id=skin_id)      # wiederholtes Loeschen ist kein Fehler
        return guarded(handler)


def main():
    import argparse
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('command', choices=('export', 'entfernen'))
    p.add_argument('--db', required=True)
    p.add_argument('--bestaetigt', action='store_true')
    a = p.parse_args()
    if not os.path.isfile(a.db):
        p.error('Datenbank nicht gefunden')
    con = sqlite3.connect(a.db, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        if a.command == 'export':
            present = con.execute("SELECT 1 FROM sqlite_master WHERE name='custom_skins'").fetchone()
            print(json.dumps([dict(r) for r in con.execute('SELECT * FROM custom_skins')] if present else [], ensure_ascii=False, indent=1))
        elif not a.bestaetigt:
            p.error('ohne --bestaetigt wird nichts entfernt')
        else:
            with con:
                con.execute('DROP TABLE IF EXISTS custom_skin_writes')
                con.execute('DROP TABLE IF EXISTS custom_skins')
            print('Tabellen entfernt')
    finally:
        con.close()


if __name__ == '__main__':
    sys.exit(main())
