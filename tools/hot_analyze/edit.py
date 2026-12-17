"""Dựng: cắt cảnh, độ dài cảnh, chữ trên hình theo thời gian, chuyển động, mặt, màu, khung đầu.

- Cắt cảnh: giải mã xám 144x144 @15 fps (méo tỉ lệ không ảnh hưởng so khung liền kề), mỗi khung so với khung trước:
  khoảng cách histogram 32 bin (0..1) + chênh điểm ảnh trung bình (0..1), ngưỡng tuyệt đối + thích nghi (so trung vị
  ±1 s). Bắt tốt cắt cứng; chuyển mờ dần/crossfade chậm thường KHÔNG bắt (ghi rõ trong method).
- Khung mẫu 1 khung / 2 s trong 60 s đầu (rộng 720): OCR chữ trên hình, mặt (Haar), bão hoà, độ ấm.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np

from . import vision as V
from .common import Metrics, QuoteBudget, run_cmd, sanitize

DEC_FPS = 15
DEC_W = DEC_H = 144
HIST_BINS = 32
CUT_HIST_HARD = 0.55       # khoảng cách histogram >= mức này: chắc chắn đổi cảnh
CUT_HIST = 0.25            # ... hoặc >= mức này VÀ chênh điểm ảnh >= CUT_MAD VÀ >= ADAPT_K lần trung vị quanh đó
CUT_MAD = 0.08
CUT_MAD_MIN_HARD = 0.04  # cả cắt "chắc chắn" cũng phải đổi điểm ảnh >= 4% (ảnh phẳng mờ dần đổi histogram mà không đổi hình)
ADAPT_K = 3.0
MIN_SHOT_S = 0.3
SAMPLE_EVERY_S = 2.0
SAMPLE_SPAN_S = 60.0
SAMPLE_W = 480             # OCR khung ở 480 px: chữ phụ đề Short vẫn đọc được, nhanh ~7x so với 720
TEXT_MIN_WORDS = 2
OCR_BUDGET_S = 90.0        # trần thời gian OCR khung mẫu mỗi video (máy 2 lõi); quá thì dừng, ghi số khung đã đọc


# ---------------- hàm thuần ----------------
def parse_rate(s: str | None) -> float | None:
    try:
        if s and "/" in s:
            a, b = s.split("/")
            return float(a) / float(b) if float(b) else None
        return float(s) if s else None
    except ValueError:
        return None


def aspect_label(w: int, h: int) -> str:
    r = w / h if h else 0
    for name, v in (("9:16", 9 / 16), ("16:9", 16 / 9), ("1:1", 1.0), ("4:5", 0.8), ("4:3", 4 / 3)):
        if abs(r - v) < 0.03:
            return name
    return f"{w}:{h}"


def frame_diffs(frames: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(hist_dist[i], mad[i]) giữa khung i và i-1; phần tử 0 = 0."""
    n = len(frames)
    hd = np.zeros(n)
    md = np.zeros(n)
    if n < 2:
        return hd, md
    hists = np.stack([np.bincount((f.ravel() >> 3), minlength=HIST_BINS) for f in frames]).astype(np.float64)
    hists /= hists.sum(axis=1, keepdims=True)
    hd[1:] = 0.5 * np.abs(np.diff(hists, axis=0)).sum(axis=1)
    for i in range(1, n):   # từng khung: không cấp phát cả mảng int16 (Long 300 s = 4500 khung)
        md[i] = np.abs(frames[i].astype(np.int16) - frames[i - 1]).mean() / 255.0
    return hd, md


def detect_cuts(hd: np.ndarray, md: np.ndarray, fps: float = DEC_FPS) -> list[float]:
    """Mốc (giây) cắt cảnh."""
    n = len(hd)
    w = max(1, int(fps))
    cuts: list[float] = []
    for i in range(1, n):
        lo, hi = max(1, i - w), min(n, i + w + 1)
        neigh = np.concatenate([hd[lo:i], hd[i + 1:hi]])
        base = float(np.median(neigh)) if len(neigh) else 0.0
        hard = hd[i] >= CUT_HIST_HARD and md[i] >= CUT_MAD_MIN_HARD
        soft = hd[i] >= CUT_HIST and md[i] >= CUT_MAD and hd[i] >= ADAPT_K * max(base, 0.02)
        mad_only = md[i] >= 2 * CUT_MAD and md[i] >= ADAPT_K * max(float(np.median(md[lo:hi])), 0.01)
        if hard or soft or mad_only:
            t = i / fps
            if cuts and t - cuts[-1] < MIN_SHOT_S:
                continue
            cuts.append(round(t, 3))
    return cuts


def cuts_per_10s(cuts: list[float], start: float, end: float) -> float | None:
    if end - start < 1.0:
        return None
    return sum(1 for c in cuts if start <= c < end) / (end - start) * 10


