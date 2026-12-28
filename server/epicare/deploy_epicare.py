#!/usr/bin/env python3
"""Check or install the additive EpiCare service. The real private key never leaves
the server. All feature flags remain disabled. No existing DB or APK is modified.
Run under the existing provisioning service's Python virtualenv as root.
"""
from __future__ import annotations
import argparse, contextlib, fcntl, hashlib, importlib.util, json, os, pwd
from pathlib import Path
import re, shutil, sqlite3, subprocess, sys, tempfile, time
import urllib.request, urllib.error

ROOT=Path("/opt/epimediahub/provisioning")
SERVICE="epimediahub-provisioning.service"
LOCAL="http://127.0.0.1:8787"
PUBLIC="https://api.epimediahub.com"
FILES=("prepare_epicare.py","store.py","signatures.py","routes.py","epicare_dashboard.html","epicare_help.html","epicare_alerts.js","epicare_help.js")
UPDATE_SHA="de7fe4a0517b4747c21ade24f746b4f0d20d4ecbed87aedf401ab9de7363685f"
SECURITY_SHA="946bcd1e4382110f4934e68b6f3882a0f72895a08300ebce5e31961542dee20a"
def require(condition,message):
    if not condition:raise RuntimeError(message)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def property(name):
    return subprocess.check_output(["systemctl","show",SERVICE,"-p",name,"--value"],text=True,timeout=10).strip()
def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kw):return None
def request(url,data=None,token=False):
    headers={"Content-Type":"application/json"} if data else {}
    if token:headers["Authorization"]="Bearer invalid-epicare-preflight-token"
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    try:
        with opener.open(urllib.request.Request(url,data=data,headers=headers),timeout=10) as r:return r.status,r.read(4096)
    except urllib.error.HTTPError as e:return e.code,e.read(4096)
def healthy():
    try:
        code,data=request(LOCAL+"/health")
        return code==200 and json.loads(data).get("status")=="ok" and property("ActiveState")=="active"
    except Exception:return False
def wait_health():
    for _ in range(30):
        if healthy():return True
        time.sleep(1)
    return False
def service_info():
    require(property("WorkingDirectory")==str(ROOT),"Unerwartetes Service-Verzeichnis")
    user=property("User")
    require(user and user!="root","Service muss als eigener Benutzer laufen")
    info=pwd.getpwnam(user)
    pid=int(property("MainPID"));require(pid>1,"Service nicht aktiv")
    raw=Path(f"/proc/{pid}/environ").read_bytes()
    value=next((v.split(b"=",1)[1] for v in raw.split(b"\0") if v.startswith(b"EPIMEDIAHUB_DATA_DIR=")),b"/var/lib/epimediahub")
    data=Path(os.fsdecode(value))
    require(data.is_absolute() and data.is_dir(),"Datenpfad unbekannt")
    source=(ROOT/"app.py").read_text()
    require(re.search(r'BASE_DIR\s*=\s*Path\(os\.environ\.get\(["\']EPIMEDIAHUB_DATA_DIR["\']\s*,\s*["\']/var/lib/epimediahub["\']\s*\)\s*\)',source) and re.search(r'DB_PATH\s*=\s*BASE_DIR\s*/\s*["\']provisioning\.db["\']',source),"DB-Konfiguration unbekannt")
    db=data/"provisioning.db";require(db.is_file() and db.stat().st_size>0,"Provisioning DB fehlt")
    return info,data,db
def download(commit,dest):
    require(re.fullmatch(r"[a-f0-9]{40}",commit) is not None,"Use exact Git commit, not mutable branch")
    # HTTPS, exact immutable commit, bounded file lengths; caller verifies installer SHA.
    base=f"https://raw.githubusercontent.com/epimediahub/EpiMediaHub/{commit}/server/epicare/"
    with urllib.request.urlopen(base+"SHA256SUMS",timeout=30) as f:manifest=f.read(8193).decode("ascii")
    require(len(manifest)<8193,"Manifest too large")
    mapping={}
    for line in manifest.splitlines():
        digest,name=line.split()
        require(name in FILES and name not in mapping and re.fullmatch(r"[a-f0-9]{64}",digest),"Invalid manifest")
        mapping[name]=digest
    require(set(mapping)==set(FILES),"Incomplete manifest")
    dest.mkdir()
    for name in FILES:
        with urllib.request.urlopen(base+name,timeout=30) as f:data=f.read(1024*1024+1)
        require(len(data)<=1024*1024 and hashlib.sha256(data).hexdigest()==mapping[name],"Checksum failed: "+name)
        (dest/name).write_bytes(data)
