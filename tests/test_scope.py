"""Intercept exec in a copy of the script. No media or GPU required."""

from pathlib import Path
import subprocess

wrapper = (
    Path("quicksync/bin/ffmpeg")
    .read_text()
    .replace("/config/log", "/dev/null")
    .replace("/live/force-compat", "/dev/null/absent")
    .replace("-x /live/live-recover", "-x /dev/null/absent")
    .replace(
        "real=/usr/lib/jellyfin-ffmpeg/ffmpeg",
        r'''real=/usr/bin/printf
set -- "%s\0" "$@"''',
    )
)


def transform(args):
    return (
        subprocess.check_output(["bash", "-c", wrapper, "test", *args])
        .decode()
        .split("\0")[:-1]
    )


for codec in ("h264_qsv", "hevc_qsv"):
    args = [
        "-filter_hw_device",
        "qs",
        "-hwaccel",
        "vaapi",
        "-hwaccel_output_format",
        "vaapi",
        "-i",
        "/LiveTv/LiveStreamFiles/" + "a" * 32 + "/stream.ts",
        "-codec:v:0",
        codec,
        "-vf",
        "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709,scale_vaapi=format=nv12:extra_hw_frames=24,hwmap=derive_device=qsv,format=qsv",
        "-f",
        "hls",
    ]
    out = transform(args)
    assert "-hwaccel" in out and codec in out and out[out.index("-r:v:0")+1] == "30000/1001"
    graph = out[out.index("-vf") + 1]
    assert "scale_vaapi=w=1920:h=1080" in graph and "pad_vaapi=" in graph
    assert transform(args + ["-i", "other.ts"]) == args + ["-i", "other.ts"]
    for flag, value in [("-vf", "custom"), ("-codec:v:0", "libx264"), ("-f", "mp4")]:
        other = args.copy()
        other[other.index(flag)+1] = value
        assert transform(other) == other
    for path in ["/recordings/live.ts", "/tv/a file.mp4", "/movies/movie.mkv"]:
        args[args.index("-i") + 1] = path
        assert transform(args) == args
assert transform(["-version"]) == ["-version"]
print("PASS live wrapper scope")