def motion_intensity(md: np.ndarray, cuts: list[float], fps: float = DEC_FPS) -> float | None:
    if len(md) < 3:
        return None
    mask = np.ones(len(md), bool)
    mask[0] = False
    for c in cuts:
        mask[max(0, int(round(c * fps)) - 1): int(round(c * fps)) + 2] = False
    return float(np.median(md[mask])) if mask.any() else None


# ---------------- ffmpeg ----------------
def probe(media: str) -> dict | None:
    rc, so, _ = run_cmd(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                         "stream=width,height,avg_frame_rate,r_frame_rate:stream_side_data=rotation:format=duration",
                         "-of", "json", media], timeout=60)
    if rc != 0:
        return None
    try:
        d = json.loads(so)
        st = (d.get("streams") or [{}])[0]
    except (ValueError, IndexError):
        return None
    w, h = st.get("width"), st.get("height")
    rot = 0
    for sd in st.get("side_data_list") or []:
        if isinstance(sd, dict) and "rotation" in sd:
            try:
                rot = int(float(sd["rotation"]))
            except (TypeError, ValueError, OverflowError):
                rot = 0
    if w and h and abs(rot) % 180 == 90:
        w, h = h, w
    try:   # WebM/MKV hoặc đoạn cắt hay trả "N/A"
        dur = float((d.get("format") or {}).get("duration") or 0) or None
    except (TypeError, ValueError, OverflowError):
        dur = None
    if dur is not None and dur != dur:   # NaN
        dur = None
    return {"width": w, "height": h, "fps": parse_rate(st.get("avg_frame_rate")) or parse_rate(st.get("r_frame_rate")),
            "duration": dur}


def decode_gray(media: str, window_s: float) -> np.ndarray | None:
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-i", media, "-t", str(window_s), "-an",
           "-vf", f"fps={DEC_FPS},scale={DEC_W}:{DEC_H},format=gray", "-f", "rawvideo", "-"]
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=1800)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if p.returncode != 0 or not p.stdout:
        return None
    fsz = DEC_W * DEC_H
    k = len(p.stdout) // fsz
    return np.frombuffer(p.stdout[: k * fsz], dtype=np.uint8).reshape(k, DEC_H, DEC_W) if k else None


