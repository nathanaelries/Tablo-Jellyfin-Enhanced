"""Run inside a disposable Jellyfin container with GPU access, using host Python."""

import sys, tempfile, shutil
from pathlib import Path
import subprocess as sp

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "captions"))
from test_transitions import clip

mode = sys.argv[2] if len(sys.argv) == 3 else "wrapper"
if len(sys.argv) not in (2, 3) or mode not in ("wrapper", "--stock", "--scale-only", "--compat"):
    raise SystemExit("Pass a Jellyfin image and optionally --stock, --scale-only or --compat")
image = sys.argv[1]
tmp = tempfile.TemporaryDirectory()
mount = Path(tmp.name) / "bin"
shutil.copytree("quicksync/bin", mount, symlinks=True)
if mode == "--compat":
    (mount / "force-compat").touch()
cmd = [
    "podman",
    "run",
    "--rm",
    "-i",
    "--pull=never",
    "--network=none",
    "--userns=keep-id",
    "--device=/dev/dri/renderD128",
    "-v",
    str(mount) + ":/live:ro,Z",
    "--entrypoint",
    "/bin/bash",
    image,
]
data = b"".join(
    clip(size, 2.002)
    for size in ["1920x1080", "640x360", "1280x720", "960x540", "1920x1080"]
)
for codec in ["h264_qsv", "hevc_qsv"]:
    path = "/tmp/LiveTv/LiveStreamFiles/" + "a" * 32 + "/stream.ts"
    args = [
        "-v",
        "error",
        "-fflags",
        "+igndts",
        "-f",
        "mpegts",
        "-init_hw_device",
        "vaapi=va:/dev/dri/renderD128,driver=iHD",
        "-init_hw_device",
        "qsv=qs@va",
        "-filter_hw_device",
        "qs",
        "-hwaccel",
        "vaapi",
        "-hwaccel_output_format",
        "vaapi",
        "-noautorotate",
        "-i",
        path,
        "-noautoscale",
        "-sn",
        "-codec:v:0",
        codec,
        "-preset",
        "veryfast",
        "-b:v",
        "10000000",
        "-g:v:0",
        "180",
        "-vf",
        "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709,scale_vaapi=format=nv12:extra_hw_frames=24,hwmap=derive_device=qsv,format=qsv",
        "-codec:a:0",
        "libmp3lame",
        "-ac",
        "2",
        "-f",
        "hls",
        "-hls_time",
        "6",
        "-hls_playlist_type",
        "event",
        "/tmp/test.m3u8",
    ]
    script = 'mkdir -p "$(dirname "$0")"; cat > "$0"; /live/ffmpeg "$@"; cat /tmp/test*.ts | /live/ffprobe -v quiet -select_streams v -count_packets -show_entries stream=nb_read_packets -of csv=p=0 -'
    if mode == "--scale-only":
        idx = args.index("-vf") + 1
        args[idx] = args[idx].replace("scale_vaapi=", "scale_vaapi=w=1920:h=1080:")
    if mode in ("--stock", "--scale-only"):
        script = script.replace("/live/", "/usr/lib/jellyfin-ffmpeg/")
    print(codec, mode, flush=True)
    result = sp.run(cmd + ["-ec", script, path] + args, input=data, capture_output=True, timeout=60)
    if mode == "--stock" and result.returncode == 234 and b"invalid video parameters (-15)" in result.stderr:
        print(codec, "reproduced QSV -15, exit 234")
        continue
    if result.returncode:
        print(result.stderr.decode(errors="replace"), file=sys.stderr)
        result.check_returncode()
    if mode == "--stock":
        print(codec, "stock failure did not reproduce")
    output = result.stdout
    count = int(output.splitlines()[0])
    assert 296 <= count <= 304, (codec, count)
    print(codec, count, "video packets across four size changes")
