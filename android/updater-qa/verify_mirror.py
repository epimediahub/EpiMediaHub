#!/usr/bin/env python3
"""Read-only updater mirror audit. No publishing or production changes."""
import argparse
import hashlib
import json
import re
import subprocess
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://download.epimediahub.com/android/"
ABIS = ("armeabi-v7a", "arm64-v8a", "universal")
PACKAGE = "de.epimediahub.app"
MAX_APK = 1024**3

def require(condition, message):
    if not condition:
        raise ValueError(message)

def validate(doc, version, code):
    require(doc.get("version") == version and type(doc.get("versionCode")) is int
            and doc["versionCode"] == code, "unexpected manifest version/build")
    apks = doc.get("apks")
    require(isinstance(apks, dict), "ABI map missing")
    for abi in ABIS:
        item = apks.get(abi)
        require(isinstance(item, dict), "missing ABI " + abi)
        url = urllib.parse.urlsplit(item["url"])
        require(url.scheme == "https" and url.hostname == "download.epimediahub.com"
                and url.username is None and url.password is None and url.port in (None,443)
                and url.path.startswith("/android/") and url.path.lower().endswith(".apk")
                and not url.fragment, "invalid publisher URL: " + abi)
        require(re.fullmatch(r"[a-fA-F0-9]{64}", item.get("sha256","")) is not None, "invalid SHA-256: "+abi)
        require(type(item.get("size")) is int and 1024**2 <= item["size"] <= MAX_APK,
                "invalid size: "+abi)
    return apks

class HTTPSOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        dest = urllib.parse.urlsplit(newurl)
        require(dest.scheme == "https" and dest.username is None and dest.password is None
                and dest.port in (None,443), "unsafe redirect")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def get(url):
    return urllib.request.build_opener(HTTPSOnly()).open(
        urllib.request.Request(url,headers={"Cache-Control":"no-cache","User-Agent":"EpiMediaHub-readonly-QA/2.0"}),
        timeout=60)

def output(cmd):
    return subprocess.check_output(cmd,text=True,stderr=subprocess.STDOUT)

def validate_identity(badging, version, code, abi):
    m = re.search(r"^package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'",badging,re.M)
    require(m is not None and m.groups() == (PACKAGE,str(code),version),"APK identity mismatch: "+abi)

def inspect(abi, item, path, args):
    digest=hashlib.sha256()
    size=0
    with get(item["url"]) as response, path.open("wb") as file:
        require(response.status == 200,"unexpected download status")
        while chunk := response.read(1024*1024):
            size += len(chunk)
            require(size <= item["size"], "download larger than manifest")
            digest.update(chunk)
            file.write(chunk)
    require(size == item["size"] and digest.hexdigest() == item["sha256"].lower(),
            "download length or SHA mismatch: "+abi)
    badging = output([args.aapt,"dump","badging",str(path)])
    validate_identity(badging,args.version,args.code,abi)
    native = re.search(r"^native-code:(.*)$",badging,re.M)
    expected = {"armeabi-v7a","arm64-v8a"} if abi=="universal" else {abi}
    require(native is not None and set(re.findall(r"'([^']+)'",native[1])) == expected,"native ABI mismatch: "+abi)
    signatures=output([args.apksigner,"verify","--min-sdk-version","25","--print-certs",str(path)])
    certs=sorted(re.findall(r"^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]{64})",signatures,re.M))
    require(bool(certs),"missing signer certificate")
    return {"abi":abi,"size":size,"sha256":digest.hexdigest(),"signers":certs}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--version",required=True)
    p.add_argument("--code",required=True,type=int)
    p.add_argument("--aapt",required=True)
    p.add_argument("--apksigner",required=True)
    p.add_argument("--expected-signer",action="append",default=[])
    args=p.parse_args()
    with get(BASE+"latest.json") as response:
        raw=response.read(256*1024+1)
    require(len(raw)<=256*1024,"manifest too large")
    doc=json.loads(raw)
    apks=validate(doc,args.version,args.code)
    results=[]
    with tempfile.TemporaryDirectory() as tmp:
        for abi in ABIS:
            results.append(inspect(abi,apks[abi],Path(tmp)/(abi+".apk"),args))
    signers=results[0]["signers"]
    require(all(x["signers"]==signers for x in results),"ABI signer mismatch")
    if args.expected_signer:
        require(sorted(x.lower() for x in args.expected_signer)==[x.lower() for x in signers],
                "signing identity differs from approved prior release")
    report={"version":args.version,"versionCode":args.code,"apks":results}
    Path("updater-mirror-report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    main()
