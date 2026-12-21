import hashlib, json, os, re, shutil, subprocess as sp, time, zipfile
from pathlib import Path
REPO = "epimediahub/EpiMediaHub"
SHA = os.environ["BUILD_SHA"]
RUN = int(os.environ["BUILD_RUN"])
RELEASE_COMMIT = ""
TARGET = "v2.0.2"
CHANNEL = "v0.7.0-test"
ALIAS = "EpiMediaHub_Android_v0.7.0-test.apk"
URL = "https://download.epimediahub.com/android/"
BASE = f"https://github.com/{REPO}/releases/download/"
CERT = "7939e7ddcbaba56f03d5fb0833d8a580b7797c12c4cce378ca086c46f1b36d8e"
INTRO = "6e45d9e082e2d29b3a882f3026d31e828a90c504dd9f759b1116455bec357c56"
PREVIOUS = {}
NOTES = "EpiMediaHub 2.0.2: Smart On Demand erkennt 24/7-Themensender dynamisch anhand verfügbarer Videothek-Metadaten und berücksichtigt deutsche und italienische Titelvarianten. Überarbeitete Filmreihen- und Serienauswahl mit Filmplakaten, sofern verfügbar, und bereinigten Titeln. Unveränderte Live-TV-Wiedergabe. Automatische Build-Prüfungen bestanden; keine vollständige Abdeckung aller Anbieter oder physischer Gerätetest bestätigt."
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
    fetch(BASE + tag + "/" + name + "?v=2007", out)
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
    run = api(f"actions/runs/{RUN}")
    check(run["head_sha"] == SHA and run["head_branch"] == "qa/epimediahub-2.0-signed-rc1" and
          run["path"] == ".github/workflows/android-v2000-signed-qa.yml", "Unexpected build")
    jobs = api(f"actions/runs/{RUN}/jobs?filter=latest&per_page=100")["jobs"]
    for name in ("signed-test-build",):
        check(any(j["name"]==name and j["conclusion"]=="success" for j in jobs),"Required QA missing: "+name)
    check(str(run["id"])==os.environ["GITHUB_RUN_ID"] and run["status"] in ("in_progress","completed"),"Unexpected release run")
    print("Operator-authorized release; physical device QA not completed")
    candidates=[a for a in api(f"actions/runs/{RUN}/artifacts")["artifacts"] if a["name"]=="EpiMediaHub-v2002-signed-official" and not a["expired"]]
    check(len(candidates)==1,"Wrong artifact")
    a=candidates[0]; ARTIFACT=a["id"]; ZIP_HASH=a["digest"].removeprefix("sha256:")
    check(a.get("workflow_run",{}).get("head_sha",SHA)==SHA and re.fullmatch(r"[a-f0-9]{64}",ZIP_HASH) and a["size_in_bytes"]>0,"Unexpected signed artifact")
    with open("signed.zip","wb") as stream:
        sp.run(["gh","api",f"repos/{REPO}/actions/artifacts/{ARTIFACT}/zip"],stdout=stream,check=True)
    check(digest("signed.zip")==ZIP_HASH, "Artifact checksum differs")
    tools = Path(os.environ["ANDROID_HOME"])/"build-tools"
    tools = tools/"35.0.0" if (tools/"35.0.0/apksigner").is_file() else max(
        (x for x in tools.iterdir() if (x/"apksigner").is_file() and (x/"aapt").is_file()
         and x.name.replace(".","").isdigit()), key=lambda x:tuple(map(int,x.name.split("."))))
    manifest = {"version":"2.0.2","versionCode":2007,"notes":NOTES,"apks":{}}
    checksums = []
    expected = {
        "arm64-v8a":{"arm64-v8a"},
        "armeabi-v7a":{"armeabi-v7a"},
        "universal":{"arm64-v8a","armeabi-v7a","x86","x86_64"},
    }
    with zipfile.ZipFile("signed.zip") as archive:
        candidate=json.loads(archive.read("candidate-manifest.json"))
        check(candidate["testOnly"] is False and candidate["version"]=="2.0.2" and candidate["versionCode"]==2007 and candidate["gitCommit"]==SHA and str(candidate["buildRun"])==str(RUN) and candidate["package"]=="de.epimediahub.app" and candidate["certificateSha256"]==CERT and candidate["minSdk"]==25 and candidate["introSha256"]==INTRO,"Unexpected 2.0.2 candidate metadata")
        check(set(candidate["apks"])==set(expected),"Incomplete candidate ABI list")
        sums = {}
        for line in archive.read("SHA256SUMS.txt").decode().splitlines():
            h,n = line.split(maxsplit=1)
            sums[n.strip().lstrip("*")] = h
        for abi in ("arm64-v8a","armeabi-v7a","universal"):
            source = f"EpiMediaHub-Android-v2.0.2-{abi}.apk"
            name = f"EpiMediaHub_Android_v2.0.2-{abi}.apk"
            with archive.open(source) as src, open(name,"wb") as dest: shutil.copyfileobj(src,dest)
            h = digest(name)
            native = expected[abi]
            record=candidate["apks"][abi]
            check(sums.get(source)==h==record["sha256"] and Path(name).stat().st_size==record["bytes"] and record["bytes"]>1024*1024 and source==record["file"] and set(record["nativeAbis"])==native,"Exact 2.0.2 build checksum/identity mismatch")
            sig = sp.check_output([tools/"apksigner","verify","--min-sdk-version","25","--print-certs",name],text=True)
            check(set(re.findall(r"certificate sha-?256 digest:\s*([0-9a-f]{64})\b",sig.lower()))=={CERT},"Signing identity mismatch")
            info = sp.check_output([tools/"aapt","dump","badging",name],text=True)
            for value in ("package: name='de.epimediahub.app'","versionCode='2007'","versionName='2.0.2'","sdkVersion:'25'"):
                check(value in info,value)
            with zipfile.ZipFile(name) as apk:
                arch = {n.split("/")[1] for n in apk.namelist() if n.startswith("lib/") and n.endswith(".so")}
                check(arch==native,"ABI mismatch")
                check(any(hashlib.sha256(apk.read(n)).hexdigest()==INTRO for n in apk.namelist() if n.startswith("res/") and n.endswith(".mp4")),"Intro mismatch")
            manifest["apks"][abi]={"url":URL+name,"sha256":h,"size":Path(name).stat().st_size}
            checksums.append(f"{h}  {name}\n")
            print("Verified signed APK",abi,h)
    Path("latest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
    shutil.copyfile("latest.json","android-latest.json")
    Path("SHA256SUMS.txt").write_text("".join(checksums))
    shutil.copyfile("EpiMediaHub_Android_v2.0.2-universal.apk",ALIAS)
    return manifest
def verify_channel():
    if not PREVIOUS:
        previous=assets("v2.0.1")
        for name in ("latest.json","android-latest.json","SHA256SUMS.txt"):
            PREVIOUS[name]=remote(previous[name])
        PREVIOUS[ALIAS]=remote(previous["EpiMediaHub_Android_v2.0.1-universal.apk"])
    c=release(CHANNEL)
    check(c["id"]==390942081 and c["prerelease"] and not c["draft"],"Wrong channel")
    current={a["name"]:a for a in c["assets"]}
    for name,old in PREVIOUS.items():
        check(remote(current[name]) in {old,digest(name)},"Unexpected updater asset: "+name)
    check(api("git/ref/tags/"+CHANNEL)["object"]["sha"]=="3a89811d134a432ac8d7d8957487a7f93acbb1cc","Channel tag changed")
    check(api("releases/latest")["tag_name"] in ("v2.0.1",TARGET),"Newer release exists")
    return current
def rename(asset,new):
    result=api(f"releases/assets/{asset['id']}","--method","PATCH","-f",f"name={new}")
    check(result["id"]==asset["id"] and result["name"]==new,"Rename failed")
def promote(name):
    current=verify_channel()
    if remote(current[name])==digest(name): return
    pending="pending-2.0.2-"+name
    backup="previous-2.0.1-"+name
    check(backup not in current,"Backup exists: "+backup)
    check(remote(current[pending])==digest(name),"Staged asset mismatch")
    old=current[name]
    rename(old,backup)
    try: rename(current[pending],name)
    except Exception:
        if name not in assets(CHANNEL): rename(old,name)
        raise
    print("Activated",name)
def check_epg():
    from urllib.parse import urlencode
    names = {
      "DE": ["Das Erste", "ZDF", "RTL", "RTL Zwei", "ProSieben", "ProSieben MAXX",
             "SAT.1", "SAT.1 Gold", "SAT.1 emotions", "Kabel Eins", "Kabel Eins Classics",
             "Kabel Eins Doku", "VOX", "VOXup", "Nitro", "RTLup", "ZDFneo", "ZDFinfo",
             "Sky Cinema Premiere", "Sky Cinema Action", "Sky Cinema Classics", "Sky Cinema Family",
             "Sky Cinema Special", "Sky One", "Sky Atlantic", "WDR Köln", "Tele 5"],
      "IT": ["Rai 1", "Rai 2", "Rai 3", "Rai News 24", "Rai Movie", "Canale 5", "Italia 1",
             "Rete 4", "La7", "Sky Cinema Uno", "Sky Cinema Action"],
      "TR": ["TRT 1", "TRT Haber", "TRT Spor", "Kanal D", "Show TV"],
      "PL": ["TVP 1", "TVP 2", "TVP Info", "TVN 24", "Polsat Sport"]
    }
    rows=[]
    for country, channels in names.items():
        for channel in channels:
            try:
                fetch("https://api.epimediahub.com/v1/smart-epg?"+urlencode({"name":country+" "+channel}),"epg-check.json",15)
                result=json.loads(Path("epg-check.json").read_text())
                now=int(time.time())
                status=result.get("status","unavailable")
                station=result.get("station","")
                current=[e for e in result.get("events",[]) if e.get("start",0)<=now<e.get("end",0) and e.get("title")]
                # Only a single unexpired programme for the expected country can count.
                if status in ("verified","single-source"):
                    if len(current)!=1 or result.get("expires",0)<=now or not station:
                        status="invalid-window"
                    elif not station.lower().startswith(country.lower()+":") and not (
                        country=="DE" and channel=="Sky Cinema Action" and station=="pl:SkyAction.pl"):
                        status="wrong-scope"
                rows.append(dict(country=country,channel=channel,status=status,station=station,
                    event_count=len(result.get("events",[]))))
            except (ValueError,TypeError,KeyError,sp.CalledProcessError):
                rows.append(dict(country=country,channel=channel,status="unavailable"))
            time.sleep(.15)
    Path("epg-coverage.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    from collections import Counter
    print("Fixed reference stations (not full customer playlist coverage)",dict(Counter(r["status"] for r in rows)))
    for row in rows:
        if row["status"]!="verified": print("EPG review:",row["country"],row["channel"],row["status"])
    # No fabricated programme or production guide changes. This sample is diagnostic.

def publish(manifest):
    check_epg()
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
        RELEASE_COMMIT=post("git/commits",{"message":"Verified Android 2.0.2 release source","tree":source_tree,"parents":[main_sha]})["sha"]
    built, source = tree(SHA), tree(RELEASE_COMMIT)
    for folder in ("android","build_tools","server","media"):
        check(source[folder]==built[folder],"Release source differs: "+folder)
    check(source[".github"]==main[".github"],"Release must retain default workflow definitions")
    print("Verified exact signed Android source and default workflow definitions", RELEASE_COMMIT)
    current=verify_channel()
    files=[m["url"].rsplit("/",1)[1] for m in manifest["apks"].values()]
    # Stage immutable APKs and all channel replacements before changing any updater file.
    for name in files:
        upload(CHANNEL,name)
        verify_public(CHANNEL,name)
    for name in PREVIOUS:
        if remote(current[name])!=digest(name):
            staged="pending-2.0.2-"+name
            shutil.copyfile(name,staged)
            upload(CHANNEL,staged)
    # Publish the stable release only after every versioned asset and both manifests are uploaded.
    stable_files=files+["SHA256SUMS.txt","android-latest.json","latest.json"]
    releases=api("releases?per_page=100")
    existing=next((r for r in releases if r["tag_name"]==TARGET),None)
    if existing is None:
        gh("release","create",TARGET,*stable_files,"--draft","--target",RELEASE_COMMIT,
           "--title","EpiMediaHub 2.0.2","--notes",NOTES)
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
    gh("release","edit",CHANNEL,"--prerelease","--title","EpiMediaHub Android v2.0.2 – In-App-Updater","--notes",NOTES)
    final=verify_channel()
    for name in PREVIOUS:
        check(remote(final[name])==digest(name),"Live updater asset mismatch")
        verify_public(CHANNEL,name)
    print("UPDATER_GITHUB_VERIFIED 2.0.2 / 2007")
def probe(manifest):
    for attempt in range(30):
        try:
            fetch(URL+"latest.json",Path("device.json"),18)
            obj=json.loads(Path("device.json").read_text())
            print("Android endpoint reports",obj.get("versionCode"),"attempt",attempt+1)
            if obj.get("versionCode")==2007 and obj.get("version")=="2.0.2":
                check(obj["apks"]==manifest["apks"],"Endpoint metadata differs")
                fetch(URL+"android-latest.json",Path("device-other.json"),18)
                other=json.loads(Path("device-other.json").read_text())
                check(other==obj,"Two endpoint manifests differ")
                break
        except (ValueError, KeyError, TypeError, RuntimeError, sp.CalledProcessError) as e:
            print("Endpoint pending",type(e).__name__)
        if attempt<29: time.sleep(30)
    else: raise RuntimeError("Download service has not confirmed 2.0.2")
    for abi,meta in manifest["apks"].items():
        fetch(meta["url"],"device.apk")
        check(Path("device.apk").stat().st_size==meta["size"] and digest("device.apk")==meta["sha256"],"Endpoint APK mismatch "+abi)
        Path("device.apk").unlink()
        print("Android download verified",abi)
    print("APP_ENDPOINT_VERIFIED 2.0.2 / 2007")
if __name__=="__main__":
    import sys
    if sys.argv[1]=="publish":
        manifest=prepare()
        publish(manifest)
    else: probe(json.loads(Path("latest.json").read_text()))
