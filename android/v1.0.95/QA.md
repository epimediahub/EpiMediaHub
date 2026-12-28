# Android 1.0.95 — VOD preview candidate

Official signing and version code 1095, no updater publication by this build.
TV movie and series hub: large default (214 dp / 18 sp), compact and XL selectable, fixed selected-title panel, 2 s D-pad dwell, one official embedded YouTube player, muted initially, destruction on focus change or exit. Separate persistent settings. No Live TV or EpiScene edits.

Existing provider detail trailer ID or recognized YouTube URL only. TMDB search/language fallback requires a separately configured licensed metadata service; do not use a guessed title or unverified video. No playback of restricted content while the adult PIN policy is enabled. No extra provider playback stream.

Before publication: complete Kotlin compile, unit suite, release APK verification; manually test Fire TV 4K first generation and newer device, fast navigation, fallback, audio toggle, PIN lock, category restoration, detail opening, 720p/1080p and existing player/update paths. A successful CI run is not proof of WebView autoplay on physical Fire TV.
