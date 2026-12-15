# Canonical Android 2.0 source transition
The successful run [49568459800](https://github.com/epimediahub/EpiMediaHub/actions/runs/49568459800) exported the directly editable complete Gradle project. The new read-only internal workflow consumes the exact pinned artifact, verifies both archive digests and the unchanged intro, then compiles and repeats the complete Android test suite without reconstructing the legacy patch chain.

Baseline commit: 855cd8e18953f5c97205c41867573c01abcf09ae
Artifact: 16895027024; expires 2026-12-22 14:55:36 UTC.
ZIP SHA256: 9ca54a10e542204759482d1b3d90037f4b2a07c1e9822456877c92caa15876e1

This is a transition check, not permanent storage or a release. Before expiry preserve the reviewed baseline in an appropriate repository or private source store. No Android signing, APK publication, updater writes or production deployment is authorized by this QA. The live server source contains security-sensitive infrastructure and is deliberately excluded from this public repository.
