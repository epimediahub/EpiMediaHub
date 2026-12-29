"""Runtime body embedded in the checksum-pinned upgrade installer."""

def require_upgrade_source(source):
    # The control-center installation modified two root files. Undo only its
    # exact anchors in a DISPOSABLE SOURCE COPY for the existing integration
    # regression suite; never do this against the live service.
    wsgi=source/"wsgi.py"
    marker="\n\n# EpiMediaHub Control Center 2.1\nfrom control_center import install as install_control_center\ninstall_control_center(app, db)\n"
    text=wsgi.read_text()
    require(text.endswith(marker) and text.count(marker)==1,"Unerwartete WSGI-Integration")
    wsgi.write_text(text[:-len(marker)]+"\n")
    dash=source/"dashboard_v080.py"
    old=(
        '            con.execute(\n'
        '                "INSERT INTO activations(customer_id,code_hash,token_hash,expires_at,created_at) VALUES(?,?,?,?,?)",\n'
        '                (customer_id, digest(raw), digest(token), iso(expires), iso(utcnow())),\n'
        '            )\n'
        '            _audit(con, "reseller", rid, "create", "activation", None, customer_id=customer_id)'
    )
    new=old.replace("            con.execute(","            activation_id = con.execute(",1).replace(
        '            )\n            _audit','            ).lastrowid\n            _audit',1).replace('"activation", None,','"activation", activation_id,',1)
    text=dash.read_text();require(text.count(new)==1,"Unerwartete Aktivierungs-Audit-Integration")
    dash.write_text(text.replace(new,old,1))
    for f in ("control-center.css","control-center.js"):
        (source/"static"/f).unlink()

def unpack_upgrade(dest):
    raw=base64.b64decode(PAYLOAD)
    require(hashlib.sha256(raw).hexdigest()==PAYLOAD_SHA,"Payload-Prüfsumme falsch")
    dest.mkdir()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(len(z.infolist())<=150 and sum(i.file_size for i in z.infolist())<8*MiB,"Ungültiges Paket")
        seen=set()
        for i in z.infolist():
            p=Path(i.filename)
            require(not p.is_absolute() and ".." not in p.parts and len(p.parts)>1 and p.parts[0] in ("control_center","tests","tools","assets") and not i.is_dir() and i.filename not in seen and not stat.S_ISLNK(i.external_attr>>16),"Ungültige Paketdatei")
            seen.add(i.filename);out=dest/p;out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(z.read(i))
    require((dest/"tools/prepare_control_center_upgrade.py").is_file(),"Staging-Tool fehlt")

def backup_upgrade(data,stage,m):
    BACKUPS.mkdir(mode=0o700,exist_ok=True)
    require(not BACKUPS.is_symlink() and BACKUPS.stat().st_uid==0 and stat.S_IMODE(BACKUPS.stat().st_mode)==0o700,"Unsicherer Backup-Pfad")
    dbs=[data/"provisioning.db",data/"epicare/epicare.db"]
    needed=sum(p.stat().st_size+(Path(str(p)+"-wal").stat().st_size if Path(str(p)+"-wal").exists() else 0) for p in dbs)+4*GiB
    require(shutil.disk_usage(BACKUPS).free>needed,"Nicht genügend Platz für konsistente DB-Backups plus 4 GiB Reserve. Keine Sicherung gelöscht.")
    backup=Path(tempfile.mkdtemp(prefix="cc-211-",dir=BACKUPS));originals={}
    for rel in m["changes"]:
        p=ROOT/rel
        if rel in m["base"]:
            originals[rel]=metadata(p);dst=backup/"files"/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(p,dst);os.chmod(dst,0o600)
            require(sha(dst)==m["base"][rel],"Fehlerhafte Dateisicherung: "+rel)
    for db in dbs:backup_db(db,backup/db.name)
    (backup/"manifest.json").write_text(json.dumps({"originals":originals,"installed":m["changes"]},indent=2))
    print("Sicherungen verifiziert:",backup,flush=True)
    return backup,originals

def verify_staging(stage,m):
    for rel,digest in m["changes"].items():
        require(sha(stage/rel)==digest,"Staging verändert: "+rel)
    for rel,digest in m["base"].items():
        require((ROOT/rel).is_file() and not (ROOT/rel).is_symlink() and sha(ROOT/rel)==digest,"Live Control Center verändert: "+rel)
    for rel in m["changes"].keys()-m["base"].keys():
        require(not (ROOT/rel).exists() and not (ROOT/rel).is_symlink(),"Neue Datei inzwischen vorhanden: "+rel)

