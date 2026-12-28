# Intel Quick Sync and commercial breaks

If the tuner continues serving multiple viewers and one Roku stops, look at that session's FFmpeg transcode log. We saw `h264_qsv` reject changed input parameters with error −15 and FFmpeg exit 234. A client may keep playing buffered video for several seconds after that failure.

The [wrapper](../quicksync/bin/ffmpeg) only intercepts the recognized Jellyfin live MPEG-TS input, standard VAAPI-to-QSV filter chain and HLS output using H.264 or HEVC Quick Sync. It keeps VAAPI decoding, scaling and padding on the GPU, then maps NV12 surfaces to Quick Sync for encoding. Audio options stay unchanged. [Test results and limits](hardware-scaling.md) cover both codecs and one live Roku session.

The fixed 1920×1080 canvas at 30000/1001 fps can upscale small inputs or reduce higher frame rates. Check client limits, codec level and source cadence before deployment. Direct play, custom scaling filters, personal captions and ordinary files bypass this path.

## Automatic recovery

The optional [Linux supervisor](../quicksync/supervise.c) watches new HTTP live transcodes with a fresh MPEG-TS event playlist under `/transcodes`, a 32-character lowercase hex name, matching numbered segments starting at zero, unlimited list size and no custom HLS flags. It keeps the playlist open during hardware encoding. On a recognized video failure and nonzero encoder exit, it reopens the live input once and appends compatibility output with a discontinuity. Playback may pause or skip ahead. A dead tuner or unavailable Intel encoder can still end the stream.

The [compatibility wrapper](../quicksync/bin/ffmpeg-compat) uses CPU decoding and scaling and still needs Quick Sync encoding. Even without the supervisor, new matching launches check `/config/log/FFmpeg.Transcode*.log` for a marked failure or retry for that codec in logs modified within 30 minutes. This affects all profiles using that codec. Hardware is tried again when those logs age out.

Create `quicksync/bin/force-compat` to force compatibility or `quicksync/bin/disable-retry` to disable only in-session retry. Delete the corresponding empty file to undo it. Changes apply to new launches.

## Optional build for in-session recovery

Build from the repository root on Linux with an architecture and C library compatible with your Jellyfin container. Check that the container can execute the binary before enabling it.

```sh
cc -O2 -Wall -Wextra -Werror -o quicksync/bin/live-recover quicksync/supervise.c
```

## Install in a Jellyfin container

1. Confirm Quick Sync works in Jellyfin first. The container needs Bash and the bundled executables under `/usr/lib/jellyfin-ffmpeg`. Keep the existing GPU mapping. Clone this repo with Git to preserve the executable bit and relative layout of the two symlinks.
2. Back up the container definition. For Podman Quadlet, add the following inside the existing Container section. Replace the host path with the absolute path of the checkout. Mount only the bin directory.

```ini
Volume=/absolute/path/Tablo-Jellyfin-Enhanced/quicksync/bin:/live:ro,Z
Environment=JELLYFIN_FFMPEG=/live/ffmpeg
```

3. Wait until all playback and recordings are idle and no recording is about to start. Reload the user systemd manager and restart the Jellyfin unit. For other container managers, set the same mount and environment variable and recreate the container.
4. Verify the startup log reports `FFmpeg: /live/ffmpeg`. Play a channel through both sides of a commercial break. Check the client position, transcoding log and CPU load. Play a normal movie as a control.
5. For rollback remove the mount, restore the prior environment value and restart when idle. The bundled binaries remain untouched.

## Reproduce without a broadcast

Run from the repository root. Use a local, compatible Jellyfin image on a machine with Intel Quick Sync and permission to access the render device. The synthetic test also requires host FFmpeg with libx264 and both H.264 and HEVC hardware encoders in the container. The script uses a temporary copy of the wrapper for SELinux labeling.

```sh
python3 -B tests/test_scope.py
image=$(podman inspect jellyfin --format '{{.Image}}')
python3 -B tests/test_quicksync.py "$image" --stock
python3 -B tests/test_quicksync.py "$image" --scale-only
python3 -B tests/test_quicksync.py "$image"
python3 -B tests/test_quicksync.py "$image" --compat
python3 -B tests/test_recovery.py "$image"
```

The stock control reports whether error −15 reproduces. The next three runs count output packets across four size changes. The last test needs the compiled helper, host FFprobe and Perl inside the container. It serves generated clips over container loopback with external networking disabled. It checks retry, playlist continuity, decoded frames, stop handling and source failure. Rerun after upgrades because changes to Jellyfin’s arguments may cause the wrapper to pass commands through unchanged.
