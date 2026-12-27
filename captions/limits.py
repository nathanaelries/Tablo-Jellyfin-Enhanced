"""Isolate each caption pipeline under the service's delegated memory budget."""

from pathlib import Path
import time, secrets


class Pipeline:
    def __init__(self):
        self.group = None
        self.prefix = []
        name = next(
            line[3:]
            for line in Path("/proc/self/cgroup").read_text().splitlines()
            if line.startswith("0::")
        )
        here = Path("/sys/fs/cgroup" + name)
        if here.name != "caption-manager":
            raise RuntimeError("Caption service needs its delegated subgroup")
        root = here.parent
        (root / "cgroup.subtree_control").write_text("+memory")
        g = root / ("stream-" + secrets.token_hex(8))
        g.mkdir()
        try:
            (g / "memory.max").write_text(str(512 * 1024**2))
            (g / "memory.swap.max").write_text(str(64 * 1024**2))
            (g / "memory.oom.group").write_text("1")
        except Exception:
            g.rmdir()
            raise
        self.group = g
        self.prefix = [
            "/bin/sh",
            "-ec",
            'echo $$ > "$1/cgroup.procs"; shift; exec "$@"',
            "caption-worker",
            str(g),
        ]

    def close(self):
        g = self.group
        if not g:
            return
        if "oom_kill 0" not in (g / "memory.events").read_text().splitlines():
            print("Stopped one caption pipeline at its memory limit", flush=True)
        print(
            "Caption pipeline peak MiB",
            int((g / "memory.peak").read_text()) // 1024**2,
            flush=True,
        )
        (g / "cgroup.kill").write_text("1")
        for _ in range(20):
            try:
                g.rmdir()
                return
            except OSError:
                time.sleep(0.05)
        print("Caption subgroup cleanup delayed", flush=True)
