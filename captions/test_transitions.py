"""Exercise a 360p -> 1080p -> 360p station break with resetting TS clocks."""

from pathlib import Path
import subprocess as sp


def clip(size, seconds):
    return sp.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"testsrc2=s={size}:r=30000/1001",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=48000:cl=stereo",
            "-t",
            str(seconds),
            "-c:v",
            "libx264",
            "-threads",
            "3",
            "-preset",
            "ultrafast",
            "-g",
            "30",
            "-c:a",
            "aac",
            "-f",
            "mpegts",
            "pipe:1",
        ]
    )


def times(stream, track):
    rows = sp.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            track,
            "-show_entries",
            "packet=dts_time",
            "-of",
            "csv=p=0",
            "-i",
            "pipe:0",
        ],
        input=stream,
    )
    return [float(row.split(b",")[0]) for row in rows.splitlines() if row[:1].isdigit()]


if __name__ == "__main__":
    show = clip("640x360", 12)
    ad = clip("1920x1080", 6)
    result = sp.check_output(
        ["python3", "-B", str(Path(__file__).with_name("relay.py"))],
        input=show + ad + show,
        timeout=60,
    )
    for track in ("v", "a"):
        stamps = times(result, track)
        gaps = [b - a for a, b in zip(stamps, stamps[1:])]
        print(
            track, len(stamps), "packets", stamps[-1], "seconds, largest gap", max(gaps)
        )
        assert 29.8 < stamps[-1] < 30.3
        assert min(gaps) > 0 and max(gaps) < 0.04
