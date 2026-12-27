# Automatic live captions for one account

This optional renderer was developed for a Roku client that lost embedded captions during live transcoding. It keeps the original channel numbers, guide and favorites. An early prototype added duplicate captioned channels. That approach was retired because the duplicates appeared in everyone's guide.

**The selected user gets captions drawn directly into the video.** The client cannot turn them off within that stream. The renderer reads the first embedded closed-caption field supported by FFmpeg. It does not transcribe audio, translate speech, or generate captions when the station provides none. Captions often stop during ads.

## Requirements

- A Linux host running Jellyfin on loopback port 8096 and an existing HTTPS nginx reverse proxy. The example assumes the proxy runs on the same host and serves Jellyfin at the site root.
- A systemd user manager with cgroup v2 memory delegation, DelegateSubgroup, memory.swap.max and cgroup.kill. The reference system used systemd 262.
- Python 3 with Requests and Pillow, FFmpeg and FFprobe. The tested renderer used FFmpeg 9 with lavfi, subcc, libx264 for test input, VAAPI H.264 encoding, and access to `/dev/dri/renderD128`. Older versions can lack required options such as filter_buffered_frames.
- A readable bold TrueType font and a music-symbol font. The examples use Noto Sans Bold and Symbola. Override the paths for your distribution.

## Install

1. Check out the repository at `~/Tablo-Jellyfin-Enhanced` or update WorkingDirectory in [the service unit](../captions/personal-cc.service). Run the synthetic transition test before enabling the service.

```sh
python3 -B captions/test_transitions.py
mkdir -p "$HOME/.config/systemd/user"
install -m 644 captions/personal-cc.service "$HOME/.config/systemd/user/"
```

2. Create `~/.config/personal-cc.env` privately with the selected user's Jellyfin ID. The ID is the 32-character hexadecimal value shown in the user editor URL. Never put a password or API token in this file. Replace the example values before starting.

```ini
CAPTION_USER_ID=REPLACE_WITH_JELLYFIN_USER_ID
CAPTION_FONT=/usr/share/fonts/google-noto/NotoSans-Bold.ttf
CAPTION_NOTES_FONT=/usr/share/fonts/gdouros-symbola/Symbola.ttf
```

3. Start the service and inspect the journal.

```sh
chmod 600 "$HOME/.config/personal-cc.env"
systemctl --user daemon-reload
systemctl --user enable --now personal-cc.service
journalctl --user -u personal-cc.service -n 20
```

4. Back up nginx. Merge [the location example](../captions/nginx.conf.example) into the existing TLS server. Keep normal Jellyfin routing. Check for conflicting locations, run `nginx -t`, then reload nginx. If traffic enters through a different proxy, route both playback requests and segment requests through this same path. A direct connection to port 8096 bypasses this feature.
5. Use the selected account to play a channel with spoken captions. Check dialogue, music symbols and lip sync. Repeat on a second account and play a movie. Only the first live stream should produce caption renderer events. Verify a program-to-ad-to-program transition and check that switching channels releases old workers.

## How it works

[The local service](../captions/automatic.py) checks the request's user ID against the authenticated Jellyfin identity. It only rewrites the playback URL for eligible native live streams. Nonmatching requests return an internal 418 response so nginx can route them normally. Startup failure leaves the original playback response intact. Clients with different request patterns may bypass the renderer.

[The relay](../captions/relay.py) repairs timestamp jumps before splitting the input for caption extraction and video encoding. A transparent text layer uses white text on a dark background. Music symbols use a separate font. The output is 720p H.264 with AAC audio. Both streams use the input timeline. Resetting only the video clock previously advanced the picture by about 5.4 seconds during a midstream join.

Each session has a temporary random HLS URL. Anyone who obtains a working URL could view the stream during its lifetime. Keep the service bound to loopback. Protect the proxy, disable segment access logging, redact error logs, and never post URLs, cookies or headers. Keep the renderer on a trusted network. This is a small experimental Python HTTP service.

## Recovery and limits

The renderer uses two-second segments, a rolling playlist and an eight-second initial delivery burst. The 55-second source timeout lets the tuner reacquire a feed. Unused sessions expire after approximately 48 seconds plus worker shutdown. The renderer limits buffered frames and caps concurrency at five.

[Per-session cgroups](../captions/limits.py) group the four FFmpeg processes under 512 MiB of RAM and 64 MiB of swap per stream. The parent has a 3 GiB RAM ceiling. A worker failure can trigger up to three restarts in two minutes while the original connection stays open. Segment numbers continue on the same URL with an HLS discontinuity marker. If the source closes, the player times out or retries are exhausted, reopen the channel. Memory limits cannot guarantee uninterrupted playback.

For rollback first remove the nginx locations, validate and reload the proxy. Then run `systemctl --user disable --now personal-cc.service`. No guide cleanup is necessary for this implementation.
