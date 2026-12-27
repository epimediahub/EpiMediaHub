# EpiMediaHub Control Center — Server-Deployment
Additive Admin/Reseller UI and EpiCare L1/L2 workflow. Installs against current
/opt/epimediahub/provisioning, not a copied production snapshot.

Run the self-contained deploy_control_center.py using the provisioning virtualenv
as root. By default it checks the exact live source and synthetic isolated tests.
--apply additionally makes verified online SQLite backups, copies only the reviewed
overlay, restarts provisioning once, and checks routes. A failed post-check restores
the old source files. --rollback /root/epimediahub-control-center-backups/cc-...
withdraws outstanding delegated actions and restores the previous dashboard; it
does not overwrite active databases with old snapshots.

The current logo is retained. The bundled fallback is the exact original
390x130 app brand_header.png (verified SHA256 e9b05e0d37f6...). No live data, private
key, environment file or old provisioning source is shipped.

No new APK, required/optional update campaign, or EpiCare feature flag is activated.
Technical operations remain behind existing device consent and EpiCare protection.
After deployment, all dashboard users should log in again. Real EpiScene/VPN service
checks and Fire TV/phone smoke tests are still required. App-side Yes/No answers,
mail/background push, MFA and staged-update automation are not part of this release.
