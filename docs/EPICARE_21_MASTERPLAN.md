# EpiMediaHub 2.1 – EpiCare Edition

**Development branch; not a release.** Verified production baseline: 2.0.5 build 2010,
tag v2.0.5 (024c336782eb6273785e9b42601a99e8a2a57a54); exact signed build source
821cfd973942980d088b113e590b36b7f96321b8. Preserve all prior overlays and updater.

## Contract and release scope

One coherent beta release for all current test customers after internal checks. No
interim public APK, automatic global mandatory campaign, or live provisioning
change before backup and verification. Every function is individually stoppable.
The TV image stays clean: the manual SmartStream action is only in the existing
sender banner, no permanent overlay, no change to default zap priority.

## Internal work packages (one target release, not user-facing milestones)

| Area | Scope | State |
|---|---|---|
| Data and control core | Isolated SQLite, bounded consent-driven data, settings revisions, safe command states, grouping, reports | Implemented; store/signature unit tests passed |
| Server/API | Existing pairing auth, signed envelopes, protected CSRF dashboard, summaries, support status | Implemented; 18 store, signature and Flask API tests passed; no live deployment |
| App transport/security | Fixed HTTPS endpoint, pinned RSA public key, audience/expiry, replay journal, scoped execution, real foreground checks/Not-Aus | HTTPS and pinned verification implemented; remote executor not yet wired; Android QA pending |
| Support UX | 4 simple/3 senior choices, optional secondary selection, confirm data, local queue, status, home and banner access, outside-app form | On-device support picker, confirm, bounded paired offline queue, status, quick menu, senior home, settings and playback info implemented; UI QA and remaining entry points pending |
| SmartStream | Existing single connection, priority arbitration, same station alternatives, +1 exclusion, RAW/VIP preserved, manual banner focus, learned ranking | Integrated explicit Menu focus mode, single-player manual cycle, bounded fallback and parental/profile checks; Android QA pending |
| Automatic diagnosis/repair | Network & player checks, bounded retry, last known good, safe restore, test stream from own authorized source, outcome feedback | Open |
| Setup and protection | Profiles, constrained senior settings, recovery mode, secure device swap, optional authorized helper, training | Open |
| Monitoring and reporting | Opt-in aggregated metrics, conservative correlation and low-sample guard, daily/weekly reports, non-spam alerts | Core store only; integration open |
| Deployment | Staged backend overlay, separate storage/retention, pinned signer public key, test real provisioning and proxy, verified backups, sign APKs, confirm TV/mobile behavior, same full beta update | Open |

## Security contract

* Provisioning's existing device bearer verifier resolves device and customer
  IDs; client cannot choose IDs. Admin session & separate CSRF check.
* Commands are a small typed allowlist, not shell scripts, URLs, credentials,
  outside-app control or arbitrary preferences. All flags initially disabled.
* Config and command list/claim signed over raw canonical bytes with RSA-3072+
  SHA-256, token-hash audience, 30-second lease and immutable command id.
  App must verify pinned public key, audience, freshness, known action and
  durable execution journal before executing. Claim must be obtained immediately
  before an idle, authorized app action. A lost claim cannot be retried blindly.
  Not-Aus revokes pending/claimed commands but cannot undo already completed
  actions; client must do local bounded rollback where supported.
* Telemetry excludes free text, URLs, titles, tokens, provider credentials and
  raw logs. Opt-in monitoring is separate from explicitly confirmed reports.
  The grouping is a possible shared symptom, not proven provider cause.
* No rollout or key generation in this source-only workflow; private signer
  held by operator, separate from APK signing. Public key provisioning and
  rotation will be part of release integration. Never commit private keys.
* Validate actual active provisioning DB and HTTPS reverse-proxy routes, build
  a dedicated restricted EpiCare DB, review storage and backups before applying.

## Source reconstruction

Use the already verified 2.0.5 pipeline's checksum-pinned canonical source,
apply its existing 2.0.3 startup/series, managed app-updates, 2.0.4 posters and
2.0.5 shelf overlays. Do not copy stale dashboard source to production.
No existing release is modified by this QA branch.

### Android QA track

Private compile, existing unit suite, EpiCare signature checks and debug assembly only. No official signing, release publication or updater promotion. A blank pin deliberately disables API access in internal builds.
