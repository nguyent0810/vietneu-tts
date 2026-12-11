"""Lưu bản dựng xong của một Long lên máy phụ (không xoá gì ở máy chính).

    python tools/ops/archive_to_mac.py <topic> [--force]

Điều kiện: upload_log (state.sqlite, mở chỉ-đọc) có dòng slug=<topic> state='done' và video_id.
Chép: final.mp4, broll/, chNN/*.mp4, *.json, t*.jpg, description.txt -> <MAC_ARCHIVE_ROOT>/long/<topic>/
Kiểm kích thước từng file + sha256 của final.mp4, ghi manifest.json bên máy phụ.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _macssh import ARCHIVE_ROOT, CREATOR_ROOT, scp_to, sha256, say, ssh  # noqa: E402


def uploaded(topic: str) -> str | None:
    db = CREATOR_ROOT / "state.sqlite"
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        row = con.execute("SELECT video_id FROM upload_log WHERE slug IN (?, ?) AND state='done' "
                          "AND video_id IS NOT NULL AND video_id<>'' ORDER BY done_at DESC LIMIT 1",
                          (topic, "long-" + topic)).fetchone()
    finally:
        con.close()
    return row[0] if row else None


def collect(src: Path) -> list[Path]:
    files: list[Path] = []
    if (src / "final.mp4").is_file():
        files.append(src / "final.mp4")
    files += sorted(p for p in src.glob("*.json") if p.is_file())
    files += sorted(p for p in src.glob("t*.jpg") if p.is_file())
    if (src / "description.txt").is_file():
        files.append(src / "description.txt")
    files += sorted(p for p in src.glob("ch[0-9][0-9]/*.mp4"))
    if (src / "broll").is_dir():
        files += sorted(p for p in (src / "broll").rglob("*") if p.is_file())
    return files


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("topic")
    ap.add_argument("--force", action="store_true", help="bỏ qua kiểm tra upload_log (không khuyến khích)")
    a = ap.parse_args()
    src = CREATOR_ROOT / "output" / "long" / a.topic
    if not src.is_dir():
        say(f"Không có thư mục {src.name}"); return 2
    vid = uploaded(a.topic)
    if not vid and not a.force:
        say("Chưa có dòng upload_log state='done' + video_id: KHÔNG lưu (chưa đăng xong)."); return 3
    files = collect(src)
    if not any(f.name == "final.mp4" for f in files):
        say("Thiếu final.mp4"); return 4
    dest = f"{ARCHIVE_ROOT}/long/{a.topic}"
    ssh(f"mkdir -p '{dest}'")
    t0 = time.time()
    # gom theo thư mục cha để mỗi lần scp một nhóm
    groups: dict[str, list[str]] = {}
    for f in files:
        rel = f.relative_to(src)
        groups.setdefault(rel.parent.as_posix(), []).append(rel.as_posix())
    for parent, names in groups.items():
        rdir = dest if parent == "." else f"{dest}/{parent}"
        ssh(f"mkdir -p '{rdir}'")
        scp_to(names, rdir, cwd=src)
    # kiểm kích thước
    out = ssh(f"cd '{dest}' && find . -type f -printf '%P\\t%s\\n'", timeout=900).stdout
    remote = {l.split("\t")[0]: int(l.split("\t")[1]) for l in out.splitlines() if "\t" in l}
    bad = [f.relative_to(src).as_posix() for f in files
           if remote.get(f.relative_to(src).as_posix()) != f.stat().st_size]
    if bad:
        say("LỖI kích thước không khớp: " + ", ".join(bad[:10])); return 5
    local_sha = sha256(src / "final.mp4")
    rsha = ssh(f"sha256sum '{dest}/final.mp4'", timeout=1800).stdout.split()[0]
    if rsha != local_sha:
        say("LỖI sha256 final.mp4 không khớp"); return 6
    manifest = {"topic": a.topic, "video_id": vid, "archived_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "final_sha256": local_sha,
                "files": {f.relative_to(src).as_posix(): f.stat().st_size for f in files}}
    ssh(f"cat > '{dest}/manifest.json'", stdin=json.dumps(manifest, ensure_ascii=False, indent=1))
    gb = sum(f.stat().st_size for f in files) / 1e9
    say(f"{len(files)} file, {gb:.2f} GB, {time.time()-t0:.0f}s, sha256 final.mp4 khớp.")
    say("đã lưu, có thể xoá bản trên máy chính")
    return 0


if __name__ == "__main__":
    sys.exit(main())
