"""Verify and unpack the pinned, already-tested Android source candidate."""
import hashlib
import pathlib
import tarfile
import zipfile
import sys

bundle = pathlib.Path(sys.argv[1])
dest = pathlib.Path(sys.argv[2])
expected = "9ca54a10e542204759482d1b3d90037f4b2a07c1e9822456877c92caa15876e1"
def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
if digest(bundle) != expected:
    raise SystemExit("Canonical artifact digest mismatch")
dest.mkdir(parents=True, exist_ok=False)
archive = bundle.parent / "project-source-2.0-candidate.tar.gz"
with zipfile.ZipFile(bundle) as z:
    names = z.namelist()
    assert names.count("project-source-2.0-candidate.tar.gz") == 1
    assert names.count("SHA256SUMS.txt") == 1
    manifest = z.read("SHA256SUMS.txt").decode("ascii").split()
    assert len(manifest) == 2 and pathlib.PurePosixPath(manifest[1]).name == archive.name
    with archive.open("xb") as out, z.open(archive.name) as src:
        import shutil
        shutil.copyfileobj(src, out)
    assert digest(archive) == manifest[0], "Source archive digest mismatch"
with tarfile.open(archive, "r:gz") as t:
    for m in t.getmembers():
        p = pathlib.PurePosixPath(m.name)
        if p.is_absolute() or ".." in p.parts:
            raise SystemExit("Unsafe source archive path")
        if any(part in (".git", ".gradle", "local.properties") or part.startswith(".env") or part.endswith((".jks", ".keystore")) for part in p.parts):
            raise SystemExit("Excluded configuration found")
    t.extractall(dest, filter="data")
for name in ("settings.gradle.kts","build.gradle.kts","app/build.gradle.kts","app/src/main/AndroidManifest.xml"):
    assert (dest/name).is_file(), "Missing required project file: "+name
gradle = (dest/"app/build.gradle.kts").read_text()
assert 'versionName = "2.0.0"' in gradle and "versionCode = 2000" in gradle
intro = dest/"app/src/main/res/raw/epimedia_intro_v5.mp4"
assert digest(intro) == "a1b650aedcad538d2c116a11f86b3738a0f524365bb7801ed81aac06b29d8878"
assert (dest/"ffmpeg-audio/src/main/jni/CMakeLists.txt").is_file()
print("Canonical 2.0 project, pinned version and approved intro verified.")
