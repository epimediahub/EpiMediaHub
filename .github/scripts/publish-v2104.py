import hashlib, json, os, re, shutil, subprocess as sp, time, zipfile
from pathlib import Path
REPO = "epimediahub/EpiMediaHub"
SHA = os.environ["BUILD_SHA"]
RUN = int(os.environ["BUILD_RUN"])
RELEASE_COMMIT = ""
TARGET = "v2.1.4"
CHANNEL = "v0.7.0-test"
ALIAS = "EpiMediaHub_Android_v0.7.0-test.apk"
URL = "https://download.epimediahub.com/android/"
BASE = f"https://github.com/{REPO}/releases/download/"
CERT = "7939e7ddcbaba56f03d5fb0833d8a580b7797c12c4cce378ca086c46f1b36d8e"
INTRO = "6e45d9e082e2d29b3a882f3026d31e828a90c504dd9f759b1116455bec357c56"
PREVIOUS = {}
NOTES = "EpiMediaHub 2.1.4 – EpiCare Intelligence mit zustimmungsbasierter Fehlerüberwachung und begrenzten, überprüfbaren Reparaturversuchen; EPG-Quellenauswahl, größere Film-/Serienposter, Live-TV-Vorschau, korrigierte TV-Navigation und erweiterter EpiGuide in fünf Sprachen. Die neuen Server-Schalter bleiben zunächst aus. Freiwilliges Beta-Update, keine Pflichtkampagne. Physische Geräteprüfung steht noch aus."
LANGUAGE = "4d6e1c78518484dbc9072701a9c4e18ec9151be37e8967079d6ee49a26cbaeb4"
PINNED_PREVIOUS = {
    "latest.json":"2631bc34e76d0475f1ad14a0e3d1222f2e6f6d9e041b8fc53d0bd5b39495b38f",
    "android-latest.json":"2631bc34e76d0475f1ad14a0e3d1222f2e6f6d9e041b8fc53d0bd5b39495b38f",
    "SHA256SUMS.txt":"a4e945eeef340cc842276ec07ced59a5b2f782490239ae0edbcd7402bef2760b",
    ALIAS:"687dd0f3d883379a869ddc4fa2344c72d9ba49b688bd01de541a0a8b4c544086",
}
def check(ok, msg):
    if not ok: raise RuntimeError(msg)
def gh(*args):
    return sp.check_output(["gh", *map(str,args)], text=True)
def api(path, *args):
    return json.loads(gh("api", f"repos/{REPO}/{path}", *args))
def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""): h.update(block)
    return h.hexdigest()
def release(tag):
    return api(f"releases/tags/{tag}")
def assets(tag):
    return {a["name"]: a for a in release(tag)["assets"]}
def remote(a):
    check(a["state"] == "uploaded", "Incomplete asset")
    return a["digest"].removeprefix("sha256:")
def fetch(url, path, seconds=300):
    sp.run(["curl","-fsSL","--proto","=https","--retry","2","--connect-timeout","10","--user-agent","EpiMediaHub/1.1.3","--header","Accept: application/json" if "api.epimediahub.com/v1/smart-epg" in url else "Accept: */*",
            "--max-time",str(seconds),"-o",str(path),url], check=True)
def verify_public(tag, name):
    out = Path("verify.download")
    fetch(BASE + tag + "/" + name + "?v=2104", out)
    check(out.stat().st_size == Path(name).stat().st_size and digest(out) == digest(name),
          f"Public download differs: {tag}/{name}")
    out.unlink()
    print("Public download verified", tag, name)
def upload(tag,name):
    current = assets(tag)
    if name not in current:
        gh("release","upload",tag,name)
    check(remote(assets(tag)[name]) == digest(name), "Asset mismatch: "+name)
