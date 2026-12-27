import os, re, sys, html, threading, subprocess as sp, queue, time, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import requests

FONT = os.getenv("CAPTION_FONT", "/usr/share/fonts/google-noto/NotoSans-Bold.ttf")
NOTES = os.getenv("CAPTION_NOTES_FONT", "/usr/share/fonts/gdouros-symbola/Symbola.ttf")
MUSIC = re.compile(r"([♩♪♫♬🎵🎶]+)[\ufe0e\ufe0f]?")


def card(text):
    # Generate only the transparent caption layer. FFmpeg composites it over the picture.
    im = Image.new("RGBA", (1100, 164))
    if text:
        draw = ImageDraw.Draw(im)
        lines = text.splitlines()[-3:]
        if any(MUSIC.search(line) for line in lines):
            for size in range(39, 23, -2):
                fonts = ImageFont.truetype(FONT, size), ImageFont.truetype(NOTES, size)
                rows = [
                    [
                        (part, fonts[n % 2], draw.textlength(part, font=fonts[n % 2]))
                        for n, part in enumerate(MUSIC.split(line))
                        if part
                    ]
                    for line in lines
                ]
                widths = [sum(run[2] for run in row) for row in rows]
                if max(widths) < 1060:
                    break
            for i, (row, width) in enumerate(zip(reversed(rows), reversed(widths))):
                x, y = 550 - width / 2, 132 - 52 * i
                draw.rounded_rectangle(
                    (x - 12, y - 26, x + width + 12, y + 25), 5, fill=(0, 0, 0, 226)
                )
                for part, font, length in row:
                    draw.text((x, y), part, font=font, anchor="lm", fill="white")
                    x += length
            return im.tobytes()
        for size in range(39, 23, -2):
            font = ImageFont.truetype(FONT, size)
            if max(draw.textlength(line, font=font) for line in lines) < 1060:
                break
        for i, line in enumerate(reversed(lines)):
            pos = (550, 132 - 52 * i)
            x, y, r, b = draw.textbbox(pos, line, font=font, anchor="mm")
            draw.rounded_rectangle(
                (x - 12, pos[1] - 26, r + 12, pos[1] + 25), 5, fill=(0, 0, 0, 226)
            )
            draw.text(pos, line, font=font, anchor="mm", fill="white")
    return im.tobytes()