def test_stage(stage,db_path):
    from flask import Flask
    from cryptography.hazmat.primitives.asymmetric import rsa
    sys.path.insert(0,str(stage))
    try:
        from epicare_service.store import Store
        from epicare_service.signatures import EnvelopeSigner
        from epicare_service.routes import install,CSRF
        update=load(ROOT/"update_control.py","epi_update_live_preflight")
        security=load(ROOT/"dashboard_security.py","epi_security_live_preflight")
        test=Flask("epicare_stage",template_folder=str(stage/"templates"),static_folder=str(stage/"static"))
        test.config.update(TESTING=True,SECRET_KEY=os.urandom(32))
        @contextlib.contextmanager
        def db():
            with contextlib.closing(sqlite3.connect(db_path.resolve().as_uri()+"?mode=ro",uri=True,timeout=5)) as con:
                con.row_factory=sqlite3.Row
                yield con
        with tempfile.TemporaryDirectory(prefix="epicare-test-") as work:
            store=Store(Path(work)/"test.db")
            signer=EnvelopeSigner(rsa.generate_private_key(public_exponent=65537,key_size=3072))
            security.install(test)
            install(test,db,store,signer,update.authenticate)
            client=test.test_client()
            require(client.get("/admin/epicare").status_code==403,"Admin-Route ungeschützt")
            require(client.get("/admin/epicare/alerts").status_code==403,"Hinweise ungeschützt")
            require(client.post("/v1/device/epicare",json={"action":"poll","payload":{}},headers={"Authorization":"Bearer invalid-epicare-preflight-token"}).status_code==401,"Geräte-Route ungeschützt")
            require(client.get("/epicare/help").status_code==200,"Hilfeseite nicht erreichbar")
            with client.session_transaction() as s:s["admin"]=True
            r=client.get("/admin/epicare");require(r.status_code==200 and b"EpiCare" in r.data,"Dashboard nicht renderbar")
            require(client.post("/admin/epicare",data={"action":"flag"}).status_code==403,"CSRF fehlt")
            with client.session_transaction() as s:
                data={"_dashboard_csrf":s.get("_dashboard_csrf",""),CSRF:s[CSRF],"action":"flag","flag":"support","enabled":"off","confirm":"BESTÄTIGEN"}
            require(client.post("/admin/epicare",data=data).status_code==303,"Live-CSRF-Kompatibilität fehlt")
            with store.tx() as c:require(c.execute("SELECT COUNT(*) FROM flags WHERE enabled<>0").fetchone()[0]==0,"Feature aktiviert")
    finally:sys.path.remove(str(stage))
