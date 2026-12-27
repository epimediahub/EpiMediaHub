"""Stage immutable signed APKs for a single-device practical test.
Never modify the stable release, latest manifests, existing APK aliases or campaigns."""
import hashlib, json, os, re, shutil, subprocess as sp, tempfile, zipfile
from pathlib import Path
REPO="epimediahub/EpiMediaHub"
SHA="6fb2fa11ebb2f57905c8a5e99fe6ae7857f49ac8"
RUN=52112283957
ARTIFACT=17977398201
ZIP_SHA="9455ddca04fbb81fb48a35e620d2ee0bf9400ae05b376232a5e40afe292878bb"
CHANNEL="v0.7.0-test"
CERT="7939e7ddcbaba56f03d5fb0833d8a580b7797c12c4cce378ca086c46f1b36d8e"
INTRO="6e45d9e082e2d29b3a882f3026d31e828a90c504dd9f759b1116455bec357c56"
OLD={"latest.json":"d80f1198ccd1b5024bfe3f21e127e8bba7e8c8924994075f3e0ba56a27df12f6",
     "android-latest.json":"d80f1198ccd1b5024bfe3f21e127e8bba7e8c8924994075f3e0ba56a27df12f6",
     "SHA256SUMS.txt":"a9041ad16b9453ab7bab59826dcde60d6de04f9e2b78668f741fe570d7997d24",
     "EpiMediaHub_Android_v0.7.0-test.apk":"b83ab69d80eb77c2c8f30663ba562b0d8a92abcc42dd443f070bfbaeac303e8f"}
ABIS={"arm64-v8a":{"arm64-v8a"},"armeabi-v7a":{"armeabi-v7a"},"universal":{"arm64-v8a","armeabi-v7a","x86","x86_64"}}
def check(ok,why):
    if not ok: raise RuntimeError(why)
def gh(*args):return sp.check_output(["gh",*map(str,args)],text=True)
def api(path):return json.loads(gh("api",f"repos/{REPO}/{path}"))
def digest(path):
    with open(path,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def assets():
    r=api("releases/tags/"+CHANNEL)
    check(r["id"]==390942081 and r["prerelease"] and not r["draft"],"Unexpected channel")
    check(api("releases/latest")["tag_name"]=="v2.0.5","Stable release has changed")
    a={x["name"]:x for x in r["assets"]}
    for name,h in OLD.items():
        check(a[name]["state"]=="uploaded" and a[name]["digest"]=="sha256:"+h,"Updater manifest/alias changed: "+name)
    return a
def download(url,dest):
    sp.run(["curl","-fsSL","--proto","=https","--retry","2","--connect-timeout","10","--max-time","300","--user-agent","EpiMediaHub/2.1.0","-o",str(dest),url],check=True)
def main():
    before=assets()
    run=api(f"actions/runs/{RUN}")
    check(run["head_sha"]==SHA and run["head_branch"]=="feature/epicare-2.1-complete" and run["path"]==".github/workflows/epicare-21-signed-candidate.yml" and run["status"]=="completed" and run["conclusion"]=="success","Signed run not verified")
    candidates=[x for x in api(f"actions/runs/{RUN}/artifacts")["artifacts"] if x["id"]==ARTIFACT]
    check(len(candidates)==1,"Exact signed artifact missing")
    a=candidates[0]
    check(a["name"]=="EpiMediaHub-v2100-signed-candidate" and a["digest"]=="sha256:"+ZIP_SHA and a["workflow_run"]["id"]==RUN and a["workflow_run"]["head_sha"]==SHA and not a["expired"],"Artifact identity changed")
    sdk=Path(os.environ["ANDROID_HOME"])/"build-tools"/"35.0.0"
    with tempfile.TemporaryDirectory(prefix="epicare-stage-") as work:
        root=Path(work); archive=root/"signed.zip"
        with archive.open("wb") as stream:sp.run(["gh","api",f"repos/{REPO}/actions/artifacts/{ARTIFACT}/zip"],stdout=stream,check=True)
        check(digest(archive)==ZIP_SHA,"Artifact zip SHA mismatch")
        records={}
        with zipfile.ZipFile(archive) as z:
            m=json.loads(z.read("candidate-manifest.json"))
            for k,v in {"testOnly":True,"version":"2.1.0","versionCode":2100,"package":"de.epimediahub.app","minSdk":25,"certificateSha256":CERT,"introSha256":INTRO,"gitCommit":SHA,"buildRun":str(RUN)}.items():check(str(m[k])==str(v),f"Candidate field mismatch: {k}")
            check(set(m["apks"])==set(ABIS),"ABI set mismatch")
            sums=dict((f,h) for h,f in (line.split() for line in z.read("SHA256SUMS.txt").decode().splitlines()))
            for abi,native in ABIS.items():
                source=f"EpiMediaHub-Android-v2.1.0-{abi}.apk"
                name=f"EpiMediaHub_Android_v2.1.0-{abi}.apk"
                dst=root/name
                with z.open(source) as inp,dst.open("wb") as out:shutil.copyfileobj(inp,out)
                h=digest(dst); rec=m["apks"][abi]
                check(rec["file"]==source and rec["sha256"]==h==sums[source] and rec["bytes"]==dst.stat().st_size and set(rec["nativeAbis"])==native,"Candidate APK verification failed")
                sig=sp.check_output([sdk/"apksigner","verify","--min-sdk-version","25","--print-certs",dst],text=True)
                check(set(re.findall(r"certificate sha-?256 digest:\s*([0-9a-f]{64})\b",sig.lower()))=={CERT},"Wrong certificate")
                info=sp.check_output([sdk/"aapt","dump","badging",dst],text=True)
                for v in ("package: name='de.epimediahub.app'","versionCode='2100'","versionName='2.1.0'","sdkVersion:'25'"):check(v in info,"Wrong APK identity: "+v)
                records[name]=(dst,h,dst.stat().st_size)
                print("Verified",name,h,flush=True)
        # Exact new versioned filenames only; do not overwrite or rename anything.
        for name,(dst,h,size) in records.items():
            current=assets()
            if name not in current:gh("release","upload",CHANNEL,dst,"--repo",REPO)
            live=assets()[name]
            check(live["state"]=="uploaded" and live["digest"]=="sha256:"+h and live["size"]==size,"Staged asset mismatch")
            tmp=root/"download.apk"
            download(f"https://github.com/{REPO}/releases/download/{CHANNEL}/{name}",tmp)
            check(tmp.stat().st_size==size and digest(tmp)==h,"Public candidate differs")
            tmp.unlink()
            print("Staged and publicly checked direct APK",name,flush=True)
        after=assets()
        for name,h in OLD.items():check(before[name]["id"]==after[name]["id"] and after[name]["digest"]=="sha256:"+h,"Unexpected updater change")
        manifest=root/"live.json"
        download("https://download.epimediahub.com/android/latest.json",manifest)
        stable=json.loads(manifest.read_text())
        check(stable.get("version")=="2.0.5" and stable.get("versionCode")==2010,"Live manifest changed")
        print("PASS: EpiCare 2.1 candidate APKs available via explicit direct links; regular updater remains 2.0.5. No campaign activated.",flush=True)
if __name__=="__main__":main()