def deploy_upgrade(apply):
    require(healthy(),"Dashboard vor Änderung nicht gesund")
    info,data=service_info();verify_routes(LOCAL,True);preflight_schema(data)
    with tempfile.TemporaryDirectory(prefix="epi-cc-211-",dir="/run") as temp:
        work=Path(temp);pkg=work/"package";source=work/"source";stage=work/"stage"
        unpack_upgrade(pkg)
        prep=load(pkg/"tools/prepare_control_center_upgrade.py","prepare_upgrade")
        prep.prepare(ROOT,stage)
        m=json.loads((stage/"upgrade_manifest.json").read_text())
        manifest=source_copy(source)
        require_upgrade_source(source)
        for p in (pkg,source,stage):mode_tree(p,info.pw_gid)
        os.chown(work,0,info.pw_gid);os.chmod(work,0o750)
        test_live(pkg,source,work,info,data)
        same_source(manifest);verify_staging(stage,m)
        print("PASS: EpiCare-, Support-, Sprach-, Nachrichten- und Dashboard-Regression gegen aktuelle Live-Quelle.",flush=True)
        if not apply:print("Vorprüfung abgeschlossen. Keine Änderungen am Server.",flush=True);return
        backup,originals=backup_upgrade(data,stage,m)
        same_source(manifest);verify_staging(stage,m);require(healthy(),"Dienst nach Backup nicht gesund")
        changed=[];stopped=False
        default=metadata(ROOT/"control_center/__init__.py")
        try:
            subprocess.run(["systemctl","stop",SERVICE],check=True,timeout=90);stopped=True
            verify_staging(stage,m)
            for rel in sorted(m["changes"]):
                dst=ROOT/rel;dst.parent.mkdir(parents=True,exist_ok=True)
                meta=originals.get(rel,default)
                atomic(stage/rel,dst,meta["uid"],meta["gid"],meta["mode"])
                changed.append(rel)
            subprocess.run(["systemctl","start",SERVICE],check=True,timeout=90)
            require(wait_health(),"Dashboard nach Update nicht gesund")
            verify_routes(LOCAL,True)
            require(sha(ROOT/"templates/dashboard_diagnostics.html")==manifest["templates/dashboard_diagnostics.html"],"Live-Fehlerdiagnose verändert")
            with contextlib.closing(readonly(data/"epicare/epicare.db")) as c:
                require(c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name IN ('cc_case_context','cc_report_context')").fetchone()[0]==2,"Kontextspezifisches Schema fehlt")
            print("PASS: Live-Dienst und lokale Schnittstellen.",flush=True)
        except BaseException:
            if stopped:
                subprocess.run(["systemctl","stop",SERVICE],check=True,timeout=90)
                for rel in reversed(changed):
                    dst=ROOT/rel
                    if rel in originals:
                        meta=originals[rel];src=backup/"files"/rel
                        require(sha(src)==meta["sha"],"Sicherung fehlerhaft; manuell prüfen.")
                        atomic(src,dst,meta["uid"],meta["gid"],meta["mode"])
                    else:dst.unlink(missing_ok=True)
                subprocess.run(["systemctl","start",SERVICE],check=True,timeout=90)
                require(wait_health(),"Rollback-Dienst nicht gesund; Backups erhalten.")
            raise
        try:
            verify_routes(PUBLIC)
            require(request(PUBLIC,"/v1/device/epicare/support",b'{"action":"status"}',True)[0]==401,"Öffentliche Support-API nicht erwartungsgemäß geschützt")
        except Exception:
            print("Upgrade lokal abgeschlossen; ÖFFENTLICHE API NICHT VERIFIZIERT. KEINE APP-FREIGABE.",flush=True)
            print("Backup:",backup,flush=True)
            raise
        print("Upgrade abgeschlossen. Keine Features oder Update-Kampagnen aktiviert.",flush=True)
        print("Backup:",backup,flush=True)

def main_upgrade():
    parser=argparse.ArgumentParser(description="Control Center 2.1.1 QA upgrade; default is read-only preflight")
    parser.add_argument("--apply",action="store_true",help="After all checks, install and restart only provisioning")
    args=parser.parse_args()
    require(os.geteuid()==0,"Als root ausführen")
    os.umask(0o077)
    def interrupted(*unused):raise KeyboardInterrupt("Installation unterbrochen")
    for sig in (signal.SIGTERM,signal.SIGHUP):signal.signal(sig,interrupted)
    with open("/run/lock/epimediahub-control-center.lock","w") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        deploy_upgrade(args.apply)

if __name__=="__main__":
    try:main_upgrade()
    except (Exception,KeyboardInterrupt) as exc:
        print("ABBRUCH:",type(exc).__name__,str(exc),file=sys.stderr,flush=True)
        sys.exit(1)
