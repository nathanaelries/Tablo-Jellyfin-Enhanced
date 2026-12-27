# Live validation on December 26, 2026

After deploying both changes, we monitored one regular Moonfin 3.2.0 Roku session on ION Mystery 504.3 through two ad breaks and the return to programming. Jellyfin 12.3.0 ran on Linux under Podman with Intel Quick Sync H.264. The timed bridge retried one download at the same timeline position. Input switched between 1080p and several smaller sizes including 360p, 480p, 540p and 720p. Output stayed at 1080p.

- Over 355 seconds (173 samples), playback advanced from 166 to 523 seconds. We saw no sustained stall, backward seek, session replacement or encoder exit.
- Across 50 consecutive HLS segments, the largest video timestamp step was 33.37 ms with no regressions. Audio had a maximum forward step of 123.91 ms and three regressions of up to 24 ms. These measurements cannot establish what a viewer saw or heard.
- Separate startup checks returned HTTP 200 and advancing segments for both regular and captioned playback. The captioned viewer was idle during the monitored breaks. Simultaneous playback across those breaks remains unverified.

See the [earlier measurements and follow-up checks](diagnosis.md).

## Isolated encoder comparison

With the Jellyfin 12.4 container, bundled FFmpeg 8.1.3-Jellyfin and Intel UHD 730, the stock H.264 command failed with invalid video parameters (−15). The wrapper delivered 301 video packets with each of H.264 and HEVC. This comparison uses a synthetic command outside the server. The stock control stops on the first failure, so it does not establish a stock HEVC result.

Run from the repository root with the [Quick Sync prerequisites](quicksync.md). The first command is the failing control on the affected hardware.

```sh
podman pull ghcr.io/jellyfin/jellyfin:12.4
python3 tests/test_quicksync.py ghcr.io/jellyfin/jellyfin:12.4 --stock
python3 tests/test_quicksync.py ghcr.io/jellyfin/jellyfin:12.4
```
