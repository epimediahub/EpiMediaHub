# General EPG provider reconciliation — held source draft

No release, APK, version increment, dashboard campaign or server configuration change.
Combine with the already prepared large-TV-posters draft only when Daniel authorizes
the next build. Apply after the full signed 2.1.2 overlay sequence.

    python3 android/general-provider-epg/apply_general_epg.py "$PROJECT_ROOT"

## Reproduced observations, 28 December 2026

4K IPTV (Daniel's own test playlist): eight audited German services, 470/470
matched full-table XMLTV entries at -180 minutes, no hard-coded channel or vendor
offset. The tester confirmed XMLTV matched actual playback. XMLTV has overlapping
events as well; those are not automatically proof of what is being broadcast.
The reported EpiSmart 403 public / 404 local remains a separate route/auth diagnostic.

## Draft behavior

- Fetch standard XMLTV once per active Xtream playlist outside the playback path;
  refresh at two hours, failed fetch backoff 15 minutes. Exact XMLTV IDs, strict
  explicit UTC offsets, no redirect, no credentials logged. 96 MiB decompressed,
  50,000 rows, 105-second deadline; reject incomplete feeds rather than use a prefix.
- Reference available: use real XMLTV rows directly when raw agrees, has no current
  event, or a strong per-channel offset is demonstrated. Do not blindly choose
  between conflicting current raw and XML entries on an unverified provider.
  For competing current XML rows, prefer a uniquely matching corrected short-feed
  row only for display. If not unique, keep actual competing entries and label
  the conflict in the primary banner/live info/senior programme panel.
- No global minus-three-hours setting, no alteration of provider archive timestamps.
  Preserve existing behavior when no XMLTV current reference exists, except
  previously controlled reference gaps do not switch back to potentially shifted data.
- Missing EPG ID: only exact country-scoped station peers with one unique ID in the
  active playlist catalogue. Never borrow by partial title, timeshift or from a
  different profile. New reference data cannot be propagated by legacy EPG worker.
- Restore full table limit to 8192; retain distinct time windows for equal titles.
- Corrected, borrowed or ambiguous reference data is display-only for SOD, sport
  inference and catchup. Exact current timing/title agreement with unaltered raw
  provider data retains existing trust rules. Archive data requires matching original
  row. No change to authenticated EpiSmart endpoints or existing external trust rules.

## Verification and release gates

Overlay applied against recovered 2.0.2 with existing 2.1.2 EPG patches. This is
not the complete assembled signed project, so every anchor and compile must be
checked after the entire current release overlay stack. Kotlin/Android compiler
not available in this workspace; included JUnit tests have not run here. In
particular, measure real feed memory and latency on first-generation Fire TV,
and verify normalized source IDs and all applicable translated UI strings.
Check all eight DE stations (including ZDF VIP), THE BEST Italian stations,
EFE TV, playlist change while download is in flight, provider offline, gzip,
missing/invalid timezone, due schedule boundaries, duplicate/overlap/uncertain
events, SOD and catchup. Larger poster draft requires separate visual QA.
