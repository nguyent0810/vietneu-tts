"""Dựng Short "explainer" (cảnh vẽ bằng code, chụp từng khung): lời -> TTS -> mốc từng từ -> chụp khung -> ghép tiếng.

Chạy từ gốc repo bằng .venv/bin/python:
  build.py check  [id...]                  soát spec + cảnh, không cần trình duyệt hay TTS
  build.py tts    <id>                     TTS + mốc từng từ -> hyperframes_short/jobs/<id>/timing.json
  build.py snap   <id> --at 0,3.5,12       chụp vài khung ra jobs/<id>/snap/ để soát (tts trước)
  build.py render <id> [--workers N]       chụp đủ khung, trộn nhạc + tiếng động, ra mp4
  build.py bench  <id> [--seconds 2]       đo nhanh: giây chụp cho mỗi giây video ở 6 đoạn rải đều bài
  build.py bench  <id> --full              render trọn bài (mp4 thử ở jobs/<id>/bench_full.mp4), in giây thật từng khâu
Trình duyệt: HYPERFRAMES_BROWSER_PATH -> Chrome của Mac -> pipelines/vsd/browser.py. Máy không GPU tự dùng SwiftShader,
số tiến trình tự chọn theo số nhân CPU; --cpu ép vẽ không GPU, --workers ép số tiến trình.
--light: bỏ khử răng cưa, bóng đổ 1024 (cảnh 3D không GPU nhanh hơn, mép hơi gai).
Giọng, chuẩn âm lượng, kho nhạc lấy nguyên từ studio.py; ở đây chỉ thay phần vẽ hình.
Kênh khác (channel: fs, bud) dựng cùng đường: mp4 ở output/cl_staging/<kênh>/explainer/, nhạc theo bộ của kênh; ghi hàng plan bằng tools/short/explainer_row.py.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import importlib.util
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from tts_core import key as tts_key  # noqa: E402


def near(name: str):
    """Nạp file cùng thư mục dưới tên riêng. Không đặt HERE vào sys.path: `build` ở đây trùng tên với creator_v2/motion/stier/build.py."""
    key = f"explainer_{name}"
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, HERE / f"{name}.py")
        sys.modules[key] = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(sys.modules[key])
        except BaseException:
            del sys.modules[key]
            raise
    return sys.modules[key]


sys.modules.setdefault("explainer_build", sys.modules[__name__])       # chạy trực tiếp: near("build") trả về chính bản này


JOBS = ROOT / "hyperframes_short" / "jobs"
OUT = ROOT / "output" / "cl_staging" / "vsd" / "explainer"
SFX = ("bell", "bowl", "chime", "gong", "woodblock", "tick", "whoosh", "brush", "paper", "drum", "drum_roll")   # = studio.SFX_NAMES
WORDS, SECONDS = (90, 130), (30, 45)
LOOP_WORDS, LOOP_SECONDS = (45, 62), (15, 21)              # spec loai = "lap_vong": hết bài là về đúng khung 0
PART_WORDS, PART_SECONDS = (10, 1500), (5, 600)            # spec loai = "chuong": một chương của Long, khung ngang (pipelines/vsd/long_ex.py)
CARD_WORDS, CARD_SECONDS = (8, 60), (9, 12)                # spec loai = "the_ke": thẻ kệ sống, không lời đọc, lặp vòng; giây lấy từ khoá giay, moc
FLIP_WORDS, FLIP_SECONDS = (50, 75), (17, 25)              # spec loai = "hoi_lat": hỏi, thấy, lật; có lời, có kết
CHU_TO, CHU_NHO = 24, 56                                   # trần ký tự trên hình: chữ lớn / dòng chú thích nhỏ


# ---------------- soát spec, cảnh (không trình duyệt) ----------------
def norm(w: str) -> str:
    return re.sub(r"[^\w]|_", "", w.lower())


def has_word(line: str, word: str, nth: int = 1) -> bool:
    return [norm(x) for x in line.split()].count(norm(word)) >= nth


HOME: Path | None = None                                    # thư mục cảnh ngoài repo (--home); None = scenes/ + specs/ của repo


def valid_at(at, lines: list[str]) -> bool:
    """Mốc `[câu, "từ"]`, `[câu, "từ", lần thứ ≥ 1]` hoặc `[câu, tỉ lệ 0..1]`: đúng những dạng studio.resolve đọc được."""
    num = lambda v, *t: isinstance(v, t) and not isinstance(v, bool)  # noqa: E731
    if not (isinstance(at, list) and len(at) in (2, 3) and num(at[0], int) and 0 <= at[0] < len(lines)):
        return False
    if isinstance(at[1], str):
        nth = at[2] if len(at) == 3 else 1
        return bool(norm(at[1])) and num(nth, int) and nth >= 1 and has_word(lines[at[0]], at[1], nth)
    return len(at) == 2 and num(at[1], int, float) and 0 <= at[1] <= 1


def is_card(spec: dict) -> bool:
    return spec.get("loai") == "the_ke"


def is_loop(spec: dict) -> bool:
    return spec.get("loai") == "lap_vong" or is_card(spec)


def is_part(spec: dict) -> bool:
    return spec.get("loai") == "chuong"


def limits(spec: dict) -> tuple[tuple[int, int], tuple[int, int]]:
    """(số tiếng, số giây) cho phép."""
    return {"lap_vong": (LOOP_WORDS, LOOP_SECONDS), "chuong": (PART_WORDS, PART_SECONDS), "the_ke": (CARD_WORDS, CARD_SECONDS),
            "hoi_lat": (FLIP_WORDS, FLIP_SECONDS)}.get(spec.get("loai"), (WORDS, SECONDS))


def length(spec: dict, end: float) -> float:
    """Độ dài video = hết lời + tail. Bài lặp vòng và chương Long làm tròn LÊN đúng số khung để tiếng và hình cùng khép một chỗ."""
    dur = end + spec.get("tail", .3 if is_loop(spec) else 1.4)
    return round(math.ceil(dur * 30 - 1e-6) / 30, 4) if is_loop(spec) or is_part(spec) else round(dur, 2)


def out_dir(spec: dict) -> Path:
    """Chỗ để mp4 của bài: mỗi kênh một thư mục."""
    return (OUT if spec["channel"] == "vsd" else ROOT / "output" / "cl_staging" / spec["channel"] / "explainer") / spec["id"]


def audio_plan(spec: dict, L: list[dict]) -> dict:
    """studio.audio_opts, cộng hai điều riêng của làn này: nhạc theo bộ của kênh (studio chỉ tự chọn cho VSD), bài lặp thì nhạc khép vòng."""
    import hf_music
    import studio as ST
    aud = ST.audio_opts(spec, L)
    if not aud.get("pool") and spec["channel"] in hf_music.SHORT_POOL:
        aud["pool"] = spec["channel"]
    if is_loop(spec):
        aud["loop_bed"] = True
    return aud


def kim_lau(nam: int, tu: int, den: int) -> dict:
    """Bảng Kim Lâu của năm `nam` cho người sinh từ `tu` tới `den`: chín ô theo số dư, tính bằng fs_calendar."""
    from fs_calendar import tuvi_year as TY
    o = [{"du": d, "ten": (TY.KIM_LAU.get(d) or "").removeprefix("Kim Lâu "), "nam": []} for d in (1, 2, 3, 4, 5, 6, 7, 8, 0)]
    for y in range(tu, den + 1):
        o[(TY.tuoi(y, nam) - 1) % 9]["nam"].append(y)
    return {"nam": nam, "can_chi": TY.year_row(tu, nam)["can_chi"], "o": o}


def tam_tai(tu: int) -> dict:
    """Tam Tai đủ mười hai chi: mỗi nhóm tam hợp và ba năm liền của nhóm; năm dương lấy trong mười hai năm kể từ `tu`."""
    from fs_calendar import canchi as K
    from fs_calendar import tuvi_year as TY
    nam = {TY.chi_of(y): y for y in range(tu, tu + 12)}
    return {"nhom": [{"tuoi": list(n), "nam": [{"chi": c, "i": K.CHI.index(c), "nam": nam[c]} for c in ba]} for n, ba in TY.TAM_TAI.items()]}


def can_so(tu: int) -> dict:
    """Số cuối năm sinh -> Can, kèm ba năm sinh kể từ `tu` (năm tròn chục); vi_du là ba năm có số cuối 0."""
    from fs_calendar import canchi as K
    return {"so": [{"can": K.can_chi(tu + d)[0], "nam": [tu + d + 10 * k for k in range(3)]} for d in range(10)],
            "vi_du": [{"nam": tu + 10 * k, "can_chi": " ".join(K.can_chi(tu + 10 * k))} for k in range(3)]}


def hop_xung() -> dict:
    """Sáu hàng lục hợp, xếp sao cho chi xung nằm đối qua tâm bảng: trải vòng mười hai chi từ Ngọ, Mùi xuống Sửu, Tý."""
    from fs_calendar import canchi as K
    doi = lambda cap, c: next(b if a == c else a for a, b in cap if c in (a, b))  # noqa: E731
    o = lambda c: {"chi": c, "xung": doi(K.LUC_XUNG, c)}  # noqa: E731
    return {"hang": [[o(c), o(doi(K.LUC_HOP, c))] for c in ("Ngọ", "Tỵ", "Thìn", "Mão", "Dần", "Sửu")]}


BANG = {"kim_lau": kim_lau, "tam_tai": tam_tai, "can_so": can_so, "hop_xung": hop_xung}                                 # khoá "bang" của spec: {"kim_lau": {tham số}} -> cảnh đọc ở st.tm.bang.kim_lau


def rests(spec: dict) -> dict[int, float]:
    """{câu: số giây lặng sau câu ấy}, khoá "lang" của chương Long: [[14, 2], [31, 4]]. Lặng sau câu cuối thì dùng tail."""
    return {i: float(s) for i, s in spec.get("lang") or []}


def insert_rests(raw: Path, man: dict, want: dict[int, float], out: Path) -> dict:
    """Chép bản đọc `raw` sang `out`, chèn khoảng lặng vào giữa chỗ nghỉ sẵn có sau từng câu. Trả manifest đã dời mốc."""
    import numpy as np
    import soundfile as sf
    a, sr = sf.read(raw, dtype="float32")
    segs, parts, last, them = [dict(s) for s in man["segments"]], [], 0, 0.0
    for i, s in enumerate(segs):
        s["start"], s["end"] = round(s["start"] + them, 3), round(s["end"] + them, 3)
        if i in want and i + 1 < len(segs):
            cat = round((man["segments"][i]["end"] + man["segments"][i + 1]["start"]) / 2 * sr)
            n = round(want[i] * sr)
            parts += [a[last:cat], np.zeros((n, *a.shape[1:]), dtype="float32")]
            last, them = cat, them + n / sr
    sf.write(out, np.concatenate([*parts, a[last:]]), sr)
    return {**man, "segments": segs, "_lang": sorted(want.items())}


def marks(spec: dict) -> dict:
    """Khoá thêm của timing.json cho stage.js."""
    return {**({"ngoai": True} if HOME else {}), **({"loai": "lap_vong"} if is_loop(spec) else {}), **({"kho": "ngang"} if is_part(spec) else {}),
            **({"chu_hien": spec["chu_hien"]} if spec.get("chu_hien") else {}),
            **({"bang": {k: BANG[k](**v) for k, v in spec["bang"].items()}} if spec.get("bang") else {})}


def scene_file(spec: dict) -> Path:
    if HOME:
        return HOME / spec["id"] / "scene.js"
    return HERE / "scenes" / f"{spec.get('scene', '')}.js"


def spec_errors(spec: dict) -> list[str]:
    e = [f"thiếu khoá {k}" for k in ("id", "channel", "lane", "scene", "webgl", "lines", "audio") if k not in spec]
    if e:
        return e
    lines, js_p = spec["lines"], scene_file(spec)
    e += near("ngoai").chu_hien_errors(spec.get("chu_hien", {}))
    if not lines or not all(isinstance(x, str) and x.strip() for x in lines):
        return ["lines rỗng hoặc có câu trống"]
    n, (lo, hi) = sum(len(x.split()) for x in lines), limits(spec)[0]
    if not lo <= n <= hi:
        e.append(f"lời {n} chữ, cần {lo}–{hi}")
    if limits(spec)[0] == WORDS and not lines[-1].rstrip().endswith("?"):
        e.append("câu cuối phải là câu hỏi")
    if not js_p.is_file():
        return [*e, f"chưa có cảnh scenes/{spec['scene']}.js"]
    js = js_p.read_text(encoding="utf-8")
    if "export async function init" not in js:
        e.append("cảnh không xuất init()")
    if is_card(spec):
        moc, giay = spec.get("moc"), spec.get("giay")
        if not (type(giay) in (int, float) and isinstance(moc, list) and len(moc) == len(lines) and all(type(x) in (int, float) for x in moc)
                and all(a < b for a, b in zip(moc, [*moc[1:], giay])) and moc[0] >= 0):
            e.append("the_ke cần giay (độ dài) và moc: giây bắt đầu của từng dòng, tăng dần, trước giay")
    e += [f"bang lạ: {k}" for k in spec.get("bang") or {} if k not in BANG]
    if spec["webgl"] != ("three3d.js" in js):
        e.append("webgl trong spec không khớp cảnh (có dùng three3d.js hay không)")
    cues = [(c.get("at"), c.get("sfx")) for c in spec["audio"].get("cues") or []]
    e += [f"sfx lạ: {s}" for s in [s for _, s in cues] + [x[0] for x in spec.get("sfx_open") or []] if s not in SFX]
    # "het" ở vế cuối = im tới hết chương. Chỉ chương Long: nhạc của Short nối vòng, im tới hết là đứt vòng.
    lang = spec.get("lang", [])
    lang_errs = [x for x in lang if not (isinstance(x, list) and len(x) == 2 and type(x[0]) is int and 0 <= x[0] < len(lines) - 1
                                                           and type(x[1]) in (int, float) and .3 <= x[1] <= 5)]
    if lang and (not is_part(spec) or lang_errs or len(rests(spec)) != len(lang)):
        e.append(f"lang (chỉ chương Long) có dạng [[câu, giây]], câu 0–{len(lines) - 2} mỗi câu một lần, giây .3–5: {lang_errs or lang}")
    moc = [x for pair in spec["audio"].get("hush") or [] for i, x in enumerate(pair) if not (i == 1 and x == "het" and is_part(spec))]
    for at in [at for at, _ in cues] + moc:
        if not valid_at(at, lines):
            e.append(f"mốc tiếng động hoặc khoảng lặng không có trong lời: {at}")
    for i, w, k in re.findall(r'st\.cue\((\d+), "([^"]+)"(?:, (\d+))?\)', js):
        if int(i) >= len(lines) or not has_word(lines[int(i)], w, int(k or 1)):
            e.append(f"cảnh gắn vào từ không có trong lời: câu {i}, '{w}'")
    e += [f"cảnh gọi câu {i} ngoài lời" for i in called_lines(js) if i >= len(lines)]
    for s, rest in screen_texts(js) if not is_part(spec) else ():     # khung ngang: st.type tự co chữ, QA đo hộp chữ thật
        m = re.search(r"size: (\d+)", rest)
        cap = max(CHU_TO, min(CHU_NHO, int(940 / (.55 * int(m[1]))))) if m else CHU_TO      # 940 px là bề rộng an toàn
        if len(s) > cap:
            e.append(f"chữ trên hình quá {cap} ký tự: '{s}'")
    return e


def called_lines(js: str) -> set[int]:
    """Số câu cảnh gọi tới: st.cue(3), T(3) và [1, 2, 3].map(T)."""
    one = re.findall(r"(?:st\.cue|\bT)\((\d+)[,)]", js)
    return {int(i) for i in one + [x for m in re.findall(r"\[([\d, ]+)\]\.map\(T\)", js) for x in m.split(",")]}


def screen_texts(js: str) -> list[tuple[str, str]]:
    """Mọi chuỗi cố định đưa lên hình qua st.type / st.tag / nhan, kèm phần tham số ngay sau (để đọc size)."""
    return re.findall(r'(?:st\.type|st\.tag|\bnhan)\((?:t < \w+ \? )?"([^"]+)"(.*?)(?=st\.type|st\.tag|\bnhan\(|\n|$)', js)


def timing_errors(timing: dict, spec: dict) -> list[str]:
    """Mốc giây sau TTS: tăng dần, nằm trong độ dài, mọi từ có giờ."""
    dur, last, e = timing["duration"], 0.0, []
    lo, hi = limits(spec)[1]
    if not lo <= dur <= hi:
        e.append(f"dài {dur} s, cần {lo}–{hi} s")
    if [x["text"] for x in timing["lines"]] != [x.replace("**", "") for x in spec["lines"]]:
        e.append("timing.json không khớp lời trong spec: chạy lại tts")
    for i, ln in enumerate(timing["lines"]):
        for w in ln["words"]:
            if not last - 1e-6 <= w["t"] <= dur:
                e.append(f"câu {i} từ '{w['w']}' ở giây {w['t']} ngoài thứ tự hoặc ngoài {dur} s")
            last = w["t"]
    return e


def stop_if(errs: list[str], rid: str) -> None:
    if errs:
        raise SystemExit(f"[{rid}] " + " | ".join(errs))


# ---------------- dựng ----------------
def load(rid: str) -> tuple[dict, Path]:
    if HOME:
        ngoai = near("ngoai")
        try:
            spec, js = ngoai.load(HOME, rid)
        except ValueError as exc:
            raise SystemExit(f"[{rid}] {exc}") from None
    else:
        spec, js = json.loads((HERE / "specs" / f"{rid}.json").read_text(encoding="utf-8")), None
    stop_if(spec_errors(spec), rid)
    job = JOBS / rid
    job.mkdir(parents=True, exist_ok=True)
    if js is not None:
        write(job / "scene.js", js)                              # máy chủ chỉ đưa ra bản này
    return spec, job


def write(p: Path, text: str) -> None:
    """Ghi trọn rồi mới thay: tiến trình khác không bao giờ đọc phải nửa file."""
    tmp = p.with_name(f".{p.name}.{os.getpid()}")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, p)


def card(rid: str) -> dict:
    """Thẻ kệ: không đọc lời. Mốc từng chữ rải đều giữa hai moc của spec; vo.wav là khoảng lặng để trộn chung đường với bài có lời."""
    import wave
    spec, job = load(rid)
    dur, lines = math.ceil(spec["giay"] * 30 - 1e-6) / 30, []
    for text, a, b in zip(spec["lines"], spec["moc"], [*spec["moc"][1:], dur]):
        ws = text.replace("**", "").split()
        step = (b - a) / len(ws)
        lines.append({"text": " ".join(ws), "start": a, "end": round(b, 3), "words": [{"w": w, "t": round(a + i * step, 3), "d": round(step, 3)} for i, w in enumerate(ws)]})
    timing = {"id": rid, "scene": spec["scene"], "fps": 30, "duration": round(dur, 4), "lines": lines, **marks(spec)}
    audio_plan(spec, lines)
    with wave.open(str(job / "vo.wav"), "wb") as f:
        f.setparams((1, 2, 48000, 0, "NONE", ""))
        f.writeframes(bytes(2 * round(dur * 48000)))
    write(job / "timing.json", json.dumps(timing, ensure_ascii=False, indent=1))
    print(f"{rid}: {timing['duration']}s, không lời đọc")
    stop_if(timing_errors(timing, spec), rid)
    return timing


def tts(rid: str) -> dict:
    import hf_batch_render as R
    import studio as ST
    spec, job = load(rid)
    if is_card(spec):
        return card(rid)
    want = {} if voiced(rid) else rests(spec)                # bản đã chèn lặng dùng lại được: đừng đọc lại (chụp thử chỉ mang theo vo.wav, vo.json)
    ten = "vo_doc" if want else "vo"                         # có khoảng lặng chèn thêm: giữ riêng bản đọc, đổi số giây không phải đọc lại
    wav, txt, man_p = job / f"{ten}.wav", job / f"{ten}.txt", job / f"{ten}.json"
    lines = [x.replace("**", "") for x in spec["lines"]]
    man = json.loads(man_p.read_text(encoding="utf-8")) if man_p.exists() and wav.exists() else {}
    cfg = ST.short_tts_config(spec)
    voice = tts_key.identity(cfg, lines)
    if man.get("_text") != lines or man.get("_tts") != voice or (man.get("_lang") and not voiced(rid)):      # đổi lời hoặc đổi giọng đều đọc lại
        txt.write_text("\n".join(lines) + "\n", encoding="utf-8")
        if not R.render_tts(txt, wav, lines, **cfg):
            raise SystemExit("TTS hỏng")
        man = json.loads(man_p.read_text(encoding="utf-8"))
        man["_text"], man["_tts"] = lines, voice
        man_p.write_text(json.dumps(man, ensure_ascii=False), encoding="utf-8")
    if want:
        (job / "vo.json").unlink(missing_ok=True)            # ngắt giữa chừng thì vo.wav không còn sổ, lần sau làm lại chứ không ghép nhầm mốc
        tam, wav = job / ".vo_tam.wav", job / "vo.wav"
        man = insert_rests(job / "vo_doc.wav", man, want, tam)
        os.replace(tam, wav)
        write(job / "vo.json", json.dumps(man, ensure_ascii=False))
    words = ST.line_words(wav, man["segments"], lines)
    dur = length(spec, words[-1]["end"])
    timing = {"id": rid, "scene": spec["scene"], "fps": 30, "duration": dur, "lines": words, **marks(spec)}
    audio_plan(spec, words)                                  # nhạc, tiếng động, khoảng lặng sai thì hỏng ngay ở đây, không phải sau khi chụp xong
    write(job / "timing.json", json.dumps(timing, ensure_ascii=False, indent=1))
    print(f"{rid}: {dur}s, {sum(len(x.split()) for x in lines)} chữ")
    stop_if(timing_errors(timing, spec), rid)
    return timing


def estimate(rid: str) -> dict:
    """Mốc giây ƯỚC LƯỢNG khi chưa có giọng (0,24 s mỗi tiếng): đủ để chụp thử bố cục, không dùng để render."""
    spec, job = load(rid)
    if is_card(spec):
        return card(rid)
    t, words = 0.0, []
    for i, text in enumerate(x.replace("**", "") for x in spec["lines"]):
        ws, a = [], t
        for w in text.split():
            ws.append({"w": w, "t": round(t, 3), "d": .25})
            t += .24 + (.18 if w[-1] in ",.?!" else 0)
        words.append({"text": text, "start": round(a, 3), "end": round(t, 3), "words": ws})
        t += .12 + rests(spec).get(i, 0)
    timing = {"id": rid, "scene": spec["scene"], "fps": 30, "duration": length(spec, t), "lines": words, "uoc_luong": True, **marks(spec)}
    write(job / "timing.json", json.dumps(timing, ensure_ascii=False, indent=1))
    return timing


def voiced(rid: str) -> bool:
    """Đã có giọng đọc đúng lời và đúng giọng hiện tại chưa (cùng điều kiện dùng lại của tts())."""
    spec, job = load(rid)
    try:
        man = json.loads((job / "vo.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    lines = [x.replace("**", "") for x in spec["lines"]]
    if not (job / "vo.wav").is_file() or man.get("_text") != lines or [tuple(x) for x in man.get("_lang") or []] != sorted(rests(spec).items()):
        return False
    import studio as ST
    cfg = ST.short_tts_config(spec)
    return man.get("_tts") == tts_key.identity(cfg, lines)


def capture(rid: str, *args: str) -> None:
    spec, job = load(rid)
    # stderr đi qua file tạm: lỗi JS của cảnh phải lên tới sổ (agent không đọc được journal), và vẫn ra journal dù bị ngắt giữa chừng
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as log:
        p = subprocess.Popen([sys.executable, str(HERE / "capture.py"), "--job", str(job), *args, *(["--webgl"] if spec["webgl"] else [])], stderr=log)
        try:
            rc = p.wait()
        except BaseException:                              # Ctrl+C / SIGTERM: chờ capture.py tự dọn Chromium rồi mới thoát
            p.terminate()
            try:
                p.wait(15)
            except subprocess.TimeoutExpired:
                p.kill()
            raise
        finally:
            log.seek(0)
            err = log.read()
            sys.stderr.write(err)
    if rc:
        raise SystemExit(f"[{rid}] chụp khung hỏng (mã {rc}): {err.strip()[-700:]}")


def render(rid: str, flags: list[str], out: Path | None = None) -> dict:
    """Trả giây thật từng khâu."""
    import studio as ST
    t0 = time.perf_counter()
    timing = tts(rid)
    t1 = time.perf_counter()
    spec, job = load(rid)
    silent = job / "silent.mp4"
    capture(rid, "render", "--out", str(silent), *flags)
    t2 = time.perf_counter()
    out = out or out_dir(spec) / f"{rid}.mp4"
    aud = audio_plan(spec, timing["lines"])
    bgm, gain = ST.mix_audio(job, silent, job / "vo.wav", [(0.0, n, g) for n, g in spec.get("sfx_open", [])],
                             ST.theme(spec.get("audio_theme", "archive")), timing["duration"], out, rid, aud)
    sec = {"tts_s": round(t1 - t0, 1), "chup_s": round(t2 - t1, 1), "tron_tieng_s": round(time.perf_counter() - t2, 1), "tong_s": round(time.perf_counter() - t0, 1)}
    cap = json.loads((job / "capture.json").read_text(encoding="utf-8"))
    out.with_suffix(".render.json").write_text(json.dumps(
        {"ok": True, "duration_s": timing["duration"], "style": "explainer:" + spec["scene"], "script": [x["text"] for x in timing["lines"]], "bgm": bgm, "bgm_gain": gain, "capture": cap, "seconds": sec},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print("->", out)
    return {**cap, **sec, "tong_per_video_s": round(sec["tong_s"] / timing["duration"], 1)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check", "tts", "snap", "render", "bench"])
    ap.add_argument("id", nargs="*")
    ap.add_argument("--at", default="0")
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--seconds", type=float, default=2)
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--home", type=Path, help="thư mục cảnh ngoài repo: <home>/<id>/{scene.js,spec.json}, soát bằng ngoai.py")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--light", action="store_true")
    a = ap.parse_args()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    global HOME
    HOME = a.home.resolve() if a.home else None
    ids = a.id or (sorted(p.stem for p in (HERE / "specs").glob("*.json")) if a.cmd == "check" else ap.error("thiếu id"))
    flags = ["--workers", str(a.workers), *(["--cpu"] if a.cpu else []), *(["--light"] if a.light else [])]
    for rid in ids:
        if a.cmd == "check":
            load(rid)
            print(rid, "OK")
        elif a.cmd == "tts":
            for i, w in enumerate(tts(rid)["lines"]):
                print(f"  {i} {w['start']:6.2f}-{w['end']:6.2f} {w['text']}")
        elif a.cmd == "render":
            render(rid, flags)
        elif a.cmd == "snap":
            capture(rid, "snap", "--at", a.at, *flags)
        elif a.full:
            note = near("capture").note
            note(JOBS / rid, {"full": True, **render(rid, flags, JOBS / rid / "bench_full.mp4")})
        else:
            capture(rid, "bench", "--seconds", str(a.seconds), *flags)


if __name__ == "__main__":
    main()
