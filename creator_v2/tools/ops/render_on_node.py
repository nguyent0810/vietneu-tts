"""Dựng một Long creator_v2 trên mint QUA HÀNG ĐỢI CHUNG (cấm ssh chạy thẳng build_long.py).

    python tools/ops/render_on_node.py <topic> [--steps render,final] [--priority N] [--no-wait] [--team mim-ck-cl]

Các bước: 1) sync_topic_to_node.py <topic> (đẩy đúng tập file), 2) tools/node/node.py render (xếp hàng, một job nặng
một lúc cho cả hai team, đợi xong), 3) sync_topic_to_node.py <topic> --pull (kéo final + chương về).
`html` cần chạy cho cả topic trước `render`; mặc định --steps render,final (thêm html nếu chưa có html mới).
Xem ../../../docs/ops/may-phu.md và docs/ops/render-node.md.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NODE_PY = HERE.parents[2] / "tools" / "node" / "node.py"      # gốc repo/tools/node/node.py
VALID_STEPS = ("html", "render", "final")


def build_cmd(topic: str, steps: list[str]) -> str:
    """Lệnh chạy trong ~/vietneu-main trên mint (runner đã chạy dưới nice -n 10)."""
    if not re.match(r"^[A-Za-z0-9._-]+$", topic):
        raise SystemExit("tên topic chỉ gồm chữ, số, . _ -")
    bad = [s for s in steps if s not in VALID_STEPS]
    if bad or not steps:
        raise SystemExit(f"--steps chỉ gồm {','.join(VALID_STEPS)}")
    parts = ["git pull -q --ff-only || true", "cd creator_v2"]
    parts += [f".venv/bin/python motion/long/build_long.py {topic} {s}" for s in steps]
    return " && ".join(parts)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("topic")
    ap.add_argument("--steps", default="render,final")
    ap.add_argument("--priority", type=int, default=0)
    ap.add_argument("--team", default="mim-ck-cl")
    ap.add_argument("--no-wait", action="store_true", help="chỉ đồng bộ + xếp hàng; kéo về sau bằng sync_topic_to_node.py --pull")
    ap.add_argument("--eta", type=int, default=None)
    a = ap.parse_args(argv)
    cmd = build_cmd(a.topic, [s for s in a.steps.split(",") if s])
    sync = [sys.executable, str(HERE / "sync_topic_to_node.py"), a.topic]
    if subprocess.run(sync).returncode:
        return 2
    job = [sys.executable, str(NODE_PY), "render", "--name", f"{a.team}-{a.topic}", "--team", a.team,
           "--priority", str(a.priority), "--cmd", cmd, "--no-wait"]
    if a.eta:
        job += ["--eta", str(a.eta)]
    if subprocess.run(job).returncode:
        return 3
    if a.no_wait:
        return 0
    # đợi bằng `status` qua node.py: dùng lại wait_done của node.py
    sys.path.insert(0, str(NODE_PY.parent))
    import node  # noqa: PLC0415
    res = node.wait_done(node.L.NODE_HOST, f"{a.team}-{a.topic}")
    if not res or res.get("rc") != 0:
        print(f"job lỗi hoặc bị huỷ: {res}")
        return 4
    return subprocess.run(sync + ["--pull"]).returncode


if __name__ == "__main__":
    sys.exit(main())
