"""Biến thể hiển thị cho cảnh Short (#885): đợt 1 counter, date, slam, kinetic; đợt 2 photo, chart, ledger, cards3d, timeline.

Cùng tinh thần với `motion/long/build_long.py` (SCENE_VARIANTS / apply_scene_variants), CHỈ THÊM:
- Short cũ (slug nằm trong data/stier/_legacy_shorts.json = mọi spec có trước 17/12/2026) không được gán gì
  -> JS dùng kiểu cũ, render lại không đổi byte. Không có file danh sách = coi mọi Short là cũ.
- Short mới: băm slug chọn điểm xuất phát, các cảnh cùng loại trong video xoay vòng qua biến thể.
- Thứ tự ưu tiên: `variant` ghi tay trong cảnh > khoá spec `<type>_variant` > Short cũ (kiểu cũ) > Short mới (băm + xoay).
- Chạy cả CL (không phụ thuộc `mix` / look). Kiểu cũ không bao giờ được ghi vào cảnh.
JS: bảng SV trong motion/hf/assets/engine/casefile.js; B.<type> có một dòng điều phối đầu hàm.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEGACY_FILE = ROOT / "data" / "stier" / "_legacy_shorts.json"

# type -> (biến thể mới xoay vòng, kiểu cũ = mặc định, khoá spec ép cả video)
SHORT_VARIANTS = {
    "counter": (("stack", "ring", "odometer"), "classic", "counter_variant"),
    "date": (("tearcal", "postmark", "typed"), "reel", "date_variant"),
    "slam": (("glitch", "slice", "zoom", "outline", "ink", "banner"), "punch", "slam_variant"),
    "kinetic": (("wordstack", "ticker", "karaoke"), "classic", "kinetic_variant"),
    # đợt 2
    "photo": (("polaroid", "halfsplit", "stampcrop"), "classic", "photo_variant"),
    "chart": (("race", "lollipop", "area"), "classic", "chart_variant"),
    "ledger": (("receipt",), "classic", "ledger_variant"),
    "cards3d": (("versus",), "classic", "cards3d_variant"),
    "timeline": (("zigzag", "bigyear"), "classic", "timeline_variant"),
}


def _fits(stype: str, variant: str, sc: dict, first: bool) -> bool:
    """Cảnh nào không hợp biến thể thì không chọn biến thể đó (hết biến thể hợp -> giữ kiểu cũ)."""
    if first:
        return False   # cảnh mở: khung 0 là thumbnail, kiểu cũ có hình ngay từ giây 0
    if stype == "counter":
        return not sc.get("img")   # ảnh in kèm số chỉ có ở kiểu cũ
    if stype == "kinetic":
        if sc.get("win") or sc.get("hypo"):
            return False   # cửa sổ video / nhãn phỏng dựng đo theo .kin của kiểu cũ
        return not any(q.get("fx") == "type" for q in sc.get("items") or [])   # dòng lệnh gõ chữ của giao diện terminal
    if stype == "photo":
        return bool(sc.get("img")) and not (sc.get("circles") or sc.get("focus"))   # vòng khoanh/điểm cắt người viết đã chọn theo khung cũ
    if stype == "chart":
        if sc.get("ref") or sc.get("badge"):
            return False
        if sc.get("kind") == "line":
            return variant == "area" and len(sc.get("points") or []) >= 2
        bars = sc.get("bars") or []
        return variant in ("race", "lollipop") and 2 <= len(bars) <= 7 and all(b.get("v", 0) >= 0 and b.get("ghost") is None for b in bars)
    if stype == "ledger":
        return 1 <= len(sc.get("rows") or []) + (1 if sc.get("total") else 0) <= 8
    if stype == "cards3d":
        return len(sc.get("cards") or []) == 2 and not sc.get("hypo")
    if stype == "timeline":
        items = sc.get("items") or []
        return 2 <= len(items) <= (5 if variant == "zigzag" else 6) and all(len(str(q.get("text") or "")) <= 64 for q in items)
    return True


def legacy_slugs(path: Path | None = None) -> set[str] | None:
    p = path or LEGACY_FILE
    if not p.exists():
        return None
    return set(json.loads(p.read_text(encoding="utf-8")))


def is_legacy_short(slug: str | None, legacy: set[str] | None = None) -> bool:
    legacy = legacy_slugs() if legacy is None else legacy
    if legacy is None or not slug:
        return True   # không có danh sách / không biết slug: giữ hành vi cũ
    return slug in legacy


def short_variant(stype: str, slug: str, spec: dict, k: int, legacy: set[str] | None = None, fit=None) -> str:
    variants, old, key = SHORT_VARIANTS[stype]
    forced = spec.get(key)
    if forced in variants or forced == old:
        return forced
    if is_legacy_short(slug, legacy):
        return old
    base = int(hashlib.sha1(slug.encode("utf-8")).hexdigest()[:8], 16)
    cands = [x for x in variants if fit is None or fit(x)]
    return cands[(base + k) % len(cands)] if cands else old


def apply_short_variants(spec: dict, slug: str | None = None, legacy: set[str] | None = None) -> None:
    """Gán `variant` cho cảnh Short chưa ghi tay (sửa spec tại chỗ). Kiểu cũ: không ghi gì."""
    slug = slug or spec.get("slug") or ""
    ks: dict[str, int] = {}
    for i, sc in enumerate(spec.get("scenes") or []):
        stype = sc.get("type")
        if stype not in SHORT_VARIANTS:
            continue
        k = ks.get(stype, 0)
        ks[stype] = k + 1
        if "variant" in sc:
            continue   # ghi tay thắng
        if stype == "slam" and sc.get("fx") not in (None, "punch"):
            continue   # fx ghi tay khác punch: giữ SLAM[fx]
        v = short_variant(stype, slug, spec, k, legacy, lambda x, t=stype, c=sc, f=(i == 0): _fits(t, x, c, f))
        if v == SHORT_VARIANTS[stype][1] or not _fits(stype, v, sc, i == 0):
            continue
        sc["variant"] = v
