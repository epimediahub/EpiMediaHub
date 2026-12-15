# Approved EpiMediaHub 2.0 intro V7
The operator approved the Claude-created V7 master on 15 December 2026, unchanged (including its original visual assets and audio). The MP4 is a separately supplied binary, not included in this commit. Its checksum, dimensions, duration and existing Android resource destination are pinned in manifest.json.

Run `python3 media/intro-v7/install.py "$PROJECT_ROOT" /path/to/EpiMediaHub_Intro_V7_Master.mp4` after reconstructing or obtaining the canonical source, before the final 2.0 build. The current running direct-source QA was started with the previous V6 baseline and is not the final release. Verify that every final APK includes the V7 bytes, test start and skip on TV and mobile, and do not release with the prior intro or a transcoded V7.

No public version, updater, existing QA pipeline or production configuration is changed by this approval commit.
