# EpiMediaHub – TV browser preview and explicit category navigation

Source-only draft, no Android build, version increment, release, server deployment or update campaign.

Apply in a disposable checkout of the reconstructed Android source **after**
the existing general provider EPG and large TV poster overlays:
`python android/live-nav-preview/apply_live_nav_preview.py /path/to/Android-source`.
The installer checks every expected preimage before writing any file; a different
source version requires review, not a forced replacement.

- Normal TV: retained Media3/VLC player in an EpiMediaHub-styled 16:9 preview
  above the existing EPG panel. OK tunes the selected channel; a second OK
  on the same logical channel enlarges it, without a second player.
  Navigation focus alone never opens a new stream. If browsing other programmes,
  the preview label identifies the channel actually playing.
- Senior TV: same interaction and existing large readable guide, preview only
  on sufficiently large wide screens. Touch/mobile layout is not redesigned.
- Explicit D-pad LEFT from a vertical channel/catalogue list returns to the
  active category by its identity; it scrolls that category into view when
  necessary. In the cinematic shelf, LEFT moves between cards as before;
  the first card and the shelf's All action return to the shelf's category.
  The Continue Watching synthetic category is accounted for.
- Includes five-language preview labels for the existing UI catalogue.
- Tests added for Live TV category focus, cinematic shelf edge transitions,
  synthetic rail indices and retained player composition.

Validation so far: Python syntax and fail-closed overlay application against
the isolated reconstructed source; it lacks the full current international
catalogue and Android toolchain. The Android regression tests have NOT been
executed, and actual Fire TV native video rendering, decoder retention, app
internationalization, and remote focus must be verified before release.
