"""Caption only authenticated Live TV playback for the selected Jellyfin account."""

from pathlib import Path
import queue, sys, time, os, json, re, tempfile, secrets, subprocess, threading, shutil, requests
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qsl

from relay import relay
from limits import Pipeline

PROFILE = os.environ["CAPTION_USER_ID"].replace("-", "").lower()
if not re.fullmatch("[0-9a-f]{32}", PROFILE):
    raise ValueError("Expected a Jellyfin user ID")
BASE = "http://127.0.0.1:8096"
CLOCK = time.monotonic
ROOT = Path(os.environ["RUNTIME_DIRECTORY"])
jobs = {}
lock = threading.Lock()


class Job:
    def __init__(self, src, headers):
        self.token = secrets.token_hex(24)
        self.dir = Path(tempfile.mkdtemp(dir=ROOT))
        self.last = CLOCK()
        self.done = False
        self.stop = threading.Event()
        self.thread = threading.Thread(
            target=self.run, args=(src, headers), daemon=True
        )

    def run(self, src, headers):
        # A replacement renderer consumes the same open connection. Never retune,
        # reopen the live file at byte zero, or pass the client a new stream URL.
        chunks = queue.Queue(128)
        eof = threading.Event()

        def read_feed():
            try:
                with requests.get(
                    BASE + src,
                    headers=headers,
                    timeout=(4, 55),
                    stream=True,
                    allow_redirects=False,
                ) as resp:
                    if resp.status_code != 200:
                        return
                    for data in resp.iter_content(32768):
                        while not self.stop.is_set() and not self.done:
                            try:
                                chunks.put(data, timeout=0.25)
                                break
                            except queue.Full:
                                pass
                        else:
                            return
            except requests.RequestException as exc:
                print("Live source ended", type(exc).__name__, flush=True)
            finally:
                eof.set()

        threading.Thread(target=read_feed, daemon=True).start()
        retries = []
        try:
            while not self.stop.is_set():
                ended = threading.Event()

                def source(cancel=ended):
                    while not self.stop.is_set() and not cancel.is_set():
                        try:
                            block = chunks.get(timeout=0.2)
                        except queue.Empty:
                            if eof.is_set():
                                return
                            continue
                        yield block

                try:
                    self.render(source)
                finally:
                    ended.set()
                if self.stop.is_set() or eof.is_set() or CLOCK() - self.last > 48:
                    break
                retries = [t for t in retries if CLOCK() - t < 120]
                if len(retries) >= 3:
                    print("Caption recovery retry limit reached", flush=True)
                    break
                retries.append(CLOCK())
                print(
                    "Restarting caption workers on same feed, attempt",
                    len(retries),
                    flush=True,
                )
                self.stop.wait(0.25 * len(retries))
        finally:
            self.done = True

    def render(self, source):
        pack = budget = None
        try:
            budget = Pipeline()
            pack = subprocess.Popen(
                budget.prefix
                + [
                    "/usr/bin/ffmpeg",
                    "-nostdin",
                    "-v",
                    "error",
                    "-readrate",
                    "1",
                    "-readrate_initial_burst",
                    "8",
                    "-readrate_catchup",
                    "1.15",
                    "-analyzeduration",
                    "600000",
                    "-probesize",
                    "1000000",
                    "-f",
                    "mpegts",
                    "-i",
                    "pipe:0",
                    "-map",
                    "0:v",
                    "-map",
                    "0:a",
                    "-codec",
                    "copy",
                    "-f",
                    "hls",
                    "-hls_time",
                    "2",
                    "-hls_list_size",
                    "12",
                    "-hls_delete_threshold",
                    "6",
                    "-hls_flags",
                    "delete_segments+temp_file+independent_segments+append_list+omit_endlist",
                    "-hls_segment_filename",
                    "part%d.ts",
                    "index.m3u8",
                ],
                cwd=self.dir,
                stdin=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            relay(source(), pack.stdin, "Personal Live TV", budget.prefix)
        except Exception as e:
            print("Caption session ended", type(e).__name__, flush=True)
        finally:
            if pack:
                try:
                    pack.stdin.close()
                except OSError:
                    pass
                if pack.poll() is None:
                    pack.kill()
                pack.wait()
            if budget:
                budget.close()


def expire():
    while True:
        time.sleep(3)
        with lock:
            for token, j in list(jobs.items()):
                if CLOCK() - j.last > 48 or j.stop.is_set():
                    j.stop.set()
                    if j.done:
                        jobs.pop(token)
                        shutil.rmtree(j.dir, ignore_errors=True)


def prepare(data, headers):
    m = data["MediaSources"][0]
    if not (
        m.get("IsInfiniteStream")
        and m.get("LiveStreamId")
        and m.get("Id", "").startswith("native_")
    ):
        return False
    src = urlsplit(m["Path"]).path
    if not re.fullmatch("/LiveTv/LiveStreamFiles/[a-fA-F0-9]{32}/stream.ts", src):
        return False
    with lock:
        if sum(not item.done for item in jobs.values()) >= 5:
            return False
        j = Job(src, headers)
        jobs[j.token] = j
        j.thread.start()
    for _ in range(105):
        if (j.dir / "index.m3u8").exists() and not j.done:
            m.update(
                SupportsDirectPlay=False,
                SupportsDirectStream=False,
                SupportsTranscoding=True,
                TranscodingContainer="ts",
                TranscodingSubProtocol="hls",
                TranscodingUrl="/Items/cc-live/" + j.token + "/master.m3u8",
            )
            return True
        if j.done:
            break
        time.sleep(0.1)
    j.stop.set()
    print("No captioned segment ready, keeping original", flush=True)
    return False


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def log_error(self, *args):
        pass

    def reply(self, code, data=b"", mime="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_POST(self):
        path = urlsplit(self.path)
        args = {k.lower(): v for k, v in parse_qsl(path.query)}
        if (
            not re.fullmatch(
                r"/Items/[a-fA-F0-9-]{32,36}/PlaybackInfo/?", path.path, re.I
            )
            or args.get("userid", "").replace("-", "").lower() != PROFILE
            or args.get("autoopenlivestream", "").lower() != "true"
        ):
            return self.reply(418)
        auth = {
            k: v
            for k, v in self.headers.items()
            if k.lower()
            in [
                "x-emby-token",
                "x-emby-authorization",
                "authorization",
                "x-mediabrowser-token",
                "x-mediabrowser-authorization",
            ]
        }
        if not auth:
            return self.reply(418)
        try:
            me = requests.get(
                BASE + "/Users/Me", headers=auth, timeout=3, allow_redirects=False
            )
            if me.status_code != 200 or me.json()["Id"] != PROFILE:
                return self.reply(418)
        except Exception:
            return self.reply(418)
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.reply(400)
        if not 0 < size < 2000000:
            return self.reply(418)
        headers = {
            k: v
            for k, v in self.headers.items()
            if k.lower()
            in [
                "content-type",
                "accept",
                "user-agent",
                "x-forwarded-for",
                "x-forwarded-proto",
                "host",
            ]
        }
        try:
            r = requests.post(
                BASE + self.path,
                headers={**headers, **auth},
                data=self.rfile.read(size),
                timeout=32,
                allow_redirects=False,
            )
        except requests.RequestException:
            return self.reply(504)
        result = r.content
        if r.status_code == 200:
            try:
                payload = r.json()
                if prepare(payload, auth):
                    result = json.dumps(payload).encode()
                    print("Captioned live session ready", flush=True)
            except Exception as e:
                print("Original playback retained", type(e).__name__, flush=True)
        self.reply(
            r.status_code, result, r.headers.get("Content-Type", "application/json")
        )

    def do_GET(self):
        m = re.fullmatch(
            r"/Items/cc-live/([a-f0-9]{48})/(master\.m3u8|index\.m3u8|part[0-9]+\.ts)",
            urlsplit(self.path).path,
        )
        if not m:
            return self.reply(404)
        with lock:
            j = jobs.get(m[1])
            if j and not j.stop.is_set() and not j.done:
                j.last = CLOCK()
            else:
                j = None
        if not j:
            return self.reply(404)
        name = m[2]
        mime = "application/vnd.apple.mpegurl"
        if name == "master.m3u8":
            return self.reply(
                200,
                b"#EXTM3U\n#EXT-X-VERSION:6\n#EXT-X-STREAM-INF:BANDWIDTH=5200000,RESOLUTION=1280x720\nindex.m3u8\n",
                mime,
            )
        try:
            data = (j.dir / name).read_bytes()
        except OSError:
            return self.reply(404)
        self.reply(200, data, mime if name.endswith("m3u8") else "video/mp2t")

    do_HEAD = do_GET


if __name__ == "__main__":
    threading.Thread(target=expire, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", 18478), Handler).serve_forever()
