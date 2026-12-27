"""Intercept exec in a copy of the script. No media or GPU required."""

from pathlib import Path
import subprocess

wrapper = (
    Path("quicksync/bin/ffmpeg")
    .read_text()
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
    assert "-reinit_filter:v" in out and "-hwaccel" not in out and codec in out
    assert "scale=1920:1080" in out[out.index("-vf") + 1]
    for path in ["/recordings/live.ts", "/tv/a file.mp4", "/movies/movie.mkv"]:
        args[args.index("-i") + 1] = path
        assert transform(args) == args
assert transform(["-version"]) == ["-version"]
print("PASS live wrapper scope")
