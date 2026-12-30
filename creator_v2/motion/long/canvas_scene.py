"""Cảnh `canvas` (ghi tay): ba cảnh canvas 2D nhận dữ liệu, mã ở motion/hf/assets/engine/canh/<tên>/scene.js.

Dạng: {"type": "canvas", "canh": "<tên>", "data": {...}, "at": ..., "img": "<khoá ảnh, riêng cảnh hồ sơ>"}.
Mốc trong `data` (khoá CUE_KEYS): số = giây tính từ ĐẦU CẢNH; [dòng, "từ", n, lệch] = neo vào lời.
"""
from __future__ import annotations

from typing import Any, Callable, Iterator

CK = "ck-to-tien-cat-phan-v1"
CL = "cl-ho-so-duoi-den-v1"
MIM = "mim-ban-ve-tu-sang-v1"
CANVAS_SCENES = (CK, CL, MIM)
PHOTO_SCENES = frozenset({CL})
CUE_KEYS = frozenset({"at", "ghi_at", "het"})
MIN_S, MAX_S = 4.0, 19.6
_THEMES = {CK: ("giay", "dem"), CL: ("am", "lanh"), MIM: ("xanh", "than")}


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _cue(v: Any) -> bool:
    return _num(v) or (isinstance(v, (list, tuple)) and len(v) >= 1)


def _text(v: Any) -> bool:
    return isinstance(v, str) and bool(v.strip())