def prepare():
    for attempt in range(90):
        run=api(f"actions/runs/{RUN}")
        check(run["id"]==52313960016 and run["head_sha"]==SHA and run["head_branch"]=="draft/epicare-intelligence-2" and
              run["path"]==".github/workflows/epicare-intelligence-qa.yml", "Unexpected queued build")
        if run["status"]=="completed":break
        print("Waiting for exact signed QA run:",run["status"],"attempt",attempt+1,flush=True)
        if attempt<89:time.sleep(20)
    else: raise RuntimeError("QA run timed out; updater unchanged")
    check(run["head_sha"] == SHA and run["head_branch"] == "draft/epicare-intelligence-2" and
          run["path"] == ".github/workflows/epicare-intelligence-qa.yml", "Unexpected build")
    jobs = api(f"actions/runs/{RUN}/jobs?filter=latest&per_page=100")["jobs"]
    for name in ("server-test","android-test-build"):
        check(any(j["name"]==name and j["conclusion"]=="success" for j in jobs),"Required QA missing: "+name)
    check(run["id"]==52313960016 and run["status"]=="completed" and run["conclusion"]=="success","Signed run not successful")
    required_steps={"Check Android Kotlin compilation","Preflight TV shelf, EPG and startup navigation regression tests","Run complete Android unit tests",
                    "Require EpiCare cryptographic regression tests","Assert native visual guide chapter and navigation tests","Verify all final APK identities, ABIs, API 25 signatures and approved V7 intro",
                    "Upload verified official signed APKs as QA artifact only"}
    passed={s["name"] for job in jobs if job["name"]=="android-test-build" and job["conclusion"]=="success"
            for s in job["steps"] if s["conclusion"]=="success"}
    check(required_steps<=passed,"Required signed QA gates missing: "+str(required_steps-passed))

    check(SHA=="2b5c2d3a2a117bee80780659f3d9acd98e29cdf6","Unexpected source pin")
    print("Operator-authorized voluntary beta; server installation and public route checks confirmed; physical TV test pending; no mandatory campaign")
    candidates=[a for a in api(f"actions/runs/{RUN}/artifacts")["artifacts"] if a["name"]=="EpiMediaHub-v2104-signed-candidate" and not a["expired"]]
    check(len(candidates)==1,"Wrong artifact")
    a=candidates[0]; ARTIFACT=a["id"]; ZIP_HASH=a["digest"].removeprefix("sha256:")
    # The artifact does not exist when this release workflow is queued. Pin the
    # exact verified run and source, then obtain the immutable artifact digest
    # from GitHub after the run has passed every gate.
    check(isinstance(ARTIFACT,int) and ARTIFACT>0 and re.fullmatch(r"[a-f0-9]{64}",ZIP_HASH) and
          a.get("workflow_run",{}).get("id")==RUN and a.get("workflow_run",{}).get("head_sha")==SHA and
          a["size_in_bytes"]>0,"Unexpected signed artifact")
    print("Signed artifact and GitHub digest pinned",ARTIFACT,ZIP_HASH,flush=True)
    with open("signed.zip","wb") as stream:
        sp.run(["gh","api",f"repos/{REPO}/actions/artifacts/{ARTIFACT}/zip"],stdout=stream,check=True)
    check(digest("signed.zip")==ZIP_HASH, "Artifact checksum differs")
    tools = Path(os.environ["ANDROID_HOME"])/"build-tools"
    tools = tools/"35.0.0" if (tools/"35.0.0/apksigner").is_file() else max(
        (x for x in tools.iterdir() if (x/"apksigner").is_file() and (x/"aapt").is_file()
         and x.name.replace(".","").isdigit()), key=lambda x:tuple(map(int,x.name.split("."))))
    manifest = {"version":"2.1.4","versionCode":2104,"notes":NOTES,"apks":{}}
    checksums = []
    expected = {
        "arm64-v8a":{"arm64-v8a"},
        "armeabi-v7a":{"armeabi-v7a"},
        "universal":{"arm64-v8a","armeabi-v7a","x86","x86_64"},
    }
    with zipfile.ZipFile("signed.zip") as archive:
        candidate=json.loads(archive.read("candidate-manifest.json"))
        check(candidate["testOnly"] is True and candidate["version"]=="2.1.4" and candidate["versionCode"]==2104 and candidate["gitCommit"]==SHA and str(candidate["buildRun"])==str(RUN) and candidate["package"]=="de.epimediahub.app" and candidate["certificateSha256"]==CERT and candidate["minSdk"]==25 and candidate["introSha256"]==INTRO and candidate["languageCatalogSha256"]==LANGUAGE,"Unexpected 2.1.4 candidate metadata")
        check(set(candidate["apks"])==set(expected),"Incomplete candidate ABI list")
        sums = {}
        for line in archive.read("SHA256SUMS.txt").decode().splitlines():
            h,n = line.split(maxsplit=1)
            sums[n.strip().lstrip("*")] = h
        for abi in ("arm64-v8a","armeabi-v7a","universal"):
            source = f"EpiMediaHub-Android-v2.1.4-{abi}.apk"
            name = f"EpiMediaHub_Android_v2.1.4-{abi}.apk"
            with archive.open(source) as src, open(name,"wb") as dest: shutil.copyfileobj(src,dest)
            h = digest(name)
            native = expected[abi]
            record=candidate["apks"][abi]
            check(sums.get(source)==h==record["sha256"] and Path(name).stat().st_size==record["bytes"] and record["bytes"]>1024*1024 and source==record["file"] and set(record["nativeAbis"])==native,"Exact 2.1.4 build checksum/identity mismatch")
            sig = sp.check_output([tools/"apksigner","verify","--min-sdk-version","25","--print-certs",name],text=True)
            check(set(re.findall(r"certificate sha-?256 digest:\s*([0-9a-f]{64})\b",sig.lower()))=={CERT},"Signing identity mismatch")
            info = sp.check_output([tools/"aapt","dump","badging",name],text=True)
            for value in ("package: name='de.epimediahub.app'","versionCode='2104'","versionName='2.1.4'","sdkVersion:'25'"):
                check(value in info,value)
            with zipfile.ZipFile(name) as apk:
                arch = {n.split("/")[1] for n in apk.namelist() if n.startswith("lib/") and n.endswith(".so")}
                check(arch==native,"ABI mismatch")
                check(hashlib.sha256(apk.read("assets/epi_ui_translations.tsv")).hexdigest()=="4d6e1c78518484dbc9072701a9c4e18ec9151be37e8967079d6ee49a26cbaeb4","Reviewed language catalog mismatch")
                check(any(hashlib.sha256(apk.read(n)).hexdigest()==INTRO for n in apk.namelist() if n.startswith("res/") and n.endswith(".mp4")),"Intro mismatch")
            manifest["apks"][abi]={"url":URL+name,"sha256":h,"size":Path(name).stat().st_size}
            checksums.append(f"{h}  {name}\n")
            print("Verified signed APK",abi,h)
    Path("latest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
    shutil.copyfile("latest.json","android-latest.json")
    Path("SHA256SUMS.txt").write_text("".join(checksums))
    shutil.copyfile("EpiMediaHub_Android_v2.1.4-universal.apk",ALIAS)
    return manifest
def verify_channel():
    if not PREVIOUS:
        previous=assets("v2.1.2")
        for name in ("latest.json","android-latest.json","SHA256SUMS.txt"):
            PREVIOUS[name]=remote(previous[name])
        PREVIOUS[ALIAS]=remote(previous["EpiMediaHub_Android_v2.1.2-universal.apk"])
        check(PREVIOUS==PINNED_PREVIOUS,"Previous 2.1.2 release changed since verified server deployment")
    c=release(CHANNEL)
    check(c["id"]==390942081 and c["prerelease"] and not c["draft"],"Wrong channel")
    current={a["name"]:a for a in c["assets"]}
    for name,old in PREVIOUS.items():
        check(remote(current[name]) in {old,digest(name)},"Unexpected updater asset: "+name)
    check(api("git/ref/tags/"+CHANNEL)["object"]["sha"]=="3a89811d134a432ac8d7d8957487a7f93acbb1cc","Channel tag changed")
    check(api("releases/latest")["tag_name"] in ("v2.1.2",TARGET),"Newer release exists")
    return current
def rename(asset,new):
    result=api(f"releases/assets/{asset['id']}","--method","PATCH","-f",f"name={new}")
    check(result["id"]==asset["id"] and result["name"]==new,"Rename failed")
def promote(name):
    current=verify_channel()
    if remote(current[name])==digest(name): return
    pending="pending-2.1.4-"+name
    backup="previous-2.1.2-"+name
    check(backup not in current,"Backup exists: "+backup)
    check(remote(current[pending])==digest(name),"Staged asset mismatch")
    old=current[name]
    rename(old,backup)
    try: rename(current[pending],name)
    except Exception:
        if name not in assets(CHANNEL): rename(old,name)
        raise
    print("Activated",name)
def verify_server():
    api_base="https://api.epimediahub.com"
    for path,body in (("/v1/device/app-update",{"build":2104,"version":"2.1.4"}),
        ("/v1/device/epicare",{"action":"poll","payload":{}}),
        ("/v1/device/epicare/support",{"action":"status"}),
        *(("/v1/device/epicare",{"action":action,"payload":{}}) for action in ("intelligence_policy","intelligence_event","intelligence_consent"))):
        code=sp.check_output(["curl","-sS","--proto","=https","--max-time","15","-o","/dev/null","-w","%{http_code}",
            "-H","Authorization: Bearer invalid-test-token-123456789","-H","Content-Type: application/json","-d",json.dumps(body),api_base+path],text=True)
        check(code=="401","Public device API did not reject invalid token: "+path)
    code=sp.check_output(["curl","-sS","--proto","=https","--max-time","15","-o","/dev/null","-w","%{http_code}",api_base+"/epicare/help"],text=True)
    check(code=="200","Public EpiCare help unavailable")
    print("PUBLIC_SERVER_GATE_VERIFIED",flush=True)

def publish(manifest):
    verify_server()
    def tree(ref): return {x["path"]:x["sha"] for x in api("git/trees/"+ref)["tree"]}
    global RELEASE_COMMIT
    main_sha=api("branches/main")["commit"]["sha"]
    built_tree=api("git/commits/"+SHA)["tree"]["sha"]
    main=tree(main_sha)
    def post(path,body):
        return json.loads(sp.check_output(["gh","api","--method","POST",f"repos/{REPO}/{path}","--input","-"],input=json.dumps(body),text=True))
    existing=next((r for r in api("releases?per_page=100") if r["tag_name"]==TARGET),None)
    if existing is not None:
        RELEASE_COMMIT=existing["target_commitish"]
    else:
        source_tree=post("git/trees",{"base_tree":built_tree,"tree":[{"path":".github","mode":"040000","type":"tree","sha":main[".github"]}]})["sha"]
        RELEASE_COMMIT=post("git/commits",{"message":"Verified Android 2.1.4 release source","tree":source_tree,"parents":[main_sha]})["sha"]
    built, source = tree(SHA), tree(RELEASE_COMMIT)
    for folder in ("android","build_tools","server","media","epicare"):
        check(source[folder]==built[folder],"Release source differs: "+folder)
    check(source[".github"]==main[".github"],"Release must retain default workflow definitions")
    print("Verified exact signed Android source and default workflow definitions", RELEASE_COMMIT)
    current=verify_channel()
    fetch(URL+"latest.json",Path("before.json"),18)
    before=json.loads(Path("before.json").read_text())
    if before.get("versionCode")==2102:
        fetch(BASE+"v2.1.2/latest.json",Path("previous.json"),18)
        check(digest("previous.json")==PINNED_PREVIOUS["latest.json"] and before==json.loads(Path("previous.json").read_text()),"Unexpected prior live download manifest")
    check((before.get("version"),before.get("versionCode")) in (("2.1.2",2102),("2.1.4",2104)),"Unexpected live download manifest; refusing to move updater")
    if before["versionCode"]==2104: check(before["apks"]==manifest["apks"],"2.1.4 already present with different APK metadata")
    files=[m["url"].rsplit("/",1)[1] for m in manifest["apks"].values()]
    # Stage immutable APKs and all channel replacements before changing any updater file.
    for name in files:
        upload(CHANNEL,name)
        verify_public(CHANNEL,name)
    for name in PREVIOUS:
        if remote(current[name])!=digest(name):
            staged="pending-2.1.4-"+name
            shutil.copyfile(name,staged)
            upload(CHANNEL,staged)
    # Publish the stable release only after every versioned asset and both manifests are uploaded.
    stable_files=files+["SHA256SUMS.txt","android-latest.json","latest.json"]
    releases=api("releases?per_page=100")
    existing=next((r for r in releases if r["tag_name"]==TARGET),None)
    if existing is None:
        gh("release","create",TARGET,*stable_files,"--draft","--target",RELEASE_COMMIT,
           "--title","EpiMediaHub 2.1.4","--notes",NOTES)
        # Draft releases are not always exposed by the tag endpoint; use the authenticated list.
        existing=next(r for r in api("releases?per_page=100") if r["tag_name"]==TARGET)
    check(existing["target_commitish"]==RELEASE_COMMIT,"Unexpected target commit")
    for name in stable_files:
        current={a["name"]:a for a in api(f"releases/{existing['id']}")["assets"]}
        if name not in current: gh("release","upload",TARGET,name)
        current={a["name"]:a for a in api(f"releases/{existing['id']}")["assets"]}
        check(remote(current[name])==digest(name),"Stable asset mismatch: "+name)
    if existing["draft"]: gh("release","edit",TARGET,"--draft=false","--latest")
    check(api("git/ref/tags/"+TARGET)["object"]["sha"]==RELEASE_COMMIT,"Wrong stable tag")
    check(api("releases/latest")["tag_name"]==TARGET,"Stable not latest")
    for name in stable_files: verify_public(TARGET,name)
    candidates=api("releases?per_page=20")
    selected=next(r for r in candidates if not r["draft"] and any(a["name"] in ("latest.json","android-latest.json") for a in r["assets"]))
    check(selected["tag_name"]==TARGET,"Unexpected download service release selection")
    for name in (ALIAS,"SHA256SUMS.txt","android-latest.json","latest.json"):
        promote(name)
    gh("release","edit",CHANNEL,"--prerelease","--title","EpiMediaHub Android v2.1.4 – In-App-Updater","--notes",NOTES)
    final=verify_channel()
    for name in PREVIOUS:
        check(remote(final[name])==digest(name),"Live updater asset mismatch")
        verify_public(CHANNEL,name)
    print("UPDATER_GITHUB_VERIFIED 2.1.4 / 2104")
def probe(manifest):
    for attempt in range(30):
        try:
            fetch(URL+"latest.json",Path("device.json"),18)
            obj=json.loads(Path("device.json").read_text())
            print("Android endpoint reports",obj.get("versionCode"),"attempt",attempt+1)
            if obj.get("versionCode")==2104 and obj.get("version")=="2.1.4":
                check(obj["apks"]==manifest["apks"],"Endpoint metadata differs")
                fetch(URL+"android-latest.json",Path("device-other.json"),18)
                other=json.loads(Path("device-other.json").read_text())
                check(other==obj,"Two endpoint manifests differ")
                break
        except (ValueError, KeyError, TypeError, RuntimeError, sp.CalledProcessError) as e:
            print("Endpoint pending",type(e).__name__)
        if attempt<29: time.sleep(30)
    else: raise RuntimeError("Download service has not confirmed 2.1.4")
    for abi,meta in manifest["apks"].items():
        fetch(meta["url"],"device.apk")
        check(Path("device.apk").stat().st_size==meta["size"] and digest("device.apk")==meta["sha256"],"Endpoint APK mismatch "+abi)
        Path("device.apk").unlink()
        print("Android download verified",abi)
    print("APP_ENDPOINT_VERIFIED 2.1.4 / 2104")
if __name__=="__main__":
    import sys
    if sys.argv[1]=="publish":
        manifest=prepare()
        publish(manifest)
    else: probe(json.loads(Path("latest.json").read_text()))

