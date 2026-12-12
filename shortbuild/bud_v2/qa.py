"""Cổng QA Short v2 (trước khi coi là xong) + tờ khung 1 khung/giây.

Năm cổng (PO 12/12/2026):
  (a) chuyển động trung vị ≥ 15 px/s — chênh lệch điểm ảnh trung bình giữa hai khung cách 1 s, khung thu về 90×160
      xám (cùng cách đo scratchpad style/*/motion.json: đối thủ nổ 26–42, Short cũ 0,9–1,1);
  (b) không cảnh nào > 5 s (trừ thẻ kết);
  (c) tiêu đề ≤ 35 ký tự;
  (d) độ to −14 ± 1 LUFS (thêm: đỉnh thật ≤ −1 dBTP);
  (e) khe giữa câu ≤ −45 dB.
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
GAP_MAX_DB = -45.0
PROBE_W, PROBE_H = 90, 160


@dataclass
class Gate:
    name: str
    ok: bool
    value: object
    limit: str
    note: str = ""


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


def evaluate(*, motion_median: float, scene_durations: list[float], title: str, lufs: float, true_peak: float,
             gap_db: float | None) -> list[Gate]:
    """Thuần: từ số đo -> danh sách cổng. Không đọc file."""
    longest = max(scene_durations) if scene_durations else 0.0
    t = nfc(title).strip()
    gates = [
        Gate("a_motion", bool(motion_median >= MOTION_MIN), round(motion_median, 2), f">= {MOTION_MIN} px/s"),
        Gate("b_scene_len", bool(longest <= SCENE_MAX_S + 1e-6), round(longest, 2), f"<= {SCENE_MAX_S} s/cảnh (trừ thẻ kết)"),
        Gate("c_title", 0 < len(t) <= TITLE_MAX, len(t), f"<= {TITLE_MAX} ký tự", t),
        Gate("d_loudness", bool(abs(lufs - LUFS_TARGET) <= LUFS_TOL and true_peak <= TP_MAX),
             {"lufs": round(lufs, 2), "true_peak": round(true_peak, 2)}, f"{LUFS_TARGET}±{LUFS_TOL} LUFS, đỉnh <= {TP_MAX} dBTP"),
        Gate("e_gap", bool(gap_db is None or gap_db <= GAP_MAX_DB), gap_db, f"<= {GAP_MAX_DB} dB",
             "không có khe" if gap_db is None else ""),
    ]
    return gates


def report(gates: list[Gate]) -> str:
    rows = [f"  [{'ĐẠT' if g.ok else 'LỖI'}] {g.name}: {g.value} (cần {g.limit}){' — ' + g.note if g.note else ''}" for g in gates]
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
