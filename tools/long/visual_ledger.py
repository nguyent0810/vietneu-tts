"""Sổ cái hình giữa các video (PR6), theo mẫu sổ nhạc `hf_music`: `output/cl_staging/long/visual_ledger.json` (gitignored).

Ghi một bản ghi khi `tools/long/qa_gate.py <id> --approve` (chỉ plan có shotlist): chữ ký cảnh mở, world, Pexels đã dùng
(query + id nếu có), biểu tượng SYMBOL, mô-típ, kiểu thẻ chương, loại cảnh dữ liệu, kênh, ngày. `shotlist build` đọc 8 bản
gần nhất cùng kênh (`avoid`) để cảnh báo cảnh mở trùng, xoay mô-típ và né query Pexels đã dùng (mix).

03/12: thêm `community_refs` (id chuẩn mọi asset cộng đồng: `si:…`, `commons:File:…`, `ov:…`, `europeana:…`, `pdvideo`,
`<nhà stock>:<id>`); `media_plan fill --online` né asset đã dùng trong `RC.COMMUNITY_REUSE_WINDOW` (40) tập cùng kênh.
Bản ghi cũ không có khoá này = không có gì để né.

17/12: sổ RIÊNG `variant_ledger.json` ({id: {channel, day, variants: {họ: {biến thể: số lần}}}}) -- biến thể kho hiệu ứng
longform.js thực dùng, ghi khi --approve với MỌI plan (render.json "variants"); `variant_history` cộng 6 Long gần nhất cùng
kênh để pick() của Long mới ưu tiên biến thể ít dùng. Tách sổ để bản ghi chỉ-biến-thể không chiếm chỗ recent()/avoid().
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEDGER = ROOT / "output/cl_staging/long/visual_ledger.json"
VARIANT_LEDGER = ROOT / "output/cl_staging/long/variant_ledger.json"
OUT = ROOT / "output/cl_staging/long/out"     # `<id>.stock.json`: id Pexels đã đóng băng lúc render (hf_batch_render)
WINDOW = 8
VARIANT_WINDOW = 6       # xoay biến thể longform.js: so với 6 Long gần nhất cùng kênh (17/12)


def ledger() -> dict:
    return json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else {}


def _save(d: dict) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _day(s: str) -> int:
    try:
        y, m, d = (int(x) for x in str(s)[:10].split("-"))
        return y * 372 + m * 31 + d
    except ValueError:
        return 0


def stock_sidecar(pid: str) -> list[dict]:
    p = OUT / f"{pid}.stock.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else []
    except (OSError, json.JSONDecodeError):
        return []


COMMUNITY_KINDS = ("museum", "commons", "openverse", "ext", "pdvideo")


def _spec_id(spec: dict) -> str:
    """Id chuẩn của media cộng đồng: "commons:File:X.jpg" cho commons, còn lại spec["ref"]."""
    if spec.get("kind") == "commons":
        f = str(spec.get("file") or "")
        if not f:
            return ""
        return f if f.startswith("commons:") else f"commons:{f}"
    return str(spec.get("ref") or "")


def _community(row: dict, stock_ids: list[dict] | None) -> list[str]:
    out = set()
    for v in (row.get("media") or {}).values():
        if not isinstance(v, dict):
            continue
        for x in [v, *[c for c in v.get("cuts") or [] if isinstance(c, dict)]]:
            if isinstance(x, dict) and x.get("kind") in COMMUNITY_KINDS and _spec_id(x):
                out.add(_spec_id(x))
            src = (x.get("stock_source") or {}) if isinstance(x, dict) else {}
            if src.get("id"):
                out.add(f"{src.get('provider') or 'pexels'}:{src['id']}")
    for x in stock_ids or []:
        if x.get("id"):
            out.add(f"{x.get('provider') or 'pexels'}:{x['id']}")
    return sorted(out)


def entry(row: dict, sl: dict, channel: str, day: str, stock_ids: list[dict] | None = None) -> dict:
    from tools.long import shotlist as S
    script = [str(x) for x in row.get("script") or []]
    beats = sl.get("beats", [])
    role_of = {n: b["role"] for b in beats for n in b.get("lines", [])}
    stock = [(int(k), v) for k, v in (row.get("media") or {}).items() if str(k).isdigit() and isinstance(v, dict) and v.get("provider") == "pexels"]
    # pexels_ids: CHỈ id Pexels (avoid_ids trần của pexels_long.fetch); clip Pixabay/Coverr (03/12) đi community_refs
    ids = {str(v.get("pexels_id") or v.get("id") or (v.get("stock_source") or {}).get("id")) for _, v in stock
           if (v.get("pexels_id") or v.get("id") or (v.get("stock_source") or {}).get("id"))
           and str((v.get("stock_source") or {}).get("provider") or "pexels") == "pexels"}
    ids |= {str(x.get("id")) for x in (stock_ids or []) if x.get("id") and str(x.get("provider") or "pexels") == "pexels"}
    bible = sl.get("bible") or {}
    return {
        "channel": str(channel or row.get("series") or "").lower(), "day": str(day)[:10],
        "opening_signature": sl.get("opening_signature") or S.opening_signature(script, bible),
        "world": bible.get("world", ""),
        "pexels_queries": sorted({str(v.get("query")) for _, v in stock if v.get("query")} | {str(x.get("query")) for x in (stock_ids or []) if x.get("query")}),
        "pexels_ids": sorted(ids, key=str),
        "symbols": sorted({str(v.get("query")) for n, v in stock if role_of.get(n) == "SYMBOL" and v.get("query")}),
        "motifs": [m.get("prop") for m in bible.get("motifs", []) if m.get("prop")],
        "chapter_card": "image+title" if row.get("chapter_bg") else "text",
        "data_types": sorted({str(v.get("type")) for v in (row.get("visuals") or {}).values() if isinstance(v, dict)}),
        "roles": dict(Counter(b["role"] for b in beats)),
        "community_refs": _community(row, stock_ids),
    }


def record(pid: str, row: dict, sl: dict, channel: str | None = None, day: str | None = None) -> dict:
    d = ledger()
    d[pid] = entry(row, sl, channel or row.get("series") or "", day or row.get("day") or date.today().isoformat(), stock_sidecar(pid))
    _save(d)
    return d[pid]


def record_variants(pid: str, variants: dict, channel: str | None = None, day: str | None = None) -> dict:
    """Biến thể kho hiệu ứng Long `pid` thực dùng ({họ: {biến thể: số lần}}, render.json "variants") -- ghi khi qa_gate
    --approve, với MỌI plan (có shotlist hay không), vào sổ riêng VARIANT_LEDGER."""
    d = json.loads(VARIANT_LEDGER.read_text(encoding="utf-8")) if VARIANT_LEDGER.exists() else {}
    me = {"channel": str(channel or "").lower(), "day": str(day or date.today().isoformat())[:10],
          "variants": {str(f): {str(v): int(n) for v, n in (c or {}).items()} for f, c in (variants or {}).items()}}
    d[pid] = me
    VARIANT_LEDGER.parent.mkdir(parents=True, exist_ok=True)
    VARIANT_LEDGER.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return me


def variant_history(channel: str, exclude: str | None = None, day: str | None = None, n: int | None = None) -> dict:
    """Cộng số lần dùng từng biến thể ở VARIANT_WINDOW (6) Long gần nhất cùng kênh có ghi biến thể -> longform.js pick()
    ưu tiên biến thể ít dùng (hf_batch_render đóng băng kết quả theo video: <id>.vhist.json)."""
    n = VARIANT_WINDOW if n is None else n
    ch = str(channel or "").lower()
    book = json.loads(VARIANT_LEDGER.read_text(encoding="utf-8")) if VARIANT_LEDGER.exists() else {}
    rows = [(k, v) for k, v in recent(ch, 10**6, exclude, day, book=book) if v.get("variants")][:n]
    out: dict[str, dict[str, int]] = {}
    for _, v in rows:
        for fam, counts in (v.get("variants") or {}).items():
            slot = out.setdefault(fam, {})
            for var, c in (counts or {}).items():
                slot[var] = slot.get(var, 0) + int(c)
    return out


def recent(channel: str, n: int = WINDOW, exclude: str | None = None, day: str | None = None,
           book: dict | None = None) -> list[tuple[str, dict]]:
    """n bản ghi cùng kênh gần ngày `day` nhất (mặc định: mới nhất). `book`: sổ khác (mặc định sổ cái hình)."""
    ch = str(channel or "").lower()
    rows = [(i, k, v) for i, (k, v) in enumerate((ledger() if book is None else book).items()) if isinstance(v, dict) and v.get("channel") == ch and str(k) != str(exclude)]
    if day and _day(day):
        rows.sort(key=lambda t: (abs(_day(t[2].get("day", "")) - _day(day)) if _day(t[2].get("day", "")) else 10**9, -t[0]))
    else:   # ngày mới trước; ngày hỏng (0) xuống cuối; cùng ngày: chèn sau trước
        rows.sort(key=lambda t: (-_day(t[2].get("day", "")), -t[0]))
    return [(k, v) for _, k, v in rows[:n]]


def avoid(channel: str, exclude: str | None = None, day: str | None = None, n: int = WINDOW) -> dict:
    """Những gì 8 bài gần cùng kênh đã dùng -> shotlist/mix né hoặc cảnh báo."""
    rows = recent(channel, n, exclude, day)
    out = {"ids": [str(k) for k, _ in rows], "opening_signatures": set(), "worlds": set(), "pexels_queries": set(),
           "pexels_ids": set(), "symbols": set(), "motifs": Counter(), "chapter_cards": Counter()}
    for _, v in rows:
        if v.get("opening_signature"):
            out["opening_signatures"].add(v["opening_signature"])
        if v.get("world"):
            out["worlds"].add(v["world"])
        out["pexels_queries"].update(v.get("pexels_queries") or [])
        out["pexels_ids"].update(str(x) for x in (v.get("pexels_ids") or []))
        out["symbols"].update(v.get("symbols") or [])
        out["motifs"].update(v.get("motifs") or [])
        out["chapter_cards"][v.get("chapter_card", "text")] += 1
    return out


def community_refs(channel: str, exclude: str | None = None, day: str | None = None, n: int | None = None) -> set[str]:
    """Mọi asset cộng đồng đã dùng trong n tập gần nhất cùng kênh (mặc định RC.COMMUNITY_REUSE_WINDOW = 40)."""
    if n is None:
        from tools.long import rebalance_config as RC
        n = RC.COMMUNITY_REUSE_WINDOW
    out: set[str] = set()
    for _, v in recent(channel, n, exclude, day):
        out.update(str(x) for x in (v.get("community_refs") or []))
    return out
