"""Đưa các hồ sơ S-tier đã dựng (output/stier/<slug>/final.mp4) vào store để publish_batch đăng.

    python motion/stier/enqueue.py --start 2026-10-06 [--dry] [--limit N] [--only a,b] [--spec-time]

- `--spec-time`: dùng `publish_at` trong spec (nếu có) thay cho khung giờ tự xếp.
- Slug trên kênh: "cl-hs-<slug>". Mỗi ngày 5 khung giờ của kênh Hình Sự (giờ VN).
- Xếp xen kẽ theo nhóm chủ đề để các ngày liền nhau không lặp khuôn (YPP 07/2025).
- Chống trùng: tiêu đề so với toàn bộ video trên kênh (factory.lines.novelty); trùng thì BỎ, không đăng.
  Bản dựng lại khai `"remake_of": "<video_id cũ>"` trong spec: chỉ video đó không bị tính là trùng.
- Không bao giờ đè item đã có video_id (store.enqueue là "ON CONFLICT DO NOTHING").
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from factory import safe_cli, store  # noqa: E402
from factory.bundle import Bundle  # noqa: E402
from factory.lines import novelty  # noqa: E402

SPECS = ROOT / "data" / "stier" / "specs"
OUT = ROOT / "output" / "stier"
SLOTS_VN = ["07:00", "11:30", "15:00", "19:00", "22:00"]
FOOT = ("Ảnh tư liệu: Wikimedia Commons (phạm vi công cộng). Dữ kiện đối chiếu với các nguồn dưới đây; "
        "chỗ nào là diễn ý đã ghi rõ trên hình.\n\n#hồsơvụán #vụánlịchsử #hìnhsự #shorts")


def _remake_ids(spec) -> set:
    old = spec.get("remake_of")
    return {old} if isinstance(old, str) and old else set()


def _used_slots(conn, replaced: set) -> set:
    """Giờ đã có item giữ. Bản cũ đang được thay (`replaced`) và đã gỡ lịch trong upload_log thì không còn giữ giờ."""
    freed = set()
    if replaced:  # chỉ hỏi sổ khi thật sự có bản thay; bình thường giữ hành vi cũ
        freed = {r[0] for r in conn.execute(
            "SELECT video_id FROM upload_log WHERE channel='CL' AND publish_at IS NULL")}
    return {r[0] for r in conn.execute(
        "SELECT publish_at, video_id FROM item WHERE channel='CL' AND publish_at IS NOT NULL")
        if not (r[1] in replaced and r[1] in freed)}


def args():
    a = sys.argv[1:]
    start = a[a.index("--start") + 1] if "--start" in a else "2026-10-15"
    limit = int(a[a.index("--limit") + 1]) if "--limit" in a else 999
    only = a[a.index("--only") + 1].split(",") if "--only" in a else None
    return start, "--dry" in a, limit, only, "--spec-time" in a


def main():
    safe_cli.guard(__doc__, ("--start", "--dry", "--limit", "--only", "--spec-time"))
    start, dry, limit, only, spec_time = args()
    ready = []
    for f in sorted(SPECS.glob("*.json")):
        s = f.stem
        if only and s not in only:
            continue
        fin = OUT / s / "final.mp4"
        if s == "monalisa":
            fin = OUT / "monalisa_stier.mp4"
        if fin.exists() and fin.stat().st_mtime >= f.stat().st_mtime - 5:
            ready.append((s, json.loads(f.read_text(encoding="utf-8")), fin))
    # Xen kẽ: thứ tự đã trộn sẵn theo tên để tránh các vụ cùng loại liền nhau
    order = sorted(ready, key=lambda r: (sum(ord(c) * (i + 3) for i, c in enumerate(r[0])) % 97, r[0]))
    with store.connect() as conn:
        used = _used_slots(conn, set().union(*(_remake_ids(spec) for _, spec, _ in order)))
        day = datetime.strptime(start, "%Y-%m-%d")
        slots = []
        while len(slots) < len(order) + 20:
            for hm in SLOTS_VN:
                h, m = map(int, hm.split(":"))
                utc = (day + timedelta(hours=h, minutes=m) - timedelta(hours=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
                # `used` né mọi item, kể cả failed. slot_conflicts bắt thêm giờ chỉ có trong upload_log.
                if utc not in used and not store.slot_conflicts(conn, "CL", utc):
                    slots.append(utc)
            day += timedelta(days=1)
    done, skipped = 0, []
    with store.connect() as conn:
        for s, spec, fin in order:
            if done >= limit:
                break
            slug = f"cl-hs-{s}"
            row = conn.execute("SELECT stage, video_id FROM item WHERE channel='CL' AND slug=?", (slug,)).fetchone()
            if row:
                skipped.append(f"{s}: đã có trong store ({row['stage']})")
                continue
            # `remake_of`: id bản cũ (đã gỡ lịch, chủ kênh duyệt thay). Chỉ bỏ qua đúng id đó khi so trùng.
            dup = novelty.duplicate_on_channel("CL", spec["title"], _remake_ids(spec))
            if dup:
                skipped.append(f"{s}: TRÙNG CHỦ ĐỀ với '{dup['title']}'")
                continue
            if spec_time and spec.get("publish_at"):
                # --spec-time (07/11): giờ đã chọn trong spec (Short L phải lên SAU Long), vẫn né giờ trùng như slot tự động.
                when = spec["publish_at"]
                if when in used or store.slot_conflicts(conn, "CL", when):
                    skipped.append(f"{s}: giờ {when} đã có video khác")
                    continue
                used.add(when)
            else:
                when = slots.pop(0)
            store.refuse_slot(conn, "CL", when, exclude_slug=slug)
            # sources có thể là chuỗi URL hoặc {title, url} (spec series 11/2026)
            srcs = [x if isinstance(x, str) else (x.get("url") or x.get("title", "")) for x in spec.get("sources", [])]
            desc = spec["description"] + "\n\nNguồn: " + "; ".join(srcs) + "\n\n" + FOOT
            b = Bundle(channel="CL", kind="short", slug=slug, script=" ".join(spec["lines"]), title=spec["title"][:100],
                       description=desc[:5000], tags=spec.get("tags", [])[:12], thumbnail_text=spec["title"][:60],
                       publish_at=when, voice="Anh Khôi", bgm="", broll_queries=[],
                       render={"engine": "casefile", "spec": f"data/stier/specs/{s}.json"},
                       source_note="; ".join(srcs))
            b.validate()
            vn = (datetime.strptime(when, "%Y-%m-%dT%H:%M:%SZ") + timedelta(hours=7)).strftime("%d/%m %H:%M")
            print(f"  {vn} VN  {slug:28} {spec['title'][:70]}")
            if not dry:
                store.save_bundle(b)
                store.enqueue(b, conn)
                wav = OUT / s / "voice.wav"
                store.mark(conn, b.id, "assembled", video_path=str(fin), wav_path=str(wav) if wav.exists() else None,
                           timing_path=str(OUT / s / "timing.json"))
            done += 1
    print(f"{'CHẠY KHÔ — ' if dry else ''}xếp lịch {done} video S-tier" + (f" · bỏ {len(skipped)}:" if skipped else ""))
    for x in skipped:
        print("   -", x)


if __name__ == "__main__":
    from factory.console import utf8_console  # noqa: E402
    utf8_console()  # console Windows cp1252 không in được tiếng Việt (retro 2 mục 7)
    main()
