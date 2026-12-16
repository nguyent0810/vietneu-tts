"""Lô BUD clip một cảnh 01–28/01/2027 (#818) thêm LỜI ĐỌC: spec khuôn shortbuild.bud_v2 cho bản `_narr`.

PO duyệt 15/12: bản không lời dễ bị YouTube coi là "minimal or no narrative" -> mỗi bài 2–3 câu lời giọng thầy +
phụ đề theo lời, giữ nguyên cảnh clip gốc, nhạc nền cũ hạ dưới giọng, thẻ hỏi A/B cuối. Lịch (day/slot) giữ như plan.

    .venv/bin/python builders/short/build_bud_clip_narr.py [--repo /đường/dẫn/repo/chính] [--ids s01 s02 ...]
        -> <repo>/output/cl_staging/bud/work_clip_narr/specs/<id>_narr.json

Rồi dựng từng spec (tuần tự, không song song):

    .venv/bin/python -m shortbuild.bud_v2 build SPEC --out-root <repo>/output/cl_staging/bud/work_clip_narr \\
        --work <repo>/output/cl_staging/bud/work_v2 --hf-dir <repo>/hyperframes_short

--out-root là thư mục RIÊNG (không phải output/cl_staging/bud) để plan_bud_clip_narr_0101.json không lọt vào
upload_bud (đọc plan_*.json ở bud/); Lead duyệt xong mới chép mp4 sang bud/out/ và thay row trong plan lô.

Nguồn: plan `plan_bud_clip_0101.json` (lịch, tiêu đề, tags), `clip_narration_s01_s12.json` (lời, thẻ kết, nguồn),
`out/<id>.render.json` (nhạc nền đã dùng), clip gốc `work_clip1213/<sNN_x>/clip.mp4`.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BATCH = "bud_clip_narr_0101"
SUFFIX = "_narr"
MAX_SCENE_S = 2.4


def story_dir(rid: str) -> str:
    """bud_clip_s01_mucalinda -> s01_mucalinda (thư mục trong work_clip1213)."""
    return rid.removeprefix("bud_clip_")


def make_spec(row: dict, narr: dict, *, clip: Path, music: Path | str, old_pkg: dict | None = None) -> dict:
    """Một spec bud_v2: một cảnh clip duy nhất (builder tự tách reframe ≤4,5 s, phát nối tiếp), lời + thẻ kết từ narr."""
    old_pkg = old_pkg or {}
    return {
        "id": row["id"] + SUFFIX,
        "day": row["day"], "slot": row["slot"], "series": "bud",
        "lane": row.get("lane", "canh_chuyen_bien"), "style": "clip_scene_narr", "batch_id": BATCH,
        "test_cell": row.get("test_cell"), "replaces": row["id"],
        "hypothesis": "clip một cảnh + 2–3 câu lời giọng thầy + phụ đề (chống 'minimal or no narrative')",
        "title": row["title"],
        "script": list(narr["script"]),
        "scenes": [{"clip": str(clip), "at": 0, "motion": "push_in"}],
        # một clip liền: builder tách khung reframe ≤ MAX_SCENE_S, zoom đảo chiều mỗi khung -> nhịp hình ≤2,5 s (cổng f)
        "max_scene_s": MAX_SCENE_S,
        "end_card": {**narr["end_card"], "seconds": 2.6},
        "audio": {"music": str(music), "ambience": "bowl", "whoosh_every": 0},
        "packaging": {
            "insight": old_pkg.get("insight") or "",
            "cta": f"{narr['end_card']['question']} A. {narr['end_card']['a']} hay B. {narr['end_card']['b']}? "
                   f"Chọn A hoặc B ở bình luận nhé.",
            "tags": list(row.get("tags") or old_pkg.get("tags") or []),
            "tags_vi": list(row.get("tags_vi") or []),
            "hashtags": list(old_pkg.get("hashtags") or ["#Shorts", "#phậtpháp", "#chuyệnphật", "#lờiphậtdạy"]),
            "source": narr["packaging_source"],
            "media_credits": list(old_pkg.get("media_credits") or []),
            "ai_faces": bool(row.get("ai_faces", True)),
        },
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, default=ROOT, help="repo chính (output/, bgm/ là gitignore, worktree không có)")
    ap.add_argument("--ids", nargs="*", default=None, help="lọc theo tiền tố sNN (mặc định cả lô)")
    a = ap.parse_args(argv)
    bud = a.repo / "output" / "cl_staging" / "bud"
    plan = {r["id"]: r for r in json.loads((bud / "plan_bud_clip_0101.json").read_text(encoding="utf-8"))}
    narr = {it["id"]: it for it in json.loads((bud / "clip_narration_s01_s12.json").read_text(encoding="utf-8"))["items"]}
    out = bud / "work_clip_narr" / "specs"
    out.mkdir(parents=True, exist_ok=True)
    missing = []
    for rid, row in plan.items():
        sd = story_dir(rid)
        if a.ids and not any(sd.startswith(x) for x in a.ids):
            continue
        if rid not in narr:
            missing.append(f"{rid}: không có lời trong clip_narration")
            continue
        clip = bud / "work_clip1213" / sd / "clip.mp4"
        rj = bud / "out" / f"{rid}.render.json"
        bgm = json.loads(rj.read_text(encoding="utf-8")).get("bgm") if rj.exists() else None
        music = a.repo / bgm if bgm else "auto"
        pkg_p = bud / "packaging" / f"{rid}.json"
        old_pkg = json.loads(pkg_p.read_text(encoding="utf-8")) if pkg_p.exists() else {}
        if not clip.is_file():
            missing.append(f"{rid}: thiếu clip {clip}")
            continue
        spec = make_spec(row, narr[rid], clip=clip, music=music, old_pkg=old_pkg)
        p = out / f"{spec['id']}.json"
        p.write_text(json.dumps(spec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(p)
    for m in missing:
        print("THIẾU", m, file=sys.stderr)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
