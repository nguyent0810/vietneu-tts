"""Sao lưu hằng ngày lên máy phụ: state.sqlite (ảnh chụp nhất quán), predictions.jsonl, danh mục sfx_lib.

    python tools/ops/backup_to_mac.py [--keep-days 30] [--list | --dry-run]

Ngoài ba thứ trên còn chép gói `extras.tar.gz` (+ `extras_manifest.json`, sha256 từng file): data/long/, data/stier/,
data/variety/, data/ab_log.json, data/playlists.json, motion/long/thumbs/, phần CHƯA track của docs/pm/, sổ video
(data/analytics/video_ledger.sqlite hay biến VIDEO_LEDGER_DB), nhật ký thao tác (output/ops/journal.jsonl hay biến
OPS_JOURNAL_PATH), output/ops/predictions_scored.jsonl. Mục nào không có trên máy thì bỏ qua và in một dòng.
Kiểm sha256 của gói ở máy phụ sau khi chép. `--list` (hay `--dry-run`) chỉ in những gì SẼ chép và tổng dung lượng,
không gọi ssh, không đọc state.sqlite.

Đích: <MAC_ARCHIVE_ROOT>/backups/<YYYY-MM-DD>/ ; xoá thư mục sao lưu cũ hơn --keep-days (chỉ ở máy phụ).
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _macssh import ARCHIVE_ROOT, CREATOR_ROOT, scp_to, say, sha256, ssh  # noqa: E402

# (đường dẫn tương đối so với creator_v2, loại) ; loại: "dir" | "file"
EXTRA_FIXED = [
    ("data/long", "dir"), ("data/stier", "dir"), ("data/variety", "dir"),
    ("data/ab_log.json", "file"), ("data/playlists.json", "file"),
    ("motion/long/thumbs", "dir"),
    ("output/ops/predictions_scored.jsonl", "file"),
]


def _git_untracked(root: Path, rel: str) -> list[str]:
    """File chưa track (và không bị ignore) dưới <rel>, tương đối so với root. Ném lỗi nếu git không chạy được."""
    r = subprocess.run(["git", "ls-files", "--others", "--exclude-standard", "-z", "--", rel], cwd=root,
                       capture_output=True, timeout=30, stdin=subprocess.DEVNULL, check=True,
                       env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})
    return [x for x in r.stdout.decode("utf-8", errors="replace").split("\0") if x]


def _arc(root: Path, p: Path) -> str:
    try:
        return p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return "ngoai_cay/" + p.name


def collect_extras(root: Path, git_untracked=None) -> tuple[list[tuple[Path, str]], list[str]]:
    """Trả (danh sách (đường dẫn thật, tên trong gói)), danh sách dòng 'bỏ qua'). Không ghi gì, không gọi ssh."""
    git_untracked = git_untracked or _git_untracked
    items: list[tuple[Path, str]] = []
    skipped: list[str] = []
    seen: set[str] = set()

    def add(p: Path):
        arc = _arc(root, p)
        if arc not in seen and "__pycache__" not in arc.split("/"):
            seen.add(arc)
            items.append((p, arc))

    for rel, kind in EXTRA_FIXED:
        p = root / rel
        if kind == "dir":
            if not p.is_dir():
                skipped.append(f"bỏ qua {rel}/: không có trên máy này"); continue
            for f in sorted(p.rglob("*")):
                if f.is_file() and not f.is_symlink():
                    add(f)
        elif p.is_file():
            add(p)
        else:
            skipped.append(f"bỏ qua {rel}: không có trên máy này")
    try:
        if not (root / "docs" / "pm").is_dir():
            skipped.append("bỏ qua docs/pm (chưa track): không có thư mục")
        else:
            for rel in git_untracked(root, "docs/pm"):
                if (root / rel).is_file():
                    add(root / rel)
    except Exception as e:  # noqa: BLE001
        skipped.append(f"bỏ qua docs/pm (chưa track): không chạy được git ({type(e).__name__})")
    ledger = Path(os.environ.get("VIDEO_LEDGER_DB") or root / "data" / "analytics" / "video_ledger.sqlite")
    jr = os.environ.get("OPS_JOURNAL_PATH", "").strip()
    journal = Path(jr) if jr else root / "output" / "ops" / "journal.jsonl"
    for label, p in (("sổ video", ledger), ("nhật ký thao tác", journal)):
        if p.is_file():
            add(p)
        else:
            skipped.append(f"bỏ qua {label}: không có file")
    return items, skipped


def build_extras(items: list[tuple[Path, str]], tmp: Path) -> list[str]:
    """Ghi extras.tar.gz và extras_manifest.json vào tmp; trả tên hai file. Sổ video (sqlite) chụp nhất quán bằng backup API."""
    manifest = {}
    with tarfile.open(tmp / "extras.tar.gz", "w:gz") as tf:
        for p, arc in items:
            src = p
            if p.suffix.lower() in (".sqlite", ".db"):
                snap = tmp / ("snap_" + p.name)
                a = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True)
                b = sqlite3.connect(snap)
                a.backup(b); b.close(); a.close()
                src = snap
            manifest[arc] = {"size": src.stat().st_size, "sha256": sha256(src)}
            tf.add(src, arcname=arc)
    (tmp / "extras_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return ["extras.tar.gz", "extras_manifest.json"]


def list_plan(root: Path, git_untracked=None) -> int:
    items, skipped = collect_extras(root, git_untracked)
    total = 0
    say("Sẽ chép (cơ bản): state.sqlite (ảnh chụp), predictions.jsonl nếu có, danh mục sfx_lib nếu có")
    say("Sẽ chép (gói extras.tar.gz):")
    for p, arc in items:
        try:
            sz = p.stat().st_size
        except OSError:
            sz = 0
        total += sz
        say(f"  {arc} ({sz} byte)")
    for line in skipped:
        say(line)
    say(f"Tổng gói extras: {len(items)} file, {total / 1e6:.2f} MB (chưa nén). Chế độ liệt kê: không gọi ssh.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep-days", type=int, default=30)
    ap.add_argument("--list", "--dry-run", dest="list_only", action="store_true",
                    help="chỉ liệt kê những gì sẽ chép và tổng dung lượng, không gọi ssh")
    a = ap.parse_args()
    if a.list_only:
        return list_plan(CREATOR_ROOT)
    day = time.strftime("%Y-%m-%d")
    dest = f"{ARCHIVE_ROOT}/backups/{day}"
    ssh(f"mkdir -p '{dest}'")
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        src = sqlite3.connect(f"file:{(CREATOR_ROOT / 'state.sqlite').as_posix()}?mode=ro", uri=True)
        dst = sqlite3.connect(tmp / "state.sqlite")
        src.backup(dst); dst.close(); src.close()
        names = ["state.sqlite"]
        pred = CREATOR_ROOT / "output" / "ops" / "predictions.jsonl"
        if pred.is_file():
            (tmp / "predictions.jsonl").write_bytes(pred.read_bytes()); names.append("predictions.jsonl")
        sfx = CREATOR_ROOT / "output" / "sfx_lib"
        if sfx.is_dir():
            cat = {p.relative_to(sfx).as_posix(): p.stat().st_size for p in sorted(sfx.rglob("*")) if p.is_file()}
            (tmp / "sfx_lib_catalog.json").write_text(json.dumps(cat, ensure_ascii=False, indent=1), encoding="utf-8")
            names.append("sfx_lib_catalog.json")
            # file không phải wav (danh mục thật nếu có) chép nguyên
            for p in sfx.rglob("*"):
                if p.is_file() and p.suffix.lower() not in (".wav", ".mp3", ".ogg"):
                    flat = "sfx_" + p.relative_to(sfx).as_posix().replace("/", "__")
                    (tmp / flat).write_bytes(p.read_bytes()); names.append(flat)
        extras_ok = True
        try:
            items, skipped = collect_extras(CREATOR_ROOT)
            for line in skipped:
                say(line)
            names += build_extras(items, tmp)
            extras_sha = sha256(tmp / "extras.tar.gz")
        except Exception as e:  # noqa: BLE001  (lỗi phần thêm không được làm hỏng bản sao lưu cơ bản)
            say(f"CẢNH BÁO: không dựng được gói extras ({type(e).__name__}: {str(e)[:120]}), bỏ qua phần này")
            extras_ok = False
        scp_to(names, dest, cwd=tmp)
        if extras_ok:
            rs = ssh(f"sha256sum '{dest}/extras.tar.gz'").stdout.split()
            if not rs or rs[0] != extras_sha:
                say("LỖI sha256 extras.tar.gz không khớp"); return 6
            say(f"extras.tar.gz: {len(items)} file, sha256 khớp")
    ssh(f"find '{ARCHIVE_ROOT}/backups' -mindepth 1 -maxdepth 1 -type d -mtime +{a.keep_days} -exec rm -rf {{}} +")
    out = ssh(f"ls -l '{dest}'").stdout
    say(out.strip())
    say(f"đã sao lưu vào backups/{day} (giữ {a.keep_days} ngày)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
