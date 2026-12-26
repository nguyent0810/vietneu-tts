"""Cảnh explainer (vẽ bằng mã) chèn vào Long như một clip, khớp từng từ của giọng thật (#1069).

Khai ngay trong `media`, khoá là câu đầu, `until` là câu cuối:

    "36": {"kind": "explainer", "scene": "creator_v2/data/long/<bài>/canh/tamtai.js", "until": 47,
           "sfx": [{"at": 46, "word": "Mùi", "s": "chime", "gain": 0.4}]}

`scene` cùng khuôn với hyperframes_short/explainer/scenes/*.js; trong cảnh, câu 0 là câu đầu của dải (st.cue(0, "từ")).
hf_batch_render gọi hai lần: `declare` trước khi đọc giọng (kiểm khai báo), `render` sau khi có giọng (dựng mp4 câm).
Plan không có kind "explainer": cả hai trả đúng row nhận vào.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXPLAINER = ROOT / "hyperframes_short" / "explainer"
KIND, FPS = "explainer", 30
TAIL = .7                       # giây hình dư sau dải câu: bridge giữ clip thêm 0,6 s để mờ sang cảnh kế
# Long đã có phụ đề riêng: tắt lớp phụ đề của cảnh mà không đụng stage.js (sửa lib là Long VSD đang dựng dở phải chụp lại).
MUTE = '\nimport { Stage as LongStage } from "../lib/stage.js";\nLongStage.prototype.captions = () => {};\n'
# Vùng của lớp Long nằm trên clip (wide.css): phụ đề hai dòng ở đáy, nhãn kênh ở góc trái trên.
SUBS, HUD = (300, 885, 1620, 1080), (60, 40, 620, 130)
SAFE, MIN_PX = (60, 40, 1860, 1050), 26


def scenes(row: dict) -> dict[int, dict]:
    return {int(k): v for k, v in (row.get("media") or {}).items() if isinstance(v, dict) and v.get("kind") == KIND}


def scene_file(spec: dict) -> Path:
    return ROOT / str(spec.get("scene") or "")


def declare(row: dict, need_file: bool = True) -> dict:
    """Kiểm khai báo, đặt bố cục tràn khung, chuyển `sfx` của cảnh sang `sound.fx` của Long. Khai sai -> ValueError."""
    if not scenes(row):
        return row
    import hyperframes_bridge as HB  # noqa: PLC0415
    row = copy.deepcopy(row)
    script, media, visuals = row.get("script") or [], row["media"], row.get("visuals") or {}
    for a, spec in sorted(scenes(row).items()):
        b = spec["until"] = int(spec.get("until") or a)
        if need_file and not scene_file(spec).is_file():
            raise ValueError(f"cảnh câu {a}: không thấy file {spec.get('scene')!r}")
        if not 1 <= a <= b <= len(script):
            raise ValueError(f"cảnh câu {a}: until={b} ngoài kịch bản ({len(script)} câu)")
        for k in range(a, b + 1):
            v = visuals.get(str(k))
            if (k > a and str(k) in media) or (v and not HB.is_overlay_visual(v)):
                raise ValueError(f"cảnh câu {a}-{b}: câu {k} đã khai ảnh/sơ đồ khác -- bỏ một trong hai")
            if script[k - 1].startswith("**") and script[k - 1].endswith("**") and script[k - 1].count("**") == 2:
                raise ValueError(f"cảnh câu {a}-{b}: câu {k} là tiêu đề chương, cảnh không đi qua được")
        spec["layout"] = "full"
        if (sfx := spec.pop("sfx", None)):
            if row.get("sound") or row.get("chapters"):
                row["sound"] = {**(row.get("sound") or {}), "fx": [*((row.get("sound") or {}).get("fx") or []), *sfx]}
            else:
                print(f"    !! cảnh câu {a}: plan không có `sound` nên tiếng động của cảnh không phát", flush=True)
    return row


def timing(script: list[str], segs: list[dict], a: int, b: int, total: float, wav: Path, job: Path) -> dict:
    """timing.json cho câu a..b (đếm từ 1), giây 0 là đầu câu a. Đo từ trên đúng đoạn tiếng ấy nên chương trước
    dài ngắn thế nào cũng không đổi kết quả."""
    import soundfile as sf  # noqa: PLC0415
    import hf_align  # noqa: PLC0415
    import hyperframes_bridge as HB  # noqa: PLC0415
    from hf_batch_render import _shift_word_segment  # noqa: PLC0415
    sr = sf.info(str(wav)).samplerate

    def at(seg: dict, edge: str) -> int:
        return int(seg["s0" if edge == "start" else "s1"]) if "s0" in seg and "s1" in seg else round(float(seg[edge]) * sr)

    s0, s1 = at(segs[a - 1], "start"), at(segs[b - 1], "end")
    after = at(segs[b], "start") if b < len(segs) else round(total * sr)
    voice = job / "giong.wav"
    sf.write(voice, sf.read(str(wav), start=s0, stop=s1, dtype="float32")[0], sr)
    env, lines = hf_align.energy_envelope(voice), []
    for text, seg in zip(script[a - 1:b], segs[a - 1:b]):
        seg = {**_shift_word_segment(seg, s0 / sr), "start": round((at(seg, "start") - s0) / sr, 3), "end": round((at(seg, "end") - s0) / sr, 3)}
        words, _ = HB.segment_words(text, seg, env)
        lines.append({"text": text.replace("**", ""), "start": seg["start"], "end": seg["end"],
                      "words": [{"w": w["w"], "t": round(w["t"], 3), "d": round(w["d"], 3)} for w in words]})
    frames = math.ceil(((after - s0) / sr + TAIL) * FPS)
    return {"id": "canh", "scene": "canh", "fps": FPS, "duration": round(frames / FPS, 4), "lines": lines, "ngoai": True, "kho": "ngang"}


def text_warnings(texts: dict[str, list]) -> list[str]:
    """Chữ trong cảnh, đo từ sổ texts.json của capture.py: tràn khung, quá nhỏ, nằm dưới phụ đề hoặc nhãn kênh của Long."""
    out: dict[str, str] = {}
    for t, boxes in sorted(texts.items(), key=lambda kv: float(kv[0])):
        for s, x0, y0, x1, y1, size, alpha in boxes:
            if alpha < .35 or not str(s).strip():
                continue
            hit = lambda z: x0 < z[2] and x1 > z[0] and y0 < z[3] and y1 > z[1]  # noqa: E731
            why = [w for w, bad in (("ra ngoài vùng an toàn", x0 < SAFE[0] or y0 < SAFE[1] or x1 > SAFE[2] or y1 > SAFE[3]),
                                    (f"cỡ {size:.0f}px < {MIN_PX}px", size < MIN_PX),
                                    ("đè vùng phụ đề", hit(SUBS)), ("đè nhãn kênh góc trái", hit(HUD))) if bad]
            if why:
                out.setdefault(str(s), f"giây {float(t):.1f} \"{s}\": {', '.join(why)}")
    return list(out.values())


def _key(js: str, tm: dict) -> str:
    h = hashlib.sha1(js.encode() + json.dumps(tm, ensure_ascii=False, sort_keys=True).encode())
    shared = sorted((EXPLAINER / "scenes").glob("*.js")) if "scenes/" in js else []
    for f in [*sorted((EXPLAINER / "lib").glob("*.js")), *shared, *(EXPLAINER / n for n in ("index.html", "capture.py", "cdp.py"))]:
        if f.is_file():
            h.update(f.read_bytes())
    return h.hexdigest()


def capture(job: Path, out: Path) -> None:
    """Một tiến trình chụp: máy thường đang render việc khác."""
    proc = subprocess.run([sys.executable, str(EXPLAINER / "capture.py"), "--job", str(job), "render", "--out", str(out), "--workers", "1"],
                          cwd=ROOT, capture_output=True, text=True)
    if proc.returncode or not out.is_file():
        raise ValueError((proc.stdout + proc.stderr).strip()[-500:])


def render(row: dict, out_dir: Path, wav: Path) -> dict:
    """Dựng (hoặc lấy lại từ cache) mp4 câm của từng cảnh rồi ghi `path` + `sig` vào media của câu ấy."""
    if not scenes(row):
        return row
    row = copy.deepcopy(row)
    man = json.loads(wav.with_suffix(".json").read_text(encoding="utf-8"))
    for a, spec in sorted(scenes(row).items()):
        with tempfile.TemporaryDirectory() as tmp:
            tm = timing(row["script"], man["segments"], a, spec["until"], float(man["duration_s"]), wav, Path(tmp))
        js = scene_file(spec).read_text(encoding="utf-8") + MUTE
        key = _key(js, tm)
        # Thư mục theo nội dung, không theo số câu: thêm câu ở chương trước không làm dựng lại cảnh và chương này.
        job = out_dir / f"{row['id']}_chapters" / f"canh_{key[:12]}"  # cùng thư mục chương: hf_cleanup dọn chung
        job.mkdir(parents=True, exist_ok=True)
        mp4, stamp, book = job / "canh.mp4", job / "khoa.txt", job / "texts.json"
        if not (mp4.is_file() and book.is_file() and stamp.is_file() and stamp.read_text(encoding="utf-8") == key):
            stamp.unlink(missing_ok=True)
            (job / "scene.js").write_text(js, encoding="utf-8")
            (job / "timing.json").write_text(json.dumps(tm, ensure_ascii=False, indent=1), encoding="utf-8")
            try:
                capture(job, job / "tam.mp4")
            except ValueError as exc:
                raise ValueError(f"cảnh câu {a} ({spec['scene']}): {exc}") from None
            os.replace(job / "tam.mp4", mp4)
            stamp.write_text(key, encoding="utf-8")
            print(f"    cảnh câu {a}-{spec['until']}: dựng {tm['duration']:.1f}s", flush=True)
        for w in text_warnings(json.loads(book.read_text(encoding="utf-8"))):
            print(f"    !! cảnh câu {a}: {w}", flush=True)
        spec.update(path=str(mp4), sig=key[:16])
    return row