def atomic_install(src,dst,uid,gid,mode):
    fd,tmp=tempfile.mkstemp(prefix=".epicare-",dir=dst.parent);os.close(fd)
    try:
        shutil.copyfile(src,tmp);os.chown(tmp,uid,gid);os.chmod(tmp,mode);os.replace(tmp,dst)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def init_data(data,info):
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives import serialization
    directory=data/"epicare"
    require(not directory.exists() and not directory.is_symlink(),"EpiCare-Datenverzeichnis existiert bereits; manuell prüfen.")
    directory.mkdir(mode=0o700)
    try:
        key=rsa.generate_private_key(public_exponent=65537,key_size=3072)
        signer=directory/"signer.pem"
        with signer.open("xb") as f:f.write(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        os.chmod(signer,0o600);os.chown(signer,info.pw_uid,info.pw_gid)
        db=directory/"epicare.db";db.touch(mode=0o600,exist_ok=False);os.chown(db,info.pw_uid,info.pw_gid)
        os.chown(directory,info.pw_uid,info.pw_gid)
        import base64
        public=key.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
        return directory,base64.urlsafe_b64encode(public).decode("ascii").rstrip("=")
    except BaseException:
        # only remove directory created by this invocation before service use
        shutil.rmtree(directory)
        raise
def deploy(package,apply):
    require(os.geteuid()==0,"Als root ausführen")
    require(healthy(),"Dashboard vor Änderung nicht gesund")
    info,data,db=service_info()
    require(sha(ROOT/"update_control.py")==UPDATE_SHA,"Update-Control-Stand abweichend: bitte prüfen")
    require(sha(ROOT/"dashboard_security.py")==SECURITY_SHA,"Dashboard-Sicherheit abweichend: bitte prüfen")
    require(shutil.disk_usage(ROOT).free>64*1024*1024 and shutil.disk_usage(data).free>128*1024*1024,"Zu wenig freier Speicher")
    with tempfile.TemporaryDirectory(prefix="epicare-stage-") as work:
        stage=Path(work)/"stage"
        prep=load(package/"prepare_epicare.py","epicare_prepare")
        dashboard=prep.prepare(ROOT,package,stage)
        old={Path("wsgi.py"),dashboard}
        paths=sorted(p.relative_to(stage) for p in stage.rglob("*") if p.is_file())
        baseline={p:sha(ROOT/p) for p in old}
        test_stage(stage,db)
        print("PASS: Aktuelle WSGI, Nur-Lese-Datenbankprüfung, echte Dashboard-Sicherheit, Admin- und Geräte-API, Hilfeseite.",flush=True)
        if not apply:
            print("PRÜFUNG ABGESCHLOSSEN. Keine Live-Datei, Datenbank oder Kampagne geändert.",flush=True);return
        require(healthy() and all(sha(ROOT/p)==baseline[p] for p in old),"Live-Dateien inzwischen geändert")
        require(all(not (ROOT/p).exists() and not (ROOT/p).is_symlink() for p in paths if p not in old),"Live-Dateien existieren inzwischen")
        backup_root=Path("/root/epimediahub-epicare-backups");backup_root.mkdir(mode=0o700,exist_ok=True)
        backup=Path(tempfile.mkdtemp(prefix="epicare-",dir=backup_root));os.chmod(backup,0o700)
        for p in old:
            dest=backup/p;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/p,dest)
            st=(ROOT/p).stat();os.chown(dest,st.st_uid,st.st_gid)
        # Existing provisioning DB is read-only to EpiCare. No 7 GB duplicate DB or
        # invasive migration; source files are backed up and new data lives separately.
        (backup/"manifest.json").write_text(json.dumps({"originals":{str(k):v for k,v in baseline.items()},"new":[str(p) for p in paths if p not in old]},indent=2))
        directory,pin=init_data(data,info)
        changed=[];restarted=False
        try:
            (ROOT/"epicare_service").mkdir(mode=0o755)
            os.chmod(ROOT/"epicare_service",0o755)
            for p in sorted(paths,key=lambda p:p==Path("wsgi.py")):
                f=ROOT/p;st=(f if p in old else ROOT/"wsgi.py").stat()
                atomic_install(stage/p,f,st.st_uid,st.st_gid,st.st_mode&0o777)
                changed.append(p)
            restarted=True
            subprocess.run(["systemctl","restart",SERVICE],check=True,timeout=60)
            require(wait_health(),"Dashboard nach Neustart nicht gesund")
            require(request(LOCAL+"/admin/epicare")[0]==403,"Admin-Route ungeschützt")
            require(request(LOCAL+"/v1/device/epicare",b'{"action":"poll","payload":{}}',True)[0]==401,"Geräte-Route fehlt oder ungeschützt")
            require(request(LOCAL+"/epicare/help")[0]==200,"Hilfeseite fehlt")
            with contextlib.closing(sqlite3.connect((directory/"epicare.db").as_uri()+"?mode=ro",uri=True)) as c:
                require(c.execute("PRAGMA quick_check(1)").fetchone()[0]=="ok","EpiCare DB fehlerhaft")
                require(c.execute("SELECT COUNT(*) FROM flags WHERE enabled<>0").fetchone()[0]==0,"Feature unerwartet aktiv")
        except BaseException:
            for p in reversed(changed):
                if p in old:
                    f=backup/p;st=f.stat();atomic_install(f,ROOT/p,st.st_uid,st.st_gid,st.st_mode&0o777)
                else:(ROOT/p).unlink(missing_ok=True)
            package_dir=ROOT/"epicare_service"
            if package_dir.exists():shutil.rmtree(package_dir)
            if restarted:
                subprocess.run(["systemctl","restart",SERVICE],check=True,timeout=60)
                require(wait_health(),"Rollback: Service nicht gesund; Backup vorhanden")
            print("ROLLBACK. Neue EpiCare-Daten gesichert, nicht gelöscht. Backup:",backup,flush=True)
            raise
        public_ok=False
        try:public_ok=request(PUBLIC+"/v1/device/epicare",b'{"action":"poll","payload":{}}',True)[0]==401 and request(PUBLIC+"/epicare/help")[0]==200
        except Exception:pass
        print("PASS: Live lokal geschützt. Öffentliche API und Hilfe:", "PASS" if public_ok else "NICHT VERIFIZIERT – KEINE APP-FREIGABE",flush=True)
        print("Backup:",backup,flush=True)
        print("EPICARE_PUBLIC_KEY_DER="+pin,flush=True)
        print("INSTALLATION ABGESCHLOSSEN. Alle neuen Funktionen AUS. Keine Update-Kampagne aktiviert.",flush=True)
def main():
    parser=argparse.ArgumentParser();parser.add_argument("commit");parser.add_argument("--apply",action="store_true");args=parser.parse_args()
    os.umask(0o077)
    require(os.geteuid()==0,"Als root ausführen")
    with open("/run/lock/epicare-deploy.lock","w") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with tempfile.TemporaryDirectory(prefix="epicare-package-") as directory:
            package=Path(directory)/"package"
            download(args.commit,package)
            deploy(package,args.apply)
if __name__=="__main__":
    try:main()
    except Exception as e:
        print("ABBRUCH:",type(e).__name__,str(e),file=sys.stderr)
        sys.exit(1)
