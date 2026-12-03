"""Thống nhất tông media cho Long MIM/CK/CL (opt-in: spec.json `"tone": true`), dùng `hf_tone.py` ở gốc repo (PR #631).

Ảnh AI (aiNN / EXT:ai:*) và clip Flow là THAM CHIẾU: không đụng. Chỉ ảnh công cộng (Commons, EXT:met/dpla/...), b-roll stock
có trong `broll/index.json` (Pexels/Pixabay/Coverr) và phim tư liệu `pd` được kéo về profile `cv2.<look>`.
Bản đã chỉnh nằm ở `output/long/<topic>/tone/`; file gốc giữ nguyên (dHash, sổ cái, mô tả tính trên gốc). Cache theo sha256
nội dung gốc nằm ở `chunks_cache/tone/` (hf_tone), build lại không chỉnh lại.

Mode: `std`; ảnh/clip tư liệu đen trắng -> `sepia`, TRỪ ảnh của chương đầu và cảnh pd chạy trong 0-40 s (thiết kế §4.5: mở đầu
không sepia/memory). Không dùng `memory` (khối ký ức cần shot list; engine Long này không có).

    python motion/long/tone_long.py sheet <topic> [--max 12]    # tờ trước/sau: output/long/<topic>/tone_sheet.jpg
    python motion/long/tone_long.py profiles                    # in profile cv2.<look> (đã chép vào library/look/profiles.json)
"""
from __future__ import annotations

import filecmp
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]            # creator_v2/
REPO = HERE.parents[2]            # gốc repo (hf_tone.py)
OPENING_S = 40.0
STOCK = ("pexels", "pixabay", "coverr")
MUSEUM = ("met", "dpla", "wellcome", "artic", "europeana", "smithsonian", "nasa", "loc", "rijks")


def _hf():
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    import hf_tone  # noqa: PLC0415
    return hf_tone


def enabled(spec: dict) -> bool:
    return bool(spec.get("tone"))


def tone_id(spec: dict) -> str:
    t = spec.get("tone")
    return t if isinstance(t, str) and t not in ("", "true") else f"cv2.{spec.get('look') or 'classic'}"


def is_ai(key, file) -> bool:
    return bool(re.fullmatch(r"ai\d+", str(key), re.I)) or str(file).startswith("EXT:ai")


def image_source(file: str) -> str | None:
    """Nhóm nguồn cho hf_tone (ARCHIVAL/soften); None = không chỉnh."""
    f = str(file)
    if f.startswith("EXT:"):
        src = f.split(":")[1] if f.count(":") >= 1 else ""
        if src in ("ai", "sentinel2"):
            return None
        return "museum" if src in MUSEUM else "openverse" if src == "openverse" else "ext"
    return "commons"


