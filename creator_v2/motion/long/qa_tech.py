"""QA kỹ thuật trên final.mp4 của Long (#979): đoạn đen, màn trống, đứng hình, lặng tiếng. CHỈ BÁO, không chặn.

    python motion/long/qa_tech.py <topic> [--json] [--no-sheet]       # quét output/long/<topic>/final.mp4, ghi qa_tech.json
    python motion/long/qa_tech.py --file <mp4> [--topic <t>] [--out <thư mục>] [--json] [--no-sheet]
                                                                     # hiệu chỉnh trên video cũ (máy lưu trữ); không --out thì chỉ in

`build_long.py <t> final` gọi lượt quét này SAU KHI final đã ghi `ok` (lỗi của lượt quét chỉ thành một dòng cảnh báo).
Tắt: cờ `--no-qa-tech` của lệnh `final` hoặc biến môi trường `LONG_QA_TECH=0`. Giới hạn thời gian cứng:
`LONG_QA_TECH_TIMEOUT` giây (mặc định 900); hết giờ thì ghi trạng thái `timeout` và đi tiếp.

Một lượt giải mã ffmpeg gom: blackdetect + freezedetect (nhánh video đủ khung), silencedetect (âm thanh), và nhánh 4 khung/giây
thu nhỏ đưa qua ống để đo "màn trống" (cùng công thức `scripts/qa_blank.py`). KHÔNG đặt ngưỡng mới; nguồn từng số:
  - đoạn đen:  blackdetect d=2, pix_th=0.08      <- tools/ops/qa_on_mac.py (REMOTE)
  - lặng tiếng: silencedetect n=-50dB, d=2       <- tools/ops/qa_on_mac.py (REMOTE)
  - đứng hình: freezedetect n=0.003, d=12        <- scripts/freeze_check.py (n cố định, d = --max mặc định 12)
  - màn trống: THRESH, min 1.0 s, 4 khung/giây, SOFT_MAX, EDGE <- scripts/qa_blank.py (scan/classify)
Khi biết topic, mốc thời gian đổi sang chương/cảnh (data.js của chương) và các trường hợp cố ý được CHỪA (vẫn ghi vào file,
đánh dấu excused + lý do): màn hình kết (endcard), cảnh giữ hình (thẻ chương, logo, giấy trích, sổ) và cảnh biểu đồ/thẻ đang
hiện dần (qa_blank.classify). Không có topic: đoạn chạm cuối file được chừa vì nhiều khả năng là màn hình kết.

Kết quả: output/long/<topic>/qa_tech.json (gắn sha256 + kích thước final.mp4) và qa_tech_sheet.jpg (khung giữa của các đoạn
nghi vấn chưa được chừa). Mức: `đỏ` = đoạn đen, màn trống, đứng hình (cùng tính chất cổng của Short/freeze_check); `vàng` = lặng tiếng
(qa_on_mac chỉ liệt kê). Mã thoát 0 trừ khi không quét được (thiếu file/ffmpeg, lỗi, hết giờ).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

SCHEMA = 1
REPORT = "qa_tech.json"
SHEET = "qa_tech_sheet.jpg"
DEFAULT_TIMEOUT_S = 900.0
SHEET_MAX = 36          # số khung tối đa trên tờ (giới hạn khung tờ, không phải ngưỡng phát hiện)
SHEET_COLS = 4
SHEET_CELL_W = 320
END_TOL_S = 1.0         # đoạn kết thúc cách cuối file không quá chừng này coi là "chạm cuối file"

BLACK_D, BLACK_PIX_TH = 2.0, 0.08        # qa_on_mac.py
SILENCE_DB, SILENCE_D = -50.0, 2.0       # qa_on_mac.py
FREEZE_N, FREEZE_D = 0.003, 12.0         # freeze_check.py
BLANK_MIN, BLANK_FPS, BLANK_W = 1.0, 4.0, 480   # qa_blank.py (scan: mn, fps; frames: scale=480)

# Cảnh cố ý giữ hình: engine dựng khung/thẻ rồi để yên (thẻ chương, logo, màn kết, giấy trích, sổ).
HOLD_TYPES = {"chapter", "brand", "endcard", "quote", "ledger"}
LEVEL_RED, LEVEL_YELLOW = "đỏ", "vàng"
# Xếp mức cho mục đen/màn trống (#979): đo trên các khung 4 fps của chính đoạn đó, loại cảnh chỉ hạ ngưỡng "có hình" cho cảnh có nội dung chủ ý.
DRAWN_EDGE = 0.0008     # tỉ lệ điểm ảnh có biên (chênh sáng liền kề >= EDGE_DELTA) từ mức này là "có nét vẽ"
DRAWN_BRIGHT = 0.001    # hoặc tỉ lệ điểm ảnh sáng (>= BRIGHT_LUMA) từ mức này
BRIGHT_LUMA, EDGE_DELTA = 48, 16
INTENT_TYPES = {"map", "photo", "pano", "broll", "file", "print"}    # cảnh có hình chủ ý: ngưỡng một nửa
INTENT_FACTOR = 0.5
FADE_TYPES = {"myth"}      # đầu cảnh hiện dần từ đen
FADE_START_TOL, FADE_MAX_S = 1.2, 4.0
KIND_LEVEL = {"black": LEVEL_RED, "blank": LEVEL_RED, "freeze": LEVEL_RED, "silence": LEVEL_YELLOW}


def default_thresholds() -> dict:
    import qa_blank as QB
    return {
        "black": {"d": BLACK_D, "pix_th": BLACK_PIX_TH, "source": "tools/ops/qa_on_mac.py"},
        "silence": {"noise_db": SILENCE_DB, "d": SILENCE_D, "source": "tools/ops/qa_on_mac.py"},
        "freeze": {"n": FREEZE_N, "d": FREEZE_D, "source": "scripts/freeze_check.py"},
        "grade": {"drawn_edge": DRAWN_EDGE, "drawn_bright": DRAWN_BRIGHT, "bright_luma": BRIGHT_LUMA, "edge_delta": EDGE_DELTA,
                  "intent_factor": INTENT_FACTOR, "source": "#979: đặt giữa các khung rỗng cố ý (0,0000) và đoạn có hình nhỏ nhất đo trên MỘT Long thật (biên 0,0011, sáng 0,0015); n=1, chưa kiểm trên mẫu rộng; chỉ xếp mức, không lọc mục"},
        "blank": {"min": BLANK_MIN, "fps": BLANK_FPS, "width": BLANK_W, "thresh": QB.THRESH, "soft_max": QB.SOFT_MAX,
                  "edge": QB.EDGE, "source": "scripts/qa_blank.py"},
    }


# ---------------------------------------------------------------- tiện ích
def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def fmt_t(s: float) -> str:
    s = max(0.0, float(s))
    return f"{int(s // 3600):02d}:{int(s % 3600 // 60):02d}:{s % 60:05.2f}" if s >= 3600 else f"{int(s // 60):02d}:{s % 60:05.2f}"


def _num(env: str, default: float) -> float:
    try:
        v = float(os.environ.get(env, ""))
        return v if v > 0 else default
    except ValueError:
        return default


def timeout_from_env() -> float:
    return _num("LONG_QA_TECH_TIMEOUT", DEFAULT_TIMEOUT_S)


def enabled(rest=(), env=None) -> bool:
    env = os.environ if env is None else env
    return env.get("LONG_QA_TECH") != "0" and "--no-qa-tech" not in rest


# ---------------------------------------------------------------- thời gian -> chương/cảnh
def timeline(topic: str, root: Path | None = None) -> tuple[list[dict] | None, str | None]:
    """[{chapter, index, type, t0, t1}] TUYỆT ĐỐI trong final.mp4 (nối chương theo spec). Thiếu dữ liệu -> (None, lý do)."""
    root = root or ROOT
    try:
        spec = json.loads((root / "data" / "long" / topic / "spec.json").read_text(encoding="utf-8"))
        out, off = [], 0.0
        for name in spec["chapters"]:
            f = root / "output" / "long" / topic / name / "data.js"
            case = json.loads(f.read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";"))
            for i, s in enumerate(case["scenes"]):
                out.append({"chapter": name, "index": i, "type": str(s.get("type") or ""),
                            "t0": off + float(s["t0"]), "t1": off + float(s["t1"])})
            off += float(case["dur"])
        return out, None
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        return None, f"không đọc được spec/data.js của chương ({type(e).__name__}); mốc không đổi được sang chương/cảnh"


def scene_at(tl: list[dict] | None, t: float) -> dict | None:
    if not tl:
        return None
    for s in tl:
        if s["t0"] <= t < s["t1"]:
            return s
    return min(tl, key=lambda s: min(abs(t - s["t0"]), abs(t - s["t1"]))) if t <= tl[-1]["t1"] + 1.0 else None


# ---------------------------------------------------------------- ffmpeg
def _probe(video: Path, ffprobe: str, timeout: float) -> dict:
    r = subprocess.run([ffprobe, "-v", "error", "-show_entries", "stream=codec_type,width,height", "-show_entries", "format=duration",
                        "-of", "json", str(video)], capture_output=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError("ffprobe lỗi: " + (r.stderr or b"").decode("utf-8", "replace").strip()[-300:])
    j = json.loads(r.stdout.decode("utf-8", "replace"))
    vs = [s for s in j.get("streams", []) if s.get("codec_type") == "video"]
    if not vs or not vs[0].get("width"):
        raise RuntimeError("file không có luồng hình")
    dur = float((j.get("format") or {}).get("duration") or 0)
    if dur <= 0:
        raise RuntimeError("không đọc được thời lượng")
    return {"width": int(vs[0]["width"]), "height": int(vs[0]["height"]), "audio": any(s.get("codec_type") == "audio" for s in j["streams"]),
            "duration": dur}


def build_cmd(video: Path, info: dict, th: dict, ffmpeg: str, sw: int, sh: int) -> list[str]:
    b, s, f, bl = th["black"], th["silence"], th["freeze"], th["blank"]
    fg = (f"[0:v]split=2[v1][v2];"
          f"[v1]blackdetect=d={b['d']:g}:pix_th={b['pix_th']:g},freezedetect=n={f['n']:g}:d={f['d']:g}[vo];"
          f"[v2]fps={bl['fps']:g},scale={sw}:{sh}:flags=bilinear,format=rgb24[vg]")
    cmd = [ffmpeg, "-nostdin", "-hide_banner", "-nostats", "-v", "info", "-i", str(video)]
    maps = ["-map", "[vo]"]
    if info["audio"]:
        fg += f";[0:a]silencedetect=n={s['noise_db']:g}dB:d={s['d']:g}[ao]"
        maps += ["-map", "[ao]"]
    return cmd + ["-filter_complex", fg] + maps + ["-f", "null", "-", "-map", "[vg]", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]


def parse_log(log: str, dur: float) -> dict:
    """-> {black, freeze, silence: [(s, e)]}. Đoạn mở mà không có kết thúc (tới hết file) được khép bằng `dur`."""
    black = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)]
    freeze, start = [], None
    for m in re.finditer(r"freeze_(start|end): ([\d.]+)", log):
        if m.group(1) == "start":
            start = float(m.group(2))
        elif start is not None:
            freeze.append((start, float(m.group(2))))
            start = None
    if start is not None:
        freeze.append((start, dur))
    silence, start = [], None
    for m in re.finditer(r"silence_(start|end): (-?[\d.]+)", log):
        if m.group(1) == "start":
            start = max(0.0, float(m.group(2)))
        elif start is not None:
            silence.append((start, float(m.group(2))))
            start = None
    if start is not None:
        silence.append((start, dur))
    return {"black": black, "freeze": freeze, "silence": silence}


def frame_stats(buf: bytes, w: int, h: int) -> tuple[float, float, float]:
    """(độ sáng trung bình, tỉ lệ điểm sáng, tỉ lệ điểm có biên) của một khung RGB: tín hiệu đo để xếp mức đen/trống."""
    import numpy as np
    import qa_blank as QB
    x0, y0, x1, y1 = QB.mid_box(w, h)      # cùng vùng giữa với màn trống: HUD trên và phụ đề dưới có ở mọi cảnh, không tính
    g = (np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 3)[y0:y1, x0:x1].astype(np.float32)
         @ np.array([0.299, 0.587, 0.114], dtype=np.float32))
    dx = np.abs(np.diff(g, axis=1))
    dy = np.abs(np.diff(g, axis=0))
    edge = ((dx >= EDGE_DELTA).sum() + (dy >= EDGE_DELTA).sum()) / float(dx.size + dy.size)
    return float(g.mean()), float((g >= BRIGHT_LUMA).mean()), float(edge)


def run_pass(video: Path, info: dict, th: dict, ffmpeg: str, budget: float) -> tuple[dict, list[float], bool]:
    """Một lượt ffmpeg. -> (đoạn theo loại, độ nội dung từng khung blank, hết_giờ). Ném RuntimeError khi ffmpeg lỗi."""
    bl = th["blank"]
    sw = min(bl["width"], info["width"])
    sh = max(2, round(sw * info["height"] / info["width"]))
    cmd = build_cmd(video, info, th, ffmpeg, sw, sh)
    need = sw * sh * 3
    vals: list[float] = []
    stats: list[tuple[float, float, float]] = []
    try:
        import numpy as np
        from PIL import Image
        import qa_blank as QB
        measure = lambda buf: QB.content_img(Image.frombytes("RGB", (sw, sh), buf))      # noqa: E731
    except ImportError:
        measure = None      # thiếu numpy/Pillow: bỏ nhánh màn trống, các nhánh khác vẫn chạy
    with tempfile.TemporaryFile() as errf:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errf, stdin=subprocess.DEVNULL)
        timed = threading.Event()

        def _kill():
            timed.set()
            try:
                proc.kill()
            except OSError:
                pass
        timer = threading.Timer(max(1.0, budget), _kill)
        timer.start()
        try:
            while True:
                buf = b""
                while len(buf) < need:
                    chunk = proc.stdout.read(need - len(buf))
                    if not chunk:
                        break
                    buf += chunk
                if len(buf) < need:
                    break
                if measure:
                    vals.append(measure(buf))
                    stats.append(frame_stats(buf, sw, sh))
        except BaseException:      # Ctrl+C hoặc lỗi đo khung: dừng ffmpeg ngay, không chờ nó quét hết file
            try:
                proc.kill()
            except OSError:
                pass
            raise
        finally:
            timer.cancel()
            try:
                proc.stdout.close()
            except OSError:
                pass
            proc.wait()
        if timed.is_set():
            return {}, [], True
        errf.seek(0)
        log = errf.read().decode("utf-8", "replace")
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg thoát mã {proc.returncode}: " + log.strip()[-300:])
    segs = parse_log(log, info["duration"])
    if measure:
        import qa_blank as QB
        segs["blank"] = QB.runs_of(vals, bl["min"], bl["fps"])
        segs["frame_stats"], segs["fps"] = stats, bl["fps"]
    else:
        segs["blank"] = None
    return segs, vals, False


# ---------------------------------------------------------------- gom mục, chừa
def _excuse(kind: str, s: float, e: float, dur: float, tl: list[dict] | None) -> str | None:
    edge = default_thresholds()["blank"]["edge"]
    if tl:
        for sc in tl:
            inside = sc["t0"] - edge <= s and e <= sc["t1"] + edge
            if inside and sc["type"] == "endcard":
                return "màn hình kết (cảnh endcard)"
            if inside and kind == "freeze" and sc["type"] in HOLD_TYPES:
                return f"cảnh cố ý giữ hình ({sc['type']})"
        return None
    if e >= dur - END_TOL_S:
        return "chạm cuối file, nhiều khả năng màn hình kết (chưa có topic để xác nhận)"
    return None


def _merge_black_blank(black, blank) -> list[tuple[float, float, list[dict]]]:
    """Gộp đoạn đen và màn trống chồng thời gian thành một sự kiện (hợp của các đoạn). -> [(s, e, [{kind,start,end}])]."""
    parts = sorted([(s, e, "black") for s, e in black] + [(s, e, "blank") for s, e in blank])
    out: list[list] = []
    for s, e, k in parts:
        if out and s < out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
            out[-1][2].append({"kind": k, "start": round(s, 2), "end": round(e, 2)})
        else:
            out.append([s, e, [{"kind": k, "start": round(s, 2), "end": round(e, 2)}]])
    return [(s, e, p) for s, e, p in out]


def measure_span(stats, fps: float, s: float, e: float) -> dict | None:
    """Trung vị (độ sáng, tỉ lệ sáng, tỉ lệ biên) trên các khung 4 fps nằm trong [s, e]. None khi không có số đo."""
    if not stats:
        return None
    lo, hi = int(s * fps), max(int(s * fps) + 1, int(e * fps + 0.999))
    seg = stats[lo:hi]
    if not seg:
        return None
    import statistics as st
    return {"frames": len(seg), "mean_luma": round(st.median(x[0] for x in seg), 2),
            "bright_frac": round(st.median(x[1] for x in seg), 4), "edge_frac": round(st.median(x[2] for x in seg), 4)}


def grade(kind_span: tuple[float, float], sc: dict | None, m: dict | None) -> tuple[str, str]:
    """Mức cho mục đen/trống chưa được chừa: đỏ nếu đoạn thật sự không có hình; vàng nếu đo thấy nét vẽ/vùng sáng
    (ảnh tối, bản đồ nền tối) hoặc là đầu cảnh đang hiện dần. -> (mức, lý do)."""
    s, e = kind_span
    ty = sc["type"] if sc else ""
    if m is not None:
        f = INTENT_FACTOR if ty in INTENT_TYPES else 1.0
        if m["edge_frac"] >= DRAWN_EDGE * f or m["bright_frac"] >= DRAWN_BRIGHT * f:
            return LEVEL_YELLOW, (f"đo thấy có hình (biên {m['edge_frac']:.3f}, vùng sáng {m['bright_frac']:.3f}, "
                                  f"độ sáng TB {m['mean_luma']:.0f})" + (f" trên cảnh {ty}" if ty else "") + ": nhiều khả năng ảnh/bản đồ tối")
    if sc and ty in FADE_TYPES and abs(s - sc["t0"]) <= FADE_START_TOL and e - s <= FADE_MAX_S and e < sc["t1"] - EDGE_END:
        return LEVEL_YELLOW, f"đầu cảnh {ty} đang hiện dần rồi có hình trở lại"
    if m is None:
        return LEVEL_RED, "không đo được nội dung đoạn (thiếu numpy/Pillow)"
    return LEVEL_RED, (f"đoạn không có hình (biên {m['edge_frac']:.3f}, vùng sáng {m['bright_frac']:.3f}, "
                       f"độ sáng TB {m['mean_luma']:.0f})" + (f" trên cảnh {ty}" if ty else ""))


EDGE_END = 0.3


def make_items(segs: dict, dur: float, tl: list[dict] | None) -> list[dict]:
    items = []
    blank_soft = []
    if segs.get("blank"):
        import qa_blank as QB
        sp = [(a["t0"], a["t1"], a["type"]) for a in (tl or []) if a["type"] in (QB.CHART_DRAW | QB.CARD_FRAME)]
        hard, blank_soft = QB.classify(segs["blank"], sp)
        segs = dict(segs, blank=hard)
    stats, fps = segs.get("frame_stats"), float(segs.get("fps") or BLANK_FPS)
    for s, e, parts in _merge_black_blank(segs.get("black") or [], segs.get("blank") or []):
        kinds = sorted({p["kind"] for p in parts}, key=("black", "blank").index)
        it = _item(kinds[0], s, e, dur, tl, _excuse(kinds[0], s, e, dur, tl))
        it["kinds"], it["parts"] = kinds, parts
        m = measure_span(stats, fps, s, e)
        it["measure"] = m
        if not it["excused"]:
            sc = scene_at(tl, (s + e) / 2)
            it["level"], it["level_reason"] = grade((s, e), sc, m)
        items.append(it)
    for kind in ("freeze", "silence"):
        for s, e in segs.get(kind) or []:
            items.append(_item(kind, s, e, dur, tl, _excuse(kind, s, e, dur, tl)))
    for s, e, ty in blank_soft:
        items.append(_item("blank", s, e, dur, tl, f"{'biểu đồ' if ty in ('candles', 'race') else 'thẻ'} {ty} đang hiện dần"))
    items.sort(key=lambda x: (x["start"], x["kind"]))
    return items


def _item(kind, s, e, dur, tl, why):
    sc = scene_at(tl, (s + e) / 2)
    return {"kind": kind, "start": round(s, 2), "end": round(e, 2), "duration": round(e - s, 2),
            "chapter": sc["chapter"] if sc else None, "scene_index": sc["index"] if sc else None,
            "scene_type": sc["type"] if sc else None, "level": KIND_LEVEL[kind],
            "excused": why is not None, "excuse_reason": why}


def summarize(items: list[dict]) -> dict:
    live = [i for i in items if not i["excused"]]
    return {"red": sum(i["level"] == LEVEL_RED for i in live), "yellow": sum(i["level"] == LEVEL_YELLOW for i in live),
            "excused": len(items) - len(live),
            "by_kind": {k: sum(i["kind"] == k for i in live) for k in KIND_LEVEL}}


# ---------------------------------------------------------------- tờ khung hình
def pick_for_sheet(items: list[dict], limit: int = SHEET_MAX) -> list[dict]:
    """Đoạn nghi vấn chưa chừa, đỏ trước vàng; bỏ đoạn có khung giữa đã nằm trong đoạn được chọn (đen thường kéo theo đứng hình/trống)."""
    live = sorted((i for i in items if not i["excused"]), key=lambda i: (i["level"] != LEVEL_RED, i["start"]))
    chosen: list[dict] = []
    for i in live:
        mid = (i["start"] + i["end"]) / 2
        if any(c["start"] <= mid <= c["end"] for c in chosen):
            continue
        chosen.append(i)
        if len(chosen) >= limit:
            break
    return sorted(chosen, key=lambda i: i["start"])


def make_sheet(video: Path, picks: list[dict], out: Path, ffmpeg: str, deadline: float) -> bool:
    from PIL import Image, ImageDraw
    cells = []
    for it in picks:
        left = deadline - time.monotonic()
        if left < 2:
            break
        t = (it["start"] + it["end"]) / 2
        r = subprocess.run([ffmpeg, "-nostdin", "-hide_banner", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
                            "-vf", f"scale={SHEET_CELL_W}:-2", "-f", "image2pipe", "-c:v", "png", "pipe:1"],
                           capture_output=True, timeout=min(60, left))
        if r.returncode != 0 or not r.stdout:
            continue
        import io
        cells.append((Image.open(io.BytesIO(r.stdout)).convert("RGB"), it))
    if not cells:
        return False
    ch = max(c.size[1] for c, _ in cells) + 18
    rows = (len(cells) + SHEET_COLS - 1) // SHEET_COLS
    sheet = Image.new("RGB", (SHEET_COLS * SHEET_CELL_W, rows * ch), (24, 24, 24))
    d = ImageDraw.Draw(sheet)
    for n, (img, it) in enumerate(cells):
        x, y = (n % SHEET_COLS) * SHEET_CELL_W, (n // SHEET_COLS) * ch
        sheet.paste(img, (x, y + 18))
        tag = f"{it['kind']} {fmt_t(it['start'])} {it['duration']:.0f}s" + (f" {it['chapter']}" if it["chapter"] else "")
        d.text((x + 4, y + 3), tag, fill=(255, 90, 90) if it["level"] == LEVEL_RED else (255, 210, 80))
    tmp = out.with_name(f".{out.stem}-{os.getpid()}{out.suffix}")
    try:
        sheet.save(tmp, "JPEG", quality=85)
        os.replace(tmp, out)
    finally:
        tmp.unlink(missing_ok=True)
    return True


# ---------------------------------------------------------------- điểm vào thư viện
def _atomic_json(path: Path, data: dict) -> None:
    tmp = path.with_name(f".{path.stem}-{os.getpid()}{path.suffix}")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def scan_video(video, topic: str | None = None, *, root: Path | None = None, ffmpeg: str = "ffmpeg", ffprobe: str = "ffprobe",
               timeout: float | None = None, thresholds: dict | None = None, out_dir: Path | None = None,
               make_sheet_file: bool = True) -> dict:
    """Quét một file mp4, trả báo cáo (dict). KHÔNG ném lỗi quét: lỗi/hết giờ thành status `error`/`timeout`.
    Riêng Ctrl+C: ghi báo cáo `error` ("bị ngắt") rồi NÉM LẠI, để lệnh và chuỗi lệnh bên ngoài dừng thật.
    `out_dir` có thì ghi qa_tech.json (nguyên tử) và qa_tech_sheet.jpg ở đó. `thresholds` chỉ để test/hiệu chỉnh ghi đè."""
    video = Path(video)
    t0 = time.monotonic()
    budget = timeout if timeout else timeout_from_env()
    deadline = t0 + budget
    th = thresholds or default_thresholds()
    rep = {"schema": SCHEMA, "topic": topic, "ran_at": datetime.now().astimezone().isoformat(timespec="seconds"),
           "file": {"name": video.name, "sha256": None, "size_bytes": None}, "duration_s": None, "thresholds": th, "status": "error",
           "error": None, "timeline_note": None, "items": [], "summary": summarize([]), "sheet": None, "elapsed_s": None}
    interrupted = None
    try:
        rep["file"]["size_bytes"] = video.stat().st_size
        rep["file"]["sha256"] = sha256_of(video)
        info = _probe(video, ffprobe, max(5.0, budget))
        rep["duration_s"] = round(info["duration"], 2)
        tl = None
        if topic:
            tl, rep["timeline_note"] = timeline(topic, root)
        segs, _vals, timed_out = run_pass(video, info, th, ffmpeg, deadline - time.monotonic())
        if timed_out:
            rep["status"] = "timeout"
            rep["error"] = f"quá {budget:g} giây; kết quả chưa đủ, bỏ qua"
        else:
            rep["items"] = make_items(segs, info["duration"], tl)
            rep["summary"] = summarize(rep["items"])
            rep["status"] = "ok"
            if segs.get("blank") is None:
                rep["timeline_note"] = ((rep["timeline_note"] or "") + " không đo màn trống: thiếu numpy/Pillow").strip()
            if out_dir is not None and make_sheet_file:
                picks = pick_for_sheet(rep["items"])
                if picks and make_sheet(video, picks, Path(out_dir) / SHEET, ffmpeg, deadline):
                    rep["sheet"] = SHEET
    except BaseException as e:      # noqa: BLE001  (Ctrl+C: ghi trạng thái xuống file rồi ném lại ở cuối hàm)
        rep["status"], rep["error"] = "error", f"{type(e).__name__}: {e}"[:400]
        if isinstance(e, KeyboardInterrupt):
            rep["error"] = "bị ngắt (Ctrl+C)"
            interrupted = e
    rep["elapsed_s"] = round(time.monotonic() - t0, 1)
    if out_dir is not None:
        out_dir = Path(out_dir)
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
            if not rep["sheet"]:
                (out_dir / SHEET).unlink(missing_ok=True)      # tờ cũ của file khác không được nằm cạnh báo cáo mới
            _atomic_json(out_dir / REPORT, rep)
        except OSError as e:
            rep["error"] = ((rep["error"] or "") + f" không ghi được {REPORT}: {e}").strip()
    if interrupted is not None:
        raise interrupted      # không nuốt Ctrl+C: người bấm muốn dừng cả lệnh, không chỉ lượt quét
    return rep


def one_line(rep: dict, rel: str = REPORT) -> str:
    s = rep["summary"]
    if rep["status"] != "ok":
        return f"qa_tech: {rep['status']} sau {rep['elapsed_s']} s ({rep.get('error')}); không chặn"
    return f"qa_tech: {s['red']} đỏ, {s['yellow']} vàng, {s['excused']} chừa ({rep['elapsed_s']} s) -> {rel}"


def red_lines(rep: dict, limit: int = 3) -> list[str]:
    reds = [i for i in rep["items"] if not i["excused"] and i["level"] == LEVEL_RED]
    out = []
    for i in reds[:limit]:
        where = f" {i['chapter']}" + (f" cảnh {i['scene_index']} ({i['scene_type']})" if i["scene_type"] else "") if i["chapter"] else ""
        out.append(f"  ! qa_tech đỏ: {i['kind']} {fmt_t(i['start'])} -> {fmt_t(i['end'])} ({i['duration']:.1f}s){where}")
    if len(reds) > limit:
        out.append(f"  ! qa_tech đỏ: còn {len(reds) - limit} mục nữa trong {REPORT}")
    return out


def run_after_final(topic: str, od: Path, *, ffmpeg: str = "ffmpeg", ffprobe: str = "ffprobe", root: Path | None = None,
                    rest=(), env=None, printer=print, scanner=None) -> dict | None:
    """Gọi từ `build_long.py final` sau khi final ghi `ok`. In tối đa vài dòng. Có thể ném lỗi (bên gọi bọc try/except)."""
    if not enabled(rest, env):
        printer("  qa_tech: tắt (--no-qa-tech hoặc LONG_QA_TECH=0)")
        return None
    od = Path(od)
    printer(f"  qa_tech: đang quét final.mp4 (một lượt ffmpeg, tối đa {timeout_from_env():g} s; tắt: --no-qa-tech)")
    rep = (scanner or scan_video)(od / "final.mp4", topic, root=root, ffmpeg=ffmpeg, ffprobe=ffprobe, out_dir=od)
    printer("  " + one_line(rep))
    for ln in red_lines(rep):
        printer(ln)
    return rep


# ---------------------------------------------------------------- đọc cho publish_long / preflight
def publish_notes(od: Path) -> tuple[list[str], list[str]]:
    """-> (dòng tóm tắt, cảnh báo) từ qa_tech.json cạnh final.mp4. Không ném lỗi, không từ chối gì."""
    od = Path(od)
    topic = od.name
    redo = f"python motion/long/qa_tech.py {topic}"
    rp, fin = od / REPORT, od / "final.mp4"
    try:
        if not rp.is_file():
            return [], [f"chưa có {REPORT}: final.mp4 chưa qua QA kỹ thuật tự động (chạy: {redo})"]
        try:
            rep = json.loads(rp.read_text(encoding="utf-8"))
            if not isinstance(rep, dict):
                raise ValueError("không phải đối tượng JSON")
        except (OSError, ValueError) as e:
            return [], [f"{REPORT} không đọc được ({e}); chạy lại: {redo}"]
        warns = []
        recorded = (rep.get("file") or {}).get("sha256")
        if fin.is_file():
            if recorded != sha256_of(fin):
                warns.append(f"{REPORT} không khớp final.mp4 hiện tại (sha256 khác: đã dựng lại sau khi quét?); chạy lại: {redo}")
        else:
            warns.append("thiếu final.mp4 để đối chiếu sha256 của qa_tech.json")
        if rep.get("status") != "ok":
            warns.append(f"{REPORT} trạng thái {rep.get('status')!r} ({rep.get('error')}): lượt QA kỹ thuật chưa xong; chạy lại: {redo}")
        reds = [i for i in rep.get("items") or [] if not i.get("excused") and i.get("level") == LEVEL_RED]
        for i in reds[:5]:
            where = f", {i.get('chapter')}" if i.get("chapter") else ""
            warns.append(f"QA kỹ thuật đỏ: {i.get('kind')} {fmt_t(i.get('start', 0))} -> {fmt_t(i.get('end', 0))}{where}; xem {SHEET}")
        if len(reds) > 5:
            warns.append(f"QA kỹ thuật đỏ: còn {len(reds) - 5} mục nữa trong {REPORT}")
        s = rep.get("summary") or {}
        line = (f"QA kỹ thuật ({rep.get('ran_at', '?')}): {s.get('red', '?')} đỏ, {s.get('yellow', '?')} vàng, "
                f"{s.get('excused', '?')} chừa; trạng thái {rep.get('status')}")
        return [line], warns
    except Exception as e:      # noqa: BLE001  (đọc để báo thôi, không bao giờ làm hỏng lệnh đăng)
        return [], [f"không đọc được kết quả QA kỹ thuật ({type(e).__name__}: {e})"]


# ---------------------------------------------------------------- CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="QA kỹ thuật trên final.mp4 (chỉ báo)")
    ap.add_argument("topic", nargs="?")
    ap.add_argument("--file", help="quét một file mp4 bất kỳ (hiệu chỉnh trên video cũ)")
    ap.add_argument("--topic", dest="topic_opt", help="với --file: topic để đổi mốc sang chương/cảnh")
    ap.add_argument("--out", help="với --file: thư mục ghi qa_tech.json và tờ khung hình (không có thì chỉ in)")
    ap.add_argument("--json", action="store_true", help="in báo cáo JSON")
    ap.add_argument("--no-sheet", action="store_true", help="không dựng tờ khung hình")
    a = ap.parse_args(argv)
    if a.file:
        video, topic, out = Path(a.file), a.topic_opt or a.topic, Path(a.out) if a.out else None
    elif a.topic:
        topic = a.topic
        out = ROOT / "output" / "long" / topic
        video = out / "final.mp4"
    else:
        ap.error("cần <topic> hoặc --file <mp4>")
    if not video.is_file():
        print(f"không thấy {video.name}", file=sys.stderr)
        return 2
    ff = os.environ.get("FFMPEG_DIR")
    ffmpeg = str(Path(ff) / "ffmpeg") if ff else "ffmpeg"
    ffprobe = str(Path(ff) / "ffprobe") if ff else "ffprobe"
    rep = scan_video(video, topic, ffmpeg=ffmpeg, ffprobe=ffprobe, out_dir=out, make_sheet_file=not a.no_sheet)
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        print(one_line(rep, str(out / REPORT) if out else "(không ghi file)"))
        for i in rep["items"]:
            tag = f" [chừa: {i['excuse_reason']}]" if i["excused"] else ""
            where = f" {i['chapter']} cảnh {i['scene_index']} ({i['scene_type']})" if i["chapter"] else ""
            print(f"  {i['level']:5} {i['kind']:7} {fmt_t(i['start'])} -> {fmt_t(i['end'])} ({i['duration']:.1f}s){where}{tag}")
        if rep.get("timeline_note"):
            print("  ghi chú:", rep["timeline_note"])
        if rep.get("sheet"):
            print(f"  tờ khung hình: {out / rep['sheet']}")
    return 0 if rep["status"] == "ok" else 2


if __name__ == "__main__":
    from factory.console import utf8_console  # noqa: E402
    utf8_console()
    raise SystemExit(main())
