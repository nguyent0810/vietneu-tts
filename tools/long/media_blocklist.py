"""Thư viện chặn nguồn cộng đồng (PO 02/12): vòng học thay cho giữ bài chờ duyệt.

QA/Lead thấy một asset cộng đồng xấu (Pexels ra cờ quốc gia, điếu thuốc, phố hiện đại trong truyện cổ, chữ giả) thì THÊM mẫu
vào `library/media_blocklist.json` để nó không quay lại:

    .venv/bin/python tools/long/media_plan.py blocklist add <all|fs|bud|bud_ancient> "<cụm truy vấn | id>" --why "..." [--kind query|id|caption]
    .venv/bin/python tools/long/media_plan.py blocklist list

Kind: `query` (cụm có trong truy vấn -> bỏ truy vấn), `id` (`pexels:123`, `commons:File:X.jpg`, `aic:42`... -> không dùng lại),
`caption` (từ có trong alt/tiêu đề/tag kết quả -> bỏ kết quả). Scope: `all`, kênh (`fs`, `bud`) hoặc thế giới (`bud_ancient`;
thế giới cổ cũng nhận luật của `bud`). Đọc bởi long_media_mix (truy vấn Pexels), pexels_long (id + alt), media_plan (công cộng/pdvideo).
Chỉ stdlib; `MEDIA_BLOCKLIST=<file>` đổi chỗ (test).
"""
from __future__ import annotations

import json
import os
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KINDS = ("query", "id", "caption")
_CACHE: dict = {}


def path() -> Path:
    env = os.environ.get("MEDIA_BLOCKLIST")
    if env:
        return Path(env)
    from tools.long import rebalance_config as C
    return ROOT / C.BLOCKLIST_FILE


def load() -> list[dict]:
    p = path()
    try:
        key = (str(p), p.stat().st_mtime_ns)
    except OSError:
        return []
    if key not in _CACHE:
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            data = {}
        _CACHE.clear()
        _CACHE[key] = [e for e in (data.get("entries") or []) if isinstance(e, dict) and e.get("value")]
    return _CACHE[key]


def scopes(channel: str | None, world: str | None = None) -> set[str]:
    ch = str(channel or "").lower()
    out = {"all", ch}
    if world:
        out.add(str(world).lower())
    if ch == "bud_ancient":
        out.add("bud")
    return out


def _entries(kind: str, channel, world=None) -> list[dict]:
    sc = scopes(channel, world)
    return [e for e in load() if e.get("kind", "query") == kind and str(e.get("scope", "all")).lower() in sc]


def _has(text: str, term: str) -> bool:
    t = term.lower()
    if any(ord(ch) > 127 for ch in t) and not re.search(r"\s", t) and re.search(r"[\u3000-\u9fff\uf900-\ufaff]", t):
        return t in text.lower()   # chữ Nhật/Hán: không có ranh giới \w -> so chuỗi con
    return bool(re.search(rf"(?<![\w]){re.escape(t)}(?![\w])", text.lower()))


def query_blocked(query, channel, world=None) -> str | None:
    """Lý do nếu truy vấn chứa cụm bị cấm trong scope; không thì None."""
    q = str(query or "")
    return next((e.get("why") or e["value"] for e in _entries("query", channel, world) if q and _has(q, e["value"])), None)


def _norm_caption(text) -> str:
    """`-_./:` -> khoảng trắng, gộp khoảng trắng (Commons `File:Vietnam_flag_1900.jpg`, slug Pexels `man-smoking-...`).
    Áp cho CẢ chú thích lẫn mục chặn, để mục có dấu (`Non-Buddhists`) vẫn khớp."""
    return re.sub(r"\s+", " ", re.sub(r"[-_./:]+", " ", str(text or ""))).strip()


def caption_blocked(text, channel, world=None) -> str | None:
    t = _norm_caption(text)
    # #806: mục chỉ gồm dấu `-_./:` chuẩn hoá thành rỗng và sẽ khớp mọi chú thích -> bỏ qua.
    return next((e.get("why") or e["value"] for e in _entries("caption", channel, world)
                 if t and _norm_caption(e["value"]) and _has(t, _norm_caption(e["value"]))), None)


def ids(channel, world=None) -> set[str]:
    """Id bị cấm (dạng `pexels:123`); kèm bản trần `123` cho Pexels để so với avoid_ids của pexels_long."""
    out = set()
    for e in _entries("id", channel, world):
        v = str(e["value"])
        out.add(v)
        if v.startswith("pexels:"):
            out.add(v.split(":", 1)[1])
    return out


def add(scope: str, value: str, why: str, kind: str | None = None) -> dict:
    if kind is None:
        kind = "id" if re.match(r"^(pexels|commons|aic|met|cma|ia|nasa|openverse|si|jps|rijks|ov|wellcome|europeana|artic|pixabay|coverr|dpla|loc|archive):", value) else "query"
    if kind not in KINDS:
        raise ValueError(f"kind phải là {KINDS}")
    p = path()
    data = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {"entries": []}
    entry = {"scope": scope.lower(), "kind": kind, "value": value, "why": why, "added": date.today().isoformat()}
    if not any((e.get("scope"), e.get("kind"), e.get("value")) == (entry["scope"], kind, value) for e in data["entries"]):
        data["entries"].append(entry)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    _CACHE.clear()
    return entry


def cli(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="media_plan.py blocklist", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add"); a.add_argument("scope"); a.add_argument("value"); a.add_argument("--why", required=True)
    a.add_argument("--kind", choices=KINDS)
    sub.add_parser("list")
    args = ap.parse_args(argv)
    if args.cmd == "add":
        e = add(args.scope, args.value, args.why, args.kind)
        print(f"chặn [{e['scope']}/{e['kind']}] {e['value']!r}: {e['why']} -> {path()}")
        return 0
    for e in load():
        print(f"{e.get('scope', 'all'):12s} {e.get('kind', 'query'):8s} {e['value']!r:40s} {e.get('why', '')}")
    return 0
