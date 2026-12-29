"""Private-skin entitlement: existing paired-device bearer auth, admin-only mutation.
Install last in control-center. Pack is stored outside nginx public roots."""
import hashlib
import hmac
import os
from pathlib import Path
import secrets
from flask import abort, jsonify, redirect, request, send_file, session

def install_private_skins(app, db, web_auth=None, pack_path=None):
    if web_auth is None:
        from app import web_auth
    pack=Path(pack_path or os.environ.get('EPI_PRIVATE_SKINS_PACK','/var/lib/epimediahub/private/skins-v1.zip'))
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS private_skin_grants(
            device INTEGER PRIMARY KEY, customer INTEGER NOT NULL, session_hash TEXT NOT NULL,
            granted INTEGER NOT NULL CHECK(granted IN (0,1)))""")
    def device_row(con):
        auth=request.headers.get('Authorization','')
        if not auth.startswith('Bearer '):return None
        token=auth[7:].strip()
        if not token:return None
        digest=hashlib.sha256(token.encode()).hexdigest()
        return con.execute("""SELECT d.id,d.customer_id,d.session_token_hash,d.enabled,
            c.enabled AS customer_enabled FROM devices d JOIN customers c ON c.id=d.customer_id
            WHERE d.session_token_hash=? AND d.enabled=1 AND c.enabled=1""",(digest,)).fetchone()
    def granted(con,row):
        if row is None:return False
        return con.execute("""SELECT 1 FROM private_skin_grants WHERE device=? AND customer=?
          AND session_hash=? AND granted=1""",(row['id'],row['customer_id'],row['session_token_hash'])).fetchone() is not None
    def pack_sha():
        if not pack.is_file() or pack.stat().st_size>100*1024*1024:return None
        with pack.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
    def secure(response):
        response.headers['Cache-Control']='private, no-store, max-age=0'
        response.headers['Pragma']='no-cache'
        response.headers['Vary']='Authorization'
        response.headers['X-Content-Type-Options']='nosniff'
        return response
    @app.get('/v1/device/private-skins')
    def private_skin_status():
        with db() as con:
            row=device_row(con)
            if row is None:return secure(jsonify(allowed=False)),401
            allowed=granted(con,row)
        sha=pack_sha() if allowed else None
        if allowed and not sha:return secure(jsonify(allowed=False,error='pack_unavailable')),503
        return secure(jsonify(allowed=bool(allowed),sha256=sha))
    @app.get('/v1/device/private-skins/pack')
    def private_skin_pack():
        with db() as con:
            row=device_row(con)
            if row is None:return secure(jsonify(error='not_authorized')),401
            if not granted(con,row):return secure(jsonify(error='not_granted')),403
        if not pack_sha():return secure(jsonify(error='pack_unavailable')),503
        return secure(send_file(pack,mimetype='application/zip',as_attachment=True,
            download_name='epimediahub-private-skins.zip',conditional=False,etag=False,max_age=0))
    def skin_state(device_id):
        with db() as con:
            row=con.execute("""SELECT d.id,d.customer_id,d.session_token_hash,d.enabled,c.enabled customer_enabled
              FROM devices d JOIN customers c ON c.id=d.customer_id WHERE d.id=?""",(device_id,)).fetchone()
            return bool(row and row['enabled'] and row['customer_enabled'] and granted(con,row))
    @app.context_processor
    def private_skin_admin_context():
        if not session.get('admin'):return {}
        if request.endpoint is None or 'static' in request.endpoint:return {}
        if 'private_skin_csrf' not in session:session['private_skin_csrf']=secrets.token_urlsafe(32)
        return {'private_skin_csrf':session['private_skin_csrf'],'private_skin_state':skin_state}
    @app.post('/admin/devices/<int:device_id>/private-skins')
    def private_skin_mutate(device_id):
        denied=web_auth()
        if denied:return denied
        if not session.get('admin'):abort(403)
        csrf=session.get('private_skin_csrf','')
        if not csrf or not hmac.compare_digest(csrf,request.form.get('csrf','')):abort(403)
        value=request.form.get('grant')
        if value not in ('0','1'):abort(400)
        with db() as con:
            row=con.execute("""SELECT d.*,c.enabled customer_enabled FROM devices d
               JOIN customers c ON c.id=d.customer_id WHERE d.id=?""",(device_id,)).fetchone()
            if row is None:abort(404)
            if value=='1' and not (row['enabled'] and row['customer_enabled']):abort(409)
            if value=='1' and not pack_sha():abort(503)
            con.execute("""INSERT INTO private_skin_grants(device,customer,session_hash,granted)
              VALUES(?,?,?,?) ON CONFLICT(device) DO UPDATE SET customer=excluded.customer,
              session_hash=excluded.session_hash,granted=excluded.granted""",
              (device_id,row['customer_id'],row['session_token_hash'],int(value)))
        return redirect('/admin/geraete/'+str(device_id),303)
