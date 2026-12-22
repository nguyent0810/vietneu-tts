"""Bảng trạng thái cho Lead: mỗi Long chưa đăng đang ở bước nào, job đang chạy, lịch đã hẹn. CHỈ ĐỌC, < 5 giây.

    python tools/lead/state.py [--channel MIM|CK|CL] [--json] [--all] [--days 21] [--root <creator_v2>] [--db state.sqlite]

Nguồn: data/long/<topic>/ + output/long/<topic>/ + bảng upload_log trong state.sqlite (mở chỉ đọc) + `tools/runners/jobs.py
status --json`. Kênh suy từ tiền tố topic (cl- / mim- / ck-). Topic đã có dòng upload_log `done` với publish_at đã qua thì
coi là đã đăng và không hiện. Mặc định chỉ hiện topic có file đổi trong --days ngày gần đây (--all để hiện hết).

Bước (cao nhất mà file chứng minh được), theo thứ tự:
  plan (plan.md) > factcheck (factcheck.md / prose.md) > script (script.md) > director (director.md) > scenes (chNN.json có cảnh)
  > voice (mọi chương có voice.wav + timing.json, đúng dấu build_long đã TTS) > html (motion/hf/compositions/long/<topic>_*.html)
  > render (mọi chương có silent.mp4)
  > final (final.mp4) > approved (spec.approved) > scheduled (publish_at tương lai).
Cột "chi tiết" cho tiến độ dở dang của bước kế (vd. voice 3/7). Mặc định CHỈ xem silent.mp4 có tồn tại: lệnh này chạy đầu
mỗi phiên nên không nạp build_long, không đọc file lớn. Cờ `--key-check` (tuỳ chọn, chậm hơn: nạp build_long, render_key đọc
voice/ảnh/clip) so thêm silent.key với render_key hiện tại: chương CŨ (khoá lệch hoặc thiếu silent.key) không tính là đã dựng,
chi tiết ghi "render cũ N". Chương không tính được khoá (thiếu file đầu vào) vẫn tính là đã dựng.
Trường JSON `render_stale` luôn có (rỗng khi không bật).
Hai dòng cuối (#973, mỗi số đo bọc riêng, không tính được thì in "không đo được"): "Long đã đăng chưa có nội dung trong git"
(upload_log done mà data/long/<topic>/script.md không nằm trong `git ls-files`) và "file sổ lệch so với git" (đếm dòng
`git status --porcelain` của data/ab_log.json, data/variety/*.json, data/playlists.json). JSON thêm khoá `content_in_git`.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHANNELS = ("CL", "MIM", "CK")
STAGES = ["plan", "factcheck", "script", "director", "scenes", "voice", "html", "render", "final", "approved", "scheduled"]
PREFIX = {"cl-": "CL", "mim-": "MIM", "ck-": "CK"}


def channel_of(topic: str) -> str | None:
    for p, ch in PREFIX.items():
        if topic.startswith(p):
            return ch
    return None


def _json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def parse_ts(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d.astimezone(timezone.utc)


def load_uploads(db: Path) -> dict[tuple[str, str], str | None]:
    """{(kênh, topic): publish_at} của dòng upload_log state='done' cho Long (slug long-<topic>). Mở chỉ đọc."""
    out: dict[tuple[str, str], str | None] = {}
    if not db.is_file():
        return out
    try:
        c = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=2)
        try:
            for ch, slug, at in c.execute("SELECT channel, slug, publish_at FROM upload_log WHERE state = 'done' AND slug LIKE 'long-%'"):
                out[(ch, slug[5:])] = at
        finally:
            c.close()
    except sqlite3.Error:
        pass
    return out


_VERIFY = {}


def keyed_chapters(topic: str, root: Path, names: list[str]) -> set[str] | None:
    """Tập chương KHÔNG bị `verify` xếp CŨ (khớp, hoặc không kiểm được vì thiếu file đầu vào: không biết thì không hạ bậc).
    Cùng hàm `verify_rows` của build_long, không kiểm độ dài video cho nhanh. Chỉ dùng khi có `--key-check`.
    None = không tính được -> người gọi rơi về cách cũ. Chỉ tính trên repo chứa script này, và nạp build_long một lần."""
    try:
        if root.resolve() != ROOT.resolve():
            return None
        if "m" not in _VERIFY:
            sys.path[:0] = [str(ROOT / "motion/long"), str(ROOT)]
            import build_long
            import preflight
            _VERIFY["m"] = (build_long, preflight)
        build_long, preflight = _VERIFY["m"]
        rows = preflight.verify_rows(build_long, topic, names, check_duration=False)
        return {r["chapter"] for r in rows if r["status"] != "CŨ"}
    except (Exception, SystemExit):      # noqa: BLE001  (không để lệnh nhanh này văng lỗi)
        _VERIFY.setdefault("m", None)
        return None


def topic_state(topic: str, root: Path, uploads: dict | None = None, now: datetime | None = None, keyed=None) -> dict:
    """Bước hiện tại của một topic suy từ file. uploads = load_uploads(). keyed(topic, root, names) -> tập chương khớp khoá, hoặc None."""
    now = now or datetime.now(timezone.utc)
    d, o = root / "data/long" / topic, root / "output/long" / topic
    chs = sorted(d.glob("ch[0-9][0-9].json")) if d.is_dir() else []
    names = [c.stem for c in chs]
    scened = [n for n, c in zip(names, chs) if (_json(c) or {}).get("scenes")]
    voiced = [n for n in names if (o / n / "voice.wav").is_file() and (o / n / "timing.json").is_file()]
    rendered = [n for n in names if (o / n / "silent.mp4").is_file()]
    stale = []
    if keyed and rendered:
        ok = keyed(topic, root, rendered)
        if ok is not None:      # khoá lệch/thiếu: chương có video nhưng là bản cũ, không tính là đã dựng
            stale = [n for n in rendered if n not in ok]
            rendered = [n for n in rendered if n in ok]
    spec = _json(d / "spec.json") or {}
    pub = _json(o / "pub" / "result.json") or {}
    ch = channel_of(topic) or "?"
    up_at = (uploads or {}).get((ch, topic))
    publish_at = up_at or pub.get("publish_at") or spec.get("publish_at")
    pdt = parse_ts(publish_at)
    uploaded = bool(uploads and (ch, topic) in uploads) or bool(pub.get("video_id"))
    ev = {
        "plan": (d / "plan.md").is_file(),
        "factcheck": (d / "factcheck.md").is_file() or (d / "prose.md").is_file(),
        "script": (d / "script.md").is_file(),
        "director": (d / "director.md").is_file(),
        "scenes": bool(names) and len(scened) == len(names),
        "voice": bool(names) and len(voiced) == len(names),
        "html": any((root / "motion/hf/compositions/long").glob(f"{topic}_*.html")),
        "render": bool(names) and len(rendered) == len(names),
        "final": (o / "final.mp4").is_file(),
        "approved": bool(spec.get("approved")),
        "scheduled": bool(uploaded and pdt and pdt > now),
    }
    reached = [s for s in STAGES if ev[s]]
    stage = reached[-1] if reached else "none"
    nxt = next((s for s in STAGES if not ev[s] and STAGES.index(s) > (STAGES.index(stage) if reached else -1)), None)
    parts = []
    for key, got in (("scenes", len(scened)), ("voice", len(voiced)), ("render", len(rendered))):
        if names and got < len(names) and (key == nxt or got > 0):
            parts.append(f"{key} {got}/{len(names)}")
    if reached:   # bước production bị bỏ qua dù bước cao hơn đã có (vd. đã duyệt mà chưa render đủ)
        gap = [x for x in ("scenes", "voice", "html", "render", "final") if not ev[x] and STAGES.index(x) < STAGES.index(stage)
               and not any(p.startswith(x) for p in parts)]
        if gap:
            parts.append("thiếu " + "/".join(gap))
    if stale:
        parts.append(f"render cũ {len(stale)} ({', '.join(stale[:4])}{'...' if len(stale) > 4 else ''})")
    detail = ", ".join(parts)
    published = bool(uploaded and pdt and pdt <= now)
    return {"topic": topic, "channel": ch, "stage": stage, "next": nxt, "detail": detail, "publish_at": publish_at,
            "uploaded": uploaded, "published": published, "chapters": len(names), "render_stale": stale}


def newest_mtime(topic: str, root: Path) -> float:
    """mtime mới nhất của file ngay trong thư mục topic và trong từng chNN (không quét sâu: nhanh)."""
    best = 0.0
    for base in (root / "data/long" / topic, root / "output/long" / topic):
        try:
            for p in base.iterdir():
                best = max(best, p.stat().st_mtime)
                if p.is_dir() and re.fullmatch(r"ch\d+", p.name):
                    for q in p.iterdir():
                        best = max(best, q.stat().st_mtime)
        except OSError:
            continue
    return best


def collect(root: Path, db: Path, channel: str | None = None, show_all: bool = False, days: float = 21,
            now: datetime | None = None, keyed=None) -> dict:
    uploads = load_uploads(db)
    base = root / "data/long"
    tops = sorted(p.name for p in base.iterdir() if p.is_dir() and not p.name.startswith("_")) if base.is_dir() else []
    rows, hidden_old, hidden_pub = [], 0, 0
    cutoff = time.time() - days * 86400
    for t in tops:
        ch = channel_of(t)
        if ch is None or (channel and ch != channel.upper()):
            continue
        if not show_all and newest_mtime(t, root) < cutoff:
            hidden_old += 1
            continue
        r = topic_state(t, root, uploads, now)
        if r["published"]:
            hidden_pub += 1
            continue
        if keyed:      # chỉ topic chưa đăng mới tốn công tính khoá chương
            r = topic_state(t, root, uploads, now, keyed)
        rows.append(r)
    sched = sorted((r for r in rows if r["stage"] == "scheduled"), key=lambda r: r["publish_at"] or "")
    return {"rows": rows, "scheduled": sched, "hidden_old": hidden_old, "hidden_published": hidden_pub}


def read_jobs(root: Path, hours: float = 24, timeout: float = 4.0) -> list[dict] | None:
    """Gọi `jobs.py status --json`. None = không đọc được (không bịa)."""
    script = root / "tools/runners/jobs.py"
    if not script.is_file():
        script = Path(__file__).resolve().parents[1] / "runners/jobs.py"
    try:
        r = subprocess.run([sys.executable, str(script), "status", "--json", "--hours", str(hours)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return json.loads(r.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def _git(args: list[str], root: Path, timeout: float = 5.0) -> str:
    # GIT_OPTIONAL_LOCKS=0: `git status` không ghi lại index, không tranh khoá với lệnh git khác đang chạy ở checkout này
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, stdin=subprocess.DEVNULL, check=True, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})
    return r.stdout


def measure_unversioned_longs(root: Path, uploads: dict, run=_git) -> int | None:
    """Số Long đã đăng (upload_log done) mà data/long/<topic>/script.md không nằm trong git. None = không đo được."""
    try:
        tracked = set(run(["ls-files", "data/long"], root).splitlines())
        return sum(1 for (_ch, t) in uploads if f"data/long/{t}/script.md" not in tracked)
    except Exception:  # noqa: BLE001
        return None


def measure_ledger_drift(root: Path, run=_git) -> int | None:
    """Số file sổ đang chạy khác bản trong git (git status --porcelain). None = không đo được."""
    try:
        paths = ["data/ab_log.json", "data/variety", "data/playlists.json"]
        out = run(["status", "--porcelain", "--", *paths], root)
        return len([ln for ln in out.splitlines() if ln.strip()])
    except Exception:  # noqa: BLE001
        return None


def content_lines(uploads: dict, root: Path, run=_git) -> tuple[list[str], dict]:
    n = measure_unversioned_longs(root, uploads, run)
    m = measure_ledger_drift(root, run)
    lines = ["", "== Nội dung và sổ so với git ==",
             f"  Long đã đăng chưa có nội dung trong git: {'không đo được' if n is None else n}",
             f"  file sổ lệch so với git: {'không đo được' if m is None else m}"]
    return lines, {"unversioned_longs": n, "ledger_drift": m}


def render_text(data: dict, jobs: list[dict] | None) -> str:
    out = []
    for ch in CHANNELS:
        rs = [r for r in data["rows"] if r["channel"] == ch]
        if not rs:
            continue
        out.append(f"== {ch} ({len(rs)} Long chưa đăng) ==")
        for r in sorted(rs, key=lambda r: (STAGES.index(r["stage"]) if r["stage"] in STAGES else -1, r["topic"])):
            extra = f" [{r['detail']}]" if r["detail"] else ""
            nxt = f" -> {r['next']}" if r["next"] else ""
            at = f" hẹn {r['publish_at']}" if r["stage"] == "scheduled" else ""
            out.append(f"  {r['topic']:<48} {r['stage']:<10}{extra}{nxt}{at}")
    if not data["rows"]:
        out.append("(không có Long chưa đăng trong cửa sổ này)")
    out.append("")
    out.append("== Lịch đã hẹn ==")
    out += [f"  {r['publish_at']}  {r['channel']:<3} {r['topic']}" for r in data["scheduled"]] or ["  (chưa có)"]
    out.append("")
    out.append("== Job ==")
    if jobs is None:
        out.append("  (không đọc được tools/runners/jobs.py status)")
    else:
        live = [j for j in jobs if j.get("state") in ("RUNNING", "WAITING")]
        fails = [j for j in jobs if j.get("state") in ("FAIL", "DEAD")][-3:]
        for j in live + fails:
            err = f" :: {j['error'][:120]}" if j.get("error") else ""
            out.append(f"  {j['state']:<8} {j.get('at', ''):<6} {j['name']}  [{j.get('step_no')}/{j.get('steps')}] {str(j.get('step') or '')[:80]}{err}")
        if not live and not fails:
            out.append("  (không có job chạy hay lỗi)")
    note = []
    if data["hidden_old"]:
        note.append(f"ẩn {data['hidden_old']} topic không đổi gần đây (--all để hiện)")
    if data["hidden_published"]:
        note.append(f"ẩn {data['hidden_published']} topic đã đăng")
    if note:
        out += ["", "(" + "; ".join(note) + ")"]
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--channel", choices=[*CHANNELS, *[c.lower() for c in CHANNELS]])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--days", type=float, default=21)
    ap.add_argument("--root", default=str(ROOT), help="thư mục creator_v2 (mặc định: nơi chứa script)")
    ap.add_argument("--db", help="state.sqlite (mặc định <root>/state.sqlite)")
    ap.add_argument("--no-jobs", action="store_true")
    ap.add_argument("--key-check", action="store_true", help="so silent.key với render_key (chậm: nạp build_long; chỉ đúng ở máy đã dựng chương)")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    data = collect(root, Path(a.db) if a.db else root / "state.sqlite", a.channel, a.all, a.days,
                   keyed=keyed_chapters if a.key_check else None)
    jobs = None if a.no_jobs else read_jobs(root)
    try:
        c_lines, c_json = content_lines(load_uploads(Path(a.db) if a.db else root / "state.sqlite"), root)
    except Exception:  # noqa: BLE001
        c_lines, c_json = ["", "== Nội dung và sổ so với git ==", "  không đo được"], {"unversioned_longs": None, "ledger_drift": None}
    if a.json:
        print(json.dumps({**data, "jobs": jobs, "content_in_git": c_json}, ensure_ascii=False, indent=1))
    else:
        print(render_text(data, jobs))
        print("\n".join(c_lines))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
