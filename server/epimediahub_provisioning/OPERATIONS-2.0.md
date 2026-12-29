# Provisioning operations (2.0 candidate)
Not installed in production. Review the current deployment and data path first.

The existing /health remains a liveness endpoint; /ready returns 503 when the provisioning database cannot be read. It returns no customer, device, playlist or license details.

Example (run as a dedicated service operator with access to the DB; ensure a private backup directory exists, mode 0700):
```sh
python3 ops_v2000.py backup /var/lib/epimediahub/provisioning.db /var/backups/epimediahub/provisioning-2026-12-15.db
python3 ops_v2000.py verify /var/backups/epimediahub/provisioning-2026-12-15.db
python3 ops_v2000.py monitor /var/lib/epimediahub/provisioning.db --backup /var/backups/epimediahub/provisioning-2026-12-15.db
```
Create a new timestamped name on every scheduled run. Exit 1 indicates an unsuccessful check; forward to monitoring without including customer records. Use SQLite backup API rather than copying the live DB; verify, encrypt and retain off-site copies separately. This covers provisioning only, not EpiScene or VPN.

For a restore drill, use stage-restore BACKUP NEW_TEST_DB (a private, new destination), test the restored DB in an isolated service with no production traffic, then document an approved maintenance-window cutover including stopping writers, preserving the original DB/WAL and checking ownership and integrity. Never replace a live database. Credentials, service configuration and other data require separately secured backups.

Do not deploy until the actual server revision, configuration, backup/restore and existing licensing regressions have been verified.
