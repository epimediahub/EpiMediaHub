import hashlib, json, os, re, shutil, subprocess as sp, time, zipfile
from pathlib import Path
REPO = "epimediahub/EpiMediaHub"
SHA = os.environ["GITHUB_SHA"]
RUN = int(os.environ["GITHUB_RUN_ID"])
RELEASE_COMMIT = None
TARGET = "v1.1.2"
CHANNEL = "v0.7.0-test"
ALIAS = "EpiMediaHub_Android_v0.7.0-test.apk"
URL = "https://download.epimediahub.com/android/"
BASE = f"https://github.com/{REPO}/releases/download/"
CERT = "7939e7ddcbaba56f03d5fb0833d8a580b7797c12c4cce378ca086c46f1b36d8e"
INTRO = "1546bdb26c870122a98ee90e00ceafaaab0260d70f4b8380994d642c5e80b93f"
PREVIOUS = {
    "latest.json": "f74bba5def6cf8772f38c93943da41cffe0dbebd35f106c95def323613893953",
    "android-latest.json": "f74bba5def6cf8772f38c93943da41cffe0dbebd35f106c95def323613893953",
    "SHA256SUMS.txt": "b1d4a2fc43a9c5304cd60c1579f6e946018cce4d6f027ae5764ef1de7c44059b",
    ALIAS: "12ddc5d700929535f017ccc4d7c0bc3e8d65d3b8150dc09b00c3479655a83729",
}
NOTES = "EpiGuide, EpiSmart On Demand, unabhängiger geprüfter EPG, verbesserter Seniorenmodus und getrennte Smart-Einstellungen. Signierte APKs, Android- und Server-Tests sowie Geräteprüfung verifiziert."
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
    sp.run(["curl","-fsSL","--proto","=https","--retry","2","--connect-timeout","10",
            "--max-time",str(seconds),"-o",str(path),url], check=True)
