"""Long ngang 1920x1080 vẽ bằng bộ vẽ explainer: mỗi chương một lời + một cảnh, dựng rời từng chương rồi ghép.

    python -m pipelines.vsd.long_ex check <id>              soát long.json và mọi chương, ước tổng thời lượng
    python -m pipelines.vsd.long_ex snap <id> ch03 0,4,9    chụp thử một chương
    python -m pipelines.vsd.long_ex render <id> [ch03]      dựng các chương còn thiếu rồi ghép (nền; đứt thì gọi lại, làm tiếp từ đoạn dở)
    python -m pipelines.vsd.long_ex status [id]
    python -m pipelines.vsd.long_ex submit <id>             làm phiếu chờ Lead: KHÔNG tải lên, KHÔNG hẹn giờ

Agent viết ở $VSD_LEAD_WORK/long/<id>/: long.json, facts.md, soat.md và chNN/{spec.json, scene.js}.
Vật và người dùng ở nhiều chương để trong chung.js; scene.js có dòng `// @chung` ở đâu thì nội dung ấy được chèn vào đó.
Dựng theo đoạn PIECE giây; mỗi đoạn là một lượt giữ khoá render chung, giữa hai lượt nhường bài Short đang chờ.
Lead tải lên (riêng tư, chưa hẹn giờ): youtube_upload.py --credentials <file> --jobs-json pipelines/vsd/long_cho/<id>.json
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from tts_core.text import lines_key

from . import ex as E
from .auto import rules

B, P, ngoai = E.B, E.P, E.ngoai
RID = re.compile(r"long_[a-z0-9_]{3,40}")
CH = re.compile(r"ch\d\d")
CHUNG = re.compile(r"^[ \t]*// @chung[ \t]*$", re.M)
FPS = 30
PIECE = 45                                                   # giây video một đoạn: máy 2 nhân vẽ 2D khoảng 8 phút, 3D khoảng 35 phút
YIELD = 35 * 60                                              # n8n gọi render 30 phút/lần: có Short chờ thì nhường trọn một lượt gọi rồi mới chen
HUSH_EDGE = .5                                               # giây nhạc lui dần trước khoảng lặng và trở lại sau đó
FADE = 4                                                     # giây hai bài nhạc chồng mờ
KEYS = {"id", "lane", "tieu_de", "mo_ta", "tu_khoa", "hashtags", "nguon", "nhac", "chuong", "phut", "tts_engine", "chu_hien"}
STILL_WARN, BLANK_WARN, BLANK_FAIL, BARE_WARN, GAP_WARN = 6, .4, 3, 1.5, 4   # giây: hình đứng yên, khung trống (nhắc / chặn), chỉ còn nền, giọng lặng
SMALL = 26                                                   # px: chữ nhỏ hơn thì xem trên điện thoại không đọc được


def home(rid: str) -> Path:
    return E.WORK / "long" / rid


def cid(rid: str, ch: str) -> str:
    return f"{rid}_{ch}"


def mp4_path(rid: str) -> Path:
    return B.OUT.parent / "long" / f"{rid}.mp4"


# ---------------- đọc và soát ----------------
def book_errors(rid: str, d) -> list[str]:
    if not isinstance(d, dict):
        return ["long.json phải là một đối tượng"]
    import hf_music
    text = lambda k: isinstance(d.get(k), str) and d[k].strip()  # noqa: E731
    words = lambda k: isinstance(d.get(k), list) and d[k] and all(isinstance(x, str) and x.strip() for x in d[k])  # noqa: E731
    e = [f"long.json có khoá lạ: {k}" for k in sorted(set(d) - KEYS)]
    e += [f"long.json thiếu {k}" for k in ("tieu_de", "mo_ta") if not text(k)] + [f"long.json: {k} là danh sách chữ" for k in ("tu_khoa", "hashtags", "nguon", "nhac") if not words(k)]
    if d.get("id") != rid:
        e.append("id trong long.json phải trùng tên thư mục")
    if d.get("lane") not in ("vsd_su", "vsd_dia", "vsd_van"):
        e.append("lane phải là vsd_su, vsd_dia hoặc vsd_van")
    if text("tieu_de") and len(d["tieu_de"]) > 100:
        e.append("tiêu đề quá 100 ký tự")
    if words("nhac"):
        e += [f"nhạc phải thuộc {hf_music.SHORT_POOL['vsd']}: {x}" for x in d["nhac"] if x not in hf_music.SHORT_POOL["vsd"]]
    e += [f"long.json: {x}" for x in ngoai.chu_hien_errors(d.get("chu_hien", {}))]
    ph = d.get("phut", [30, 35])
    if not (isinstance(ph, list) and len(ph) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in ph)):
        e.append("phut có dạng [30, 35]")
    ch = d.get("chuong")
    if not (isinstance(ch, list) and ch and all(isinstance(c, dict) and set(c) == {"id", "ten"} and CH.fullmatch(str(c["id"])) and str(c["ten"]).strip() for c in ch)):
        return [*e, 'chuong có dạng [{"id": "ch01", "ten": "Tên chương"}, ...]']
    if len({c["id"] for c in ch}) != len(ch):
        e.append("chuong có id lặp")
    return e


def scene(d: Path) -> str:
    """scene.js của chương; dòng `// @chung` đầu tiên thay bằng chung.js của cả phim. Chương không gọi thì sửa chung.js không làm nó phải dựng lại."""
    js = ngoai.read(d / "scene.js", ngoai.MAX_SCENE)
    if not CHUNG.search(js):
        return js
    chung = ngoai.read(d.parent / "chung.js", ngoai.MAX_SCENE)
    js = CHUNG.sub(lambda _: chung, js, count=1)
    if len(js.encode()) > ngoai.MAX_SCENE:
        raise ValueError(f"scene.js cộng chung.js quá {ngoai.MAX_SCENE} byte")
    return js


def load(rid: str) -> tuple[dict, list[dict], list[str]]:
    """(long.json, chương [{id, ten, spec, js, khoa}], lỗi). Đọc một lần: agent sửa file giữa lúc dựng không lẫn vào bản đang dựng."""
    try:
        book = json.loads(ngoai.read(home(rid) / "long.json", 40_000))
    except (OSError, ValueError) as exc:
        return {}, [], [f"long.json: {exc}"]
    errs, parts = book_errors(rid, book), []
    engine = book.get("tts_engine") if isinstance(book, dict) else None
    if errs:
        return book, [], errs
    goi_bando = ""
    for c in book["chuong"]:
        d, me = home(rid) / c["id"], cid(rid, c["id"])
        try:
            spec, js = json.loads(ngoai.read(d / "spec.json", ngoai.MAX_SPEC)), scene(d)
        except (OSError, ValueError) as exc:
            errs.append(f"{c['id']}: {exc}")
            continue
        if not isinstance(spec, dict):
            errs.append(f"{c['id']}: spec.json phải là một đối tượng")
            continue
        if "chu_hien" in spec:
            errs.append(f"{c['id']}: chu_hien khai ở long.json, không khai trong chương: cả phim một cách viết")
            continue
        co = {re.sub(r"^[\W_]+|[\W_]+$", "", w) for x in (spec.get("lines") if isinstance(spec.get("lines"), list) else []) if isinstance(x, str) for w in x.replace("**", "").split()}   # bóc dấu câu hai đầu như stage.js
        hien = {k: v for k, v in sorted(book.get("chu_hien", {}).items()) if k in co}      # chỉ từ có trong chương: thêm một tên thì chương khác không phải dựng lại
        rieng = "tts_engine khai ở long.json, không khai trong chương: cả phim một bản đọc" if "tts_engine" in spec else ""
        spec = {**spec, "id": me, "lane": book["lane"], "loai": "chuong", **({"tts_engine": engine} if engine else {}), **({"chu_hien": hien} if hien else {})}
        bad = [*([rieng] if rieng else []), *ngoai.spec_shape(spec, me), *ngoai.scene_errors(js)]
        dang = not bad                                       # spec sai dạng thì notes() không đọc tới
        bando = ""                                           # mã băm gói bản đồ: đổi ảnh hay toạ độ thì chương có bản đồ phải dựng lại
        if "../lib/bando.js" in js:
            try:
                bando = goi_bando = goi_bando or ngoai.bando_key(ngoai.bando_doc(home(rid)))
            except ValueError as exc:
                bad.append(f"bando: {exc}")
        if not bad and spec["audio"].get("bgm"):
            bad.append("nhạc khai ở long.json, không khai trong chương")
        if not bad:
            freeze(me, spec, js, P.JOBS / me / "soat")
            bad = B.spec_errors({**spec, "channel": "vsd", "scene": me})
        errs += [f"{c['id']}: {x}" for x in bad]
        hinh = json.dumps([spec.get("lines"), spec.get("tail"), spec.get("webgl"), *([{"lang": spec["lang"]}] if spec.get("lang") else []), *([{"chu_hien": hien}] if hien else []), *([engine, lines_key([x.replace("**", "") for x in spec["lines"]])] if engine and dang else [])],
                          ensure_ascii=False)                # bản đọc hay cách đọc một chữ trong lời đổi là mốc từ đổi, chương phải dựng lại
        parts.append({**c, "cid": me, "spec": spec, "dang": dang, "js": js, "bando": bando, "khoa": hashlib.sha256((hinh + js + bando).encode()).hexdigest()})
    return book, parts, errs


def freeze(me: str, spec: dict, js: str, root: Path) -> None:
    """Bản sẽ chạy, nằm ngoài chỗ agent ghi được; B.HOME trỏ vào đây."""
    (root / me).mkdir(parents=True, exist_ok=True)
    B.write(root / me / "spec.json", json.dumps(spec, ensure_ascii=False))
    B.write(root / me / "scene.js", js)
    B.HOME = root


def digest(book: dict, parts: list[dict]) -> str:
    return hashlib.sha256(json.dumps([book, [[p["spec"], p["js"], *([p["bando"]] if p["bando"] else [])] for p in parts]], ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def notes(rid: str, book: dict, parts: list[dict]) -> list[str]:
    """Điều nên sửa, không chặn."""
    from audio_script_rules import comma_ending
    out, total, good = [], 0.0, [p for p in parts if p["dang"]]
    for p in good:
        lines, me = p["spec"]["lines"], p["id"]
        total += sum(len(x.split()) for x in lines) / 3.3 + p["spec"].get("tail", 1.4) + sum(B.rests(p["spec"]).values())      # 3,3 tiếng/giây: bài Short đã đăng, kể cả nghỉ
        out += [f"{me} câu {i}: kết bằng dấu phẩy" for i, x in enumerate(lines) if comma_ending(x)]
        out += [f"{me} câu {i}: {len(x.split())} tiếng, giọng đọc dễ hụt hơi" for i, x in enumerate(lines) if len(x.split()) > rules.WORDS_MAX]
        if ys := rules.late_years("\n".join(lines)):
            out.append(f"{me}: nhắc năm {ys}, kênh kể chuyện trước {rules.CUTOFF_YEAR}")
    lo, hi = book.get("phut", [30, 35])
    if len(good) == len(book["chuong"]) and not lo <= total / 60 <= hi:
        out.append(f"ước {total / 60:.1f} phút, đang nhắm {lo}–{hi} phút")
    try:
        facts = ngoai.read(home(rid) / "facts.md", 200_000)
        if miss := [p["id"] for p in parts if not re.search(rf"\b{p['id']}\b", facts)]:
            out.append(f"facts.md chưa có mục cho {miss}")
        if not re.search(r"https?://", facts):
            out.append("facts.md chưa có đường dẫn nguồn nào")
    except (OSError, ValueError) as exc:
        out.append(f"facts.md: {exc}")
    return out


def check(rid: str) -> tuple[dict, list[dict], list[str]]:
    book, parts, errs = load(rid)
    if book and not errs:                                    # chỉ chặn điều làm hại kênh: lãnh thổ, miệt thị, vi phạm quảng cáo
        blob = "\n".join([book["tieu_de"], book["mo_ta"], *(x for p in parts for x in p["spec"]["lines"])])
        errs += [f"có cụm cấm “{t}”" for t in rules.blocked_terms(blob)]
        sc = P._seo_check()
        if bad := sc.ad_block_reason(sc.ad_lint({"tiêu đề": book["tieu_de"], "mô tả": book["mo_ta"]})):
            errs.append(f"cổng quảng cáo: {bad}")
    return book, parts, errs


# ---------------- lượt giữ máy ----------------
def shorts_waiting() -> bool:
    """Có Short đang chờ máy: hàng ready của n8n, hoặc bài ex_ đang chờ khoá (tiến trình còn sống)."""
    if any(not p.name.endswith((".log.json", ".studio.json")) for p in (P.QUEUED / "ready").glob("*.json")):
        return True
    return any(E.settle(p.parent.name).get("state") == "cho_khoa" for p in P.JOBS.glob("ex_*/ex_state.json"))


@contextmanager
def turn(rid: str, viec: str):
    """Một lượt giữ khoá render chung. Có Short chờ thì nhường tối đa YIELD giây rồi mới lấy, để cả hai cùng tiến."""
    P.QUEUED.mkdir(parents=True, exist_ok=True)
    end, told = time.monotonic() + YIELD, False
    while True:
        if time.monotonic() >= end or not shorts_waiting():
            with P.render_slot() as free:
                if free:
                    E.put(rid, state="dang_render", viec=viec)
                    signal.signal(signal.SIGALRM, E._too_long)
                    signal.alarm(E.RENDER_MAX)
                    try:
                        yield
                    finally:
                        signal.alarm(0)
                    return
        if not told:
            E.put(rid, state="cho_khoa", viec=viec)
            told = True
        time.sleep(15)


# ---------------- dựng một chương ----------------
def done(p: dict) -> dict | None:
    """Sổ của chương đã dựng xong đúng bản này, hoặc None."""
    d = P.JOBS / p["cid"]
    rec = P._json(d / "xong.json", {})
    return rec if rec.get("khoa") == p["khoa"] and all((d / f).is_file() for f in ("silent.mp4", "vo.wav", "timing.json")) else None


def lib_key() -> str:
    return hashlib.sha256(b"".join(f.read_bytes() for f in sorted((E.EXPLAINER / "lib").glob("*.js")))).hexdigest()


def pieces(n: int) -> list[tuple[int, int]]:
    """Khung [0, n) cắt đoạn PIECE giây; đuôi dưới 10 giây nhập vào đoạn trước."""
    cut = list(range(0, n, PIECE * FPS))
    if len(cut) > 1 and n - cut[-1] < 10 * FPS:
        cut.pop()
    return list(zip(cut, [*cut[1:], n]))


def ranh_gioi(tm: dict) -> list[float]:
    """Mốc sát trước đầu mỗi câu: cảnh hay vào sớm vài phần trăm giây, lúc ấy t − đầu câu là số âm và mảng dễ trả undefined."""
    return sorted({round(ln["start"] - x, 2) for ln in tm["lines"] for x in (.03, .08) if ln["start"] >= x})


def join_video(files: list[Path], out: Path) -> None:
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{f}'\n" for f in files), encoding="utf-8")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out)], check=True)


def render_part(rid: str, p: dict, name: str) -> dict:
    """Dựng một chương; trả sổ xong.json. Đoạn đã chụp của đúng bản này được dùng lại."""
    d, t0 = P.JOBS / p["cid"], time.monotonic()
    B.JOBS = P.JOBS
    freeze(p["cid"], p["spec"], p["js"], d / "src")
    ngoai.bando_copy(home(rid), d, p["bando"])
    (d / "xong.json").unlink(missing_ok=True)                # từ đây file của chương bị ghi đè: đứt giữa chừng rồi trả lời về bản cũ cũng phải dựng lại
    with turn(rid, f"{name}: đọc lời"):
        tm = B.tts(p["cid"])
    box = d / "doan"
    key = "\n".join([p["khoa"], lib_key(), hashlib.sha256(json.dumps(tm).encode()).hexdigest()])
    if not (box / "khoa").is_file() or (box / "khoa").read_text() != key:
        shutil.rmtree(box, ignore_errors=True)
        box.mkdir(parents=True)
        B.write(box / "khoa", key)
    cuts = pieces(round(tm["duration"] * FPS))
    if (thu := ranh_gioi(tm)) and not any(box.glob("*.mp4")):    # chưa có đoạn nào của đúng bản này: lỗi JS ở chỗ đổi cảnh lộ ra trước khi tốn giờ dựng
        with turn(rid, f"{name}: thử chỗ đổi cảnh"):
            B.capture(p["cid"], "snap", "--at", ",".join(map(str, thu)), *E.flags(p["spec"]))
    for i, (a, z) in enumerate(cuts):
        out = box / f"{i:03d}.mp4"
        if out.is_file():
            continue
        with turn(rid, f"{name}: đoạn {i + 1}/{len(cuts)}"):
            B.capture(p["cid"], "render", "--frames", f"{a}:{z}", "--out", str(box / "do.mp4"), *E.flags(p["spec"]))
            shutil.copyfile(d / "texts.json", box / f"{i:03d}.json")
            os.replace(box / "do.mp4", out)                  # có file là đoạn đã trọn
    join_video([box / f"{i:03d}.mp4" for i in range(len(cuts))], d / "silent.mp4")
    texts = {k: v for i in range(len(cuts)) for k, v in P._json(box / f"{i:03d}.json", {}).items()}
    warn, bad = part_qa(d / "silent.mp4", texts, tm["duration"])
    if bad:
        shutil.rmtree(box, ignore_errors=True)               # lần sau chụp lại, không dùng đoạn hỏng
        raise SystemExit(f"{name}: " + " | ".join(bad))
    part_sheets(d / "silent.mp4", E.out_dir(home(rid) / "qa"), name)
    rec = {"khoa": p["khoa"], "dai": tm["duration"], "canh_bao": warn, "giay": round(time.monotonic() - t0)}
    P._atomic_json(d / "xong.json", rec)
    shutil.rmtree(box, ignore_errors=True)
    return rec


def runs(flags, fps: float, least: float) -> list[tuple[float, float]]:
    """Các chuỗi True liền nhau dài từ `least` giây: [(từ giây, dài)]."""
    out, start = [], None
    for i, x in enumerate([*flags, False]):
        if x and start is None:
            start = i
        elif not x and start is not None:
            if (i - start) / fps >= least:
                out.append((round(start / fps, 1), round((i - start) / fps, 1)))
            start = None
    return out


def part_qa(mp4: Path, texts: dict, dur: float) -> tuple[list[str], list[str]]:
    """(cảnh báo, lỗi chặn). Chỉ chặn khi hình thật sự hỏng: thiếu khung hoặc khung trống dài."""
    import numpy as np
    fps = 5
    f = E.frames(mp4, fps, 192, 108)
    warn, bad = [], []
    if abs(len(f) / fps - dur) > 1:
        bad.append(f"hình dài {len(f) / fps:.1f} s, tiếng dài {dur:.1f} s: dựng lại")
    blank = runs(f.std(axis=(1, 2)) < 8, fps, BLANK_WARN)
    (bad if any(n >= BLANK_FAIL for _, n in blank) else warn).extend(f"khung trống ở giây {a}, dài {n} s" for a, n in blank)
    # Nền có vân, tối dần ra góc vẫn lệch hơn 8: làm mờ vân rồi đếm nét mạnh, bỏ vùng phụ đề.
    # Đo 29/12/2026 trên 4 phim (78 phút): chỉ còn nền ra 0–0,005, khung có hình ra từ 0,02, không nhắc nhầm lần nào.
    soft = f[:, :80].reshape(len(f), 20, 4, 48, 4).mean(axis=(2, 4), dtype="float32")
    bare = (np.abs(np.diff(soft, axis=2)) > 12).mean(axis=(1, 2)) < .01
    for a, n in blank:                                       # đoạn đã báo khung trống thì không báo lần nữa
        bare[round(a * fps):round((a + n) * fps)] = False
    warn += [f"gần như chỉ còn nền từ giây {a}, dài {n} s" for a, n in runs(bare, fps, BARE_WARN)]
    pic = np.r_[0:84, 101:108]                               # y 840–1010 là phụ đề
    still = runs(np.abs(np.diff(f[:, pic], axis=0)).mean(axis=(1, 2)) < E.STILL, fps, STILL_WARN)
    warn += [f"hình đứng yên từ giây {a}, dài {n} s" for a, n in still]
    warn += E.safe_errors(texts, wide=True)
    small = {str(b[0]) for boxes in texts.values() for b in boxes if b[5] < SMALL and b[6] >= .35 and str(b[0]).strip()}
    warn += [f"chữ dưới {SMALL} px: “{s}”" for s in sorted(small)]
    return warn, bad


def part_sheets(mp4: Path, dst: Path, name: str, gap: int = 4) -> None:
    """Tờ soát của chương: một khung mỗi `gap` giây, 20 khung một tờ, nhãn là giây trong chương."""
    tmp = mp4.parent / "qa_khung"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-vf", f"fps=1/{gap}:round=up,scale=480:-1", "-q:v", "3", str(tmp / "%03d.jpg")], check=True)
    pics = [(f"{i * gap}s", p) for i, p in enumerate(sorted(tmp.glob("*.jpg")))]
    for old in dst.glob(f"{name}_*.jpg"):
        old.unlink()
    for k in range(0, len(pics), 20):
        E.sheet(pics[k:k + 20], dst / f"{name}_{k // 20 + 1}.jpg", w=480, cols=4, wide=True)
    shutil.rmtree(tmp, ignore_errors=True)


# ---------------- ghép ----------------
def voice_track(p: dict) -> tuple[Path, list[tuple[float, float]], int]:
    """Giọng + tiếng động của chương, dài đúng số khung hình: (wav, khoảng tắt nhạc, số khung)."""
    import studio as ST
    d = P.JOBS / p["cid"]
    tm = json.loads((d / "timing.json").read_text(encoding="utf-8"))
    n = round(tm["duration"] * FPS)
    aud = ST.audio_opts({**p["spec"], "channel": "vsd"}, tm["lines"])
    ST.sfx_track(d / "sfx.wav", [(0.0, s, g) for s, g in p["spec"].get("sfx_open", [])], aud, tm["duration"])
    out, size = d / "tieng.wav", n * 48000 // FPS
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(d / "vo.wav"), "-i", str(d / "sfx.wav"), "-filter_complex",
                    f"[0:a]aresample=48000,aformat=channel_layouts=stereo,apad[v];[1:a]aresample=48000,apad[s];[v][s]amix=inputs=2:normalize=0,atrim=end_sample={size}[a]",
                    "-map", "[a]", "-c:a", "pcm_s16le", str(out)], check=True)
    return out, [(a, min(b, n / FPS)) for a, b in aud["hush"]], n          # im tới hết chương thì dừng ở đó, không lấn sang chương sau


def seconds(p: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True, check=True).stdout)


def bed_filter(lens: list[float], dur: float) -> tuple[list[int], str]:
    """Nhạc chạy suốt bài, không cắt theo chương: (thứ tự bài, đoạn filter ra [m0]). Các bài nối nhau chồng mờ FADE giây."""
    order, total = [], 0.0
    while total < dur:
        k = len(order) % len(lens)
        total += lens[k] - (FADE if order else 0)
        order.append(k)
    flt, last = "", "1:a"
    for i in range(1, len(order)):
        flt += f"[{last}][{i + 1}:a]acrossfade=d={FADE}:c1=qsin:c2=qsin[x{i}];"
        last = f"x{i}"
    return order, flt + f"[{last}]anull[m0];"


def hush_filter(hush: list[tuple[float, float]]) -> str:
    """Tắt nhạc trong từng khoảng, lui và trở lại trong HUSH_EDGE giây ở hai bên. Cắt gọn một mẫu thì nghe tiếng nhạc cụt."""
    ke = "".join(f",volume='clip(max(({a:.3f}-t)/{HUSH_EDGE},(t-{b:.3f})/{HUSH_EDGE}),0,1)':eval=frame" for a, b in hush)
    return ",asetnsamples=n=480:p=0" + ke if ke else ""                    # khung 10 ms: mặc định 21 ms thì bậc âm lượng nghe rõ


def mix(book: dict, parts: list[dict], raw: Path) -> dict:
    """Ghép hình (chép luồng), trộn giọng + nhạc nền, chuẩn −16 LUFS."""
    import hf_music
    import hyperframes_bridge as HB
    import studio as ST
    tracks, hush, marks, at = [], [], [], 0
    for p in parts:
        wav, quiet, n = voice_track(p)
        marks.append((at / FPS, p["ten"]))
        hush += [(at / FPS + a, at / FPS + b) for a, b in quiet]
        tracks.append(wav)
        at += n
    dur, tmp = at / FPS, raw.parent
    voice, mixed = tmp / "giong.wav", tmp / "tron.wav"
    join_video(tracks, voice)
    beds = [hf_music.short_bed(x, "vsd", P.ROOT) for x in book["nhac"]]
    order, flt = bed_filter([seconds(b) for b in beds], dur)
    gain = hf_music.SHORT_REF["vsd"][1] * ST.theme("archive").get("bgm_scale", .8)          # cùng mức nhạc với Short
    off = hush_filter(hush)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(voice), *(x for k in order for x in ("-i", str(beds[k]))), "-filter_complex",
                    f"{flt}[m0]aresample=48000,volume={gain}{off},afade=t=in:d=1.5,afade=t=out:st={dur - 3:.3f}:d=3[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
                    "-map", "[a]", "-c:a", "pcm_f32le", "-ar", "48000", "-ac", "2", str(mixed)], check=True)
    lst = tmp / "hinh.txt"
    lst.write_text("".join(f"file '{P.JOBS / p['cid'] / 'silent.mp4'}'\n" for p in parts), encoding="utf-8")
    HB.mux_audio(lst, mixed, raw, loudness=HB.LOUD_TARGET["long"], video_concat=True, true_peak=-1.5)
    mixed.unlink()
    return {"dai": round(dur, 2), "moc": marks, "giong": voice}


def silences(wav: Path) -> list[tuple[float, float]]:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(wav), "-af", f"silencedetect=n=-45dB:d={GAP_WARN}", "-f", "null", "-"], capture_output=True, text=True).stderr
    return [(round(float(e) - float(n), 1), round(float(n), 1)) for e, n in re.findall(r"silence_end: ([\d.]+) \| silence_duration: ([\d.]+)", out)]


def film_qa(mp4: Path, voice: Path, dur: float) -> tuple[dict, list[str], list[str]]:
    """(số đo, cảnh báo, lỗi chặn) của bản ghép."""
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,duration", "-of", "json", str(mp4)], capture_output=True, text=True, check=True)
    st = {s["codec_type"]: s for s in json.loads(p.stdout).get("streams", [])}
    v, a, warn, bad = st.get("video", {}), st.get("audio", {}), [], []
    if (v.get("width"), v.get("height")) != (1920, 1080) or not a:
        return {}, [], ["bản ghép phải có hình 1920x1080 và tiếng"]
    if max(abs(float(x["duration"]) - dur) for x in (v, a)) > .5:
        bad.append(f"bản ghép lệch độ dài: hình {v['duration']} s, tiếng {a['duration']} s, cần {dur:.1f} s")
    loud = E.loudness(mp4)
    if loud["lufs"] is None or loud["lufs"] < -30:
        bad.append(f"bản ghép gần như câm: {loud['lufs']} LUFS")
    elif abs(loud["lufs"] + 16) > 1:
        warn.append(f"độ to {loud['lufs']} LUFS, đích −16")
    warn += [f"giọng lặng từ {clock(s)}, dài {n} s" for s, n in silences(voice)]
    return {"dai": round(dur, 1), "lufs": loud["lufs"], "dinh_db": loud["dinh_db"]}, warn, bad


def clock(s: float) -> str:
    s = int(s)
    return (f"{s // 3600}:{s // 60 % 60:02d}" if s >= 3600 else f"{s // 60}") + f":{s % 60:02d}"


def description(book: dict, marks: list) -> str:
    import hf_music
    src = [s if s.startswith("Nguồn") else f"Nguồn: {s}" for s in map(str.strip, book["nguon"])]
    music = "Nhạc: " + ", ".join(dict.fromkeys(hf_music.title(x) for x in book["nhac"])) + " — Kevin MacLeod (incompetech.com), CC BY 4.0."
    return "\n\n".join([book["mo_ta"].strip(), "\n".join(f"{clock(s)} {ten}" for s, ten in marks), "\n".join([*src, E.DRAWN_NOTE, music]), " ".join(book["hashtags"])])


# ---------------- lệnh ----------------
def snap(rid: str, ch: str, at: str) -> int:
    _, parts, errs = load(rid)
    p = next((x for x in parts if x["id"] == ch), None)
    mine = [e for e in errs if not CH.match(e) or e.startswith(ch)]
    if p is None:
        raise SystemExit("\n".join(mine) or f"long.json không có {ch}")
    times = sorted({round(float(x), 2) for x in at.split(",") if x.strip()})
    if not 1 <= len(times) <= E.MAX_SNAP:
        raise SystemExit(f"mỗi lần chụp 1–{E.MAX_SNAP} mốc giây")
    me = p["cid"]
    with E.owning(me, name=".snap.lock"):
        B.JOBS = P.JOBS / me / "thu"
        freeze(me, p["spec"], p["js"], B.JOBS / "src")
        (B.JOBS / me).mkdir(parents=True, exist_ok=True)
        ngoai.bando_copy(home(rid), B.JOBS / me, p["bando"])
        for f in ("vo.wav", "vo.json"):
            if (P.JOBS / me / f).is_file():
                shutil.copyfile(P.JOBS / me / f, B.JOBS / me / f)
        guess = not B.voiced(me)
        tm = B.estimate(me) if guess else B.tts(me)
        if times[0] < 0 or times[-1] > tm["duration"]:
            raise SystemExit(f"mốc giây từ 0 tới {tm['duration']}")
        B.capture(me, "snap", "--at", ",".join(map(str, times)), *E.flags(p["spec"]))
        from PIL import Image
        dst, src, pics = E.out_dir(home(rid) / ch / "snap"), B.JOBS / me / "snap", []
        for t in times:
            pic = dst / f"{t:06.2f}.jpg"
            pic.unlink(missing_ok=True)
            Image.open(src / f"{t:06.2f}.jpg").resize((1280, 720)).save(pic, quality=88)
            pics.append((f"{t:g}s", pic))
        E.sheet(pics, dst / "to.jpg", w=640, cols=min(2, len(pics)), wide=True)
        texts = P._json(src / "texts.json", {})
    print(json.dumps({"to_ghep": str(dst / "to.jpg"), "khung_lon": [str(x) for _, x in pics], "dai": tm["duration"],
                      "moc_cau": [[i, ln["start"]] for i, ln in enumerate(tm["lines"])], "gio": "ƯỚC LƯỢNG, chưa có giọng" if guess else "theo giọng thật",
                      "chu_ngoai_vung": E.safe_errors(texts, wide=True), "con_phai_sua": mine}, ensure_ascii=False))
    return 0


def render(rid: str, only: str | None = None) -> int:
    """Chạy ở unit nền. Mọi kết cục ghi vào ex_state.json; chết cứng thì status nhận ra qua khoá, gọi lại là làm tiếp."""
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    with E.owning(rid):
        try:
            return _render(rid, only)
        except BaseException as exc:
            E.put(rid, state="hong", reason=f"{type(exc).__name__}: {exc}"[-1500:])
            P.log_event("long_render", rid, "failed", f"{type(exc).__name__}: {exc}"[-800:])
            if isinstance(exc, (Exception, SystemExit)):
                print(f"hỏng: {exc}")
                return 1
            raise


def _render(rid: str, only: str | None) -> int:
    book, parts, errs = check(rid)
    if only:                                                 # dựng riêng một chương: chương khác chưa viết xong cũng không sao
        errs, parts = [e for e in errs if not CH.match(e) or e.startswith(only)], [p for p in parts if p["id"] == only]
        if not parts:
            errs = errs or [f"long.json không có {only}"]
    if errs:
        raise SystemExit("chưa đạt long-check: " + " | ".join(errs))
    E.put(rid, state="cho_khoa", reason=None, viec=None, mp4_sha=None, canh_bao=None)
    for p in parts:
        if done(p) is None:
            render_part(rid, p, p["id"])
    if only:
        E.put(rid, state="xong_chuong", viec=only)
        return 0
    raw, dst = P.JOBS / rid / "moi.mp4", mp4_path(rid)
    with turn(rid, "ghép và trộn tiếng"):
        out = mix(book, parts, raw)
        num, warn, bad = film_qa(raw, out["giong"], out["dai"])
    if bad:
        raise SystemExit(" | ".join(bad))
    lo, hi = book.get("phut", [30, 35])
    if not lo * 60 <= out["dai"] <= hi * 60:
        warn.append(f"dài {out['dai'] / 60:.1f} phút, đang nhắm {lo}–{hi} phút")
    dst.parent.mkdir(parents=True, exist_ok=True)
    os.replace(raw, dst)
    text = description(book, out["moc"])
    B.write(home(rid) / "mo_ta.txt", text + "\n")
    E.put(rid, state="xong", viec=None, sha=digest(book, parts), mp4_sha=E.file_sha(dst), so_do=num, canh_bao=warn, mo_ta=text)
    P.log_event("long_render", rid, "ok")
    print("xong")
    return 0


def warnings(st: dict, parts: list[dict]) -> list[str]:
    return [*(st.get("canh_bao") or []), *(f"{p['id']}: {w}" for p in parts for w in (done(p) or {}).get("canh_bao", []))]


def status(rid: str | None = None) -> list[dict]:
    rows = []
    for name in [rid] if rid else [p.parent.name for p in sorted(P.JOBS.glob("long_*/ex_state.json"))]:
        st = E.settle(name)
        if not st:
            continue
        book, parts, errs = load(name)
        ok = {p["id"]: done(p) for p in parts}
        rows.append({k: st.get(k) for k in ("id", "state", "at", "viec", "reason", "so_do")} | {
            "chuong_xong": f"{sum(v is not None for v in ok.values())}/{len(book.get('chuong') or [])}",
            "chuong": {k: {"dai": v["dai"], "giay_dung": v["giay"]} if v else "chưa dựng" for k, v in ok.items()},
            "sua_sau_render": bool(errs) or digest(book, parts) != st.get("sha"), "canh_bao": warnings(st, parts),
            "to_soat": sorted(map(str, (home(name) / "qa").glob("ch*.jpg")))})
    return rows


def submit(rid: str) -> int:
    """Phiếu chờ Lead, đúng dạng youtube_upload.py --jobs-json: riêng tư, không có publish_at. Không chạm hàng đợi Short nên n8n không tự hẹn."""
    with E.owning(rid):
        st, mp4 = E.state(rid), mp4_path(rid)
        if st.get("state") not in ("xong", "cho_lead"):
            raise SystemExit(f"chưa nộp được: trạng thái {st.get('state')} ({st.get('reason')})")
        book, parts, errs = check(rid)
        if errs or digest(book, parts) != st.get("sha"):
            raise SystemExit("\n".join([*errs, "đã sửa sau khi dựng: long-render lại (chỉ chương đổi hình mới dựng lại)"]))
        if not mp4.is_file() or E.file_sha(mp4) != st.get("mp4_sha"):
            raise SystemExit("file mp4 không còn là bản đã dựng: long-render lại")
        warn = warnings(st, parts)
        try:
            seen = ngoai.read(home(rid) / "soat.md", 200_000)
            if miss := [p["id"] for p in parts if not re.search(rf"\b{p['id']}\b", seen)]:
                warn.append(f"soat.md chưa soát {miss}")
        except (OSError, ValueError):
            raise SystemExit("thiếu soat.md: mở từng tờ trong qa/, ghi nhận xét theo chương") from None
        P._atomic_json(P.BASE / "long_cho" / f"{rid}.json", [{
            "label": rid, "video_path": os.path.relpath(mp4, P.ROOT), "title": book["tieu_de"].strip(), "description": st["mo_ta"],
            "tags": [f"vsd-{rid}", *book["tu_khoa"]], "category_id": "27", "privacy_status": "private", "mp4_sha": st["mp4_sha"], "canh_bao": warn}])
        E.put(rid, state="cho_lead", nop_luc=E.now().isoformat(timespec="seconds"))
    P.log_event("long_submit", rid, "ok")
    print(f"đã làm phiếu {rid} chờ Lead soát, tải lên và hẹn giờ")
    return 0


def main(argv: list[str]) -> int:
    cmd, args = (argv[0], argv[1:]) if argv else ("", [])
    if cmd == "status" and (not args or len(args) == 1 and RID.fullmatch(args[0])):
        print(json.dumps(status(*args), ensure_ascii=False, indent=1) if args else E.brief(status()))
        return 0
    if args and RID.fullmatch(args[0]):
        rid = args[0]
        if cmd == "check" and len(args) == 1:
            book, parts, errs = check(rid)
            print("\n".join([*(errs or ["ĐẠT"]), *(f"LƯU Ý: {n}" for n in (notes(rid, book, parts) if parts else []))]))
            return 1 if errs else 0
        if cmd == "snap" and len(args) == 3 and CH.fullmatch(args[1]) and re.fullmatch(r"[\d.,]+", args[2]):
            return snap(*args)
        if cmd == "render" and (len(args) == 1 or len(args) == 2 and CH.fullmatch(args[1])):
            return render(*args)
        if cmd == "submit" and len(args) == 1:
            return submit(rid)
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