def cues(value: Any, path: str = "data") -> Iterator[tuple[str, str, Any]]:
    """(đường dẫn, khoá, giá trị) của mọi mốc trong data."""
    if isinstance(value, dict):
        for k, v in value.items():
            if k in CUE_KEYS:
                yield f"{path}.{k}", k, v
            else:
                yield from cues(v, f"{path}.{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from cues(v, f"{path}[{i}]")


def relative(data: Any, A: Callable, t0: float) -> Any:
    """Bản sao data với mọi mốc đổi ra giây tính từ đầu cảnh (số giữ nguyên, neo lời -> A(neo) - t0)."""
    if isinstance(data, dict):
        return {k: (round(A(v) - t0, 3) if k in CUE_KEYS and isinstance(v, (list, tuple)) else relative(v, A, t0)) for k, v in data.items()}
    if isinstance(data, list):
        return [relative(v, A, t0) for v in data]
    return data


def used(scenes) -> tuple[str, ...]:
    """Tên cảnh canvas mà danh sách cảnh có dùng (để chỉ nạp script đó vào HTML của chương)."""
    return tuple(sorted({s["canh"] for s in scenes if s.get("type") == "canvas" and s.get("canh") in CANVAS_SCENES}))


def _items(data: dict, key: str, lo: int, hi: int, fields: dict[str, Callable], out: list[str]) -> list[dict]:
    items = data.get(key)
    if not (isinstance(items, list) and lo <= len(items) <= hi and all(isinstance(q, dict) for q in items)):
        out.append(f"data.{key} phải là danh sách {lo}-{hi} mục")
        return []
    for i, q in enumerate(items):
        bad = [name for name, ok in fields.items() if not ok(q.get(name))]
        if bad:
            out.append(f"data.{key}[{i}] thiếu hoặc sai {', '.join(bad)}")
    return items


def _object(data: dict, key: str, fields: dict[str, Callable], out: list[str]) -> dict:
    q = data.get(key)
    if not isinstance(q, dict):
        out.append(f"data.{key} phải là object")
        return {}
    bad = [name for name, ok in fields.items() if not ok(q.get(name))]
    if bad:
        out.append(f"data.{key} thiếu hoặc sai {', '.join(bad)}")
    return q


def _check_ck(data: dict, out: list[str]) -> None:
    total = _object(data, "tong", {"so": lambda v: _num(v) and v > 0, "nhan": _text, "ten": _text}, out)
    parts = _items(data, "phan", 1, 6, {"ten": _text, "nhan": _text, "so": lambda v: _num(v) and v > 0, "at": _cue}, out)
    rest = _object(data, "con_lai", {"so": lambda v: _num(v) and v > 0, "nhan": _text, "ten": _text, "at": _cue}, out)
    if out:
        return
    summed = sum(q["so"] for q in parts) + rest["so"]
    if abs(summed - total["so"]) > total["so"] * 0.002:
        out.append(f"tổng các phần {summed:g} lệch tổng {total['so']:g} quá 0,2%")
    ats = [q["at"] for q in parts] + [rest["at"]]
    if all(_num(a) for a in ats) and any(b <= a for a, b in zip(ats, ats[1:])):
        out.append("mốc phan[].at rồi con_lai.at phải tăng dần")


def _check_cl(data: dict, out: list[str]) -> None:
    _object(data, "ten", {"chu": _text, "at": _cue}, out)
    _items(data, "dong", 1, 4, {"chu": _text, "at": _cue}, out)
    ratio = lambda v: _num(v) and 0 <= v <= 1  # noqa: E731
    _object(data, "chi_tiet", {"x": ratio, "y": ratio, "r": lambda v: _num(v) and 0 < v <= 1, "at": _cue, "chu": _text}, out)
    photo = data.get("anh", {})
    if not isinstance(photo, dict):
        out.append("data.anh phải là object")
    elif "mat" in photo and not (isinstance(photo["mat"], list) and len(photo["mat"]) == 2 and all(ratio(v) for v in photo["mat"])):
        out.append("data.anh.mat phải là [x, y] trong 0..1")


def _check_mim(data: dict, out: list[str]) -> None:
    blocks = _items(data, "khoi", 1, 8, {"id": _text, "ten": _text, "x": _num, "y": _num}, out)
    ids = {q.get("id") for q in blocks}
    for i, q in enumerate(_items(data, "day", 0, 12, {"tu": _text, "toi": _text, "at": _cue}, out)):
        missing = [str(q.get(k)) for k in ("tu", "toi") if q.get(k) not in ids]
        if missing:
            out.append(f"data.day[{i}] nối khối không có: {', '.join(missing)}")
    if "nhin" in data:
        for i, q in enumerate(_items(data, "nhin", 0, 8, {"at": _cue}, out)):
            if q.get("khoi") and q["khoi"] not in ids:
                out.append(f"data.nhin[{i}] nhìn khối không có: {q['khoi']}")
    if "cau_hoi" in data:
        _object(data, "cau_hoi", {"chu": _text, "het": _cue}, out)


def problems(scene: dict) -> list[str]:
    canh, data = scene.get("canh"), scene.get("data")
    if canh not in CANVAS_SCENES:
        return [f"canh {canh!r} không có; chọn trong {list(CANVAS_SCENES)}"]
    if not isinstance(data, dict):
        return ["canvas cần data là object"]
    out: list[str] = []
    if data.get("kho"):
        out.append('Long chỉ dựng khổ ngang: bỏ data.kho')
    if "da" in data and data["da"] not in _THEMES[canh]:
        out.append(f"data.da phải là một trong {list(_THEMES[canh])}")
    if canh in PHOTO_SCENES:
        if not _text(scene.get("img")):
            out.append('cảnh hồ sơ cần img="<khoá ảnh trong spec.imgs>"; không dùng hình giữ chỗ')
        photo = data.get("anh")
        # sau bước build, data.anh.src là đường dẫn ảnh của topic (attach); người viết không tự khai
        if isinstance(photo, dict) and photo.get("src") and not str(photo["src"]).startswith("assets/long/"):
            out.append("data.anh.src do build ghi từ img, không tự khai")
        if isinstance(photo, dict) and "giu_cho" in photo:
            out.append("data.anh.giu_cho là hình giữ chỗ của bản demo: bỏ đi, dùng img")
    elif scene.get("img"):
        out.append(f"cảnh {canh} không dùng img")
    {CK: _check_ck, CL: _check_cl, MIM: _check_mim}[canh](data, out)
    start, end = scene.get("t0"), scene.get("t1")
    for path, _, v in cues(data):
        if not _cue(v):
            out.append(f"{path} thiếu mốc (số giây từ đầu cảnh hoặc [dòng, \"từ\"])")
        elif _num(v) and (v < 0 or (_num(start) and _num(end) and v > end - start + 0.01)):
            span = f" (cảnh dài {end - start:.2f}s)" if _num(start) and _num(end) else ""
            out.append(f"{path} = {v:g}s nằm ngoài cảnh{span}")
    return out


def _credit(meta: dict) -> str | None:
    """Dòng ghi công, cùng công thức với common() của casewide.js; ảnh AI (không giấy phép) thì không có."""
    if not meta.get("lic"):
        return None
    if meta.get("pd"):
        return "ẢNH: TƯ LIỆU · PHẠM VI CÔNG CỘNG"
    by = str(meta.get("by") or "").upper()[:40]
    return "ẢNH: " + (by + " · " if by else "") + str(meta["lic"]).upper()


def attach(name: str, scenes: list[dict], imgs: dict) -> list[str]:
    """Đưa ảnh của topic vào data.anh.src và ghi công; trả danh sách lỗi (thiếu ảnh -> không dựng)."""
    errors: list[str] = []
    for i, scene in enumerate(scenes):
        if scene.get("type") != "canvas" or scene.get("canh") not in PHOTO_SCENES:
            continue
        meta = imgs.get(scene.get("img"))
        if not (meta and meta.get("src")):
            errors.append(f"{name}#{i} canvas {scene['canh']}: thiếu ảnh {scene.get('img')!r} (khai trong spec.imgs)")
            continue
        data = dict(scene["data"])
        photo = {k: v for k, v in (data.get("anh") or {}).items() if k != "giu_cho"}
        photo.setdefault("mat", [0.5, 0.4])
        photo["src"] = meta["src"]
        data["anh"] = photo
        credit = _credit(meta)
        if credit and not data.get("ghi_cong"):
            data["ghi_cong"] = credit
        scene["data"] = data
        if data.get("ghi_cong"):
            scene["credit"] = False   # canvas tự vẽ dòng ghi công, không in thêm lần hai
    return errors
