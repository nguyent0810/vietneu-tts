"""Clip nền cho Short S-tier (kênh MIM): Pexels + Coverr -> 1080x1920, 30 fps, không tiếng.

    python motion/stier/clips.py search "data center" [--src pexels,coverr] [--n 12]   # in ứng viên + bảng ảnh poster
    python motion/stier/clips.py get pexels:12345 [coverr:abc ...]                      # tải + cắt sẵn vào assets/clips/

Spec: cảnh nào có "clip": "pexels:<id>" (+ "ms": giây bắt đầu trong clip, "veil": 0..1 độ tối màn che) thì có nền
video. build.py nướng thẻ <video> TĨNH vào HTML (HyperFrames chỉ đếm media khai báo tĩnh -- như video dài).

Giấy phép (kiểm 06/10/2026):
- Pexels: dùng tự do, không bắt buộc ghi công -- vẫn ghi "Video: Pexels — <tác giả>". https://www.pexels.com/license/
- Coverr: dùng thương mại được; API BẮT BUỘC ghi công Coverr -> "Video: Coverr — <tiêu đề>". Bỏ clip
  is_ai_generated (tránh nhãn nội dung AI) và is_premium. Gói Demo: 50 lần gọi/giờ -> cache index.
- local:<đường dẫn>: file video có sẵn trên đĩa (vd. mp4 Google Flow/Veo, 16:9 hoặc 9:16, có thể có tiếng). Đường dẫn
  tuyệt đối hoặc tính từ gốc creator_v2; không gọi mạng; khóa cache = băm nội dung file (đổi file -> cắt lại).
  Ghi công mặc định "Video AI (Veo)"; cảnh có thể đặt "credit" để thay.
Key: Pexels đọc như motion/long/pexels.py; Coverr: COVERR_API_KEY trong môi trường hoặc ../.local.env (tên bắt đầu COVERR).
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CLIPS = ROOT / "motion" / "hf" / "assets" / "clips"        # gitignore (motion/hf/.gitignore: assets/*)
INDEX = CLIPS / "index.json"
KEY_FILES = (ROOT.parent / ".local.env",)
PROVIDERS = ("pexels", "coverr")
LOCAL_CREDIT = "Video AI (Veo)"
_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def local_path(cid: str) -> Path:
    """Đường dẫn file của clip local: tuyệt đối, hoặc tính từ gốc creator_v2."""
    p = Path(cid)
    return p if p.is_absolute() else ROOT / p


def check_local(ref: str) -> str | None:
    """Thông báo lỗi tiếng Việt nếu clip local:<path> không dùng được; None nếu ổn."""
    f = local_path(parse(ref)[1])
    if not f.is_file():
        return f"clip {ref!r}: không thấy file {f}"
    return None


def _file_key(f: Path) -> str:
    h = hashlib.sha1()
    with open(f, "rb") as fh:
        for ch in iter(lambda: fh.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()[:16]


def parse(ref: str) -> tuple[str, str]:
    prov, _, cid = str(ref).partition(":")
    if prov == "local":
        if not cid.strip():
            raise ValueError(f"clip lạ {ref!r} (dạng local:<đường dẫn file>)")
        return prov, cid.strip()
    if prov not in PROVIDERS or not _ID.match(cid):
        raise ValueError(f"clip lạ {ref!r} (dạng pexels:<id>, coverr:<id> hoặc local:<đường dẫn>)")
    return prov, cid


def ffprobe_for(ffmpeg: str) -> str:
    """ffprobe cùng thư mục với ffmpeg được truyền vào (máy sản xuất: chỉ có trong vendor, không có trong PATH)."""
    d = os.path.dirname(ffmpeg)
    return os.path.join(d, "ffprobe") if d else (shutil.which("ffprobe") or "ffprobe")


# HDR (Pexels 10-bit HEVC / HLG / PQ / BT.2020): Chrome trong HyperFrames ve clip HDR thi lop chu/overlay bi mat.
# -> moi clip HDR duoc tonemap ve SDR 8-bit H.264 yuv420p BT.709 (Grok Bot, 09/10/2026; ban goc: clips.py.bak-20261009).
_HDR_TRC = ("smpte2084", "arib-std-b67")
_SDR_VF = ("zscale=tin={tin}:min=bt2020nc:pin=bt2020:t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,"
           "tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")


def _is_hdr(ffmpeg: str, f: Path) -> tuple[bool, str]:
    """(co phai HDR, transfer goc). HDR = transfer PQ/HLG, primaries BT.2020 hoac pixel 10/12-bit."""
    pr = subprocess.run([ffprobe_for(ffmpeg), "-v", "error", "-select_streams", "v:0", "-show_entries",
                         "stream=pix_fmt,color_transfer,color_primaries", "-of", "default=nw=1", str(f)],
                        capture_output=True, text=True)
    kv = dict(ln.split("=", 1) for ln in (getattr(pr, "stdout", "") or "").splitlines() if "=" in ln)
    trc, prim, pix = kv.get("color_transfer", ""), kv.get("color_primaries", ""), kv.get("pix_fmt", "")
    hdr = trc in _HDR_TRC or prim == "bt2020" or "10" in pix or "12" in pix
    return hdr, trc


def transcode(ffmpeg: str, src: Path, dst: Path) -> None:
    """Cắt vào file tạm rồi đổi tên: ffmpeg chết giữa chừng không để lại file trông như đã xong."""
    tmp = dst.with_name(dst.stem + ".tmp.mp4")
    cmd = transcode_cmd(ffmpeg, src, tmp)
    hdr, trc = _is_hdr(ffmpeg, src)
    if hdr:     # tonemap truoc khi scale/crop; gan nhan BT.709 cho ro
        vi = cmd.index("-vf")
        tin = trc if trc in _HDR_TRC else "bt709"   # 10-bit BT.2020 khong nhan transfer: coi nhu SDR gamma
        cmd[vi + 1] = _SDR_VF.format(tin=tin) + "," + cmd[vi + 1]
        cmd[-1:-1] = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0 or not tmp.exists():
        tmp.unlink(missing_ok=True)
        dst.unlink(missing_ok=True)
        raise SystemExit(f"{dst.name}: cắt clip hỏng {str(p.stderr)[-800:]}")
    tmp.replace(dst)


def transcode_cmd(ffmpeg: str, src: Path, dst: Path, seconds: float = 60) -> list[str]:
    return [ffmpeg, "-v", "error", "-y", "-i", str(src), "-t", f"{seconds:g}",
            "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30",
            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(dst)]


def video_tags(scenes: list[dict], info: dict, dur: float) -> tuple[list[str], list[dict]]:
    """Thẻ <video> cho cảnh có "clip"; gán s["vid"] = id thẻ. Clip bắt đầu sớm 0,2 s (đã chạy khi cảnh hiện)."""
    tags = []
    for k, s in enumerate(scenes):
        if not s.get("clip"):
            continue
        ref, ms = s.get("ckey", s["clip"]), float(s.get("ms", 0))
        st = max(0.0, s["t0"] - 0.2)
        need = s["t1"] - st + 0.3
        if ms + need > info[ref]["dur"] + 0.05:
            raise SystemExit(f"cảnh {k}: clip {ref} dài {info[ref]['dur']:.1f}s, cần {ms:.1f}+{need:.1f}s -- chọn clip dài hơn hoặc giảm ms")
        s["vid"] = f"v{k}"
        tags.append(f'  <video id="v{k}" class="clip bv" src="{info[ref]["src"]}" data-start="{st:.3f}" '
                    f'data-duration="{min(need, dur - st):.3f}" data-media-start="{ms:.2f}" muted playsinline data-track-index="1"></video>')
    return tags, scenes


# ---------------- mạng ----------------
def _env_key(names: tuple[str, ...], pattern: str) -> str | None:
    for n in names:
        if os.environ.get(n):
            return os.environ[n].strip()
    for f in KEY_FILES:
        if f.exists():
            m = re.search(pattern, f.read_text(encoding="utf-8-sig"), re.M)
            if m and m.group(1).strip().strip('"'):
                return m.group(1).strip().strip('"')
    return None


def _coverr_h() -> dict:
    k = _env_key(("COVERR_API_KEY",), r"^COVERR[A-Z_]*\s*=\s*(.+)$")
    if not k:
        raise SystemExit("không thấy Coverr key (COVERR_API_KEY trong .local.env)")
    return {"Authorization": f"Bearer {k}"}


def _pexels_h() -> dict:
    sys.path.insert(0, str(ROOT / "motion" / "long"))
    import pexels
    return {"Authorization": pexels.key()}


def _index() -> dict:
    return json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else {}


def _save_index(idx: dict) -> None:
    CLIPS.mkdir(parents=True, exist_ok=True)
    INDEX.write_text(json.dumps(idx, ensure_ascii=False, indent=1), encoding="utf-8")


def search(q: str, srcs=PROVIDERS, n: int = 12) -> list[dict]:
    import httpx
    out = []
    if "pexels" in srcs:
        r = httpx.get("https://api.pexels.com/videos/search", headers=_pexels_h(), timeout=30,
                      params={"query": q, "orientation": "portrait", "per_page": n, "size": "medium"})
        r.raise_for_status()
        for v in r.json()["videos"]:
            out.append({"ref": f"pexels:{v['id']}", "dur": v["duration"], "author": v["user"]["name"],
                        "title": v["url"].rstrip("/").split("/")[-1][:60], "poster": v.get("image", ""),
                        "files": [{"w": f["width"], "h": f["height"], "link": f["link"]} for f in v["video_files"] if f.get("width")]})
    if "coverr" in srcs:
        r = httpx.get("https://api.coverr.co/videos", headers=_coverr_h(), timeout=30,
                      params={"query": q, "page_size": n, "urls": "true"})
        r.raise_for_status()
        for v in r.json().get("hits") or []:
            if v.get("is_ai_generated") or v.get("is_premium"):
                continue
            out.append({"ref": f"coverr:{v['id']}", "dur": float(v.get("duration") or 0), "author": "Coverr",
                        "title": v.get("title", "")[:60], "poster": v.get("poster", ""),
                        "files": [{"w": v.get("max_width") or 0, "h": v.get("max_height") or 0,
                                   "link": (v.get("urls") or {}).get("mp4_download") or (v.get("urls") or {}).get("mp4")}]})
    idx = _index()
    for c in out:
        idx[c["ref"]] = c
    _save_index(idx)
    return out


def credit(c: dict) -> str:
    prov = c["ref"].split(":")[0]
    return f"Video: Pexels — {c['author']}" if prov == "pexels" else f"Video: Coverr — {c['title']}"


MIN_SHARP = 0.5   # cạnh ngắn dưới nửa mức cần -> phóng hơn 2 lần, nhoè thấy rõ: dừng


def pick_file(files: list[dict], need: int, ref: str = "") -> dict:
    """File để tải: bản NHẸ NHẤT có cạnh ngắn >= need; không bản nào đủ thì bản LỚN NHẤT.

    Lỗi 28/10/2026 (retro CK pilot P4): khóa sắp xếp cũ (thiếu chuẩn, cạnh dài) khi mọi bản đều dưới
    chuẩn lại chọn bản NHỎ nhất -- clip 7154241 có bản 1066x1920 nhưng bị tải bản 238x426 rồi phóng toàn khung.
    Bản lớn nhất vẫn dưới MIN_SHARP x need thì dừng, không âm thầm dựng clip nhoè."""
    fs = [f for f in files if f.get("link") and f.get("w") and f.get("h")]
    if not fs:
        raise SystemExit(f"{ref}: không có file tải được")
    short = lambda f: min(f["w"], f["h"])
    ok = [f for f in fs if short(f) >= need]
    if ok:
        return min(ok, key=lambda f: max(f["w"], f["h"]))
    best = max(fs, key=lambda f: (short(f), max(f["w"], f["h"])))
    if short(best) < MIN_SHARP * need:
        raise SystemExit(f"{ref}: bản lớn nhất chỉ {best['w']}x{best['h']}, cần cạnh ngắn >= {need} "
                         f"(tối thiểu {int(MIN_SHARP * need)}) -- chọn clip khác")
    return best


def ensure(ref: str, ffmpeg: str = "ffmpeg", slot: dict | None = None, credit_text: str | None = None) -> dict:
    """Clip đã cắt sẵn (tải + cắt nếu chưa có). Trả {src (đường dẫn trong project HyperFrames), dur, credit}.
    slot (Short phối, 12/10/2026): {"name", "box": (x, y, w, h)} -- ô clip sẽ hiện (toàn khung hoặc cửa sổ của look).
    motion/mediafit.py quyết định phủ kín hay đặt trọn hình trên nền nhoè theo TỈ LỆ NGUỒN so với ô; kết quả nằm đúng
    vị trí ô trên khung 1080x1920 (file <id>.<name>.mp4). Không có slot -> cắt giữa 1080x1920 như cũ."""
    import httpx
    prov, cid = parse(ref)
    local = None
    if prov == "local":
        local = local_path(cid)
        if not local.is_file():
            raise SystemExit(f"{ref}: không thấy file {local}")
        cid = _file_key(local)
    dst = CLIPS / (f"{prov}-{cid}.{slot['name']}.mp4" if slot else f"{prov}-{cid}.mp4")
    idx = _index()
    c = idx.get(ref) if local is None else {"ref": ref, "author": "", "title": ""}
    if c is None:
        if prov == "pexels":
            r = httpx.get(f"https://api.pexels.com/videos/videos/{cid}", headers=_pexels_h(), timeout=30)
            r.raise_for_status()
            v = r.json()
            c = {"ref": ref, "dur": v["duration"], "author": v["user"]["name"], "title": v["url"].rstrip("/").split("/")[-1][:60],
                 "files": [{"w": f["width"], "h": f["height"], "link": f["link"]} for f in v["video_files"] if f.get("width")]}
        else:
            r = httpx.get(f"https://api.coverr.co/videos/{cid}", headers=_coverr_h(), timeout=30, params={"urls": "true"})
            r.raise_for_status()
            v = r.json()
            if v.get("is_ai_generated") or v.get("is_premium"):
                raise SystemExit(f"{ref}: clip do AI tạo hoặc premium -- không dùng")
            c = {"ref": ref, "dur": float(v.get("duration") or 0), "author": "Coverr", "title": v.get("title", "")[:60],
                 "files": [{"w": v.get("max_width") or 0, "h": v.get("max_height") or 0,
                            "link": (v.get("urls") or {}).get("mp4_download") or (v.get("urls") or {}).get("mp4")}]}
        idx[ref] = c
        _save_index(idx)
    if dst.exists() and _is_hdr(ffmpeg, dst)[0]:   # clip cu da cat nhung van HDR -> chuyen SDR (giu ban .hdr.bak.mp4)
        bak = CLIPS / f"{prov}-{cid}.hdr.bak.mp4"
        if not bak.exists():
            shutil.copy2(dst, bak)
        transcode(ffmpeg, bak, dst)
    raw = local
    if not dst.exists() and local is None:
        # toàn khung cần cạnh ngắn 1080; ô cửa sổ cần cạnh ngắn của ô (tối đa 1080)
        need = min(1080, min(slot["box"][2], slot["box"][3])) if slot else 1080
        f0 = pick_file(c["files"], need, ref)
        raw = CLIPS / f"{prov}-{cid}.src.mp4"
        CLIPS.mkdir(parents=True, exist_ok=True)
        with httpx.stream("GET", f0["link"], timeout=180, follow_redirects=True) as r:
            r.raise_for_status()
            with open(raw, "wb") as fh:
                for ch in r.iter_bytes():
                    fh.write(ch)
    if not dst.exists():
        CLIPS.mkdir(parents=True, exist_ok=True)
        try:
            if slot:
                sys.path.insert(0, str(ROOT / "motion"))
                import mediafit
                x, y, bw, bh = slot["box"]
                hdr, trc = _is_hdr(ffmpeg, raw)
                pre = _SDR_VF.format(tin=trc if trc in _HDR_TRC else "bt709") if hdr else ""
                mode = mediafit.fit_video(raw, dst, bw, bh, canvas=(1080, 1920), pos=(x, y), ffmpeg=ffmpeg, pre_vf=pre)
                sw, sh = mediafit.probe(raw, ffprobe_for(ffmpeg))
                print(f"  mediafit: {ref} {sw}x{sh} ({mediafit.orientation(sw, sh)}) -> ô {slot['name']} {bw}x{bh}: "
                      f"{'phủ kín' if mode == 'cover' else 'đặt trọn hình trên nền nhoè'} (cắt mất nếu phủ: {mediafit.crop_loss(sw, sh, bw, bh):.0%})", flush=True)
            else:
                transcode(ffmpeg, raw, dst)
        finally:
            if local is None:
                raw.unlink(missing_ok=True)
    pr = subprocess.run([ffprobe_for(ffmpeg), "-v", "error", "-show_entries", "format=duration",
                         "-of", "csv=p=0", str(dst)], capture_output=True, text=True)
    if pr.returncode != 0 or not pr.stdout.strip():
        raise SystemExit(f"{ref}: ffprobe không đọc được {dst.name}: {pr.stderr[-300:]}")
    return {"src": f"assets/clips/{dst.name}", "dur": float(pr.stdout.strip()), "credit": credit_text or (LOCAL_CREDIT if local is not None else credit(c))}


def sheet(cands: list[dict], path: Path) -> None:
    """Bảng ảnh poster để chọn clip bằng mắt."""
    import httpx
    from PIL import Image, ImageDraw
    cells = []
    for c in cands:
        try:
            im = Image.open(io.BytesIO(httpx.get(c["poster"], timeout=30, follow_redirects=True).content)).convert("RGB")
            im.thumbnail((320, 320))
            cells.append((c, im))
        except Exception:
            continue
    if not cells:
        return
    cols = 4
    S = Image.new("RGB", (cols * 330, ((len(cells) + cols - 1) // cols) * 360), (16, 16, 16))
    d = ImageDraw.Draw(S)
    for k, (c, im) in enumerate(cells):
        x, y = (k % cols) * 330 + 5, (k // cols) * 360 + 30
        S.paste(im, (x, y))
        d.text((x, y - 24), f"{c['ref']} {c['dur']:.0f}s", fill=(120, 230, 255))
    path.parent.mkdir(parents=True, exist_ok=True)
    S.save(path, quality=82)


if __name__ == "__main__":
    import pathlib, sys  # noqa: E401
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()  # console Windows cp1252 không in được tiếng Việt (retro 2 mục 7)
    a = sys.argv[1:]
    if not a or a[0] not in ("search", "get"):
        raise SystemExit(__doc__)
    if a[0] == "search":
        srcs = tuple(a[a.index("--src") + 1].split(",")) if "--src" in a else PROVIDERS
        n = int(a[a.index("--n") + 1]) if "--n" in a else 12
        got = search(a[1], srcs, n)
        for c in got:
            print(f"{c['ref']:22s} {c['dur']:5.1f}s  {c['title']}")
        slug = re.sub(r"[^a-z0-9]+", "-", a[1].lower()).strip("-")
        sheet(got, CLIPS / "sheets" / f"{slug}.jpg")
        print("bảng poster:", CLIPS / "sheets" / f"{slug}.jpg")
    else:
        for ref in a[1:]:
            print(ref, ensure(ref))
