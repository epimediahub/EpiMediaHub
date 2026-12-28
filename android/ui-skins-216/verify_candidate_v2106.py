#!/usr/bin/env python3
"""Read and validate the final signed APKs before uploading test-only artifacts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import zipfile

PACKAGE = 'de.epimediahub.app'
VERSION = '2.1.6'
CODE = 2106
MIN_SDK = 25
CERT = '7939e7ddcbaba56f03d5fb0833d8a580b7797c12c4cce378ca086c46f1b36d8e'
INTRO_SHA = '6e45d9e082e2d29b3a882f3026d31e828a90c504dd9f759b1116455bec357c56'
INTRO_SIZE = 35043760
LANGUAGE_CATALOG_SHA = '4d6e1c78518484dbc9072701a9c4e18ec9151be37e8967079d6ee49a26cbaeb4'
EXPECTED_ARCHES = {'arm64-v8a': {'arm64-v8a'}, 'armeabi-v7a': {'armeabi-v7a'}, 'universal': {'arm64-v8a', 'armeabi-v7a', 'x86', 'x86_64'}}

def require(condition, message):
    if not condition: raise ValueError(message)

def digest(path):
    with path.open('rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()

def validate_metadata(badging, cert_output, abi):
    m = re.search(r"^package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'", badging, re.M)
    require(m is not None and m.groups() == (PACKAGE, str(CODE), VERSION), 'wrong APK package/version: '+abi)
    sdk = re.search(r"^sdkVersion:'(\d+)'", badging, re.M)
    require(sdk is not None and int(sdk[1]) == MIN_SDK, 'wrong minSdk: '+abi)
    native = re.search(r'^native-code:(.*)$', badging, re.M)
    reported = set(re.findall(r"'([^']+)'", native[1])) if native else set()
    require(reported == EXPECTED_ARCHES[abi], f'ABI mismatch: {abi}; reported {sorted(reported)} expected {sorted(EXPECTED_ARCHES[abi])}')
    certs = sorted(x.lower() for x in re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]{64})', cert_output, re.M))
    require(certs == [CERT], 'wrong signing certificate: '+abi)
    return sorted(reported)

def validate_archive(path, abi):
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        require(not any(n.startswith(("assets/skin_portraits/","assets/skin_portraits_v132/","assets/skin_variants_v131.json","assets/licenses/skin_")) or re.search(r"/(?:official_|historical_|theme_(?!catalog\.json))",n) for n in names), "Private skin payload found in release APK")
        catalog=json.loads(z.read("assets/theme_catalog.json"))
        require(set(catalog["themes"])=={"default","epi_blue","midnight","aurora","royal_gold","epi_glass","epi_light"} and all(not t["family"] for t in catalog["themes"].values()), "Nonpublic skin in release catalog")
        require(hashlib.sha256(z.read("assets/epi_ui_translations.tsv")).hexdigest()==LANGUAGE_CATALOG_SHA, "Reviewed UI language catalog missing or changed: "+abi)
        arches = {m.group(1) for name in z.namelist() if (m := re.fullmatch(r'lib/([^/]+)/[^/]+\.so',name))}
        require(arches == EXPECTED_ARCHES[abi], 'ZIP ABI mismatch: '+abi)
        candidates = [i for i in z.infolist() if i.file_size == INTRO_SIZE and i.filename.startswith('res/')]
        require(any(hashlib.sha256(z.read(i)).hexdigest() == INTRO_SHA for i in candidates), 'approved V7 intro missing or modified: '+abi)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--source', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--aapt', required=True)
    p.add_argument('--apksigner', required=True)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    records = {}
    for abi in EXPECTED_ARCHES:
        src = args.source / f'app-{abi}-release.apk'
        require(src.is_file() and src.stat().st_size > 1024*1024, 'APK missing: '+abi)
        badging = subprocess.check_output([args.aapt,'dump','badging',str(src)], text=True)
        signer = subprocess.check_output([args.apksigner,'verify','--min-sdk-version','25','--print-certs',str(src)], text=True)
        arches = validate_metadata(badging, signer, abi)
        validate_archive(src, abi)
        name = f'EpiMediaHub-Android-v2.1.6-{abi}.apk'
        dst = args.output / name
        shutil.copyfile(src, dst)
        sha = digest(dst)
        require(sha == digest(src), 'copied APK digest mismatch')
        records[abi] = {'file':name,'sha256':sha,'bytes':dst.stat().st_size,'nativeAbis':arches}
        print(f'{abi}: package, version, API, ABI, certificate, V7 intro and SHA256 verified',flush=True)
    manifest = {'testOnly':True,'package':PACKAGE,'version':VERSION,'versionCode':CODE,'minSdk':MIN_SDK,'certificateSha256':CERT,'introSha256':INTRO_SHA,'languageCatalogSha256':LANGUAGE_CATALOG_SHA,'gitCommit':os.environ.get('GITHUB_SHA',''),'buildRun':os.environ.get('GITHUB_RUN_ID',''),'apks':records}
    (args.output/'candidate-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    (args.output/'SHA256SUMS.txt').write_text(''.join(f'{r["sha256"]}  {r["file"]}\n' for r in records.values()))
    print('Official signed APKs verified; awaiting publication gate',flush=True)

if __name__ == '__main__': main()

