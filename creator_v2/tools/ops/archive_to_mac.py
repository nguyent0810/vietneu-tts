"""Lưu bản dựng xong của một Long lên máy phụ (không xoá gì ở máy chính).

    python tools/ops/archive_to_mac.py <topic> [--force]

Điều kiện: upload_log (state.sqlite, mở chỉ-đọc) có dòng slug=<topic> state='done' và video_id.
Chép: final.mp4, broll/, chNN/*.mp4, *.json, t*.jpg, description.txt -> <MAC_ARCHIVE_ROOT>/long/<topic>/
Kiểm kích thước từng file + sha256 của final.mp4, ghi manifest.json bên máy phụ.
Từ #973 chép thêm NỘI DUNG của topic: mọi file trong data/long/<topic>/ và motion/long/thumbs/<topic>_t*.html
-> <MAC_ARCHIVE_ROOT>/long/<topic>/content/<đường dẫn tương đối so với creator_v2>, kiểm sha256 từng file.
Topic không có data/long/<topic>/ thì bỏ qua phần này và in một dòng.
Phần nội dung CHỈ CẢNH BÁO: chép hỏng hay lệch sha thì in CẢNH BÁO, ghi `content.ok = false` vào manifest.json và lệnh
vẫn thoát 0 như trước (file dựng đã kiểm đủ; data/long vẫn nằm ở máy chính và trong bản sao lưu hằng ngày). Chạy lại để chép bù.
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


def collect_content(topic: str, root: Path = CREATOR_ROOT) -> list[Path]:
    """File nội dung của topic (tuyệt đối): data/long/<topic>/** và motion/long/thumbs/<topic>_t*.html."""
    files: list[Path] = []
    d = root / "data" / "long" / topic
    if d.is_dir():
        files += sorted(p for p in d.rglob("*") if p.is_file() and not p.is_symlink() and "__pycache__" not in p.parts)
    t = root / "motion" / "long" / "thumbs"
    if t.is_dir():
        files += sorted(p for p in t.glob(f"{topic}_t*.html") if p.is_file())
    return files


def archive_content(topic: str, dest: str, root: Path = CREATOR_ROOT, ssh_fn=ssh, scp_fn=scp_to) -> tuple[int, list[str]]:
    """Chép nội dung topic lên <dest>/content/ và kiểm sha256 từng file. Trả (số file, danh sách lỗi)."""
    files = collect_content(topic, root)
    if not files:
        say(f"Không có data/long/{topic}/ hay thumbnail HTML: bỏ qua phần nội dung.")
        return 0, []
    groups: dict[str, list[str]] = {}
    for f in files:
        rel = f.relative_to(root)
        groups.setdefault(rel.parent.as_posix(), []).append(rel.as_posix())
    base = f"{dest}/content"
    for parent, names in groups.items():
        rdir = f"{base}/{parent}"
        ssh_fn(f"mkdir -p '{rdir}'")
        scp_fn(names, rdir, cwd=root)
    out = ssh_fn(f"cd '{base}' && find . -type f -exec sha256sum {{}} +", timeout=900).stdout
    remote = {}
    for line in out.splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2:
            remote[parts[1].strip().removeprefix("./")] = parts[0]
    bad = [f.relative_to(root).as_posix() for f in files if remote.get(f.relative_to(root).as_posix()) != sha256(f)]
    return len(files), bad


def content_step(topic: str, dest: str, archive=None) -> dict:
    """Chạy phần nội dung, không bao giờ ném lỗi: {"files": n, "ok": bool}. Hỏng thì in CẢNH BÁO (không đổi mã thoát)."""
    try:
        n, bad = (archive or archive_content)(topic, dest)
    except Exception as e:  # noqa: BLE001
        n, bad = 0, [f"không chép được ({type(e).__name__}: {str(e)[:120]})"]
    if bad:
        say("CẢNH BÁO nội dung (data/long, thumbnail) CHƯA lưu đủ, chạy lại lệnh này để chép bù: " + ", ".join(bad[:10]))
    elif n:
        say(f"nội dung topic: {n} file, sha256 khớp")
    return {"files": n, "ok": not bad}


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
    content = content_step(a.topic, dest)
    manifest = {"topic": a.topic, "video_id": vid, "archived_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "final_sha256": local_sha, "content": content,
                "files": {f.relative_to(src).as_posix(): f.stat().st_size for f in files}}
    ssh(f"cat > '{dest}/manifest.json'", stdin=json.dumps(manifest, ensure_ascii=False, indent=1))
    gb = sum(f.stat().st_size for f in files) / 1e9
    say(f"{len(files)} file, {gb:.2f} GB, {time.time()-t0:.0f}s, sha256 final.mp4 khớp.")
    say("đã lưu, có thể xoá bản trên máy chính"
        + ("" if content["ok"] else " (file dựng đã đủ; phần NỘI DUNG chưa đủ, xem CẢNH BÁO ở trên)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
