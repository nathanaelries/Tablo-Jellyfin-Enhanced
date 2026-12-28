# Intel hardware scaling through live TV ad breaks

**AI disclosure** — OpenAI Codex wrote substantial portions of the Quick Sync wrapper, recovery code, tests and documentation. The results come from hardware tests and live playback observations.

December 28, 2026 · Jellyfin 12.3.0 on Linux · FFmpeg 8.1.3-Jellyfin · Intel UHD 730 with iHD

A lower-resolution commercial could stop a Quick Sync transcode while the tuner continued to stream. Following [nyanmisaka’s suggestion in Jellyfin FFmpeg #827](https://github.com/jellyfin/jellyfin-ffmpeg/issues/827#issuecomment-8158224840), we set both output dimensions on the VAAPI scaler. This kept hardware decoding, scaling and encoding active. This repository implements a local workaround. The tests below establish no upstream release status.

## Isolating the change

We replayed five synthetic MPEG-TS clips at 1080p → 360p → 720p → 540p → 1080p. The scale-only test used Jellyfin’s bundled FFmpeg directly and changed only the filter below. The original issue used a 12.4 image. The following results use the 12.3.0 installation described above.

| Filter or path | H.264 QSV | HEVC QSV |
| --- | --- | --- |
| `scale_vaapi=format=nv12:extra_hw_frames=24` | −15, exit 234 | −15, exit 234 |
| `scale_vaapi=w=1920:h=1080:format=nv12:extra_hw_frames=24` | 301 video packets | 301 video packets |
| Hardware wrapper with padding and output rate | 301 | 301 |
| CPU decode and scale with QSV encode | 301 | 301 |

The fixture above runs without `-copyts`. A separate test with a continuous input clock and timestamp copying yielded 300 video packets per codec with explicit dimensions. With raw timestamp resets and `-copyts`, both hardware and compatibility paths lost most of the sample. Keep the bridge’s timestamp repair enabled.

For a general server implementation, derive the target from the negotiated output geometry and client limits. The wrapper’s 1080p and 30000/1001 fps are specific to this installation.

## Recorded comparison

Both stock encoders also failed on a 1080p to 720p change in a 20-second recording excerpt. We compared the two working paths on a 56-second excerpt with ten resolution changes down to 384×216. Each hardware run decoded back to 1,657 full-HD frames. Sorted presentation timestamps and encoded audio payload hashes matched the corresponding compatibility run.

| Codec | CPU seconds with compatibility path | CPU seconds with hardware path |
| --- | ---: | ---: |
| H.264 | 13.070 | 4.415 |
| HEVC | 15.260 | 4.881 |

These are FFmpeg user plus system times for one run per codec. Compatibility jobs ran separately and hardware jobs ran concurrently. Whole-server load and repeatability were outside this test.

## Live Roku observation

Moonfin on Roku played H.264 through a full commercial break and back into the program. Over 60 HLS segments (360.36 seconds), the input changed size 18 times, down to 360p and back to 1080p. All 10,800 output frames decoded at 1920×1080. Video decode timestamps advanced by 33.366–33.367 ms per frame. The player reported no error. One status poll timed out during the break and playback position advanced across that gap.

Audio timestamps stepped backward six times by up to 17.233 ms. The largest forward step was 123.922 ms. We did not assess lip sync by ear. No fallback was triggered on the Roku.

## Separate recovery test

In an isolated container we removed the fixed dimensions from a temporary wrapper to trigger the original encoder error. For each codec the helper opened the fixture twice in total, retried once using CPU decode and scaling, and appended 300 fallback frames to the same playlist with one discontinuity. A continuous FFprobe reader counted 713 H.264 or 712 HEVC video packets. Healthy playback, termination, forced stop and an unavailable source triggered no retry.

A real client may pause or jump toward the live edge during recovery. We have not forced a failure on a live Roku. See [installation, limits and synthetic tests](quicksync.md).
