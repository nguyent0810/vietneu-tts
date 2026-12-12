"""Cổng QA Short v2 (trước khi coi là xong) + tờ khung 1 khung/giây.

Sáu cổng (PO 12/12/2026, nâng cấp lớp vẽ đè):
  (a) chuyển động trung vị ≥ 15 px/s — chênh lệch điểm ảnh trung bình giữa hai khung cách 1 s, khung thu về 90×160
      xám (cùng cách đo scratchpad style/*/motion.json: đối thủ nổ 26–42, Short cũ 0,9–1,1). MỀM khi (f) đạt:
      dưới 15 nhưng ≥ 8 px/s thì chỉ CẢNH BÁO. Lý do: đo 1 khung/giây trên ảnh 90×160 bỏ lọt cú cắt/nét vẽ rơi giữa hai
      mẫu và chấm thấp tranh sơn dầu tối dù vẫn phóng/lia đủ; (f) đếm đúng cái người xem thấy đổi (do builder tự
      phát ra). Sàn 8 px/s vẫn chặn video gần như đứng hình (Short cũ ~1).
  (b) không cảnh nào > 5 s (trừ thẻ kết);
  (c) tiêu đề ≤ 35 ký tự;
  (d) độ to −14 ± 1 LUFS (thêm: đỉnh thật ≤ −1 dBTP);
  (e) nhạc ở khe giữa câu NGHE ĐƯỢC nhưng dưới giọng: −32…−18 dB, và giọng cao hơn nhạc ≥ 8 dB lúc đọc (đối thủ thắng
      để nhạc −15…−30 dB; bỏ luật cũ ≤ −45 dB). Không nhạc (music "none") -> bỏ qua;
  (f) nhịp sự kiện hình: cú cắt + nét vẽ đè + chụm phụ đề có từ khoá + nhãn pill (tính từ timeline builder phát ra, không
      đo điểm ảnh) — khoảng trống dài nhất ≤ 2,5 s và trung bình ≥ 1 sự kiện / 2 s, trước thẻ kết.
"""
from __future__ import annotations

import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from .spec import TITLE_MAX, nfc

MOTION_MIN = 15.0
SCENE_MAX_S = 5.0
LUFS_TARGET, LUFS_TOL = -14.0, 1.0
TP_MAX = -1.0
MOTION_FLOOR = 8.0          # (a) mềm: dưới mức này luôn trượt dù (f) đạt
GAP_MIN_DB, GAP_MAX_DB = -32.0, -18.0
VOICE_OVER_MUSIC_MIN_DB = 8.0
EVENT_MAX_GAP_S = 2.5
EVENT_MIN_RATE = 0.5        # sự kiện / giây
EVENT_MERGE_S = 0.15        # sự kiện cách nhau dưới mức này tính là một
PROBE_W, PROBE_H = 90, 160


@dataclass
class Gate:
    name: str
    ok: bool
    value: object
    limit: str
    note: str = ""
    warn: bool = False


def frame_diffs(frames: np.ndarray) -> list[float]:
    """frames: (n, h, w) xám 0..255 lấy mỗi 1 s. Trả chênh lệch trung bình |f[i+1]-f[i]| (px/s)."""
    f = frames.astype(np.float32)
    return [round(float(np.abs(f[i + 1] - f[i]).mean()), 2) for i in range(len(f) - 1)]