def verify_public(tag, name):
    out = Path("verify.download")
    fetch(BASE + tag + "/" + name + "?v=1102", out)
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
    check(run["head_sha"] == SHA and run["head_branch"] == "feature/v1102-ondemand-epiguide" and
          run["path"] == ".github/workflows/android-v1102-source-qa.yml", "Unexpected build")
    jobs = api(f"actions/runs/{RUN}/jobs?filter=latest&per_page=100")["jobs"]
    for name in ("compile-test","server-tests"):
        check(any(j["name"]==name and j["conclusion"]=="success" for j in jobs),"Required QA missing: "+name)
    check(os.environ.get("DEVICE_QA_SHA")==SHA,"Physical device QA missing for this exact revision")
    candidates=[a for a in api(f"actions/runs/{RUN}/artifacts")["artifacts"] if a["name"]=="EpiMediaHub-v1102-test-APK" and not a["expired"]]
    check(len(candidates)==1,"Wrong artifact")
    a=candidates[0]; ARTIFACT=a["id"]; ZIP_HASH=a["digest"].removeprefix("sha256:")
    check(re.fullmatch(r"[a-f0-9]{64}",ZIP_HASH),"Missing artifact digest")
    with open("signed.zip","wb") as stream:
        sp.run(["gh","api",f"repos/{REPO}/actions/artifacts/{ARTIFACT}/zip"],stdout=stream,check=True)
    check(digest("signed.zip") == ZIP_HASH, "Artifact checksum differs")
    tools = Path(os.environ["ANDROID_HOME"])/"build-tools"
    tools = tools/"35.0.0" if (tools/"35.0.0/apksigner").is_file() else max(
        (x for x in tools.iterdir() if (x/"apksigner").is_file() and (x/"aapt").is_file()
         and x.name.replace(".","").isdigit()), key=lambda x:tuple(map(int,x.name.split("."))))
    manifest = {"version":"1.1.2","versionCode":1102,"notes":NOTES,"apks":{}}
    checksums = []
    with zipfile.ZipFile("signed.zip") as archive:
        sums = {}
        for line in archive.read("SHA256SUMS.txt").decode().splitlines():
            h,n = line.split(maxsplit=1)
            sums[n.strip().lstrip("*")] = h
        for abi in ("arm64-v8a","armeabi-v7a","universal"):
            source = f"EpiMediaHub-Android-v1.1.2-{abi}.apk"
            name = f"EpiMediaHub_Android_v1.1.2-{abi}.apk"
            with archive.open(source) as src, open(name,"wb") as dest: shutil.copyfileobj(src,dest)
            h = digest(name)
            check(sums.get(source)==h,"Build checksum mismatch")
            sig = sp.check_output([tools/"apksigner","verify","--print-certs",name],text=True)
            check(set(re.findall(r"certificate sha-?256 digest:\s*([0-9a-f]{64})\b",sig.lower()))=={CERT},"Signing identity mismatch")
            info = sp.check_output([tools/"aapt","dump","badging",name],text=True)
            for value in ("package: name='de.epimediahub.app'","versionCode='1102'","versionName='1.1.2'","sdkVersion:'25'"):
                check(value in info,value)
            with zipfile.ZipFile(name) as apk:
                arch = {n.split("/")[1] for n in apk.namelist() if n.startswith("lib/") and n.endswith(".so")}
                check({"arm64-v8a","armeabi-v7a"}<=arch if abi=="universal" else arch=={abi},"ABI mismatch")
                check(any(hashlib.sha256(apk.read(n)).hexdigest()==INTRO for n in apk.namelist() if n.startswith("res/") and n.endswith(".mp4")),"Intro mismatch")
            manifest["apks"][abi]={"url":URL+name,"sha256":h,"size":Path(name).stat().st_size}
            checksums.append(f"{h}  {name}\n")
            print("Verified signed APK",abi,h)
    Path("latest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
    shutil.copyfile("latest.json","android-latest.json")
    Path("SHA256SUMS.txt").write_text("".join(checksums))
    shutil.copyfile("EpiMediaHub_Android_v1.1.2-universal.apk",ALIAS)
    return manifest
def verify_channel():
    c=release(CHANNEL)
    check(c["id"]==390942081 and c["prerelease"] and not c["draft"],"Wrong channel")
    current={a["name"]:a for a in c["assets"]}
    for name,old in PREVIOUS.items():
        check(remote(current[name]) in {old,digest(name)},"Unexpected updater asset: "+name)
    check(api("git/ref/tags/"+CHANNEL)["object"]["sha"]=="3a89811d134a432ac8d7d8957487a7f93acbb1cc","Channel tag changed")
    check(api("releases/latest")["tag_name"] in ("v1.1.0",TARGET),"Newer release exists")
    return current
def rename(asset,new):
    result=api(f"releases/assets/{asset['id']}","--method","PATCH","-f",f"name={new}")
    check(result["id"]==asset["id"] and result["name"]==new,"Rename failed")
def promote(name):
    current=verify_channel()
    if remote(current[name])==digest(name): return
    pending="pending-1.1.2-"+name
    backup="previous-1.1.0-"+name
    check(backup not in current,"Backup exists: "+backup)
    check(remote(current[pending])==digest(name),"Staged asset mismatch")
    old=current[name]
    rename(old,backup)
    try: rename(current[pending],name)
    except Exception:
        if name not in assets(CHANNEL): rename(old,name)
        raise
    print("Activated",name)
def source_commit():
    def post(path,body):
        return json.loads(sp.check_output(["gh","api",f"repos/{REPO}/{path}","--method","POST","--input","-"],input=json.dumps(body),text=True))
    main=api("git/ref/heads/main")["object"]["sha"]
    main_tree=api("git/commits/"+main)["tree"]["sha"]
    built_tree=api("git/commits/"+SHA)["tree"]["sha"]
    github_dir=next(x["sha"] for x in api("git/trees/"+main_tree)["tree"] if x["path"]==".github")
    t=post("git/trees",{"base_tree":built_tree,"tree":[{"path":".github","mode":"040000","type":"tree","sha":github_dir}]})
    return post("git/commits",{"message":"Verified Android 1.1.2 release source","tree":t["sha"],"parents":[main]})["sha"]

def check_epg():
    from urllib.parse import urlencode
    ids=set()
    for channel in ("ProSieben MAXX","RTL","Das Erste","ZDF","Rai 1"):
        fetch("https://api.epimediahub.com/v1/smart-epg?"+urlencode({"name":channel}),"epg-check.json",15)
        result=json.loads(Path("epg-check.json").read_text())
        now=int(time.time())
        check(result.get("status")=="verified" and result.get("source") and result.get("expires",0)>now,
              "Independent production EPG not verified: "+channel)
        current=[e for e in result.get("events",[]) if e["start"]<=now<e["end"] and e.get("title")]
        check(len(current)==1 and result.get("station") and result["station"] not in ids,"Ambiguous production mapping: "+channel)
        ids.add(result["station"])
    print("Verified independent production EPG for representative DE/IT stations")

def publish(manifest):
    global RELEASE_COMMIT
    check_epg()
    RELEASE_COMMIT=source_commit()
    def tree(ref): return {x["path"]:x["sha"] for x in api("git/trees/"+ref)["tree"]}
    built, source, main = tree(SHA), tree(RELEASE_COMMIT), tree("main")
    for folder in ("android","build_tools","server"):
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
            staged="pending-1.1.2-"+name
            shutil.copyfile(name,staged)
            upload(CHANNEL,staged)
    # Publish the stable release only after every versioned asset and both manifests are uploaded.
    stable_files=files+["SHA256SUMS.txt","android-latest.json","latest.json"]
    releases=api("releases?per_page=100")
    existing=next((r for r in releases if r["tag_name"]==TARGET),None)
    if existing is None:
        gh("release","create",TARGET,*stable_files,"--draft","--target",RELEASE_COMMIT,
           "--title","EpiMediaHub 1.1.2 – EpiGuide & Smart On Demand","--notes",NOTES)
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
    gh("release","edit",CHANNEL,"--prerelease","--title","EpiMediaHub Android v1.1.2 – In-App-Updater","--notes",NOTES)
    final=verify_channel()
    for name in PREVIOUS:
        check(remote(final[name])==digest(name),"Live updater asset mismatch")
        verify_public(CHANNEL,name)
    print("UPDATER_GITHUB_VERIFIED 1.1.2 / 1102")
def probe(manifest):
    for attempt in range(20):
        try:
            fetch(URL+"latest.json",Path("device.json"),18)
            obj=json.loads(Path("device.json").read_text())
            print("Android endpoint reports",obj.get("versionCode"),"attempt",attempt+1)
            if obj.get("versionCode")==1102 and obj.get("version")=="1.1.2":
                check(obj["apks"]==manifest["apks"],"Endpoint metadata differs")
                break
        except (ValueError, KeyError, TypeError, RuntimeError, sp.CalledProcessError) as e:
            print("Endpoint pending",type(e).__name__)
        if attempt<19: time.sleep(30)
    else: raise RuntimeError("Download service has not confirmed 1.1.2")
    for abi,meta in manifest["apks"].items():
        fetch(meta["url"],"device.apk")
        check(Path("device.apk").stat().st_size==meta["size"] and digest("device.apk")==meta["sha256"],"Endpoint APK mismatch "+abi)
        Path("device.apk").unlink()
        print("Android download verified",abi)
    print("APP_ENDPOINT_VERIFIED 1.1.2 / 1102")
if __name__=="__main__":
    import sys
    if sys.argv[1]=="publish":
        manifest=prepare()
        publish(manifest)
    else: probe(json.loads(Path("latest.json").read_text()))
