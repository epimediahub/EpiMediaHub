import hashlib, json, os, re, shutil, subprocess as sp, time, zipfile
from pathlib import Path
REPO = "epimediahub/EpiMediaHub"
SHA = os.environ["BUILD_SHA"]
RUN = int(os.environ["BUILD_RUN"])
WORKFLOW_SHA = "5ceefa1d95a914b0aa72473f47f4f709c454d9ea"
RELEASE_COMMIT = ""
TARGET = "v2.2.0"
CHANNEL = "v0.7.0-test"
ALIAS = "EpiMediaHub_Android_v0.7.0-test.apk"
URL = "https://download.epimediahub.com/android/"
BASE = f"https://github.com/{REPO}/releases/download/"
CERT = "7939e7ddcbaba56f03d5fb0833d8a580b7797c12c4cce378ca086c46f1b36d8e"
INTRO = "6e45d9e082e2d29b3a882f3026d31e828a90c504dd9f759b1116455bec357c56"
PREVIOUS = {}
NOTES = "EpiMediaHub 2.2.0 – Neues Hauptmenü mit größerem Logo, hochwertige Standard-Skins, überarbeitete Einstellungen. Freiwilliges Update ohne Pflichtkampagne. Physischer Gerätetest ausstehend. Eigene Kundendesigns sind gerätebezogen und serverseitig verfügbar."
LANGUAGE_BLOB = "45fbf49c82a3ffa2d270f2460414655cb41c5eb8"
PREVIOUS_SOURCE = "9bc78ec2cc47cb7fd2226bb8624389982a4dcd9f"
PREVIOUS_APKS = {
    "arm64-v8a":"5ae3a11d304eb7a214d22972ba44be48581b647ae6fb9a1274f2ca493bef7d3e",
    "armeabi-v7a":"c6b89a2164ae2bda89a0b81ccbd143e5a9a0996bdd28857d618837f1df0bfb44",
    "universal":"9c3a2770b36b5651e0b1fca74a93ae32465f2f77e57256f4a3495e795dbbccb5",
}
PINNED_ARTIFACT = int(os.environ["ARTIFACT_ID"])
PINNED_ZIP = os.environ["ARTIFACT_DIGEST"]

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
    fetch(BASE + tag + "/" + name + "?v=2200", out)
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
        check(run["id"]==52530107016 and run["head_sha"]==WORKFLOW_SHA and run["head_branch"]=="draft/premium-custom-skins-220" and
              run["path"]==".github/workflows/premium-custom-skins-220-signed.yml", "Unexpected queued build")
        if run["status"]=="completed":break
        print("Waiting for exact signed QA run:",run["status"],"attempt",attempt+1,flush=True)
        if attempt<89:time.sleep(20)
    else: raise RuntimeError("QA run timed out; updater unchanged")
    check(run["head_sha"] == WORKFLOW_SHA and run["head_branch"] == "draft/premium-custom-skins-220" and
          run["path"] == ".github/workflows/premium-custom-skins-220-signed.yml", "Unexpected build")
    jobs = api(f"actions/runs/{RUN}/jobs?filter=latest&per_page=100")["jobs"]
    for name in ("server-test","android-test-build"):
        check(any(j["name"]==name and j["conclusion"]=="success" for j in jobs),"Required QA missing: "+name)
    check(run["id"]==52530107016 and run["status"]=="completed" and run["conclusion"]=="success","Signed run not successful")
    required_steps={"Check Android Kotlin compilation","Run custom skin model, caching and native Compose rendering tests","Verify native screenshot coverage","Pin reviewed 2.2.0 identity and language catalog for official signing","Preflight TV shelf, EPG and startup navigation regression tests","Run complete Android unit tests",
                    "Require EpiCare cryptographic regression tests","Assert native visual guide chapter and navigation tests","Verify all final APK identities, ABIs, API 25 signatures and approved V7 intro",
                    "Upload verified official signed APKs as QA artifact only"}
    passed={s["name"] for job in jobs if job["name"]=="android-test-build" and job["conclusion"]=="success"
            for s in job["steps"] if s["conclusion"]=="success"}
    check(required_steps<=passed,"Required signed QA gates missing: "+str(required_steps-passed))
    check(any(j["name"]=="server-test" and any(x["name"]=="Test protected skin entitlement and admin authorization" and x["conclusion"]=="success" for x in j["steps"]) for j in jobs),"Private-skin authorization QA missing")

    check(SHA=="6cc4a8a13c0f4e27ebbd424e6d1c9a3786a943c7","Unexpected source pin")
    print("Operator-authorized voluntary 2.2.0 APK publication; public server gate before publication; physical TV test pending; no campaign changes")
    candidates=[a for a in api(f"actions/runs/{RUN}/artifacts")["artifacts"] if a["name"]=="EpiMediaHub-v2200-signed-candidate" and not a["expired"]]
    check(len(candidates)==1,"Wrong artifact")
    a=candidates[0]; ARTIFACT=a["id"]; ZIP_HASH=a["digest"].removeprefix("sha256:")
    # Pin the already completed signed QA artifact and immutable digest.
    check(ARTIFACT==PINNED_ARTIFACT and ZIP_HASH==PINNED_ZIP and
          a.get("workflow_run",{}).get("id")==RUN and a.get("workflow_run",{}).get("head_sha")==WORKFLOW_SHA and
          a["size_in_bytes"]>0,"Unexpected signed artifact")
    print("Signed artifact and GitHub digest pinned",ARTIFACT,ZIP_HASH,flush=True)
    with open("signed.zip","wb") as stream:
        sp.run(["gh","api",f"repos/{REPO}/actions/artifacts/{ARTIFACT}/zip"],stdout=stream,check=True)
    check(digest("signed.zip")==ZIP_HASH, "Artifact checksum differs")
    tools = Path(os.environ["ANDROID_HOME"])/"build-tools"
    tools = tools/"35.0.0" if (tools/"35.0.0/apksigner").is_file() else max(
        (x for x in tools.iterdir() if (x/"apksigner").is_file() and (x/"aapt").is_file()
         and x.name.replace(".","").isdigit()), key=lambda x:tuple(map(int,x.name.split("."))))
    manifest = {"version":"2.2.0","versionCode":2200,"notes":NOTES,"apks":{}}
    checksums = []
    expected = {
        "arm64-v8a":{"arm64-v8a"},
        "armeabi-v7a":{"armeabi-v7a"},
        "universal":{"arm64-v8a","armeabi-v7a","x86","x86_64"},
    }
    with zipfile.ZipFile("signed.zip") as archive:
        candidate=json.loads(archive.read("candidate-manifest.json"))
        check(candidate["testOnly"] is True and candidate["version"]=="2.2.0" and candidate["versionCode"]==2200 and candidate["gitCommit"]==SHA and str(candidate["buildRun"])==str(RUN) and candidate["package"]=="de.epimediahub.app" and candidate["certificateSha256"]==CERT and candidate["minSdk"]==25 and candidate["introSha256"]==INTRO and re.fullmatch(r"[a-f0-9]{64}",candidate["languageCatalogSha256"]) is not None,"Unexpected 2.2.0 candidate metadata")
        check(set(candidate["apks"])==set(expected),"Incomplete candidate ABI list")
        sums = {}
        for line in archive.read("SHA256SUMS.txt").decode().splitlines():
            h,n = line.split(maxsplit=1)
            sums[n.strip().lstrip("*")] = h
        for abi in ("arm64-v8a","armeabi-v7a","universal"):
            source = f"EpiMediaHub-Android-v2.2.0-{abi}.apk"
            name = f"EpiMediaHub_Android_v2.2.0-{abi}.apk"
            with archive.open(source) as src, open(name,"wb") as dest: shutil.copyfileobj(src,dest)
            h = digest(name)
            native = expected[abi]
            record=candidate["apks"][abi]
            check(sums.get(source)==h==record["sha256"] and Path(name).stat().st_size==record["bytes"] and record["bytes"]>1024*1024 and source==record["file"] and set(record["nativeAbis"])==native,"Exact 2.2.0 build checksum/identity mismatch")
            sig = sp.check_output([tools/"apksigner","verify","--min-sdk-version","25","--print-certs",name],text=True)
            check(set(re.findall(r"certificate sha-?256 digest:\s*([0-9a-f]{64})\b",sig.lower()))=={CERT},"Signing identity mismatch")
            info = sp.check_output([tools/"aapt","dump","badging",name],text=True)
            for value in ("package: name='de.epimediahub.app'","versionCode='2200'","versionName='2.2.0'","sdkVersion:'25'"):
                check(value in info,value)
            with zipfile.ZipFile(name) as apk:
                check(not any(n.startswith(("assets/skin_portraits/","assets/skin_portraits_v132/","assets/skin_variants_v131.json","assets/licenses/skin_")) or re.search(r"/(?:official_|historical_|theme_(?!catalog\.json))",n) for n in apk.namelist()),"Private skin payload found in release APK")
                catalog=json.loads(apk.read("assets/theme_catalog.json"))
                check(set(catalog["themes"])=={"default","epi_blue","midnight","aurora","royal_gold","epi_glass","epi_light"} and all(not t["family"] for t in catalog["themes"].values()),"Nonpublic skin in release catalog")
                arch = {n.split("/")[1] for n in apk.namelist() if n.startswith("lib/") and n.endswith(".so")}
                check(arch==native,"ABI mismatch")
                catalog_bytes=apk.read("assets/epi_ui_translations.tsv")
                check(hashlib.sha1(b"blob "+str(len(catalog_bytes)).encode()+b"\x00"+catalog_bytes).hexdigest()==LANGUAGE_BLOB and hashlib.sha256(catalog_bytes).hexdigest()==candidate["languageCatalogSha256"],"Reviewed language catalog mismatch")
                check(any(hashlib.sha256(apk.read(n)).hexdigest()==INTRO for n in apk.namelist() if n.startswith("res/") and n.endswith(".mp4")),"Intro mismatch")
            manifest["apks"][abi]={"url":URL+name,"sha256":h,"size":Path(name).stat().st_size}
            checksums.append(f"{h}  {name}\n")
            print("Verified signed APK",abi,h)
    Path("latest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
    shutil.copyfile("latest.json","android-latest.json")
    Path("SHA256SUMS.txt").write_text("".join(checksums))
    shutil.copyfile("EpiMediaHub_Android_v2.2.0-universal.apk",ALIAS)
    return manifest
def verify_channel():
    if not PREVIOUS:
        check(api("git/ref/tags/v2.1.6")["object"]["sha"]==PREVIOUS_SOURCE,"Previous 2.1.6 release source changed")
        previous=assets("v2.1.6")
        for abi,h in PREVIOUS_APKS.items():
            check(remote(previous[f"EpiMediaHub_Android_v2.1.6-{abi}.apk"])==h,"Previous verified APK changed: "+abi)
        for name in ("latest.json","android-latest.json","SHA256SUMS.txt"):
            PREVIOUS[name]=remote(previous[name])
        PREVIOUS[ALIAS]=PREVIOUS_APKS["universal"]
        check(PREVIOUS["latest.json"]==PREVIOUS["android-latest.json"],"Prior manifests differ")
        fetch(BASE+"v2.1.6/latest.json",Path("verified-prior.json"),18)
        check(digest("verified-prior.json")==PREVIOUS["latest.json"],"Previous manifest checksum mismatch")
        prior=json.loads(Path("verified-prior.json").read_text())
        check((prior["version"],prior["versionCode"])==("2.1.6",2106) and set(prior["apks"])==set(PREVIOUS_APKS),"Previous manifest identity")
        for abi,h in PREVIOUS_APKS.items():
            check(prior["apks"][abi]["sha256"]==h and prior["apks"][abi]["url"]==URL+f"EpiMediaHub_Android_v2.1.6-{abi}.apk","Prior manifest APK mismatch")
        expected_sums="".join(f"{h}  EpiMediaHub_Android_v2.1.6-{abi}.apk\n" for abi,h in PREVIOUS_APKS.items()).encode()
        check(hashlib.sha256(expected_sums).hexdigest()==PREVIOUS["SHA256SUMS.txt"],"Prior checksum list changed")
    c=release(CHANNEL)
    check(c["id"]==390942081 and c["prerelease"] and not c["draft"],"Wrong channel")
    current={a["name"]:a for a in c["assets"]}
    for name,old in PREVIOUS.items():
        check(remote(current[name]) in {old,digest(name)},"Unexpected updater asset: "+name)
    check(api("git/ref/tags/"+CHANNEL)["object"]["sha"]=="3a89811d134a432ac8d7d8957487a7f93acbb1cc","Channel tag changed")
    check(api("releases/latest")["tag_name"] in ("v2.1.6",TARGET),"Newer release exists")
    return current
def rename(asset,new):
    result=api(f"releases/assets/{asset['id']}","--method","PATCH","-f",f"name={new}")
    check(result["id"]==asset["id"] and result["name"]==new,"Rename failed")
def promote(name):
    current=verify_channel()
    if remote(current[name])==digest(name): return
    pending="pending-2.2.0-"+name
    backup="previous-2.1.6-"+name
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
    for path,body in (("/v1/device/app-update",{"build":2200,"version":"2.2.0"}),
        ("/v1/device/epicare",{"action":"poll","payload":{}}),
        ("/v1/device/epicare/support",{"action":"status"}),
        *(("/v1/device/epicare",{"action":action,"payload":{}}) for action in ("intelligence_policy","intelligence_event","intelligence_consent"))):
        code=sp.check_output(["curl","-sS","--proto","=https","--user-agent","EpiMediaHub-220-deployment-check","--max-time","15","-o","/dev/null","-w","%{http_code}",
            "-H","Authorization: Bearer invalid-test-token-123456789","-H","Content-Type: application/json","-d",json.dumps(body),api_base+path],text=True)
        check(code=="401","Public device API did not reject invalid token: "+path)
    code=sp.check_output(["curl","-sS","--proto","=https","--user-agent","EpiMediaHub-220-deployment-check","--max-time","15","-o","/dev/null","-w","%{http_code}",api_base+"/epicare/help"],text=True)
    check(code=="200","Public EpiCare help unavailable")
    for path in ("/v1/device/private-skins","/v1/device/private-skins/pack"):
        code=sp.check_output(["curl","-sS","--proto","=https","--user-agent","EpiMediaHub-220-deployment-check","--max-time","15","-o","/dev/null","-w","%{http_code}",api_base+path],text=True)
        check(code=="401","Private skin API did not reject unauthenticated request: "+path)
    for method,suffix in (("GET",""),("POST",""),("PUT","/custom_550e8400-e29b-41d4-a716-446655440000"),("DELETE","/custom_550e8400-e29b-41d4-a716-446655440000")):
        path=api_base+"/v1/device/custom-skins"+suffix
        cmd=["curl","-sS","--proto","=https","--user-agent","EpiMediaHub-220-deployment-check","--max-time","15","-X",method,"-H","Authorization: Bearer invalid-test-token-123456789","-D","skin-headers.txt","-o","/dev/null","-w","%{http_code}"]
        if method in ("POST","PUT"): cmd+=["-H","Content-Type: application/json","-d","{}"]
        code=sp.check_output(cmd+[path],text=True)
        headers=Path("skin-headers.txt").read_text().lower()
        check(code=="401" and re.search(r"^cache-control:.*no-store",headers,re.M) and re.search(r"^vary:.*authorization",headers,re.M),"Custom-skins API not ready or authorization/cache check failed: "+method+" HTTP "+code)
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
        RELEASE_COMMIT=post("git/commits",{"message":"Verified Android 2.2.0 release source","tree":source_tree,"parents":[main_sha]})["sha"]
    built, source = tree(SHA), tree(RELEASE_COMMIT)
    for folder in ("android","build_tools","server","media","epicare"):
        check(source[folder]==built[folder],"Release source differs: "+folder)
    check(source[".github"]==main[".github"],"Release must retain default workflow definitions")
    print("Verified exact signed Android source and default workflow definitions", RELEASE_COMMIT)
    current=verify_channel()
    fetch(URL+"latest.json",Path("before.json"),18)
    before=json.loads(Path("before.json").read_text())
    if before.get("versionCode")==2106:
        fetch(BASE+"v2.1.6/latest.json",Path("previous.json"),18)
        check(digest("previous.json")==PREVIOUS["latest.json"] and before==json.loads(Path("previous.json").read_text()),"Unexpected prior live download manifest")
    check((before.get("version"),before.get("versionCode")) in (("2.1.6",2106),("2.2.0",2200)),"Unexpected live download manifest; refusing to move updater")
    if before["versionCode"]==2200: check(before["apks"]==manifest["apks"],"2.2.0 already present with different APK metadata")
    files=[m["url"].rsplit("/",1)[1] for m in manifest["apks"].values()]
    # Stage immutable APKs and all channel replacements before changing any updater file.
    for name in files:
        upload(CHANNEL,name)
        verify_public(CHANNEL,name)
    for name in PREVIOUS:
        if remote(current[name])!=digest(name):
            staged="pending-2.2.0-"+name
            shutil.copyfile(name,staged)
            upload(CHANNEL,staged)
    # Publish the stable release only after every versioned asset and both manifests are uploaded.
    stable_files=files+["SHA256SUMS.txt","android-latest.json","latest.json"]
    releases=api("releases?per_page=100")
    existing=next((r for r in releases if r["tag_name"]==TARGET),None)
    if existing is None:
        gh("release","create",TARGET,*stable_files,"--draft","--target",RELEASE_COMMIT,
           "--title","EpiMediaHub 2.2.0","--notes",NOTES)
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
    gh("release","edit",CHANNEL,"--prerelease","--title","EpiMediaHub Android v2.2.0 – In-App-Updater","--notes",NOTES)
    final=verify_channel()
    for name in PREVIOUS:
        check(remote(final[name])==digest(name),"Live updater asset mismatch")
        verify_public(CHANNEL,name)
    print("UPDATER_GITHUB_VERIFIED 2.2.0 / 2200")
def probe(manifest):
    for attempt in range(30):
        try:
            fetch(URL+"latest.json",Path("device.json"),18)
            obj=json.loads(Path("device.json").read_text())
            print("Android endpoint reports",obj.get("versionCode"),"attempt",attempt+1)
            if obj.get("versionCode")==2200 and obj.get("version")=="2.2.0":
                check(obj["apks"]==manifest["apks"],"Endpoint metadata differs")
                fetch(URL+"android-latest.json",Path("device-other.json"),18)
                other=json.loads(Path("device-other.json").read_text())
                check(other==obj,"Two endpoint manifests differ")
                break
        except (ValueError, KeyError, TypeError, RuntimeError, sp.CalledProcessError) as e:
            print("Endpoint pending",type(e).__name__)
        if attempt<29: time.sleep(30)
    else: raise RuntimeError("Download service has not confirmed 2.2.0")
    for abi,meta in manifest["apks"].items():
        fetch(meta["url"],"device.apk")
        check(Path("device.apk").stat().st_size==meta["size"] and digest("device.apk")==meta["sha256"],"Endpoint APK mismatch "+abi)
        Path("device.apk").unlink()
        print("Android download verified",abi)
    print("APP_ENDPOINT_VERIFIED 2.2.0 / 2200")
if __name__=="__main__":
    import sys
    if sys.argv[1]=="publish":
        manifest=prepare()
        publish(manifest)
    else: probe(json.loads(Path("latest.json").read_text()))

