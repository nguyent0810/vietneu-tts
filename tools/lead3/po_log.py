#!/usr/bin/env python3
"""Sổ nguyên văn lời PO (chủ kênh) cho Lead vietneu-tts.

Quét transcript phiên Claude Code của project, chỉ lấy tin do NGƯỜI gõ (origin.kind == "human"),
đổi giờ sang VN (+07:00), ghi nối vào memory/po_log/YYYY-MM.md. Chạy tăng dần theo byte offset
(state trong po_log/.state.json), nên chạy lại rất nhanh. Chỉ đọc file cục bộ, không gọi mạng.

  python3 po_log.py update             # cập nhật sổ
  python3 po_log.py search "06h" [-n 20]   # tìm (không dấu cũng khớp)
  python3 po_log.py recent [--days 3]   # lời PO mấy ngày gần nhất
  python3 po_log.py add "nguyên văn"     # ghi tay khi cần (tin chen giữa lượt nay tự vào sổ)
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import glob
import json
import os
import re
import sys
import unicodedata

try:
    import fcntl
except ImportError:                                          # Windows: không khoá
    fcntl = None



def _utf8(s: str) -> str:
    """Chữ lấy từ hệ thống (đường dẫn, đối số lệnh): Linux với LC_ALL=C trả mỗi byte của chữ có dấu thành một ký tự, ghép lại."""
    return s.encode("utf-8", "surrogateescape").decode("utf-8", "replace")


def project_dir(cwd: str | None = None) -> str:
    """Thư mục dự án của Claude Code (chứa transcript *.jsonl và memory/). LEAD_PROJECT_DIR ghi đè. Không thì đặt tên như Claude Code:
    đường dẫn làm việc, mọi ký tự ngoài chữ và số thành "-"; đang ở thư mục con thì dò ngược lên thư mục cha đã có dự án,
    nhưng không lấy thư mục nhà hay cao hơn: phiên từng mở ở đó là việc khác, ghi vào là lạc sổ."""
    if env := os.environ.get("LEAD_PROJECT_DIR"):
        return os.path.expanduser(env)
    base = os.path.join(os.path.expanduser(os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude"), "projects")
    here = os.path.abspath(cwd or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    slug = lambda p: os.path.join(base, re.sub(r"[^A-Za-z0-9]", "-", _utf8(p)))  # noqa: E731
    home, p = os.path.abspath(os.path.expanduser("~")), here
    while True:
        if os.path.isdir(slug(p)):
            return slug(p)
        p, prev = os.path.dirname(p), p
        if p == prev or home == p or home.startswith(p.rstrip(os.sep) + os.sep):
            return slug(here)


PROJ = project_dir()
OUT = os.path.join(PROJ, "memory", "po_log")
STATE = os.path.join(OUT, ".state.json")
VN = dt.timezone(dt.timedelta(hours=7))
MAX_CHARS = 2000
_REMINDER = re.compile(r"<system-reminder[^>]*>.*?</system-reminder[^>]*>", re.S)
_TAGS = re.compile(r"</?(pasted_content|command-name|command-message|command-args)[^>]*>")


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower()).replace("đ", "d")
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _text(content) -> str:
    if isinstance(content, list):
        content = "\n".join(str(b.get("text") or "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    if not isinstance(content, str):
        return ""
    t = _TAGS.sub("", _REMINDER.sub("", content)).strip()
    if len(t) > MAX_CHARS:
        t = t[:MAX_CHARS] + f" …[cắt, dài {len(t)} ký tự]"
    return t


def _dict(x) -> dict:
    return x if isinstance(x, dict) else {}


def _when(*stamps) -> dt.datetime | None:
    for s in stamps:
        try:
            t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
            return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).astimezone(VN)
        except (AttributeError, ValueError):
            continue
    return None


def _human(o) -> tuple[object, object] | None:
    """(nội dung, giờ) nếu dòng transcript là tin do người gõ, kể cả tin nhắn chen giữa lượt."""
    o = _dict(o)
    if o.get("isSidechain"):
        return None
    q = _dict(o.get("attachment"))
    if o.get("type") == "attachment" and q.get("type") == "queued_command" and _dict(q.get("origin")).get("kind") == "human":
        return q.get("prompt"), q.get("timestamp") or o.get("timestamp")
    if o.get("type") == "user" and _dict(o.get("origin")).get("kind") == "human":
        return _dict(o.get("message")).get("content"), o.get("timestamp")
    return None


def _read_new(f: str, off: int) -> tuple[list[tuple[dt.datetime, str]], int]:
    """(tin mới từ byte `off`, chỗ đọc tiếp). Dòng cuối đang được ghi dở thì dừng TRƯỚC nó, lượt sau đọc lại trọn dòng."""
    out, last = [], None
    with open(f, "rb") as fh:
        fh.seek(off)
        for raw in fh:
            whole, o = raw.endswith(b"\n"), None
            if not whole or b'"human"' in raw:
                try:
                    o = json.loads(raw)
                except ValueError:
                    if not whole:
                        break
            off += len(raw)
            if not (got := _human(o)) or not (txt := _text(got[0])):
                continue
            last = _when(got[1]) or last or dt.datetime.now(VN)      # thiếu giờ vẫn ghi: thà giờ gần đúng còn hơn mất lời
            out.append((last, txt))
    return out, off


def _entry(ts: dt.datetime, sid: str, text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")       # `\r` đọc lại thành xuống dòng: không thụt lề là vỡ mục
    return f"- {ts:%Y-%m-%d %a %H:%M} [{sid}] " + text.replace("\n", "\n    ") + "\n"


@contextlib.contextmanager
def _own():
    """Hook và lệnh tay chạy cùng lúc thì lần lượt: không ai ghi đè sổ hay chỗ đọc của ai."""
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, ".lock"), "a", encoding="utf-8") as lk:
        if fcntl:
            fcntl.flock(lk, fcntl.LOCK_EX)
        yield


def _no_project() -> bool:
    if os.path.isdir(PROJ):
        return False
    print(f"po_log: không thấy thư mục dự án {os.path.basename(PROJ)}; đặt LEAD_PROJECT_DIR")
    return True


def _append(ts: dt.datetime, entry: str) -> None:
    with open(os.path.join(OUT, ts.strftime("%Y-%m") + ".md"), "a", encoding="utf-8", errors="replace") as out:
        out.write(entry)


def update() -> int:
    if _no_project():
        return 1
    with _own():
        try:
            with open(STATE, encoding="utf-8") as fh:
                state = _dict(json.load(fh))
        except (OSError, ValueError):
            state = {}                                       # hỏng hay mất: đọc lại từ đầu, tin đã có trong sổ thì bỏ qua ở dưới
        new = []
        for f in sorted(glob.glob(os.path.join(PROJ, "*.jsonl"))):
            off = state.get(f)
            try:
                if not isinstance(off, int) or not 0 <= off <= os.path.getsize(f):
                    off = 0
                got, state[f] = _read_new(f, off)
            except OSError:
                continue
            new += [(ts, os.path.basename(f)[:8], txt) for ts, txt in got]
        new.sort()
        have = set(_lines()) if new else set()
        n = 0
        for ts, sid, txt in new:
            entry = _entry(ts, sid, txt).encode("utf-8", "replace").decode("utf-8")
            if entry not in have:
                _append(ts, entry)
                n += 1
        tmp = STATE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(state, fh, indent=0)
        os.replace(tmp, STATE)
    print(f"po_log: +{n} tin")
    return 0


def add(text: str) -> int:
    if _no_project():
        return 1
    ts = dt.datetime.now(VN)
    with _own():
        _append(ts, _entry(ts, "chen", text.strip()))
    print("po_log: đã ghi 1 tin chen")
    return 0


def _lines():
    for p in sorted(glob.glob(os.path.join(OUT, "*.md"))):
        buf = []
        with open(p, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if line.startswith("- ") and buf:
                    yield "".join(buf)
                    buf = []
                buf.append(line)
        if buf:
            yield "".join(buf)


def search(q: str, n: int) -> int:
    fq = _fold(q)
    hits = [e for e in _lines() if fq in _fold(e)]
    show = hits[-n:] if n > 0 else []
    for e in show:
        print(e, end="")
    print(f"({len(hits)} kết quả, in {len(show)} gần nhất)")
    return 0


def recent(days: int) -> int:
    cut = (dt.datetime.now(VN) - dt.timedelta(days=days)).strftime("%Y-%m-%d")
    for e in _lines():
        if e[2:12] >= cut:
            print(e, end="")
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("update")
    s = sp.add_parser("search"); s.add_argument("q"); s.add_argument("-n", type=int, default=20)
    r = sp.add_parser("recent"); r.add_argument("--days", type=int, default=3)
    ad = sp.add_parser("add"); ad.add_argument("text")
    a = ap.parse_args([_utf8(x) for x in sys.argv[1:]])
    if a.cmd == "update":
        return update()
    if a.cmd == "add":
        return add(a.text)
    if a.cmd == "search":
        return search(a.q, a.n)
    return recent(a.days)


if __name__ == "__main__":
    sys.exit(main())
