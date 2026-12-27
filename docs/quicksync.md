# Intel Quick Sync and commercial breaks

If the tuner continues serving multiple viewers and one Roku stops, look at that session's FFmpeg transcode log. We saw `h264_qsv` reject changed input parameters with error −15 and FFmpeg exit 234. A client may keep playing buffered video for several seconds after that failure.

The [wrapper](../quicksync/bin/ffmpeg) only intercepts the recognized Jellyfin live MPEG-TS input, standard VAAPI-to-QSV filter chain and HLS output using H.264 or HEVC Quick Sync. It decodes and scales on the CPU, keeps the video filter clock running across input changes, pads to 1920×1080 at 30000/1001 fps, and uploads NV12 frames for Intel encoding. Existing audio options stay in place.

This costs CPU time and can upscale small pictures or reduce high frame rates. It targets the tested North American live TV setup. Review the frame rate, hardware, codec level and client limits before using it elsewhere. It does not change direct play, custom scaling filters, the personal caption service, or ordinary file playback.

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
python3 -B tests/test_quicksync.py "$(podman inspect jellyfin --format '{{.ImageName}}')"
```

The first test checks the argument rewrite and exclusions. The second sends five synthetic clips through a disposable Jellyfin container and counts the video packets. Rerun after upgrades. Changes to Jellyfin's arguments may cause the wrapper to pass a future live command through unchanged.
