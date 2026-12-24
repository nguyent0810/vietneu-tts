"""Chọn lượt đọc rõ nhất cho từng câu Short (24/12/2026): nghe từng câu bằng ASR, câu nào nghe sai thì đọc lại nhiều lượt, giữ lượt tốt nhất.

Không sửa chữ, không sửa engine. Chạy bằng venv có faster-whisper; TTS gọi _short_tts_render.py như hf_batch_render.render_tts.
    HF_HUB_OFFLINE=1 video_tool_clone/.venv-video/bin/python builders/short/chon_giong.py <thư mục render> <id,id> [--luot 4] [--giong Sơn]
Ghi đè <id>.wav + <id>.json (bản cũ chuyển vào ~/.Trash), in điểm trước/sau. Sau đó render lại bài có đổi (builder --render --force giữ wav khi lời không đổi).
"""
import argparse
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import wave
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio

ROOT = Path(__file__).resolve().parents[2]
SO = "không một hai ba bốn năm sáu bảy tám chín".split()


def num(n: int) -> str:
    if n >= 1000:
        return " ".join(SO[int(c)] for c in str(n))
    if n < 10:
        return SO[n]
    if n >= 100:
        c, r = divmod(n, 100)
        return SO[c] + " trăm" + ("" if r == 0 else (" linh " if r < 10 else " ") + num(r))
    a, b = divmod(n, 10)
    return ("mười" if a == 1 else SO[a] + " mươi") + ("" if b == 0 else " " + SO[b])


def norm(t: str) -> list[str]:
    t = unicodedata.normalize("NFC", t.lower())
    t = re.sub(r"\d+", lambda m: num(int(m[0])), t)
    t = re.sub(r"[^\w\s]", " ", t)
    for a, b in (("nha", "nhé"), ("mốt", "một"), ("tí", "tý"), ("tị", "tỵ"), ("kị", "kỵ")):
        t = re.sub(rf"\b{a}\b", b, t)
    return t.split()