def _put(out: Path, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not (dest.is_file() and filecmp.cmp(out, dest, shallow=False)):
        shutil.copyfile(out, dest)
    return dest


def _mode(tone, src: Path, tid: str, source: str, opening: bool) -> str:
    if opening:
        return "std"
    st = tone.measure(src, tone.profile(tid))
    return "sepia" if st and st.get("mono") and source in tone.ARCHIVAL else "std"


def tone_image(od: Path, key: str, file: str, spec: dict, opening: bool = False) -> Path | None:
    """Bản đã chỉnh `od/tone/<key>.jpg`, hoặc None (ảnh AI, nguồn không chỉnh, lỗi) -> dùng file gốc."""
    if is_ai(key, file):
        return None
    source = image_source(file)
    src = od / "img" / f"{key}.jpg"
    if source is None or not src.is_file():
        return None
    tone, tid = _hf(), tone_id(spec)
    out = tone.ensure(src, tid, mode=_mode(tone, src, tid, source, opening), source=source)
    if out is None:
        return None
    mark_toned(od, key)
    return _put(out, od / "tone" / f"{key}.jpg")


def mark_toned(od: Path, key: str) -> None:
    """Sidecar ảnh ghi "toned": describe.py thêm "đã chỉnh màu" cho ảnh CC BY / BY-SA."""
    p = od / "img" / f"{key}.json"
    try:
        m = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(m, dict) and not m.get("toned"):
            m["toned"] = True
            p.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    except (OSError, ValueError):
        pass


def tone_clip(od: Path, src: Path, spec: dict, source: str, opening: bool = False) -> Path | None:
    """Clip stock/pd đã chỉnh `od/tone/<tên>.mp4`; None -> dùng clip gốc."""
    src = Path(src)
    if not src.is_file():
        return None
    tone, tid = _hf(), tone_id(spec)
    out = tone.ensure(src, tid, mode=_mode(tone, src, tid, source, opening), source=source)
    if out is None:
        return None
    return _put(out, od / "tone" / f"{src.stem}{src.suffix}")


def stock_source(od: Path, vid: str) -> str | None:
    """Nguồn của b-roll theo broll/index.json (pexels/pixabay/coverr); không có trong index (Flow/AI) -> None, không chỉnh."""
    try:
        idx = json.loads((od / "broll" / "index.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    row = idx.get(str(vid)) or {}
    src = row.get("src") or ("pexels" if row.get("user") else None)
    return src if src in STOCK else None


def opening_keys(chapter_scenes, scene_keys) -> set[str]:
    """Khoá ảnh của chương đầu (thô: coi cả chương đầu là mở bài, không sepia)."""
    out: set[str] = set()
    for s in chapter_scenes or []:
        out.update(k for k in scene_keys(s) if isinstance(k, str))
    return out


def rel_src(od: Path, topic: str, path: Path, sub: str) -> str:
    """Đường dẫn assets/long/<topic>/... của clip; clip đã chỉnh nằm ở tone/."""
    p = Path(path)
    if p.parent.name == "tone":
        return f"assets/long/{topic}/tone/{p.name}"
    return f"assets/long/{topic}/{sub}/{p.name}"


# ---------------- profile theo look ----------------
def _hex(h: str):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def build_profile(look: str) -> dict:
    """Profile cv2.<look> = fs.1 với tham chiếu dịch theo màu nhấn (--gold) của look: L giữ 28, a/b = 25 % sắc của --gold
    (nền video là bed1/bed2 gần đen nên tông ảnh nên ngả nhẹ về sắc look, không về màu gold đầy)."""
    import numpy as np  # noqa: PLC0415
    sys.path.insert(0, str(ROOT / "motion"))
    import variety  # noqa: PLC0415
    tone = _hf()
    gold = variety.LOOKS[look]["vars"].get("--gold", "#c8b38a")
    lab = tone.rgb_to_lab(np.array([_hex(gold)], np.uint8))[0]
    base = json.loads((REPO / "library" / "look" / "profiles.json").read_text(encoding="utf-8"))["tone"]["fs.1"]
    prof = json.loads(json.dumps(base))
    prof["channel"] = "cv2"
    prof["ref"] = {"mean": [28.0, round(float(lab[1]) * 0.25, 1), round(float(lab[2]) * 0.25, 1)], "std": base["ref"]["std"],
                   "n": 0, "from": f"look {look}: L 28, a/b = 25 % của --gold {gold} (variety.LOOKS); std như fs.1"}
    prof["sepia"]["ab"] = [round(float(lab[1]) * 0.2, 1), round(float(lab[2]) * 0.55, 1)]
    return prof


# ---------------- tờ trước/sau ----------------
def sheet(topic: str, limit: int = 12) -> Path:
    from PIL import Image, ImageDraw  # noqa: PLC0415
    sd, od = ROOT / "data" / "long" / topic, ROOT / "output" / "long" / topic
    spec = json.loads((sd / "spec.json").read_text(encoding="utf-8"))
    imgs = spec.get("imgs") or {}
    first = {}
    try:
        ch0 = json.loads((sd / f"{spec['chapters'][0]}.json").read_text(encoding="utf-8"))
        sys.path.insert(0, str(HERE))
        import build_long  # noqa: PLC0415
        first = opening_keys(ch0.get("scenes"), build_long._scene_image_keys)
    except Exception:  # noqa: BLE001
        pass
    ref = [k for k, f in imgs.items() if is_ai(k, f) and (od / "img" / f"{k}.jpg").is_file()][:4]
    pub = [k for k, f in imgs.items() if not is_ai(k, f) and image_source(f) and (od / "img" / f"{k}.jpg").is_file()][:limit]
    W, H = 320, 180
    rows = [(k, od / "img" / f"{k}.jpg", None) for k in ref] + [
        (k, od / "img" / f"{k}.jpg", tone_image(od, k, imgs[k], spec, opening=k in first)) for k in pub]
    cols = 4
    n = len(rows)
    sheet_im = Image.new("RGB", (cols * (W + 8), ((n + cols - 1) // cols) * (H * 2 // 1 + 24)), (20, 20, 20))
    d = ImageDraw.Draw(sheet_im)
    for i, (k, a, b) in enumerate(rows):
        x, y = (i % cols) * (W + 8), (i // cols) * (2 * H + 24)
        for j, p in enumerate((a, b)):
            if p is None or not Path(p).is_file():
                continue
            with Image.open(p) as im:
                im = im.convert("RGB")
                im.thumbnail((W, H))
                sheet_im.paste(im, (x, y + j * H))
        d.text((x + 3, y + 2 * H + 4), f"{k} {'AI (tham chiếu)' if b is None else 'trên: gốc, dưới: đã chỉnh'}", fill=(220, 220, 220))
    out = od / "tone_sheet.jpg"
    sheet_im.save(out, quality=88)
    return out


def main(argv=None) -> int:
    sys.path.insert(0, str(ROOT))
    from factory.console import utf8_console  # noqa: PLC0415
    utf8_console()
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["profiles"]:
        sys.path.insert(0, str(ROOT / "motion"))
        import variety  # noqa: PLC0415
        print(json.dumps({f"cv2.{k}": build_profile(k) for k in variety.LOOKS}, ensure_ascii=False, indent=1))
        return 0
    if a[:1] == ["sheet"] and len(a) >= 2:
        lim = int(a[a.index("--max") + 1]) if "--max" in a else 12
        print(sheet(a[1], lim))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
