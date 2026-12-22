"""Chụp NỘI DUNG văn bản của Long (kịch bản, hồ sơ nguồn, spec, cảnh, thumbnail HTML) sang một thư mục đích.

    python tools/ops/content_snapshot.py <topic> --dest <thư mục đích> [--apply]
    python tools/ops/content_snapshot.py --all-published --dest <thư mục đích> [--apply]

Mặc định CHỈ IN KẾ HOẠCH (file nào sẽ chép, file nào bị loại và vì sao). Có `--apply` mới chép.
Công cụ KHÔNG BAO GIỜ gọi git (không add, commit, mở PR). Việc đưa lên repo là của người chạy.

Chép gì: chỉ file ngay trong `data/long/<topic>/` khớp DANH SÁCH CHO PHÉP (ALLOW_PATTERNS ở dưới) và các
thumbnail `motion/long/thumbs/<topic>_t*.html`. Đường dẫn tương đối so với creator_v2 được giữ nguyên
bên trong đích. Ảnh, âm thanh, video, nhị phân, file lạ, thư mục con: không bao giờ chép.

Quét trước khi chép (file không qua thì KHÔNG chép và hiện trong báo cáo cuối):
  1. `scripts/secret_scan.py` (khoá, token, và nhóm luật "dữ liệu máy"). Không tìm được bộ quét thì không chép gì.
  2. Danh sách cấm của mô tả công khai (creator_v2/AGENTS.md, mục "Mô tả công khai") trên các trường
     `youtube.*` của spec.json và trên description.txt.

`--all-published`: lặp qua mọi Long có dòng upload_log state='done' (slug long-<topic>), mở state.sqlite chỉ đọc.

Hai cách dùng đích:
  (a) Một thư mục trên máy lưu trữ (làm được ngay): chép ra thư mục đó rồi đẩy lên bằng công cụ sao lưu.
  (b) Một worktree tạo từ origin/main (đích = <worktree>/creator_v2) để mở PR dữ liệu. Chỉ làm sau khi
      chủ kênh quyết việc đưa kịch bản và hồ sơ nguồn lên repo công khai. Công cụ này không tự làm bước git nào.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import importlib.util
import json
import re
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Danh sách cho phép: mẫu tên file (fnmatch, không phân biệt hoa thường) ngay trong data/long/<topic>/.
ALLOW_PATTERNS = (
    "script.md", "script.v*.md", "plan.md", "factcheck.md", "director.md", "prose.md", "facts.md",
    "sources.md", "research.md", "visual_plan.md", "ai_prompts.md",
    "spec.json", "ch[0-9][0-9].json",
    "gen_scenes*.py",
    "description.txt",
)
MAX_BYTES = 2 * 1024 * 1024  # file văn bản nội dung lớn hơn mức này thì coi là lạ, không chép

# AGENTS.md, mục "Mô tả công khai": không chứa các cụm này (so không phân biệt hoa thường, trừ "CẦN").
FORBIDDEN_PUBLIC = ("<", ">", "CẦN", "cần kiểm", "webfetch", "factcheck", "data/long", "tìm kiếm", "agent")

_TOPIC_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]*$")


def load_scanner(root: Path = ROOT):
    """Nạp scripts/secret_scan.py (gốc repo). None nếu không có: người gọi phải coi là không quét được."""
    p = root.parent / "scripts" / "secret_scan.py"
    if not p.is_file():
        return None
    spec = importlib.util.spec_from_file_location("secret_scan_for_snapshot", p)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception:  # noqa: BLE001
        return None
    return mod


def allowed_name(name: str) -> bool:
    low = name.lower()
    return any(fnmatch.fnmatchcase(low, pat) for pat in ALLOW_PATTERNS)


def _public_texts(path: Path, blob: bytes) -> list[str]:
    """Chuỗi công khai cần soát cấm: description.txt cả file; spec.json thì mọi chuỗi trong youtube.*."""
    text = blob.decode("utf-8", errors="replace")
    if path.name.lower() == "description.txt":
        return [text]
    if path.name.lower() == "spec.json":
        try:
            data = json.loads(text.lstrip("\ufeff"))
        except ValueError:
            return []
        out: list[str] = []

        def walk(x):
            if isinstance(x, str):
                out.append(x)
            elif isinstance(x, dict):
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)

        if isinstance(data, dict):
            walk(data.get("youtube"))
        return out
    return []


def public_forbidden(path: Path, blob: bytes) -> list[str]:
    """Các cụm cấm xuất hiện trong trường công khai (không in nội dung, chỉ tên cụm)."""
    hit: list[str] = []
    for s in _public_texts(path, blob):
        low = s.lower()
        for term in FORBIDDEN_PUBLIC:
            found = (term in s) if term == "CẦN" else (term.lower() in low)
            if found and term not in hit:
                hit.append(term)
    return hit


def _sha(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def plan_topic(topic: str, root: Path, scanner) -> dict:
    """{"topic", "copy": [{rel, size, sha}], "excluded": [{rel, reason}]} cho một topic. Không ghi gì."""
    out: dict = {"topic": topic, "copy": [], "excluded": []}
    if not _TOPIC_RE.match(topic):
        out["excluded"].append({"rel": topic, "reason": "tên topic không hợp lệ"})
        return out
    cands: list[Path] = []
    d = root / "data" / "long" / topic
    if d.is_dir():
        for p in sorted(d.iterdir()):
            cands.append(p)
    t = root / "motion" / "long" / "thumbs"
    if t.is_dir():
        cands += sorted(t.glob(f"{topic}_t*.html"))
    if not cands:
        out["excluded"].append({"rel": f"data/long/{topic}", "reason": "không có thư mục hay file nào"})
        return out
    for p in cands:
        rel = p.relative_to(root).as_posix()
        in_thumbs = p.parent == t
        if p.is_symlink():
            out["excluded"].append({"rel": rel, "reason": "liên kết tượng trưng"})
            continue
        if p.is_dir():
            out["excluded"].append({"rel": rel + "/", "reason": "thư mục con (không chụp)"})
            continue
        if not in_thumbs and not allowed_name(p.name):
            out["excluded"].append({"rel": rel, "reason": "ngoài danh sách cho phép"})
            continue
        try:
            size = p.stat().st_size
            if size > MAX_BYTES:
                out["excluded"].append({"rel": rel, "reason": f"quá lớn ({size} byte)"})
                continue
            blob = p.read_bytes()
        except OSError as e:
            out["excluded"].append({"rel": rel, "reason": f"không đọc được ({type(e).__name__})"})
            continue
        if b"\x00" in blob[:8192]:
            out["excluded"].append({"rel": rel, "reason": "nội dung nhị phân"})
            continue
        if scanner is None:
            out["excluded"].append({"rel": rel, "reason": "không nạp được scripts/secret_scan.py (không quét được)"})
            continue
        try:
            findings, _ = scanner.scan_blob("creator_v2/" + rel, blob)
        except Exception as e:  # noqa: BLE001
            out["excluded"].append({"rel": rel, "reason": f"bộ quét lỗi ({type(e).__name__})"})
            continue
        if findings:
            kinds = sorted({f.split("]")[0].split("[")[-1] for f in findings})
            out["excluded"].append({"rel": rel, "reason": "bộ quét bí mật/dữ liệu máy báo: " + ", ".join(kinds)})
            continue
        bad = public_forbidden(p, blob)
        if bad:
            out["excluded"].append({"rel": rel, "reason": "mô tả công khai chứa cụm cấm: " + ", ".join(bad)})
            continue
        out["copy"].append({"rel": rel, "size": size, "sha": _sha(blob)})
    return out


def published_topics(db: Path) -> list[str]:
    """Topic có dòng upload_log state='done' và slug long-<topic>. Mở chỉ đọc; không có DB thì danh sách rỗng."""
    if not db.is_file():
        return []
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=2)
    try:
        rows = con.execute("SELECT DISTINCT slug FROM upload_log WHERE state='done' AND slug LIKE 'long-%'").fetchall()
    finally:
        con.close()
    return sorted(r[0][5:] for r in rows)


def apply_plan(plan: dict, root: Path, dest: Path) -> list[str]:
    """Chép các file trong plan['copy'] sang dest, kiểm sha sau khi chép. Trả về danh sách lỗi."""
    errs: list[str] = []
    for it in plan["copy"]:
        src, dst = root / it["rel"], dest / it["rel"]
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            if _sha(dst.read_bytes()) != it["sha"]:
                errs.append(f"{it['rel']}: sha sau khi chép không khớp (file nguồn đổi giữa chừng?)")
        except OSError as e:
            errs.append(f"{it['rel']}: {type(e).__name__}")
    return errs


def render(plans: list[dict], apply: bool, dest: Path) -> str:
    lines = [("CHÉP vào " if apply else "KẾ HOẠCH (chưa chép gì, thêm --apply để chép) -> ") + str(dest)]
    n_copy = n_ex = 0
    for pl in plans:
        lines.append(f"== {pl['topic']}: chép {len(pl['copy'])}, loại {len(pl['excluded'])} ==")
        for it in pl["copy"]:
            lines.append(f"  + {it['rel']} ({it['size']} byte)")
        for ex in pl["excluded"]:
            lines.append(f"  - {ex['rel']}: {ex['reason']}")
        n_copy += len(pl["copy"])
        n_ex += len(pl["excluded"])
    lines.append(f"Tổng: {n_copy} file sẽ chép, {n_ex} mục bị loại.")
    scan_out = [(pl["topic"], ex) for pl in plans for ex in pl["excluded"]
                if ex["reason"].startswith(("bộ quét", "mô tả công khai", "không nạp được", "bộ quét lỗi"))]
    if scan_out:
        lines.append("File KHÔNG qua quét (không chép, cần người xem):")
        lines += [f"  {t}: {ex['rel']} ({ex['reason']})" for t, ex in scan_out]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Chụp nội dung văn bản của Long sang thư mục đích (không bao giờ gọi git).")
    ap.add_argument("topic", nargs="?")
    ap.add_argument("--dest", required=True, help="thư mục đích (chứa data/long/<topic>/... và motion/long/thumbs/...)")
    ap.add_argument("--apply", action="store_true", help="chép thật (mặc định chỉ in kế hoạch)")
    ap.add_argument("--all-published", action="store_true", help="mọi Long có upload_log state done")
    ap.add_argument("--root", default=str(ROOT), help="thư mục creator_v2 nguồn (mặc định: nơi chứa script)")
    ap.add_argument("--db", help="state.sqlite (mặc định <root>/state.sqlite), chỉ dùng với --all-published")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    if bool(a.topic) == bool(a.all_published):
        print("Chọn đúng một: <topic> hoặc --all-published.")
        return 2
    dest = Path(a.dest).resolve()
    if dest == root:
        print("Đích không được là chính thư mục nguồn.")
        return 2
    scanner = load_scanner(root)
    if scanner is None:
        print("Cảnh báo: không nạp được scripts/secret_scan.py, sẽ không chép file nào.")
    topics = [a.topic] if a.topic else published_topics(Path(a.db) if a.db else root / "state.sqlite")
    if a.all_published and not topics:
        print("Không có Long nào có upload_log state done (hoặc không mở được state.sqlite).")
        return 0
    plans = [plan_topic(t, root, scanner) for t in topics]
    print(render(plans, a.apply, dest))
    if a.apply:
        errs: list[str] = []
        for pl in plans:
            errs += apply_plan(pl, root, dest)
        if errs:
            print("LỖI khi chép:\n  " + "\n  ".join(errs))
            return 1
        print("Đã chép xong. Không có bước git nào được chạy.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
