# EpiMediaHub 2.0 — release gate

Public upgrade: 1.1.10 -> 2.0.0 (versionCode 2000). No intermediate public releases. Current intro unchanged. This branch is internal, not a finished release.

- [x] Pin baseline to published 1.1.10 source d29cdf36001c0649d9582c7ba5c255d90b7104c0.
- [x] Prepare conservative station-language detection, cross-catalogue prioritization, diagnostic additions and tests.
- [x] Add language-before-year filtering, protected numeric titles, cache v3 re-key, complete provider imports and regression tests (not yet verified).
- [x] Add provisioning read-only readiness and tested-by-CI backup/restore staging tools (not yet deployed).
- [ ] Verify reconstruction and all existing/new Android tests; establish reviewed canonical source tree and baseline equivalence.
- [ ] Validate Smart On Demand with actual EFE TV/THE BEST, trace cache age and missing snapshots, protect title numbers, test cache migration and international aliases.
- [ ] Validate updater manifests, download, ABI, signature, installation/migration on real hardware.
- [ ] Measure player/zap latency, Smart Stream/Sport, UI focus, video/audio cadence, VPN and catalogue memory/latency.
- [ ] Audit current production deployment and test backup/restore before any server changes; EpiScene scheduling/connection limits and monitoring; admin, reseller, licensing, privacy and security regression.
- [ ] Evaluate cross-device resume and other new features after baseline measurements, preserving existing customer state.
- [ ] Release only once gates are met; no production deploy or updater change from internal QA.

The initial 2.0 candidate does not include the entire audit scope; tests and device verification remain pending.
