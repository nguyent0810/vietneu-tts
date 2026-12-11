"""Look "collage" (#732): hình cắt rời cho cảnh photo.

Look `collage` (spec "look": "collage") vẽ ảnh cảnh photo thành hình cắt rời có viền giấy + bóng đổ NẾU có PNG alpha
`output/long/<topic>/img/<khoá>_cut.png`, không có thì in ảnh trong khung giấy xé. Module này:
  - attach_cuts(): build_long gọi để gắn đường dẫn PNG cắt vào meta ảnh (không có file = không đổi gì);
  - hero_keys(): chọn ảnh "chủ thể" của một chương (cảnh photo, không trùng, tối đa N);
  - batch cắt bằng cutout.py (rembg, CPU ~20 s/ảnh), cache theo hash nguồn + mô hình.

    python motion/long/collage.py cut <topic> [--chapter chNN] [--cap N] [--model NAME] [--keys k1,k2] [--clean]

Cảnh `escape` (#733, mọi look) cũng đọc `img/<khoá>_cut.png`: lệnh `cut` luôn cắt thêm ảnh của các cảnh escape trong chương
(không tính vào --cap, vì thiếu PNG thì engine dừng). `--keys` = chỉ cắt đúng các khoá chọn tay (bỏ qua bộ chọn tự động);
`--clean` = xoá mảnh vụn tách rời khỏi chủ thể sau khi cắt (cutout_clean.drop_fragments), nên dùng cho escape.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEFAULT_CAP = 6
PHOTO_TYPES = ("photo",)


def cut_file(od, key):
    return Path(od) / "img" / f"{key}_cut.png"


def attach_cuts(imgs, od, topic):
    """Gắn imgs[key]["cut"] = đường dẫn asset của PNG cắt rời nếu file có thật. Trả về số ảnh đã gắn."""
    n = 0
    for key, meta in imgs.items():
        if cut_file(od, key).is_file():
            meta["cut"] = f"assets/long/{topic}/img/{key}_cut.png"
            n += 1
    return n


def hero_keys(scenes, cap=DEFAULT_CAP):
    """Khoá ảnh của cảnh photo theo thứ tự xuất hiện, không lặp, tối đa cap (cảnh có "frame": true bị bỏ: ảnh cần giữ nguyên khung)."""
    out = []
    for s in scenes:
        k = s.get("img")
        if s.get("type") in PHOTO_TYPES and k and not s.get("frame") and k not in out:
            out.append(k)
        if len(out) >= cap:
            break
    return out


def escape_keys(scenes):
    """Khoá ảnh của các cảnh `escape` theo thứ tự xuất hiện, không lặp (engine bắt buộc có img/<khoá>_cut.png)."""
    out = []
    for s in scenes:
        k = s.get("img")
        if s.get("type") == "escape" and k and k not in out:
            out.append(k)
    return out


def missing_escape_cuts(chapters, imgs):
    """Cảnh escape mà ảnh chưa có PNG cắt rời (imgs[khoá] thiếu "cut" sau attach_cuts). chapters = [(tên, {"scenes": [...]})].
    build_long báo ngay ở bước html thay vì để casewide.js ném lỗi lúc render (cả chương đứng hình)."""
    out = []
    for name, ch in chapters:
        for i, s in enumerate(ch.get("scenes") or []):
            if s.get("type") == "escape" and not (imgs.get(s.get("img")) or {}).get("cut"):
                out.append(f"{name} cảnh {i}: escape cần img/{s.get('img')}_cut.png")
    return out


ALPHA_CUT = 128   # rembg để lại vùng nửa trong suốt ("ma") quanh vật phụ: nhị phân hoá alpha rồi làm mềm mép 1 px
POST_VERSION = "a1"


def harden_alpha(im, cut=ALPHA_CUT):
    """Ảnh RGBA -> alpha chỉ còn 0/255 (>= cut giữ), mép làm mềm nhẹ; xoá "ma" nửa trong suốt trước khi dán viền giấy."""
    from PIL import ImageFilter  # noqa: PLC0415
    im = im.convert("RGBA")
    a = im.getchannel("A").point(lambda v: 255 if v >= cut else 0).filter(ImageFilter.GaussianBlur(0.8))
    im.putalpha(a)
    return im


def src_hash(src, model):
    h = hashlib.sha1(Path(src).read_bytes())
    h.update((str(model) + POST_VERSION).encode("utf-8"))
    return h.hexdigest()[:16]


def stale(src, dst, model):
    """True nếu cần cắt lại: chưa có PNG, hoặc hash nguồn/mô hình đổi (file .json cạnh PNG)."""
    dst = Path(dst)
    meta = dst.with_suffix(".json")
    if not dst.is_file() or not meta.is_file():
        return True
    try:
        return json.loads(meta.read_text(encoding="utf-8")).get("hash") != src_hash(src, model)
    except (ValueError, OSError):
        return True


def cut_many(od, keys, model="u2net", cutter=None, clean=False):
    """Cắt từng khoá còn thiếu/lỗi thời; trả về (đã cắt, bỏ qua do cache). clean=True: xoá thêm mảnh vụn tách rời (cutout_clean)."""
    if cutter is None:
        sys.path.insert(0, str(HERE))
        from cutout import cutout as cutter  # noqa: PLC0415
    if clean:
        sys.path.insert(0, str(HERE))
        from cutout_clean import drop_fragments  # noqa: PLC0415
    tag = f"{model}+clean" if clean else model   # đổi cờ clean = cắt lại; không clean thì hash như cũ (cache cũ còn dùng được)
    done, kept = [], []
    for key in keys:
        src, dst = Path(od) / "img" / f"{key}.jpg", cut_file(od, key)
        if not src.is_file():
            continue
        if not stale(src, dst, tag):
            kept.append(key)
            continue
        cutter(src, dst, model)
        from PIL import Image  # noqa: PLC0415
        with Image.open(dst) as im:
            hard = harden_alpha(im)
        if clean:
            hard = drop_fragments(hard)
        hard.save(dst)
        dst.with_suffix(".json").write_text(json.dumps({"hash": src_hash(src, tag), "model": model, "clean": bool(clean)}), encoding="utf-8")
        done.append(key)
    return done, kept


def pick_keys(scenes, cap=DEFAULT_CAP, keys=None):
    """Khoá cần cắt của một chương. keys (chọn tay) -> đúng các khoá đó; không thì ảnh cảnh escape (bắt buộc) + ảnh chủ thể (tối đa cap)."""
    if keys:
        return list(dict.fromkeys(keys))
    esc = escape_keys(scenes)
    return esc + [k for k in hero_keys(scenes, cap) if k not in esc]


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) < 2 or a[0] != "cut":
        print("usage: collage.py cut <topic> [--chapter chNN] [--cap N] [--model NAME] [--keys k1,k2] [--clean]", file=sys.stderr)
        return 2
    topic, opt = a[1], a[2:]
    clean = "--clean" in opt
    if clean:
        opt.remove("--clean")
    get = lambda f, d: opt[opt.index(f) + 1] if f in opt and opt.index(f) + 1 < len(opt) else d  # noqa: E731
    chapter, cap, model = get("--chapter", None), int(get("--cap", DEFAULT_CAP)), get("--model", "u2net")
    keys = [k.strip() for k in (get("--keys", "") or "").split(",") if k.strip()]
    dd = ROOT / "data" / "long" / topic
    od = ROOT / "output" / "long" / topic
    if keys:   # chọn tay: không cần đọc cảnh
        done, kept = cut_many(od, keys, model, clean=clean)
        lack = [k for k in keys if k not in done and k not in kept]
        print(f"chọn tay: cắt {len(done)} ({', '.join(done)}), giữ cache {len(kept)}" + (f", KHÔNG thấy ảnh: {', '.join(lack)}" if lack else ""))
        return 1 if lack else 0
    names = [chapter] if chapter else json.loads((dd / "spec.json").read_text(encoding="utf-8"))["chapters"]
    for name in names:
        scenes = json.loads((dd / f"{name}.json").read_text(encoding="utf-8"))["scenes"]
        done, kept = cut_many(od, pick_keys(scenes, cap), model, clean=clean)
        print(f"{name}: cắt {len(done)} ({', '.join(done)}), giữ cache {len(kept)}")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()
    raise SystemExit(main())
