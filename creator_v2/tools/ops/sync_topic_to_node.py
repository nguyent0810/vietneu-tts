"""Đồng bộ đúng tập file một topic Long sang máy dựng phụ (render node) và kéo final về.

    python tools/ops/sync_topic_to_node.py <topic> [--host mint] [--stage full|render] [--all-broll] [--derived] [--dry-run]
    python tools/ops/sync_topic_to_node.py <topic> --pull [--overwrite] [--verify] [--host mint]

Chạy trên máy chính. Host lấy từ --host, rồi biến RENDER_NODE_HOST, mặc định "mint" (bí danh ssh). Thư mục repo trên máy
phụ lấy từ RENDER_NODE_DIR (đường dẫn tương đối so với thư mục nhà, mặc định "vietneu-main/creator_v2").
File cùng kích thước thì bỏ qua (file nhỏ < 1 MB và voice.wav còn so sha256). KHÔNG chép: thư mục credentials, .env, token, khoá API. state.sqlite chỉ chép
bản chụp (backup API) đã xoá session_uri.

Tập file (xem docs/ops/render-node.md):
  full   : data/long/<topic>/, data/channel_titles/, html của topic, thư mục output/long/<topic>/ (img, depth, tts, bgm, broll
           được tham chiếu, timing/voice/data.js từng chương), bản chụp state.sqlite. Đủ cho html -> render -> final.
  render : chỉ phần cần cho `render` (html, data.js từng chương, broll/img/depth được tham chiếu, state.sqlite).
Không bao giờ chép: final.mp4, silent.mp4, draft*, qa_*.jpg, sheet_*, thumb t*.jpg (máy phụ tự dựng lại).
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import importlib.util
import io
import os
import re
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

SSH_OPTS = ["-o", "BatchMode=yes", "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=4", "-o", "ConnectTimeout=15"]

ROOT = Path(__file__).resolve().parents[2]
CODE_ROOT = ROOT   # nơi có motion/long (ROOT có thể bị --root đổi sang thư mục dữ liệu)
DEFAULT_HOST = os.environ.get("RENDER_NODE_HOST", "mint")
REMOTE_DIR = os.environ.get("RENDER_NODE_DIR", "vietneu-main/creator_v2")

# Không bao giờ chép sang máy phụ (kể cả khi lỡ nằm trong thư mục topic).
NEVER = ("*.env", ".env*", "*client_secret*", "*token*.json", "*token*.pickle", "rclone.conf", "*credentials*", "*.pem", "*.key.json")
# Sản phẩm của máy phụ, hoặc file xem thử: không đẩy sang. Dấu soát asset (qa_clips.ok, qa_imgs.ok + .sheet.json) PHẢI đi theo:
# đó là kết quả soát mắt đã làm trên máy chính, cổng render trên máy phụ đọc lại chúng.
SKIP_OD = ("final.mp4", "final.commit", "final.run.json", "final_av.mp4", "final*.tmp", "draft*", "qa_*.jpg", "sheet_*", "t[0-9]*.jpg",
           "t[0-9]*.thumb.json", "*.frozen_ok", "silent.mp4", "silent.key", "render.log", "ai_fallback_sheet.jpg",
           "__pycache__", ".*", "..*")
# Mẫu "t[0-9]*.jpg" chỉ là thumb ở gốc output/long/<topic>/; trong img/ nó là ảnh cảnh (key "t03" -> img/t03.jpg).
THUMB_ONLY = ("t[0-9]*.jpg", "t[0-9]*.thumb.json")
SMALL_FILE = 1_000_000   # dưới mức này so cả sha256 (dấu qa_*.ok, *.sheet.json, spec/ch json, html cùng kích thước nhưng khác nội dung)
ALWAYS_HASH = {"voice.wav"}   # thu lại giọng có thể ra đúng số byte cũ (John Gotti ch02, ch09, 25/12/2026)
DERIVED = ("mix.wav", "mixpad.wav", "music_level.wav", "sfx.wav", "voice_level.wav")   # `html`/`mix` dựng lại; 4 x 31 MB mỗi chương
MEDIA_RE = re.compile(r"assets/long/([^/\"']+)/([A-Za-z0-9_./ -]+)")


def rpath(rel: str) -> str:
    """output/long/... là liên kết trên máy phụ; tar không ghi xuyên liên kết, nên ghi thẳng vào thư mục đích."""
    return "motion/hf/assets/long/" + rel[len("output/long/"):] if rel.startswith("output/long/") else rel


def _match(name: str, pats) -> bool:
    return any(fnmatch.fnmatch(name, p) for p in pats)


def ssh(host: str, cmd: str, **kw):
    kw.setdefault("timeout", 600)
    if "input" not in kw:  # subprocess.run cấm đưa cả stdin lẫn input
        kw.setdefault("stdin", subprocess.DEVNULL)
    return subprocess.run(["ssh", *SSH_OPTS, host, cmd], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", **kw)


def remote_hashes(host: str, rels: list[str]) -> dict[str, str]:
    """sha256 của các file (đường dẫn tương đối REMOTE_DIR) trên máy phụ, một lần ssh, danh sách đi qua stdin."""
    if not rels:
        return {}
    r = ssh(host, f"cd {REMOTE_DIR} 2>/dev/null && xargs -d '\n' sha256sum 2>/dev/null", input=chr(10).join(rels) + chr(10))
    out = {}
    for line in r.stdout.splitlines():
        h, _, p = line.partition("  ")
        if len(h) == 64 and p:
            out[p] = h
    return out


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def stamp_assets(topic: str) -> set[str]:
    """Đường dẫn tương đối (so với output/long/<topic>) của ảnh và clip mà dấu soát băm: suy ra như img_sheet/clip_sheet."""
    data, out = ROOT / "data/long" / topic, ROOT / "output/long" / topic
    rels: set[str] = set()
    try:
        spec = importlib.util.spec_from_file_location("_sync_img_sheet", CODE_ROOT / "motion/long/img_sheet.py")
        sys.path.insert(0, str(CODE_ROOT / "motion/long")); sys.path.insert(0, str(CODE_ROOT))
        try:
            img_sheet = importlib.util.module_from_spec(spec); spec.loader.exec_module(img_sheet)
            clip_sheet_spec = importlib.util.spec_from_file_location("_sync_clip_sheet", CODE_ROOT / "motion/long/clip_sheet.py")
            clip_sheet = importlib.util.module_from_spec(clip_sheet_spec); clip_sheet_spec.loader.exec_module(clip_sheet)
        finally:
            sys.path[:2] = []
        for key in {u["key"] for u in img_sheet.image_uses(data)}:
            path = img_sheet._image_path(out, key)
            if path:
                rels.add(path.relative_to(out).as_posix())
        for vid in {u["id"] for u in clip_sheet.clip_uses(data)}:
            if (out / "broll" / f"{vid}.mp4").is_file():
                rels.add(f"broll/{vid}.mp4")
    except Exception as e:   # thiếu PIL/spec hỏng: ảnh vẫn được chép đủ qua img/, clip qua tham chiếu html
        print(f"  cảnh báo: không suy được tài sản dấu soát ({e})", file=sys.stderr)
    return rels


def remote_sizes(host: str, rels: list[str]) -> dict[str, int]:
    """Kích thước file đã có trên máy phụ (đường dẫn tương đối so với REMOTE_DIR)."""
    script = ("cd " + REMOTE_DIR + " 2>/dev/null || exit 0; for d in " + " ".join(f"'{r}'" for r in rels)
              + "; do [ -e \"$d\" ] && find \"$d\" -type f -printf '%p\\t%s\\n'; done")
    r = ssh(host, script)
    out = {}
    for line in r.stdout.splitlines():
        p, _, s = line.rpartition("\t")
        if s.isdigit():
            out[p] = int(s)
    return out


def referenced_media(topic: str) -> set[str] | None:
    """Đường dẫn assets/long/<topic>/... mà html và data.js của topic tham chiếu; None nếu chưa có html."""
    comp = sorted((ROOT / "motion/hf/compositions/long").glob(f"{topic}_*.html"))
    if not comp:
        return None
    od = ROOT / "output/long" / topic
    texts = [p.read_text(encoding="utf-8", errors="replace") for p in comp] + [
        p.read_text(encoding="utf-8", errors="replace") for p in sorted(od.glob("ch*/data.js"))]
    refs = set()
    for t in texts:
        for m in MEDIA_RE.finditer(t):
            if m.group(1) == topic:
                refs.add(m.group(2))
    return refs


def plan_files(topic: str, stage: str, all_broll: bool, derived: bool) -> list[tuple[Path, str]]:
    """Danh sách (đường dẫn máy chính, đường dẫn tương đối so với ROOT)."""
    od = ROOT / "output/long" / topic
    if not od.is_dir() or not (ROOT / "data/long" / topic / "spec.json").is_file():
        raise SystemExit(f"{topic}: thiếu data/long/{topic}/spec.json hoặc output/long/{topic}/")
    items: dict[str, Path] = {}

    def add(p: Path):
        rel = p.relative_to(ROOT).as_posix()
        if not _match(p.name, NEVER):
            items[rel] = p

    if stage == "full":
        for p in (ROOT / "data/long" / topic).rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts:
                add(p)
    for p in (ROOT / "data/channel_titles").glob("*.json"):
        add(p)
    for p in (ROOT / "motion/hf/compositions/long").glob(f"{topic}_*.html"):
        add(p)
    refs = None if all_broll else referenced_media(topic)
    for p in od.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(od).as_posix()
        top = rel.split("/")[0]
        name = p.name
        if _match(name, NEVER) or any(_match(part, ("__pycache__",)) for part in p.parts):
            continue
        if re.fullmatch(r"ch\d+", top) and "/" in rel:
            if name == "data.js" or (stage == "full" and name in ("timing.json", "voice.wav", "voice.stamp.json", "music_level.json")):
                add(p)
            elif stage == "full" and derived and name in DERIVED:
                add(p)
            continue
        if _match(name, SKIP_OD if "/" not in rel else tuple(x for x in SKIP_OD if x not in THUMB_ONLY)):
            continue
        if top in ("broll", "img", "depth") and refs is not None and "/" in rel:
            if rel not in refs and not rel.startswith("img/ai/") and top != "img":
                continue   # broll/depth: chỉ file được tham chiếu; img luôn chép đủ (nhỏ, và `html` tra theo spec)
        if stage == "render" and top not in ("broll", "img", "depth"):
            continue
        add(p)
    for rel in stamp_assets(topic):   # luôn đủ mọi tài sản mà dấu soát băm
        add(od / rel)
    return sorted(((p, rel) for rel, p in items.items()), key=lambda x: x[1])


def snapshot_state() -> Path:
    """Bản chụp state.sqlite bằng backup API (an toàn khi máy chính đang ghi), bỏ session_uri."""
    src = ROOT / "state.sqlite"
    tmp = Path(tempfile.mkdtemp()) / "state.sqlite"
    s = sqlite3.connect(f"file:{src.as_posix()}?mode=ro", uri=True)
    d = sqlite3.connect(tmp)
    s.backup(d)
    s.close()
    d.execute("UPDATE upload_log SET session_uri = NULL")
    d.commit()
    d.execute("VACUUM")
    d.close()
    return tmp


def push(host: str, files: list[tuple[Path, str]], dry: bool) -> None:
    sizes = remote_sizes(host, sorted({"/".join(rpath(r).split("/")[:5]) if r.count("/") > 1 else r for _, r in files})) if files else {}
    same = [(p, r) for p, r in files if sizes.get(rpath(r)) == p.stat().st_size]
    small = [(p, r) for p, r in same if p.stat().st_size < SMALL_FILE or p.name in ALWAYS_HASH]
    rh = remote_hashes(host, [rpath(r) for _, r in small])
    changed = {r for p, r in small if rh.get(rpath(r)) != _sha(p)}
    todo = [(p, r) for p, r in files if (p, r) not in same or r in changed]
    total = sum(p.stat().st_size for p, _ in todo)
    print(f"{len(files)} file, cần gửi {len(todo)} ({total / 1e6:.0f} MB), bỏ qua {len(files) - len(todo)} (cùng nội dung)", flush=True)
    if dry or not todo:
        return
    t0 = time.time()
    proc = subprocess.Popen(["ssh", *SSH_OPTS, host, f"mkdir -p {REMOTE_DIR} && tar -xf - -C {REMOTE_DIR}"], stdin=subprocess.PIPE)
    sent = 0
    with tarfile.open(fileobj=proc.stdin, mode="w|") as tf:
        for p, r in todo:
            tf.add(p, arcname=rpath(r), recursive=False)
            sent += p.stat().st_size
            if sent // 500_000_000 != (sent - p.stat().st_size) // 500_000_000:
                print(f"  ... {sent / 1e6:.0f}/{total / 1e6:.0f} MB, {time.time() - t0:.0f}s", flush=True)
    proc.stdin.close()
    if proc.wait(timeout=4 * 3600) != 0:
        raise SystemExit("tar/ssh lỗi khi gửi")
    print(f"đã gửi {total / 1e6:.0f} MB trong {time.time() - t0:.0f}s", flush=True)


def link_layout(host: str) -> None:
    """Trên máy phụ output/long là liên kết tới motion/hf/assets/long (như máy chính): composition nạp assets/long/<topic>/."""
    ssh(host, f"cd {REMOTE_DIR} && mkdir -p motion/hf/assets/long output && "
              "{ [ -e output/long ] || ln -s ../motion/hf/assets/long output/long; }")


# File lớn kéo về và file khoá nhỏ đi cùng nó: so khoá (không chỉ kích thước) để biết bản ở máy có cũ hơn node không (#983).
COMPANION = {"silent.mp4": "silent.key", "draft.mp4": "draft.key", "final.mp4": "final.run.json"}
PULL_PATTERNS = ("final.mp4", "final.run.json", "final.commit", "captions.vi.srt", "ch*/silent.mp4", "ch*/silent.key", "ch*/silent.frozen_ok", "ch*/draft*.mp4",
                 "qa_tech.json", "qa_tech_sheet.jpg")      # #979: báo cáo QA kỹ thuật của final đi cùng final (sha256 trong đó là của final ở node)


def _companion(rel: str) -> str | None:
    head, _, name = rel.rpartition("/")
    comp = COMPANION.get(name)
    return (f"{head}/{comp}" if head else comp) if comp else None


def key_compare(host: str, topic: str, entries: list[tuple[str, int]], od: Path) -> tuple[int, dict[str, str], int]:
    """So file khoá ở máy với file khoá ở node (không phụ thuộc hệ điều hành, khác `verify`). Chỉ đọc; một lần ssh.
    Trả (số cặp khoá trùng node, {file lớn: file khoá} lệch node, số cặp không so được vì node không trả hash).
    Cùng kích thước không có nghĩa là cùng nội dung: chương render lại ở node có thể ra file cùng cỡ."""
    remote = {rel for rel, _ in entries}
    pairs = {rel: c for rel, _ in entries if (c := _companion(rel)) and c in remote and (od / c).is_file()}
    if not pairs:
        return 0, {}, 0
    rh = remote_hashes(host, [f"output/long/{topic}/{c}" for c in sorted(set(pairs.values()))])
    got = {rel: c for rel, c in pairs.items() if rh.get(f"output/long/{topic}/{c}") is not None}
    drift = {rel: c for rel, c in got.items() if rh[f"output/long/{topic}/{c}"] != _sha(od / c)}
    return len(got) - len(drift), drift, len(pairs) - len(got)


def key_drift(host: str, topic: str, entries: list[tuple[str, int]], od: Path) -> dict[str, str]:
    return key_compare(host, topic, entries, od)[1]


def pull(host: str, topic: str, overwrite: bool) -> list[str]:
    """Kéo kết quả dựng từ node. Trả danh sách file lớn có khoá lệch với node (đã cảnh báo hoặc đã kéo lại nếu --overwrite)."""
    od = ROOT / "output/long" / topic
    r = ssh(host, f"cd {REMOTE_DIR}/output/long/{topic} && find . -type f \\( -name 'final.*' -o -name 'captions.vi.srt' -o -name 'qa_tech.json' -o -name 'qa_tech_sheet.jpg' -o -path './ch*/silent.*' -o -path './ch*/draft*.mp4' \\) "
                  "-printf '%P\\t%s\\n'")
    entries = []
    for line in r.stdout.splitlines():
        rel, _, size = line.rpartition("\t")
        if size.isdigit() and _match_pull(rel):
            entries.append((rel, int(size)))
    # File nhỏ dạng khoá/manifest (silent.key, *.json nhỏ) cùng kích thước vẫn có thể khác nội dung: so sha256, không so kích thước.
    cand = [rel for rel, size in entries if overwrite and _small_by_content(rel, size) and (od / rel).is_file()
            and (od / rel).stat().st_size == size]
    rh = remote_hashes(host, [f"output/long/{topic}/{rel}" for rel in cand])
    same = unknown = 0
    try:      # tính TRƯỚC vòng kéo: file khoá nhỏ cũng nằm trong danh sách và sẽ bị thay giữa chừng
        same, drift, unknown = key_compare(host, topic, entries, od)
    except (Exception, SystemExit) as e:      # noqa: BLE001  (không đọc được khoá ở node: giữ hành vi cũ)
        print(f"  cảnh báo: không so được khoá chương với node ({type(e).__name__}: {e})", file=sys.stderr)
        drift = {}
    for rel, size in entries:
        dst = od / rel
        if dst.exists():
            if not overwrite:
                if rel in drift:
                    print(f"  ! CẢNH BÁO {rel}: khoá {drift[rel]} ở máy khác khoá ở node (chương ở máy cũ hơn node, hoặc đã render lại ở máy); "
                          "thêm --overwrite để lấy bản của node")
                print(f"  bỏ qua {rel} (đã có, thêm --overwrite để thay)")
                continue
            if dst.stat().st_size == size and rel not in drift:
                remote = rh.get(f"output/long/{topic}/{rel}")
                if rel in cand and remote is not None and remote == _sha(dst):
                    print(f"  bỏ qua {rel} (cùng nội dung)")
                    continue
                if rel not in cand:
                    print(f"  bỏ qua {rel} (cùng kích thước)")
                    continue
                # cand mà thiếu/khác sha -> kéo lại
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(f".{dst.name}.pulling")
        t0 = time.time()
        with open(tmp, "wb") as f:
            rc = subprocess.run(["ssh", *SSH_OPTS, host, f"cat {REMOTE_DIR}/output/long/{topic}/{rel}"], stdout=f, stdin=subprocess.DEVNULL, timeout=4 * 3600).returncode
        if rc != 0 or tmp.stat().st_size != int(size):
            tmp.unlink(missing_ok=True)
            raise SystemExit(f"kéo {rel} lỗi")
        os.replace(tmp, dst)
        print(f"  đã kéo {rel} ({int(size) / 1e6:.0f} MB, {time.time() - t0:.0f}s)", flush=True)
    if same or drift or unknown:
        tail = ""
        if drift:
            tail = (f"; {len(drift)} lệch (đã kéo lại vì có --overwrite)" if overwrite
                    else f"; {len(drift)} lệch (cần --overwrite để lấy bản của node)")
        print(f"khoá chương so với node: {same} trùng{tail}" + (f"; {unknown} không so được" if unknown else ""))
    return sorted(drift)


def _verify_after_pull(topic: str) -> None:
    """Chỉ khi có `--pull --verify`: chạy `verify` (chỉ đọc) và in chương không KHỚP. Lỗi ở đây chỉ in cảnh báo.
    Mặc định TẮT: ở máy Windows, chương dựng ở node Linux luôn lệch khoá (engine CRLF/LF) nên sẽ báo động giả."""
    if ROOT != CODE_ROOT:
        print("  verify: bỏ qua (--root khác thư mục mã nguồn, render_key chỉ tính được trên repo này)")
        return
    try:
        sys.path[:0] = [str(CODE_ROOT / "motion/long"), str(CODE_ROOT)]
        import build_long
        import preflight
        rows = preflight.verify_rows(build_long, topic)
    except (Exception, SystemExit) as e:      # noqa: BLE001  (SystemExit từ import cũng không được làm hỏng lần kéo)
        print(f"  cảnh báo: không chạy được verify ({type(e).__name__}: {e}); chạy tay: python motion/long/build_long.py {topic} verify")
        return
    bad = [r for r in rows if r["status"] != "KHỚP"]
    print(f"verify: {len(rows) - len(bad)}/{len(rows)} chương KHỚP khoá hiện tại")
    for r in bad:
        print(f"  ! {r['chapter']} {r['status']}: {r['reason']}")
    if any(r["status"] == "CŨ" and r["reason"].startswith("khoá lệch") for r in rows):
        print(f"  ghi chú: {preflight.ENGINE_NOTE}.")


def _small_by_content(rel: str, size: int) -> bool:
    """File so bằng nội dung (hash) thay vì kích thước: khoá, json và phụ đề nhỏ. Phụ đề thu giọng lại chỉ đổi mốc giờ
    nên cỡ file y nguyên (24/12/2026: phụ đề cũ suýt đi theo bản dựng mới)."""
    return rel.endswith(".key") or (rel.endswith((".json", ".srt")) and size < SMALL_FILE)


def _match_pull(rel: str) -> bool:
    return any(fnmatch.fnmatch(rel, p) for p in PULL_PATTERNS)


def check_plan_fields(topic: str, skip_reason: str | None = None) -> None:
    """Cùng cổng #672 như `build_long.py render`: Long mới thiếu trường plan.md thì dừng (mã thoát khác 0) thay vì lộ lỗi muộn trên máy phụ."""
    sys.path.insert(0, str(ROOT / "motion/long"))
    import plan_fields
    if skip_reason is not None and not skip_reason.strip():
        raise SystemExit('--skip-plan-fields cần lý do: --skip-plan-fields "<lý do>"')
    plan_fields.gate(topic, ROOT, skip_reason.strip() if skip_reason else None)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("topic")
    ap.add_argument("--host", default=DEFAULT_HOST)
    ap.add_argument("--stage", choices=("full", "render"), default="full")
    ap.add_argument("--all-broll", action="store_true", help="chép cả broll không được html tham chiếu")
    ap.add_argument("--derived", action="store_true", help="chép cả mix/sfx/music_level wav của chương (máy phụ tự dựng lại được)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--pull", action="store_true", help="kéo final.mp4, captions.vi.srt, báo cáo qa_tech và mp4 chương từ máy phụ về output/long/<topic>/")
    ap.add_argument("--verify", action="store_true", help="với --pull: sau khi kéo chạy verify (chỉ đọc) ở máy này; chỉ đúng nếu máy này là máy đã dựng")
    ap.add_argument("--overwrite", action="store_true", help="với --pull: thay file cục bộ khác kích thước")
    ap.add_argument("--skip-plan-fields", metavar="LÝ DO", help="bỏ qua cổng 5 trường plan.md (#672), như build_long.py render")
    ap.add_argument("--root", help="thư mục creator_v2 chứa data/ và output/ (mặc định: thư mục chứa script)")
    a = ap.parse_args()
    global ROOT
    if a.root:
        ROOT = Path(a.root).resolve()
    if a.pull:
        pull(a.host, a.topic, a.overwrite)
        if a.verify:
            _verify_after_pull(a.topic)
        return
    if not a.dry_run:
        check_plan_fields(a.topic, a.skip_plan_fields)     # thất bại sớm ở máy chính, trước mọi lần chép
    files = plan_files(a.topic, a.stage, a.all_broll, a.derived)
    link_layout(a.host)
    if not a.dry_run:
        snap = snapshot_state()
        files.append((snap, "state.sqlite"))
    push(a.host, [(p, r) for p, r in files], a.dry_run)
    if not a.dry_run:
        # state.sqlite luôn gửi lại (bản chụp mới, kích thước có thể trùng): ghi đè bằng tar riêng.
        proc = subprocess.Popen(["ssh", *SSH_OPTS, a.host, f"tar -xf - -C {REMOTE_DIR}"], stdin=subprocess.PIPE)
        with tarfile.open(fileobj=proc.stdin, mode="w|") as tf:
            tf.add(snap, arcname="state.sqlite")
        proc.stdin.close()
        proc.wait(timeout=4 * 3600)


if __name__ == "__main__":
    main()