def sample_frames(media: str, span_s: float, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    rc, _, _ = run_cmd(["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-i", media, "-t", str(span_s),
                        "-an", "-vf", f"fps=1/{SAMPLE_EVERY_S}:round=up,scale={SAMPLE_W}:-2", "-q:v", "3",
                        str(out_dir / "f_%04d.jpg")], timeout=600)
    return sorted(out_dir.glob("f_*.jpg")) if rc == 0 else []


# ---------------- phân tích ----------------
def analyze(media: str | None, window_s: float | None, budget: QuoteBudget | None = None, work: Path | None = None) -> dict:
    m = Metrics("edit")
    budget = budget or QuoteBudget()
    keys = ["width", "height", "aspect", "fps", "cuts", "cuts_per_10s_all", "cuts_per_10s_0_15", "cuts_per_10s_15_60", "cuts_per_10s_rest",
            "avg_shot_s", "motion_intensity", "first_frame_motion", "text_frame_share_60s", "text_words_mean_60s",
            "first_frame_text", "onscreen_text_sample", "face_frame_share_60s", "saturation_mean", "warmth_mean"]
    if not media:
        m.null_many(keys, "không có media (không tải hoặc tải lỗi)")
        return m.to_dict()
    pr = probe(media)
    if not pr:
        m.null_many(keys, "ffprobe không đọc được video")
        return m.to_dict()
    m.set("width", pr["width"], "ffprobe (đã xoay theo rotation)")
    m.set("height", pr["height"], "ffprobe")
    m.set("aspect", aspect_label(pr["width"], pr["height"]) if pr["width"] and pr["height"] else None, "rộng:cao")
    m.set("fps", pr["fps"], "ffprobe avg_frame_rate", "không có fps")
    cands = [x for x in (window_s, pr["duration"]) if x]
    if not cands:
        m.null_many(keys[4:], "không biết độ dài video (thiếu duration, ffprobe không đọc được)")
        return m.to_dict()
    span = min(cands)
    frames = decode_gray(media, span)
    if frames is None or len(frames) < 3:
        m.null_many(keys[4:12], "giải mã khung lỗi")
    else:
        hd, md = frame_diffs(frames)
        cuts = detect_cuts(hd, md)
        real = len(frames) / DEC_FPS
        meth = (f"xám {DEC_W}x{DEC_H}@{DEC_FPS}fps; cắt khi (hist>= {CUT_HIST_HARD}, chênh>= {CUT_MAD_MIN_HARD}) hoặc (hist>= {CUT_HIST}, chênh điểm ảnh"
                f">= {CUT_MAD}, >= {ADAPT_K}x trung vị ±1 s); cảnh >= {MIN_SHOT_S}s; crossfade chậm KHÔNG bắt")
        m.set("cuts", len(cuts), meth)
        m.set("cuts_per_10s_all", cuts_per_10s(cuts, 0, real), "cắt / 10 s trên cả đoạn phân tích", "video < 1 s")
        m.set("cuts_per_10s_0_15", cuts_per_10s(cuts, 0, min(15, real)), "cắt / 10 s trong 0-15 s", "video < 1 s")
        m.set("cuts_per_10s_15_60", cuts_per_10s(cuts, 15, min(60, real)), "cắt / 10 s trong 15-60 s", "video ngắn hơn 16 s")
        m.set("cuts_per_10s_rest", cuts_per_10s(cuts, 60, real), "cắt / 10 s từ 60 s tới hết đoạn phân tích",
              "video ngắn hơn 61 s")
        m.set("avg_shot_s", real / (len(cuts) + 1), "độ dài đoạn / (số cắt + 1)")
        m.set("motion_intensity", motion_intensity(md, cuts), "trung vị chênh điểm ảnh khung liền kề (0..1), bỏ khung cắt")
        head = md[1: min(len(md), int(0.5 * DEC_FPS) + 1)]
        m.set("first_frame_motion", bool(len(head) and float(head.mean()) >= 0.01) if len(head) else None,
              "chênh điểm ảnh trung bình 0-0,5 s >= 0,01 (khung đầu có chuyển động)", "video quá ngắn")
    tmp = Path(tempfile.mkdtemp(prefix="frames_", dir=str(work) if work else None))
    try:
        files = sample_frames(media, min(SAMPLE_SPAN_S, span), tmp)
        if not files:
            m.null_many(keys[12:], "không trích được khung mẫu")
            return m.to_dict()
        try:
            imgs = [V.load_rgb(str(f)) for f in files]
        except (V.Unavailable, ValueError) as e:   # mất phần khung mẫu, giữ nguyên số cắt cảnh / fps đã đo
            m.null_many(keys[12:], sanitize(str(e)))
            return m.to_dict()
        m.set("saturation_mean", float(np.mean([V.saturation(i).mean() for i in imgs])),
              f"S HSV trung bình trên {len(imgs)} khung mẫu (1/{SAMPLE_EVERY_S:g}s, 60 s đầu)")
        m.set("warmth_mean", float(np.mean([V.warmth(i) for i in imgs])), "(R-B)/255 trung bình khung mẫu; > 0 ấm")
        try:
            fc = [len(V.faces(i)) for i in imgs]
            m.set("face_frame_share_60s", sum(1 for c in fc if c) / len(fc), "khung mẫu có >= 1 mặt (Haar) / tổng")
        except V.Unavailable as e:
            m.null("face_frame_share_60s", sanitize(str(e)))
        try:
            ocr = []
            t_ocr = time.monotonic()
            for i in imgs:
                if ocr and time.monotonic() - t_ocr > OCR_BUDGET_S:
                    break
                ocr.append(V.ocr_words(i, psm=11))
            counts = [len(o) for o in ocr]
            has = [c >= TEXT_MIN_WORDS for c in counts]
            meth = (f"tesseract vie+eng psm 11 conf >= {V.OCR_MIN_CONF} trên {len(ocr)}/{len(imgs)} khung mẫu rộng "
                    f"{SAMPLE_W}px (trần {OCR_BUDGET_S:g}s); có chữ = >= {TEXT_MIN_WORDS} chữ; nền nhiễu có thể ra chữ rác")
            m.set("text_frame_share_60s", sum(has) / len(has), meth)
            m.set("text_words_mean_60s", float(np.mean(counts)), "chữ OCR trung bình / khung mẫu")
            m.set("first_frame_text", has[0], "khung mẫu đầu (t=0) có chữ")
            first_txt = next((" ".join(x["text"] for x in o) for o in ocr if len(o) >= TEXT_MIN_WORDS), None)
            m.set("onscreen_text_sample", budget.take(first_txt, 60),
                  "chữ trên hình ở khung mẫu đầu tiên có chữ, <= 60 ký tự", "không thấy chữ hoặc hết ngân sách trích dẫn")
        except V.Unavailable as e:
            m.null_many(["text_frame_share_60s", "text_words_mean_60s", "first_frame_text", "onscreen_text_sample"], sanitize(str(e)))
    finally:
        for f in tmp.glob("*"):
            f.unlink(missing_ok=True)
        tmp.rmdir()
    return m.to_dict()