def relay(src, out, label="test", launcher=()):
    rd, wr = os.pipe()
    ff = list(launcher) + [
        "/usr/bin/ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "fatal",
    ]
    # A mid-show resolution switch must not restart the fps clock at zero.
    dec = sp.Popen(
        ff
        + [
            "-real_time",
            "1",
            "-real_time_latency_msec",
            "100",
            "-reinit_filter:v",
            "0",
            "-data_field",
            "first",
            "-f",
            "lavfi",
            "-i",
            "movie=/dev/stdin:format_name=mpegts:dec_threads=2[out0+subcc]",
            "-map",
            "0:s",
            "-flush_packets",
            "1",
            "-f",
            "srt",
            "pipe:1",
            "-map",
            "0:v",
            "-vf",
            "fps=5,scale=2:2",
            "-pix_fmt",
            "gray",
            "-c:v",
            "rawvideo",
            "-threads",
            "1",
            "-flush_packets",
            "1",
            "-f",
            "framecrc",
            "pipe:1",
        ],
        stdin=sp.PIPE,
        stdout=sp.PIPE,
    )
    enc = sp.Popen(
        ff
        + [
            "-vaapi_device",
            "/dev/dri/renderD128",
            "-filter_complex_threads",
            "2",
            "-filter_buffered_frames",
            "96",
            "-threads",
            "2",
            "-analyzeduration",
            "800000",
            "-probesize",
            "1500000",
            "-reinit_filter:v",
            "0",
            "-thread_queue_size",
            "128",
            "-f",
            "mpegts",
            "-i",
            "pipe:0",
            "-f",
            "rawvideo",
            "-pixel_format",
            "rgba",
            "-video_size",
            "1100x164",
            "-framerate",
            "5",
            "-i",
            f"pipe:{rd}",
            "-filter_complex",
            "[0:v]fps=30000/1001:start_time=0,scale=1280:720:flags=fast_bilinear,setsar=1[bg];[bg][1:v]overlay=90:502:eof_action=pass,format=nv12,hwupload[v]",
            "-map",
            "[v]",
            "-map",
            "0:a:0",
            "-af",
            "aresample=async=1:first_pts=0",
            "-c:v",
            "h264_vaapi",
            "-b:v",
            "3700k",
            "-maxrate",
            "4800k",
            "-bufsize",
            "7400k",
            "-g",
            "60",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-muxdelay",
            "0",
            "-f",
            "mpegts",
            "pipe:1",
        ],
        stdin=sp.PIPE,
        stdout=sp.PIPE,
        pass_fds=[rd],
    )
    os.close(rd)
    stop = threading.Event()

    def overlay():
        frame = card("")
        last = ""
        lines = []
        active = False
        age = 0
        count = 0
        with os.fdopen(wr, "wb") as stream:
            for raw in dec.stdout:
                line = raw.decode("utf8", "replace").strip()
                if re.match(r"^0,\s*-?\d+,", line):
                    age += 1
                    if age > 40 and last:
                        frame = card("")
                        last = ""
                    stream.write(frame)
                elif " --> " in line:
                    active = True
                    lines = []
                elif active and line:
                    lines.append(line)
                elif active:
                    active = False
                    text = html.unescape(
                        re.sub(r"<[^>]+>|\{\\[^}]*\}", "", "\n".join(lines))
                    ).strip()
                    text = (
                        text.replace(r"\h", " ")
                        .replace(r"\N", "\n")
                        .replace(r"\n", "\n")
                    )
                    text = "\n".join(
                        " ".join(row.split())
                        for row in text.splitlines()
                        if row.strip()
                    )
                    age = 0
                    if text != last:
                        last = text
                        frame = card(text)
                        if text:
                            count += 1
                            if count == 1 or count % 50 == 0:
                                print(
                                    label,
                                    "Caption cues rendered",
                                    count,
                                    flush=True,
                                    file=sys.stderr,
                                )

    # Reacquiring the station restarts its TS clock. Repair discontinuities
    # once, before the caption decoder and the encoder see any packets.
    norm = sp.Popen(
        ff
        + [
            "-dts_delta_threshold",
            "0.8",
            "-analyzeduration",
            "800000",
            "-probesize",
            "1500000",
            "-f",
            "mpegts",
            "-i",
            "pipe:0",
            "-map",
            "0:v:0",
            "-map",
            "0:a:0",
            "-c",
            "copy",
            "-muxdelay",
            "0",
            "-f",
            "mpegts",
            "pipe:1",
        ],
        stdin=sp.PIPE,
        stdout=sp.PIPE,
    )

    def ingest():
        with norm.stdin:
            for chunk in src:
                if stop.is_set():
                    break
                norm.stdin.write(chunk)

    def pump():
        try:
            for chunk in iter(lambda: norm.stdout.read1(32768), b""):
                if stop.is_set():
                    break
                q1.put(chunk, timeout=12)
                q2.put(chunk, timeout=12)
        finally:
            for q in [q1, q2]:
                try:
                    q.put(None, timeout=1)
                except queue.Full:
                    pass

    def write(q, pipe):
        with pipe:
            while not stop.is_set():
                block = q.get(timeout=60)
                if block is None:
                    break
                pipe.write(block)

    def worker(fn, *args):
        try:
            fn(*args)
        except (
            OSError,
            ValueError,
            requests.RequestException,
            queue.Empty,
            queue.Full,
        ):
            pass

    q1 = queue.Queue(256)
    q2 = queue.Queue(256)
    for fn, args in [
        (overlay, ()),
        (write, (q1, dec.stdin)),
        (write, (q2, enc.stdin)),
        (pump, ()),
        (ingest, ()),
    ]:
        threading.Thread(target=worker, args=(fn, *args), daemon=True).start()
    try:
        import select

        while select.select([enc.stdout], [], [], 65)[0]:
            data = os.read(enc.stdout.fileno(), 65536)
            if not data:
                break
            out.write(data)
    finally:
        stop.set()
        for p in (enc, dec, norm):
            if p.poll() is None:
                p.kill()
            p.wait()


if __name__ == "__main__":
    relay(iter(lambda: sys.stdin.buffer.read(32768), b""), sys.stdout.buffer)
