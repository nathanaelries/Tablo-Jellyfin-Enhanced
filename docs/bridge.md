# Tablo2Plex bridge

## Install on Linux

Use the build and test commands in the [README](../README.md). The [Containerfile](../Containerfile) checks out a pinned Tablo2Plex revision, runs [the integration script](../bridge/apply.py), and installs the two stream handlers. Node 24, FFmpeg and the bridge dependencies run inside the container. The base image and compatible npm versions may change between builds.

The reference setup runs the bridge on the host loopback interface. Jellyfin must be able to reach that same loopback address. Another container's default loopback is separate. With rootless Podman and pasta, the reference Jellyfin container includes `-T,18181` in its existing pasta network options for host loopback access. Preserve other port mappings. Check reachability from Jellyfin before changing tuner settings.

Create a private state directory outside the checkout. Use a trusted network and review the upstream sign-in flow before entering credentials. Use the same hostname and state directory for login and playback. The first command prompts interactively for Tablo sign-in. Choose the correct tuner and profile. Keep generated files private.

```sh
umask 077
state="$HOME/.local/state/tablo-enhanced"
mkdir -p "$state"
chmod 700 "$state"
image=localhost/tablo-jellyfin-enhanced:test
podman run --rm -it --network host --hostname tablo4 --userns keep-id \
  --cap-drop all --security-opt no-new-privileges -v "$state:/output:Z" \
  "$image" node -e 'const {CONST}=require("/app/src/Constants"); CONST.init(); require("/app/src/Device").reqCreds().then(()=>process.exit(0))' login
test -s "$state/creds.bin"
```

Stop any previous bridge using port 18181 during an idle window. Start the new one and allow time for the first guide download.

```sh
podman run -d --name tablo-enhanced --network host --hostname tablo4 \
  --userns keep-id --cap-drop all --security-opt no-new-privileges \
  -v "$state:/output:Z" "$image"
curl -fsS http://127.0.0.1:18181/discover.json
curl -fsS http://127.0.0.1:18181/lineup.json | python3 -c 'import json,sys; print(len(json.load(sys.stdin)))'
curl -fsS http://127.0.0.1:18181/guide.xml | python3 -c 'import sys,xml.etree.ElementTree as ET; print(len(ET.parse(sys.stdin).findall("programme")))'
```

The one-off example does not install an auto-start service. For persistent deployment, use your existing container manager with the same arguments and private state mount. Do not expose the bridge port on the public internet.

## Connect Jellyfin

1. In the Live TV dashboard, add an HDHomeRun-compatible tuner at `http://127.0.0.1:18181` or reuse the existing entry. Enable stream sharing so two viewers of the same channel can use one upstream feed.
2. Add an XMLTV provider at `http://127.0.0.1:18181/guide.xml`. Associate it with this tuner. Wait for nonempty programme data, then refresh the guide.
3. Check the channel mappings and recording timers after changing numbering. Verify two different channels, two viewers on one channel, and a commercial break in both directions.
4. The reference deployment used four Jellyfin software slots with a two-tuner device. The OTT handler runs separately from the antenna admission check. Software slots do not add physical antenna tuners. Start with the capacity of your own device.
5. Set a writable recordings directory in Jellyfin if using DVR. Confirm scheduled recordings work before enabling the optional guard.

The guide requests seven days of data and a 12-hour update interval. Individual providers can supply less. The numbering patch uses major.minor in the lineup and XMLTV instead of concatenating digits. Exact duplicates are ordered by station ID and later entries receive multiples of 100 added to the minor number. Check for collisions with real high minor numbers after a lineup change. Guide labels cannot correct a station sending the wrong programme.

## What changed

[The timed reader](../bridge/timed-feed.js) starts roughly 36 seconds behind the feed edge when the playlist permits. This is a media-time reserve, not a mandatory 36-second startup wait. Six segments can represent 36 seconds of a show but only 12 seconds of ads. Programme timestamps identify the next segment after a playlist refresh. The reader retries a missing segment twice before advancing and logging a gap.

Each segment passes through FFmpeg stream copy to give its first video and audio tracks stable identifiers. A second, continuous pass repairs timestamp discontinuities. This avoids a full re-encode at the bridge. Alternate audio tracks and separate subtitle streams are not retained by this path.

The timed reader expects same-origin MPEG-TS segments with per-segment timestamps. If a feed is incompatible at startup, the [standard reader](../bridge/resilient.js) can take over before the first video is sent. It retries failed downloads and reacquires a stalled feed after 13.5 seconds. Retries are bounded. Neither path can recreate content missing at the source. The timed reader applies to internet channels. Antenna channels keep the upstream handler.

## Rollback

When idle, stop and remove the new container with `podman stop tablo-enhanced` and `podman rm tablo-enhanced`. Retain the private state directory. Restore the previous bridge image, tuner settings and guide mapping. Refresh the guide and review timers before deleting any old entries.