def read(p: Path):
    with wave.open(str(p)) as w:
        assert w.getsampwidth() == 2 and w.getnchannels() == 1, p
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16), w.getframerate()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("thu_muc")
    ap.add_argument("ids")
    ap.add_argument("--luot", type=int, default=4)
    ap.add_argument("--giong", default="Sơn")
    ap.add_argument("--loi", default="", help="JSON {id: [câu]} khi chưa có <id>.txt")
    ap.add_argument("--tam", default="", help="thư mục lượt đọc đã có, để chạy tiếp")
    ap.add_argument("--hat", type=int, default=101, help="seed đầu")
    ap.add_argument("--dat", type=float, default=.97)
    a = ap.parse_args()
    R = Path(a.thu_muc)
    m = WhisperModel("mobiuslabsgmbh/faster-whisper-large-v3-turbo", device="cpu", compute_type="int8", cpu_threads=4)

    def hear(x16, text):
        x = np.concatenate([np.zeros(4000, x16.dtype), x16, np.zeros(4000, x16.dtype)])
        h = " ".join(s.text for s in m.transcribe(x, language="vi", beam_size=2, temperature=0.0, without_timestamps=True, max_new_tokens=80, condition_on_previous_text=False)[0]).strip()
        q = difflib.SequenceMatcher(None, norm(text), norm(h), autojunk=False).ratio()
        print(f"    nghe {q:.2f} | {h}", file=sys.stderr, flush=True)
        return q, h

    def cuts(wav, segs):
        x16 = decode_audio(str(wav), sampling_rate=16000)
        return [x16[max(0, int((s["start"] - .06) * 16000)):int((s["end"] + .12) * 16000)] for s in segs]

    work = Path(a.tam) if a.tam else Path(tempfile.mkdtemp(prefix="chon_giong_"))
    P = {}
    for rid in a.ids.split(","):
        wav, js = R / f"{rid}.wav", R / f"{rid}.json"
        text = json.loads(Path(a.loi).read_text(encoding="utf-8"))[rid] if a.loi else (R / f"{rid}.txt").read_text(encoding="utf-8").strip().split("\n")
        if wav.is_file() and js.is_file():
            meta = json.loads(js.read_text(encoding="utf-8"))
            segs = meta["segments"]
            assert len(segs) == len(text), rid
            pcm, sr = read(wav)
            best = []
            for k, (x, t) in enumerate(zip(cuts(wav, segs), text)):
                r, h = hear(x, t)
                best.append({"r": r, "h": h, "pcm": pcm[int(segs[k]["start"] * sr):int(segs[k]["end"] * sr)], "moi": False})
        else:                                   # chưa có bản đọc (TTS đọc lồng cả 3 lần): dựng từ các lượt có seed
            meta, sr = {"output_file": wav.name, "voice": a.giong, "content_type": "Short"}, 24000
            segs, t0 = [], 0.0
            for t in text:
                segs.append({"start": t0, "end": t0 + len(t.split()) * .27 + .3, "text": t})
                t0 = segs[-1]["end"] + .1
            meta["segments"] = segs
            best = [{"r": 0.0, "h": "", "pcm": None, "moi": False} for _ in text]
        P[rid] = (wav, js, text, meta, segs, sr, best, [b["r"] for b in best])
    jobs = [{"text": t, "seed": a.hat + 37 * n, "out": str(work / f"{rid}_{k}_{n}.wav"), "k": k, "rid": rid}
            for rid, v in P.items() for k, t in enumerate(v[2]) if v[6][k]["r"] < a.dat for n in range(a.luot)]
    if jobs and not all(Path(j["out"]).with_suffix(".json").is_file() for j in jobs):
        jf = work / "jobs.json"
        jf.write_text(json.dumps(jobs, ensure_ascii=False), encoding="utf-8")
        q = subprocess.run([str(ROOT / ".venv/bin/python"), str(ROOT / "builders/short/luot_doc.py"), str(jf), a.giong], cwd=ROOT, capture_output=True, text=True,
                           env={k: v for k, v in os.environ.items() if not k.startswith("HF_HUB_OFF")})
        if q.returncode:
            print("TTS lỗi:", q.stderr[-600:])
    for j in jobs:
        tw, k = Path(j["out"]), j["k"]
        wav, js, text, meta, segs, sr, best, first = P[j["rid"]]
        if best[k]["r"] >= .995 or not tw.with_suffix(".json").is_file():
            continue
        s2 = json.loads(tw.with_suffix(".json").read_text(encoding="utf-8"))["segments"]
        p2, sr2 = read(tw)
        assert sr2 == sr
        s = {"start": s2[0]["start"], "end": s2[-1]["end"]}
        n = len(text[k].split())
        if (s["end"] - s["start"] - .35) / n > .40 or (s["end"] - s["start"]) / n < .15:     # đọc lặp / nuốt chữ
            continue
        r, h = hear(cuts(tw, [s])[0], text[k])
        if r > best[k]["r"] + .01:
            best[k] = {"r": r, "h": h, "pcm": p2[int(s["start"] * sr):int(s["end"] * sr)], "moi": True}
    for rid, (wav, js, text, meta, segs, sr, best, first) in P.items():
        if any(b["pcm"] is None for b in best):
            print(f"[{rid}] KHÔNG CÓ LƯỢT NÀO DÙNG ĐƯỢC", [k + 1 for k, b in enumerate(best) if b["pcm"] is None], flush=True)
            continue
        if any(b["moi"] for b in best):
            out, t0 = [], 0.0
            for k, (s, b) in enumerate(zip(segs, best)):
                gap = (s["start"] if k == 0 else s["start"] - segs_old_end)
                segs_old_end = s["end"]
                out.append(np.zeros(int(max(0, gap) * sr), np.int16))
                t0 += len(out[-1]) / sr
                s["start"] = round(t0, 3)
                out.append(b["pcm"])
                t0 += len(b["pcm"]) / sr
                s["end"] = round(t0, 3)
                s["take"] = "chon_giong" if b["moi"] else s.get("take", "goc")
            for p in [x for x in (wav, js) if x.exists()]:
                shutil.move(str(p), str(Path.home() / ".Trash" / f"{p.stem}_{int(time.time())}{p.suffix}"))
            with wave.open(str(wav), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(sr)
                w.writeframes(np.concatenate(out).tobytes())
            meta["duration_s"] = round(t0, 2)
            js.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[{rid}] {'ĐỔI GIỌNG' if any(b['moi'] for b in best) else 'giữ nguyên'}", flush=True)
        for k, b in enumerate(best):
            print(f"  câu {k + 1}: {first[k]:.2f} -> {b['r']:.2f}{'' if b['r'] >= .9 else '  CẦN NGHE'} | {text[k]} || {b['h']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
