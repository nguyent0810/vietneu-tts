"""Đưa một Short explainer đã render (FS, BUD) vào plan của kênh để upload_fs.py / upload_bud.py nhận như bài thường.

    .venv/bin/python -m tools.short.explainer_row fs_ex_kimlau --day 2027-01-15 --slot 14:00 [--plan plan_fs_explainer.json]

day, slot là giờ UTC như mọi plan_*.json. Lệnh làm ba việc, không đăng gì: chép mp4 + render.json sang out/ của kênh; ghi hàng plan
(lời và đóng gói lấy từ spec, qua frozen_plan.guard_write_plan); đóng dấu content_sha1 vào render.json để khâu đối chiếu lúc đăng khớp.
Chạy lại cho cùng id thì thay đúng hàng ấy. Plan mới nằm trong thư mục kênh là uploader đọc ngay: chỉ ghi bài đã soát xong.
"""
from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path

from tools.short import frozen_plan as FP

ROOT = Path(__file__).resolve().parents[2]
SPECS = ROOT / "hyperframes_short" / "explainer" / "specs"
CHANNELS = ("fs", "bud")                                     # VSD nộp bằng pipelines.vsd.ex submit


def row(spec: dict, day: str, slot: str) -> dict:
    """Hàng plan từ spec: packaging của spec (title, insight, hashtags, tags, tags_vi, cta, source) nằm phẳng trong hàng."""
    pk = spec.get("packaging") or {}
    if miss := [k for k in ("title", "insight", "tags") if not pk.get(k)]:
        raise SystemExit(f"[{spec['id']}] packaging trong spec thiếu {miss}")
    datetime.strptime(f"{day} {slot}", "%Y-%m-%d %H:%M")
    return {**pk, "id": spec["id"], "day": day, "slot": slot, "series": spec["channel"], "lane": spec["lane"], "style": "explainer:" + spec["scene"],
            "engine": "explainer", **({"loai": spec["loai"]} if spec.get("loai") else {}), "script": [x.replace("**", "") for x in spec["lines"]]}


def add(spec: dict, day: str, slot: str, plan: str | None = None, staging: Path | None = None) -> Path:
    rid, ch = spec["id"], spec["channel"]
    if ch not in CHANNELS:
        raise SystemExit(f"[{rid}] kênh {ch} không đăng qua đường này (chỉ {', '.join(CHANNELS)})")
    home = Path(staging or ROOT / "output" / "cl_staging") / ch
    r, src, out = row(spec, day, slot), home / "explainer" / rid / f"{rid}.mp4", home / "out"
    rec = src.with_suffix(".render.json")
    if not (src.is_file() and rec.is_file()):
        raise SystemExit(f"[{rid}] chưa render: chạy hyperframes_short/explainer/build.py render {rid}")
    if json.loads(rec.read_text(encoding="utf-8")).get("script") != r["script"]:
        raise SystemExit(f"[{rid}] lời trong spec khác lời của mp4: render lại rồi mới ghi plan")
    path = home / (plan or f"plan_{ch}_explainer.json")
    rows = FP.load_rows(path) if path.exists() else []
    FP.guard_write_plan([x for x in rows if x["id"] != rid] + [r], path, channel=ch)      # không đụng packaging/<id>.json Lead đã điền
    out.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, out / src.name)
    shutil.copy2(rec, out / rec.name)
    FP.stamp_render(out, rid, r, FP.load_packaging(home / "packaging", rid))
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("id")
    ap.add_argument("--day", required=True, help="ngày UTC, YYYY-MM-DD")
    ap.add_argument("--slot", required=True, help="giờ UTC, HH:MM")
    ap.add_argument("--plan", help="tên file trong thư mục kênh (mặc định plan_<kênh>_explainer.json)")
    a = ap.parse_args(argv)
    spec = json.loads((SPECS / f"{a.id}.json").read_text(encoding="utf-8"))
    print(f"{a.id}: {add(spec, a.day, a.slot, a.plan).relative_to(ROOT)} | {a.day} {a.slot} UTC")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