def probe_frames(mp4: Path, *, until: float | None = None) -> np.ndarray:
    """Khung 1 fps thu 90×160 xám (đến `until` giây nếu có)."""
    cmd = ["ffmpeg", "-v", "error", "-i", str(mp4)]
    if until:
        cmd += ["-t", f"{until:.3f}"]
    cmd += ["-vf", f"fps=1,scale={PROBE_W}:{PROBE_H},format=gray", "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (PROBE_W * PROBE_H)
    return np.frombuffer(raw[: n * PROBE_W * PROBE_H], dtype=np.uint8).reshape(n, PROBE_H, PROBE_W)


def motion_stats(diffs: list[float]) -> dict:
    if not diffs:
        return {"motion_median_px": 0.0, "motion_mean_px": 0.0, "diff_series": []}
    return {"motion_median_px": round(float(np.median(diffs)), 2), "motion_mean_px": round(float(np.mean(diffs)), 2),
            "diff_series": diffs}


def visual_events(tl: dict) -> list[dict]:
    """Sự kiện hình rời rạc builder đã phát ra trước thẻ kết: mở cảnh/cắt (cả khung reframe), nét vẽ đè, chụm phụ đề có
    từ khoá (bật vàng), nhãn pill mới. Sự kiện cách nhau < EVENT_MERGE_S gộp làm một. Trả [{"t", "kind"}] theo t."""
    end = float(tl["card_start"])
    raw = [(float(sc["t0"]), "open" if j == 0 else ("whip" if sc.get("transition") == "whip" else "cut"))
           for j, sc in enumerate(tl.get("scenes", []))]
    raw += [(float(o["t0"]), o["type"]) for o in tl.get("overlays", [])]
    raw += [(float(c["t0"]), "keyword") for c in tl.get("captions", []) if any(w.get("kw") for w in c["words"])]
    raw += [(float(lab["t0"]), "label") for lab in tl.get("labels", [])]
    out: list[dict] = []
    for t, kind in sorted(x for x in raw if x[0] < end - 1e-6):
        if out and t - out[-1]["t"] < EVENT_MERGE_S - 1e-6:
            out[-1]["kind"] += "+" + kind
            continue
        out.append({"t": round(t, 3), "kind": kind})
    return out


def event_stats(times: list[float], card_start: float) -> dict:
    """Khoảng trống dài nhất giữa hai sự kiện liên tiếp (tính cả đoạn từ 0 tới sự kiện đầu và từ sự kiện cuối tới thẻ
    kết) và tần suất sự kiện/giây trên [0, card_start)."""
    ts = sorted(t for t in times if 0 <= t < card_start)
    edges = [0.0, *ts, float(card_start)]
    gaps = [b - a for a, b in zip(edges, edges[1:])]
    worst = max(range(len(gaps)), key=gaps.__getitem__) if gaps else 0
    return {"n_events": len(ts), "max_gap_s": round(max(gaps), 3) if gaps else 0.0,
            "max_gap_at": round(edges[worst], 3) if gaps else 0.0,
            "events_per_s": round(len(ts) / card_start, 3) if card_start > 0 else 0.0}


def voice_over_music_db(speech_db: float | None, gap_db: float | None) -> float | None:
    """Giọng cao hơn nhạc bao nhiêu dB lúc đọc, ước từ bản trộn cuối: mức RMS đoạn đọc (= giọng + nhạc) trừ đi mức khe
    (= nhạc, không ducking): 10·log10(10^(Δ/10) − 1). Δ ≤ 0 -> −99."""
    if speech_db is None or gap_db is None:
        return None
    d = speech_db - gap_db
    if d <= 0.01:
        return -99.0
    return round(10 * float(np.log10(10 ** (d / 10) - 1)), 1)


def evaluate(*, motion_median: float, scene_durations: list[float], title: str, lufs: float, true_peak: float,
             gap_db: float | None, voice_margin_db: float | None = None, has_music: bool = True,
             events: dict | None = None) -> list[Gate]:
    """Thuần: từ số đo -> danh sách cổng. Không đọc file. `events` = event_stats(...) (None: timeline cũ, không có
    cổng (f) và (a) giữ cứng)."""
    longest = max(scene_durations) if scene_durations else 0.0
    t = nfc(title).strip()
    ev_ok = None
    if events is not None:
        ev_ok = bool(events["max_gap_s"] <= EVENT_MAX_GAP_S + 1e-6 and events["events_per_s"] >= EVENT_MIN_RATE - 1e-6)
    if motion_median >= MOTION_MIN:
        motion = Gate("a_motion", True, round(motion_median, 2), f">= {MOTION_MIN} px/s")
    elif ev_ok and motion_median >= MOTION_FLOOR:
        motion = Gate("a_motion", True, round(motion_median, 2), f">= {MOTION_MIN} px/s (mềm: >= {MOTION_FLOOR} khi f đạt)",
                      "CẢNH BÁO chuyển động thấp, nhịp sự kiện (f) bù", warn=True)
    else:
        motion = Gate("a_motion", False, round(motion_median, 2),
                      f">= {MOTION_MIN} px/s" + (f" (mềm: >= {MOTION_FLOOR} khi f đạt)" if events is not None else ""))
    if not has_music:
        gap = Gate("e_gap", True, {"gap_db": gap_db}, "không nhạc", "music none: bỏ qua")
    elif gap_db is None:
        gap = Gate("e_gap", True, {"gap_db": None}, f"{GAP_MIN_DB}…{GAP_MAX_DB} dB", "không có khe")
    else:
        ok = GAP_MIN_DB <= gap_db <= GAP_MAX_DB and (voice_margin_db is None or voice_margin_db >= VOICE_OVER_MUSIC_MIN_DB)
        gap = Gate("e_gap", bool(ok), {"gap_db": gap_db, "voice_over_music_db": voice_margin_db},
                   f"khe {GAP_MIN_DB}…{GAP_MAX_DB} dB, giọng >= nhạc + {VOICE_OVER_MUSIC_MIN_DB} dB",
                   "nhạc quá nhỏ (không nghe thấy)" if gap_db < GAP_MIN_DB else
                   "nhạc quá to" if gap_db > GAP_MAX_DB else
                   "nhạc lấn giọng" if not ok else "")
    gates = [
        motion,
        Gate("b_scene_len", bool(longest <= SCENE_MAX_S + 1e-6), round(longest, 2), f"<= {SCENE_MAX_S} s/cảnh (trừ thẻ kết)"),
        Gate("c_title", 0 < len(t) <= TITLE_MAX, len(t), f"<= {TITLE_MAX} ký tự", t),
        Gate("d_loudness", bool(abs(lufs - LUFS_TARGET) <= LUFS_TOL and true_peak <= TP_MAX),
             {"lufs": round(lufs, 2), "true_peak": round(true_peak, 2)}, f"{LUFS_TARGET}±{LUFS_TOL} LUFS, đỉnh <= {TP_MAX} dBTP"),
        gap,
    ]
    if events is not None:
        gates.append(Gate("f_events", bool(ev_ok), dict(events),
                          f"khoảng trống <= {EVENT_MAX_GAP_S} s, >= {EVENT_MIN_RATE} sự kiện/s (trước thẻ kết)",
                          "" if ev_ok else f"trống dài nhất từ {events['max_gap_at']} s"))
    return gates


def report(gates: list[Gate]) -> str:
    rows = [f"  [{('CẢNH BÁO' if g.warn else 'ĐẠT') if g.ok else 'LỖI'}] {g.name}: {g.value} (cần {g.limit}){' — ' + g.note if g.note else ''}" for g in gates]
    return "\n".join(rows)


def as_json(gates: list[Gate]) -> list[dict]:
    return [asdict(g) for g in gates]


def qa_sheet(mp4: Path, out_jpg: Path, *, duration: float, cols: int = 6, tile_w: int = 216) -> Path:
    """Tờ khung: 1 khung mỗi giây (giây 0, 1, 2…), ghi mốc giây trên từng ô."""
    from PIL import Image, ImageDraw
    tile_h = tile_w * 16 // 9
    n = int(duration) + 1
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-vf", f"fps=1,scale={tile_w}:{tile_h}", "-frames:v", str(n),
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    fsz = tile_w * tile_h * 3
    frames = [raw[i * fsz:(i + 1) * fsz] for i in range(len(raw) // fsz)]
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tile_w + 6) + 6, rows * (tile_h + 6) + 6), (16, 14, 12))
    d = ImageDraw.Draw(sheet)
    for i, fr in enumerate(frames):
        im = Image.frombytes("RGB", (tile_w, tile_h), fr)
        x, y = 6 + (i % cols) * (tile_w + 6), 6 + (i // cols) * (tile_h + 6)
        sheet.paste(im, (x, y))
        d.rectangle((x, y, x + 40, y + 20), fill=(0, 0, 0))
        d.text((x + 4, y + 4), f"{i}s", fill=(255, 220, 60))
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_jpg, quality=85)
    return out_jpg
