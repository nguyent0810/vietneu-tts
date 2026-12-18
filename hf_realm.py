"""Thiết bị "trục cõi" (realm_axis) cho Long BUD theo tầng (đầu tiên: 31 cõi, 27/01/2027).

Opt-in hoàn toàn: plan không có khoá `realm_axis` thì không module nào gọi tới đây, render y như cũ.
Chỉ chạy khi plan có `"motion_policy": "v2"` (longform.js chỉ gọi motion2 khi biến mp = "v2").

Khoá plan (ví dụ đủ ở docs, skill motion-library mục realm_axis):

    "realm_axis": {
      "levels": 31,
      "bands": [{"id": "kho", "from": 1, "to": 4, "name": "Bốn đường khổ", "color": "#b5532f"}, ...],
      "open": {"level": 5},                      # trạng thái trục ở cảnh mở (trước thẻ chương đầu); vắng -> ẩn tới chương đầu
      "chapter_variant": "axis",                 # thẻ chương lồng trên trục + chuyển `tower`; "" -> giữ thẻ chương cũ
      "chapters": {"18": {"level": 6, "dir": "up", "via": "cloud", "sub": "Tầng trời thấp nhất"},
                   "40": {"level": [8, 11]}, ...}
    }

Khoá câu trong `chapters` là số câu (1-based, cả video) của câu tiêu đề chương `**...**`, cùng quy ước với `media`.
`level` là một tầng hoặc [thấp, cao] cho chương gom nhiều tầng. `dir` vắng -> tự so với tầng trước. `via`: lớp
chuyển (cloud | ember | light | mist | đường dẫn ảnh). `from`/`to`: ảnh đầu/cuối của tháp (vắng -> ảnh liền trước /
ảnh đầu tiên sau thẻ chương trong cùng lần render; không có ảnh -> nền màu dải).

Hàm thuần (không đụng đĩa) trừ `apply_lines` (chép ảnh tháp vào assets).
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

REALM_JS = Path(__file__).resolve().parent / "hyperframes_short" / "compositions" / "realm" / "realm_axis.js"
SCRIPT_TAG = '<script src="./realm/realm_axis.js"></script>'
FONT_TAG = ('<link href="https://fonts.googleapis.com/css2?family=Noto+Serif:wght@600;700&display=swap" '
            'rel="stylesheet" />')

# Mặc định theo Abhidhammattha Saṅgaha (31 cõi): 4 khổ cảnh, người + 6 trời Dục giới, 11 cõi Sắc giới thường,
# 5 Tịnh Cư, 4 Vô sắc. Plan ghi `bands` thì thay hẳn bảng này.
DEFAULT_BANDS = (
    {"id": "kho", "from": 1, "to": 4, "name": "Bốn đường khổ", "color": "#c0603a"},
    {"id": "duc", "from": 5, "to": 11, "name": "Người & trời Dục giới", "color": "#e6b65a"},
    {"id": "sac", "from": 12, "to": 22, "name": "Sắc giới", "color": "#a9d0e8"},
    {"id": "tinhcu", "from": 23, "to": 27, "name": "Tịnh Cư", "color": "#cfe9e4"},
    {"id": "vo", "from": 28, "to": 31, "name": "Vô sắc giới", "color": "#f4efe2"},
)
VIAS = ("cloud", "ember", "light", "mist")
DIRS = ("up", "down")
CARDS = ("axis", "")
IMG_EXT = (".jpg", ".jpeg", ".png", ".webp")


class RealmError(ValueError):
    pass


def _level(raw, levels: int, where: str) -> tuple[int, int]:
    if isinstance(raw, bool):
        raise RealmError(f"{where}: level phải là số hoặc [thấp, cao]")
    if isinstance(raw, int):
        lo = hi = raw
    elif isinstance(raw, (list, tuple)) and len(raw) == 2 and all(isinstance(x, int) and not isinstance(x, bool) for x in raw):
        lo, hi = sorted(raw)
    else:
        raise RealmError(f"{where}: level phải là số hoặc [thấp, cao], không phải {raw!r}")
    if not (1 <= lo <= hi <= levels):
        raise RealmError(f"{where}: level {raw!r} ngoài 1..{levels}")
    return lo, hi


def _color(c, where: str) -> str:
    c = str(c or "")
    if not (c.startswith("#") and len(c) in (4, 7) and all(ch in "0123456789abcdefABCDEF" for ch in c[1:])):
        raise RealmError(f"{where}: màu {c!r} phải dạng #rrggbb")
    return c


def parse(raw) -> dict | None:
    """Chuẩn hoá khoá plan `realm_axis`. None/{} -> None (tắt). Sai cấu hình -> RealmError (chặn trước render)."""
    if not raw:
        return None
    if not isinstance(raw, dict):
        raise RealmError("realm_axis phải là object")
    levels = raw.get("levels", 31)
    if not isinstance(levels, int) or isinstance(levels, bool) or not 3 <= levels <= 60:
        raise RealmError(f"realm_axis.levels {levels!r} phải là số nguyên 3..60")
    bands_raw = raw.get("bands") or [dict(b) for b in DEFAULT_BANDS]
    if not isinstance(bands_raw, list) or not bands_raw:
        raise RealmError("realm_axis.bands phải là danh sách")
    bands, seen, covered = [], set(), set()
    for k, b in enumerate(bands_raw):
        where = f"realm_axis.bands[{k}]"
        if not isinstance(b, dict) or not b.get("id") or not b.get("name"):
            raise RealmError(f"{where}: cần id + name")
        bid = str(b["id"])
        if bid in seen:
            raise RealmError(f"{where}: id {bid!r} trùng")
        seen.add(bid)
        lo, hi = _level([b.get("from"), b.get("to")] if b.get("from") is not None else None, levels, where)
        rng = set(range(lo, hi + 1))
        if rng & covered:
            raise RealmError(f"{where}: tầng {lo}-{hi} chồng dải khác")
        covered |= rng
        via = b.get("via")
        if via is not None and via not in VIAS:
            raise RealmError(f"{where}: via {via!r} (có: {', '.join(VIAS)})")
        bands.append({"id": bid, "from": lo, "to": hi, "name": str(b["name"]),
                      "color": _color(b.get("color", "#e6b65a"), where), **({"via": via} if via else {})})
    if covered != set(range(1, levels + 1)):
        miss = sorted(set(range(1, levels + 1)) - covered)
        raise RealmError(f"realm_axis.bands chưa phủ tầng {miss[:8]}")
    bands.sort(key=lambda b: b["from"])
    card = raw.get("chapter_variant", "axis")
    if card not in CARDS:
        raise RealmError(f"realm_axis.chapter_variant {card!r} (có: axis, \"\")")
    out = {"levels": levels, "bands": bands, "card": card, "chapters": {}, "open": None, "level0": None}
    for key in ("open", "level0"):
        if raw.get(key):
            o = raw[key]
            if not isinstance(o, dict) or "level" not in o:
                raise RealmError(f"realm_axis.{key} phải là {{\"level\": n}}")
            lo, hi = _level(o["level"], levels, f"realm_axis.{key}")
            out[key] = {"lo": lo, "hi": hi}
    chapters = raw.get("chapters") or {}
    if not isinstance(chapters, dict):
        raise RealmError("realm_axis.chapters phải là object {số câu thẻ chương: {...}}")
    for k, c in chapters.items():
        where = f"realm_axis.chapters[{k}]"
        if not str(k).isdigit() or int(k) < 1:
            raise RealmError(f"{where}: khoá phải là số câu thẻ chương")
        if not isinstance(c, dict) or "level" not in c:
            raise RealmError(f"{where}: cần level")
        lo, hi = _level(c["level"], levels, where)
        d = c.get("dir")
        if d is not None and d not in DIRS:
            raise RealmError(f"{where}: dir {d!r} (có: up, down)")
        band = c.get("band")
        if band is not None and band not in seen:
            raise RealmError(f"{where}: band {band!r} không có trong bands")
        via = c.get("via")
        if via is not None and via not in VIAS and not str(via).lower().endswith(IMG_EXT):
            raise RealmError(f"{where}: via {via!r} (có: {', '.join(VIAS)} hoặc đường dẫn ảnh)")
        ent = {"lo": lo, "hi": hi}
        for opt in ("dir", "band", "via", "sub", "from", "to"):
            if c.get(opt) is not None:
                ent[opt] = str(c[opt])
        out["chapters"][str(int(k))] = ent
    return out


def band_of(cfg: dict, lo: int, hi: int | None = None) -> dict:
    """Dải chứa tầng giữa của khoảng [lo, hi]."""
    mid = (lo + (hi if hi is not None else lo)) // 2
    for b in cfg["bands"]:
        if b["from"] <= mid <= b["to"]:
            return b
    return cfg["bands"][-1]


def default_via(cfg: dict, band: dict, direction: str) -> str:
    if band.get("via"):
        return band["via"]
    if direction == "down":
        return "ember" if band["id"] == "kho" or band["from"] == 1 else "mist"
    return "light" if band["from"] > 11 else "cloud"


def chapter_slice(raw: dict | None, a: int, b: int, media: dict | None = None) -> dict | None:
    """Render theo chương [a, b) (chỉ số 0-based của câu đầu / câu sau cuối): khoá chương trừ `a`, `level0` = tầng đang
    đứng ở đầu chương (chương trước gần nhất hoặc `open`), ảnh `from` tự lấy ảnh local cuối cùng TRƯỚC thẻ chương khi plan
    không ghi (render chương không thấy ảnh của chương trước). Trả bản raw (bridge parse lại)."""
    if not raw:
        return None
    cfg = parse(raw)
    out = {k: v for k, v in raw.items() if k not in ("chapters", "level0")}
    chapters = raw.get("chapters") or {}
    keys = sorted(int(k) for k in chapters)
    before = [k for k in keys if k <= a]
    if before:
        out["level0"] = {"level": chapters[str(before[-1])]["level"]}
    elif cfg["open"]:
        out["level0"] = {"level": [cfg["open"]["lo"], cfg["open"]["hi"]]}
    sub = {}
    for k in keys:
        if not a < k <= b:
            continue
        ent = dict(chapters[str(k)])
        if not ent.get("from"):
            prev = [p for p in keys if p < k]
            prev_to = chapters[str(prev[-1])].get("to") if prev else None
            src = prev_to or last_local_image(media or {}, k)
            if src and k == a + 1:   # chỉ thẻ chương ĐẦU lần render cần ảnh ngoài; thẻ sau bridge tự lấy ảnh liền trước
                ent["from"] = src
        sub[str(k - a)] = ent
    out["chapters"] = sub
    return out


def last_local_image(media: dict, before: int) -> str | None:
    """Đường dẫn ảnh local (không clip) của câu lớn nhất < `before` trong plan media."""
    best = None
    for k, spec in media.items():
        if not str(k).isdigit() or int(k) >= before or not isinstance(spec, dict):
            continue
        shot = (spec.get("cuts") or [spec])[-1] if spec.get("cuts") else spec
        path = str(shot.get("path") or "")
        if shot.get("kind") == "local" and path.lower().endswith(IMG_EXT):
            if best is None or int(k) > best[0]:
                best = (int(k), path)
    return best[1] if best else None


def _copy(src: str, assets_dir: Path, name: str, root: Path) -> str | None:
    p = Path(src)
    if not p.is_absolute():
        p = (root / p).resolve()
    if not p.is_file() or p.suffix.lower() not in IMG_EXT:
        return None
    assets_dir.mkdir(parents=True, exist_ok=True)
    dst = assets_dir / f"{name}{p.suffix.lower()}"
    shutil.copy2(p, dst)
    return f"assets/{dst.name}"


def _media_src(ln: dict) -> str | None:
    src = (ln.get("media") or {}).get("src")
    return src if src and str(src).lower().endswith(IMG_EXT) else None


def apply_lines(lines: list[dict], cfg: dict, *, assets_dir: Path, uid: str, duration: float, root: Path) -> dict:
    """Gắn `ln.realm` cho câu tiêu đề chương có khai báo, trả payload biến `ra` (JSON) cho longform/realm_axis.js.
    Gọi SAU vòng media (cần `ln.media.src` để lấy ảnh đầu/cuối tháp)."""
    state = cfg.get("level0") or cfg.get("open")
    first_state = dict(state) if state else None
    warns: list[str] = []
    for i, ln in enumerate(lines):
        if not ln.get("heading") or not ln.get("chapter_no"):
            continue
        key = str(ln.get("source_sentence_id") or ln["sentence_id"])
        ent = cfg["chapters"].get(key)
        if not ent:
            continue
        band = next((b for b in cfg["bands"] if b["id"] == ent.get("band")), None) or band_of(cfg, ent["lo"], ent["hi"])
        mid = (ent["lo"] + ent["hi"]) / 2
        prev = state
        direction = ent.get("dir") or ("down" if prev and (prev["lo"] + prev["hi"]) / 2 > mid else "up")
        via = ent.get("via") or default_via(cfg, band, direction)
        realm = {"lo": ent["lo"], "hi": ent["hi"], "band": band["id"], "dir": direction, "card": cfg["card"],
                 "until": round(float(lines[i + 1]["start"]) if i + 1 < len(lines) else float(duration), 3)}
        if prev:
            pb = band_of(cfg, prev["lo"], prev["hi"])
            realm.update({"plo": prev["lo"], "phi": prev["hi"], "pband": pb["id"]})
        if ent.get("sub"):
            realm["sub"] = ent["sub"]
        if via in VIAS:
            realm["via"] = via
        else:
            got = _copy(via, assets_dir, f"{uid}_realm{key}_via", root)
            realm["via"] = "cloud" if direction == "up" else "ember"
            if got:
                realm["via_img"] = got
            else:
                warns.append(f"realm câu {key}: không đọc được ảnh via {via!r} -> lớp {realm['via']}")
        frm = _copy(ent["from"], assets_dir, f"{uid}_realm{key}_from", root) if ent.get("from") else None
        if not frm:
            frm = next((s for s in (_media_src(x) for x in reversed(lines[:i])) if s), None)
        to = _copy(ent["to"], assets_dir, f"{uid}_realm{key}_to", root) if ent.get("to") else None
        if not to:
            for x in lines[i + 1:]:
                if x.get("heading"):
                    break
                if (s := _media_src(x)):
                    to = s
                    break
        if frm:
            realm["from"] = frm
        if to:
            realm["to"] = to
        else:
            warns.append(f"realm câu {key}: chương không có ảnh sau thẻ -> tháp kết bằng nền màu dải")
        ln["realm"] = realm
        state = {"lo": ent["lo"], "hi": ent["hi"]}
    payload = {"levels": cfg["levels"], "bands": cfg["bands"], "card": cfg["card"]}
    if first_state:
        payload["level0"] = first_state
    return {"ra": json.dumps(payload, ensure_ascii=False), "warnings": warns}


def inject(comp_src: str) -> str:
    """Nạp realm_axis.js (thư mục con: không nằm trong băm engine của chương cũ) ngay sau longform.js + phông Noto Serif."""
    anchor = '<script src="./longform.js"></script>'
    if anchor not in comp_src:
        raise RealmError("composition không nạp longform.js: realm_axis chỉ dùng cho style video dài")
    comp_src = comp_src.replace(anchor, anchor + "\n" + SCRIPT_TAG, 1)
    return comp_src.replace("</head>", FONT_TAG + "\n</head>", 1)


def js_sig() -> str:
    import hashlib  # noqa: PLC0415
    return hashlib.sha1(REALM_JS.read_bytes()).hexdigest()[:16] if REALM_JS.is_file() else ""
