"""Release unused Jellyfin Tablo streams only after sustained, verified inactivity."""

from pathlib import Path
from datetime import datetime, timezone, timedelta
import re, time, os, subprocess, requests

LOG = Path(os.getenv("JELLYFIN_LOG_DIR", "/var/log/jellyfin"))
base = "http://127.0.0.1:8096"
api = requests.Session()
api.trust_env = False


def get(path):
    r = api.get(base + path, timeout=10, allow_redirects=False)
    r.raise_for_status()
    return r.json()


SID = r"native_[a-f0-9]{32}_[a-f0-9]{32}"


def read_events(lines, channels, opened):
    for line in lines:
        if "HdHomerunHost: GetChannelStream:" in line:
            m = re.search(
                r'channel id: "hdhr_([0-9.]+)". stream id: "(' + SID + ')"', line
            )
            if m:
                channels[m[2]] = m[1]
        if "MediaSourceManager: Live stream opened:" in line:
            m = re.search(
                r'LiveStreamId: "([0-9a-f]{32}_[0-9a-f]{32}_(' + SID + '))"', line
            )
            if m and m[2] in channels:
                opened[m[2]] = (m[1], channels[m[2]], line[:32])
        if "consumer count is now" in line:
            m = re.search(
                r'Live stream "(' + SID + ')" consumer count is now ([0-9]+)', line
            )
            if m:
                if int(m[2]) == 0:
                    opened.pop(m[1], None)
                elif m[1] in opened:
                    opened[m[1]] = (*opened[m[1]][:2], line[:32])


def protected(sessions, timers, now):
    busy = set()
    for s in sessions:
        item = s.get("NowPlayingItem") or {}
        state = s.get("PlayState") or {}
        if state.get("LiveStreamId") or item.get("Type") in (
            "TvChannel",
            "Program",
            "LiveTvChannel",
        ):
            # A paused or unidentified live viewer also blocks all cleanup.
            return None
    for t in timers:
        if t["Status"] == "InProgress" or (
            t["Status"] == "New"
            and datetime.fromisoformat(t["StartDate"].replace("Z", "+00:00"))
            <= now + timedelta(seconds=120 + t.get("PrePaddingSeconds", 0))
        ):
            key = t.get("ExternalChannelId", "")
            if not key.startswith("hdhr_"):
                return None
            busy.add(key[5:])
    return busy


def candidates(opened, busy, waiting, now):
    valid = {v for v in opened.values() if busy is not None and v[1] not in busy}
    for v in list(waiting):
        if v not in valid:
            del waiting[v]
    return [v for v in valid if now - waiting.setdefault(v, now) >= 60]


def snapshot():
    return protected(
        get("/Sessions"), get("/LiveTv/Timers")["Items"], datetime.now(timezone.utc)
    )


def restart_id():
    return subprocess.check_output(
        ["podman", "inspect", "jellyfin", "--format", "{{.State.StartedAt}}"], timeout=8
    ).strip()


def watch():
    opened, channels, waiting, offsets = {}, {}, {}, {}
    last = None
    while True:
        try:
            current = restart_id()
            if current != last:
                opened.clear()
                channels.clear()
                waiting.clear()
                offsets.clear()
                last = current
                started = datetime.strptime(
                    current.decode().split(".")[0], "%Y-%m-%d %H:%M:%S"
                )
            for f in sorted(LOG.glob("log_????????.log"))[-2:]:
                with f.open("rb") as fp:
                    if f.stat().st_size >= offsets.get(f, 0):
                        fp.seek(offsets.get(f, 0))
                    for line in iter(fp.readline, b""):
                        if not line.endswith(b"\n"):
                            break
                        if (
                            b"GetChannelStream:" in line
                            or b"Live stream opened:" in line
                            or b"consumer count is now" in line
                        ):
                            if line[1:20].decode(errors="replace") >= str(started):
                                read_events(
                                    [line.decode(errors="replace")], channels, opened
                                )
                        offsets[f] = fp.tell()
            if not opened:
                waiting.clear()
            if opened:
                for event in candidates(opened, snapshot(), waiting, time.monotonic()):
                    lid, num, _ = event
                    if os.getenv("ALLOW_CLOSE") != "1":
                        print("Dry run: idle channel", num, flush=True)
                        waiting[event] = time.monotonic()
                        continue
                    busy = snapshot()
                    if busy is None or num in busy or restart_id() != last:
                        waiting.clear()
                        break
                    r = api.post(
                        base + "/LiveStreams/Close",
                        params={"liveStreamId": lid},
                        timeout=10,
                        allow_redirects=False,
                    )
                    r.raise_for_status()
                    print("Released idle stream", num, flush=True)
                    waiting.pop(event, None)
                    opened.pop(lid.split("_", 2)[2], None)
        except Exception as e:
            waiting.clear()
            print("Check deferred", type(e).__name__, flush=True)
        time.sleep(10)


if __name__ == "__main__":
    api.headers["X-Emby-Token"] = (
        Path(os.environ["JELLYFIN_KEY_FILE"]).read_text().strip()
    )
    watch()
