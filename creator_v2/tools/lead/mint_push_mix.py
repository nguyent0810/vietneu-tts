"""Ép chép file âm thanh dẫn xuất (mix/mixpad/music_level/sfx/voice_level wav + music_level.json) của topic sang render node.

    python tools/lead/mint_push_mix.py <topic> [--host mint] [--dry-run]

Chạy từ thư mục creator_v2. Host: --host, rồi RENDER_NODE_HOST, mặc định "mint". Thư mục repo trên node:
RENDER_NODE_DIR (mặc định "vietneu-main/creator_v2"). Dùng khi sync_topic_to_node.py bỏ qua file dẫn xuất.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REMOTE_DIR = os.environ.get("RENDER_NODE_DIR", "vietneu-main/creator_v2")
NAMES = ("mix.wav", "mixpad.wav", "music_level.wav", "sfx.wav", "voice_level.wav", "music_level.json")


def collect(topic: str, root: Path = ROOT) -> list[Path]:
    od = root / "output" / "long" / topic
    return [p for ch in sorted(od.glob("ch[0-9][0-9]")) for p in sorted(ch.iterdir()) if p.name in NAMES]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("topic")
    ap.add_argument("--host", default=os.environ.get("RENDER_NODE_HOST", "mint"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    files = collect(a.topic)
    for p in files:
        rel = p.relative_to(ROOT).as_posix()
        if a.dry_run:
            print("sẽ chép", rel)
            continue
        r = subprocess.run(["scp", "-q", str(p), f"{a.host}:{REMOTE_DIR}/{rel}"], stdin=subprocess.DEVNULL)
        if r.returncode:
            print(f"scp lỗi: {rel}", file=sys.stderr)
            return 1
    print(f"{'sẽ đẩy' if a.dry_run else 'đã đẩy'} {len(files)} file")
    return 0


if __name__ == "__main__":
    sys.exit(main())
