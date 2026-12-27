# Abandoned live streams

Use this optional tool only if the server keeps tuners open after viewers leave. It depends on the tested Jellyfin log format, the local Podman container name `jellyfin`, Python 3 and Requests. The default mode reports candidates without closing them.

The [guard](../guard/stream_guard.py) reads native HDHomeRun stream IDs from recent local logs and checks the Jellyfin sessions and timers every ten seconds. A live viewer, including a paused one, blocks cleanup. It also protects active recordings and timers within two minutes plus pre-padding. If a recording cannot be mapped, it defers cleanup. It rechecks activity and the container start time after at least 60 seconds of inactivity.

## Try it

1. Create a dedicated Jellyfin API key, store only its value in a private file outside the checkout, and restrict the file to the service user. Never paste the value into a report. The local API endpoint in this example is `http://127.0.0.1:8096`.
2. Point these variables at your key file and actual host log directory. Run as the same user who manages the Podman container.

```sh
export JELLYFIN_KEY_FILE="$HOME/.config/jellyfin-guard/key"
export JELLYFIN_LOG_DIR=/absolute/path/to/jellyfin/config/log
python3 -B guard/test_guard.py
ALLOW_CLOSE=0 python3 -Bu guard/stream_guard.py
```

3. Watch a channel, pause it and resume it. Verify the script never marks that stream idle. Check an upcoming recording as well. Stop the dry run with Ctrl+C.
4. Only after validating the log format, timezone, mounted paths and protected cases, run the last command with `ALLOW_CLOSE=1` to allow calls to the Jellyfin close endpoint. An inaccurate session list can result in a false positive. Repeat validation after upgrades.

Stop the process to disable it. Revoke its key when retiring the guard.
