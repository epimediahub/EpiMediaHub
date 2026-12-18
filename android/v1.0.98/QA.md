# EpiMediaHub 1.0.98

Keep full-width 1.0.97 layout, increase poster height budget by 28 dp, reduce caption padding and shelf spacing; selected film metadata remains above. Play/Pause or Play on a focused eligible film opens fullscreen directly without changing OK behaviour. Return from fullscreen attempts to resume at last measured time; switching players may rebuffer. Official IFrame API callback is now declared before loading the script, with a single bounded retry on transient timeout/buffering/stall/network failure. Permanent errors and normal ending do not retry. Adult PIN and lifecycle safeguards retained. EpiScene/live/VPN/intro unchanged.

Device validation remains open: Fire TV remote media-key dispatch, visible frames and audio, focus after Back, correct trailer start and retry behavior, selected poster visibility on 720p/1080p and all display sizes. WebView still cannot prove rendered video frames from API time advancement. No additional licensed native source.
