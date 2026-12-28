# Large TV posters — deferred integration

This is an isolated source overlay for the released 2.1.2 generation.
It is intentionally **not** wired into any Actions workflow and does not
change a version, signing configuration, API, server, or publishing state.

Apply after the complete existing 2.1.2 source overlay sequence and before
the next approved Kotlin compilation/test run:

    python3 android/large-tv-posters/apply_large_tv_posters.py "$PROJECT_ROOT"

## Design

- Shared standard/senior movie and series hub measures the real shelf viewport.
  The permanent hero becomes a compact selected-title strip; on very short
  screens the selected title joins the existing header. The shelf, not the
  decorative hero, gets most of the available height. On spacious TVs the
  original 200dp inline trailer viewport remains available.
- Portrait ratio stays 2:3, art stays fitted, titles have up to two lines at
  18–20sp; metadata is omitted when necessary for readable cover art.
  Standard/large/extra-large preferences remain available, subject to the
  actual viewport. Fullscreen trailer shortcut remains for supported films/
  series even on short screens; automatic inline previews are intentionally
  unavailable when their minimum viewport does not fit.
- Exact profile + series ID supplies series artwork to episode cards when
  known, without altering playback identity. If the parent is not indexed,
  use that episode's original artwork. Keep parental restrictions on both.
- Selected episode is never replaced by an unrelated rotating featured title.
  Keep last focused title until a new poster is focused.
- Category/search/favorite vertical media lists use 154×231dp TV artwork
  instead of 112×160dp; mobile artwork dimensions remain unchanged.
- Separate full-screen watch-history and continue-watching grid layouts, and
  the episode browser inside an individual series, are not redesigned here.

## QA before release

The installer anchors were checked by applying the original poster and
shelf overlays to the exact recovered 2.0.2 source and the pertinent
2.1.1 internationalization patches, then applying this overlay. The geometry
was checked numerically against the old formulas at 360/480/540/720/1080dp.
This is source-level validation, not Android compilation or on-device QA.
The complete signed release source contains additional overlays; the next
approved build must apply this after all previous overlays and pass the
whole test suite, including:

    gradle :app:testDebugUnitTest --tests '*V2112VodPosterPolicyTest' --tests '*V2112VodPosterUiTest' --tests '*V2005Shelf*Test' --tests '*V2004Poster*Test'

Check on Daniel Fire TV: standard and senior skin, movies and series,
long names, scroll to a later shelf, select an episode in Weiterschauen,
switch between playlists, check fitted art and focus, and verify Play/Pause
fullscreen trailer when available. Verify the mobile layout is unchanged.
