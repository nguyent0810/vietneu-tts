"""Chạy tách rời html + render + final trên render node cho một hay nhiều topic, lần lượt.

    python tools/lead/mint_render.py <topic> [<topic> ...] [--host mint]

Host: --host, rồi RENDER_NODE_HOST, mặc định "mint". Repo trên node: RENDER_NODE_DIR. In "started" khi nohup đã lên;
log trên node: ~/render_<tên topic nối>.log. Theo dõi bằng tools/lead/mint_wait_idle.py rồi tools/lead/mint_final.py.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys

REMOTE_DIR = os.environ.get("RENDER_NODE_DIR", "vietneu-main/creator_v2")


def remote_command(topics: list[str]) -> str:
    py = "nice -n 10 .venv/bin/python motion/long/build_long.py"
    chain = " && ".join(f"{py} {t} html && {py} {t} render && {py} {t} final --check-variety" for t in topics)
    log = "$HOME/render_" + "_".join(t[:12] for t in topics) + ".log"
    return (f"cd {REMOTE_DIR} && git pull -q --ff-only; nohup sh -c '{chain}' > {log} 2>&1 < /dev/null & echo started")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("topics", nargs="+")
    ap.add_argument("--host", default=os.environ.get("RENDER_NODE_HOST", "mint"))
    a = ap.parse_args(argv)
    r = subprocess.run(["ssh", a.host, remote_command(a.topics)], capture_output=True, text=True, timeout=60)
    print(r.stdout, r.stderr)
    return 0 if "started" in r.stdout else 1


if __name__ == "__main__":
    sys.exit(main())
