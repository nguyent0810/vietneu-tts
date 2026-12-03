"""Hiệu chỉnh look (thiết kế 04/12 §6.1). PR 1 chỉ có `tone-ref`: in mean/std LAB trung vị của ảnh AI kênh để Lead chép vào
`library/look/profiles.json` (id MỚI, không sửa id đã phát hành). Không tự ghi cấu hình. `collect|sheet|label|dist` (vibe) ở PR 2.

    .venv/bin/python tools/long/look_calibrate.py tone-ref fs [--episodes 6] [--per 10]
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def ai_images(channel: str, episodes: int = 6, per: int = 10) -> list[Path]:
    """Ảnh AI `ai_b*.png` của `episodes` plan gần nhất cùng kênh (theo giờ sửa plan), tối đa `per` ảnh/tập, rải đều."""
    from tools.long import media_plan as M
    plans = sorted(M.DATA.glob("plan_L_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    out: list[Path] = []
    n = 0
    for p in plans:
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
        rows = data if isinstance(data, list) else [data]
        row = next((r for r in rows if isinstance(r, dict) and r.get("id")), None)
        if not row or str(row.get("series") or "fs").lower() != channel:
            continue
        files = sorted((M.ROOT / M.media_rel(row["id"])).glob("ai_b*.png"))
        if not files:
            continue
        step = max(1, len(files) // per)
        out += files[::step][:per]
        n += 1
        if n >= episodes:
            break
    return out


def tone_ref(channel: str, episodes: int = 6, per: int = 10) -> dict | None:
    import hf_tone
    stats = [s for s in (hf_tone.measure(p) for p in ai_images(channel, episodes, per)) if s]
    if not stats:
        return None
    med = lambda k, c: round(statistics.median(s[k][c] for s in stats), 1)  # noqa: E731
    return {"mean": [med("mean", c) for c in range(3)], "std": [med("std", c) for c in range(3)], "n": len(stats)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["tone-ref", "collect", "sheet", "label", "dist"])
    ap.add_argument("channel", choices=["fs", "bud"])
    ap.add_argument("--episodes", type=int, default=6)
    ap.add_argument("--per", type=int, default=10)
    a, _ = ap.parse_known_args(argv)
    if a.cmd != "tone-ref":
        print(f"`{a.cmd}` (hiệu chỉnh vibe) thuộc PR 2 của thiết kế 04/12, chưa có")
        return 2
    ref = tone_ref(a.channel, a.episodes, a.per)
    if ref is None:
        print(f"không tìm thấy ảnh AI kênh {a.channel}")
        return 1
    print(json.dumps({"ref": {**ref, "from": f"AI {a.channel}, {a.episodes} tập gần nhất"}}, ensure_ascii=False))
    print("(chép vào id tone MỚI trong library/look/profiles.json nếu muốn đổi tham chiếu; không sửa id đã phát hành)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
