"""Đường đi trọn vẹn của một Short explainer do agent điều phối VSD làm: soát -> chụp thử -> render + QA -> nộp vào hàng đợi.

    python -m pipelines.vsd.ex styles [loại]        gợi ý kiểu hình (ex_styles.json + sổ đã dùng)
    python -m pipelines.vsd.ex check <id>           soát spec, cảnh, nguồn, đóng gói, trùng đề
    python -m pipelines.vsd.ex tts <id>             đọc lời (nền)
    python -m pipelines.vsd.ex snap <id> 0,1.5,3    chụp thử, báo chữ ra ngoài vùng an toàn
    python -m pipelines.vsd.ex render <id>          chờ khoá render, render, QA (nền, 5–35 phút trên Oracle)
    python -m pipelines.vsd.ex status [id]
    python -m pipelines.vsd.ex submit <id>          xếp vào queue/rendered cho n8n đăng như bài thường

Agent viết ở $VSD_LEAD_WORK/ex/<id>/{scene.js, spec.json, facts.md, soat.md}; mọi thứ khác nằm ngoài chỗ nó ghi được.
Mỗi bước có chỗ làm riêng nên không giẫm nhau: render ở jobs/<id>/, đọc lời ở jobs/<id>/giong/, chụp thử ở jobs/<id>/thu/,
mỗi chỗ tự đóng băng cảnh + spec vào src/. Khoá .render.lock giữ suốt từ lúc chờ lượt tới lúc xong; nộp cũng phải lấy khoá ấy,
và chỉ nộp đúng mp4 (mã băm) của đúng bản cảnh + spec đã render.
"""
from __future__ import annotations

import fcntl
import hashlib
import importlib.util
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import kenh
from . import pipeline as P
from .auto import rules

EXPLAINER = P.ROOT / "hyperframes_short" / "explainer"
if "explainer_build" not in sys.modules:                      # tên riêng, một bản duy nhất: xem build.near
    _spec = importlib.util.spec_from_file_location("explainer_build", EXPLAINER / "build.py")
    sys.modules["explainer_build"] = importlib.util.module_from_spec(_spec)
    try:
        _spec.loader.exec_module(sys.modules["explainer_build"])
    except BaseException:
        del sys.modules["explainer_build"]
        raise
B = sys.modules["explainer_build"]
ngoai = B.near("ngoai")

WORK = Path(os.environ.get("VSD_LEAD_WORK", Path.home() / "vsd-lead" / "work"))
STYLES = Path(__file__).resolve().parent / "lead" / "ex_styles.json"
RID = re.compile(r"ex_[a-z0-9_]{3,40}")
MAX_DAY = int(os.environ.get("VSD_EX_MAX_DAY", "5"))         # số bài nộp tối đa trong một ngày, giờ Việt Nam
MAX_SNAP = 12
WAIT_SLOT = 3 * 3600                                         # chờ khoá render của pipeline tối đa chừng này
RENDER_MAX = 2 * 3600
SAFE_WIDE = (60, 50, 1860, 1030)                             # khung ngang 1920x1080 của Long
SAFE = (24, 84, 1056, 1574)                                  # chữ lớn: trái, trên, phải, đáy (18% đáy là giao diện Shorts)
BUTTONS = (960, 1000)                                        # x > 960 và y > 1000 là cột nút bên phải
STILL_MAX = 2.6                                              # giây hình đứng yên liền nhau
DRAWN_NOTE = "Hình trong video là minh hoạ dựng bằng mã lệnh có AI hỗ trợ, không phải ảnh tư liệu."


def now() -> datetime:
    return datetime.now(timezone.utc)


def home() -> Path:
    return WORK / "ex"


def job(rid: str) -> Path:
    return P.JOBS / rid


def mp4_path(rid: str) -> Path:
    return B.OUT / rid / f"{rid}.mp4"


def state(rid: str) -> dict:
    return P._json(job(rid) / "ex_state.json", {})


def put(rid: str, **kw) -> dict:
    st = {**state(rid), "id": rid, **kw, "at": now().isoformat(timespec="seconds")}
    P._atomic_json(job(rid) / "ex_state.json", st)
    return st


def book() -> Path:
    """Sổ kiểu đã dùng: cạnh sổ đăng của pipeline, agent chỉ đọc."""
    return P.BASE / "ex_so_kieu.json"


def used_styles() -> list[dict]:
    """Bài mẫu đã đăng trước khi có sổ (ex_styles.json: da_dung) + sổ."""
    return [*json.loads(STYLES.read_text(encoding="utf-8"))["da_dung"], *P._json(book(), [])]


def submitted_today() -> int:
    """Số bài đã nộp trong ngày, giờ Việt Nam: nhịp 5 Short là của một ngày, cửa sổ trượt 24 giờ làm ngày sau trễ dần. Đếm từ trạng thái của tool ở jobs/, cùng nguồn với tool.py explainer()."""
    rows = [P._json(p, {}) for p in P.JOBS.glob("ex_*/ex_state.json")]
    return sum(1 for r in rows if r.get("state") == "da_nop" and _ngay_vn(r.get("nop_luc")) == _ngay_vn(now().isoformat()))


def _ngay_vn(iso: str | None):
    try:
        return datetime.fromisoformat(iso).astimezone(timezone(timedelta(hours=7))).date()
    except (TypeError, ValueError):
        return None


PATIENCE = 3.0                                               # giây chờ khoá: lệnh xem trạng thái chỉ giữ trong chớp mắt


@contextmanager
def owning(rid: str, wait: bool = False, name: str = ".render.lock"):
    """Giữ bài cho một việc. Đang có việc khác giữ thì từ chối (sau PATIENCE giây); wait=True thì chờ tới lượt."""
    job(rid).mkdir(parents=True, exist_ok=True)
    end = time.monotonic() + PATIENCE
    with (job(rid) / name).open("a+") as lk:
        while True:
            try:
                fcntl.flock(lk, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
                break
            except BlockingIOError:
                if time.monotonic() >= end:
                    raise SystemExit(f"{rid} đang có lệnh khác chạy (render hoặc chụp): xem ex-status, đợi xong rồi gọi lại") from None
                threading.Event().wait(.1)
        yield


RUNNING = ("cho_khoa", "dang_render")


def settle(rid: str) -> dict:
    """Trạng thái đúng của bài. Render giữ .render.lock suốt đời nó, nên: lấy được khoá, ĐỌC LẠI sổ trong khoá mà sổ vẫn ghi đang
    render thì tiến trình đã chết; ghi "hỏng" trước khi nhả khoá. Không lấy được khoá là đang chạy thật."""
    st = state(rid)
    if st.get("state") not in RUNNING:
        return st
    with (job(rid) / ".render.lock").open("a+") as lk:
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return st
        st = state(rid)
        if st.get("state") in RUNNING:                       # giữ nguyên "at": tick chỉ gọi agent một lần cho sự cố này
            st = {**st, "state": "hong", "reason": "tiến trình render đã chết (hết bộ nhớ hoặc máy khởi động lại): render lại"}
            P._atomic_json(job(rid) / "ex_state.json", st)
        return st


def in_line(rid: str) -> bool:
    """Đã ở hàng đợi (kể cả đang bị giữ, đang đăng, đã hỏng) hoặc đã đăng."""
    return any(p.stem == rid for p in P.QUEUED.glob("**/*.json")) or rid in {x.get("id") for x in P.upload_ledger()} \
        or rid in {r["id"] for r in kenh.book()[0] or []}


# ---------------- chọn kiểu ----------------
def styles(tag: str | None = None, n: int = 14) -> dict:
    d = json.loads(STYLES.read_text(encoding="utf-8"))
    used = [r.get("style") for r in used_styles()]
    rank = {"cao": 0, "vua": 1, "doi_nhieu": 2}
    rows = [s for s in d["styles"] if not tag or tag in s["loai"] or rules.has_phrase(f"{s['de']} {s['viet_hoa']}", tag.replace("_", " "))]
    # chưa dùng trước; rồi mức hợp; rồi 2D (nhẹ hơn khoảng 4 lần trên máy không GPU); cùng hạng thì đảo theo ngày cho đỡ dồn vào đầu bảng
    day = now().strftime("%Y%m%d")
    rows.sort(key=lambda s: (used.count(s["id"]), rank[s["hop"]], s["ve"] == "3d", hashlib.sha1((day + s["id"]).encode()).hexdigest()))
    return {"loai": d["loai"], "da_dung": used_styles()[-20:], "goi_y": rows[:n], "con_chua_dung": sum(s["id"] not in used for s in d["styles"])}


# ---------------- soát ----------------
def fact_rows(text: str) -> set[int]:
    """Số câu đã có dòng nguồn trong facts.md: "| 0 ...", "| 2–3 ..."."""
    got: set[int] = set()
    for a, b in re.findall(r"^\|\s*(\d+)(?:\s*[–-]\s*(\d+))?\b", text, re.M):
        got |= set(range(int(a), min(int(b or a), 99) + 1))  # gõ nhầm "0–2026" không sinh ra hàng nghìn câu
    return got


bare = kenh.bare


def prior_topics(rid: str) -> list[tuple[str, str]]:
    """(id, chữ) của mọi đề và bài đã có. Chính bài này chỉ được tính khi nó đã nằm trên kênh."""
    out = []
    for d in {Path(__file__).resolve().parent / "topics", P.BASE / "topics"}:
        for p in sorted(d.glob("*.json")):
            if p.name != "schema.json":
                out += [(t.get("id", ""), str(t.get("title_hint", ""))) for t in P._json(p, {}).get("topics", []) if isinstance(t, dict)]
    for p in sorted(P.QUEUED.glob("**/*.json")):
        if not p.name.endswith((".log.json", ".studio.json")):
            it = P._json(p, {})
            if isinstance(it, dict):
                out.append((p.stem, str((it.get("packaging") or {}).get("title", ""))))
    out = [(i, t) for i, t in out if i != rid]               # bài đang làm trên máy này không tự chặn mình
    seen = {i for i, _ in out}
    for r in kenh.book()[0] or []:                           # bài thật trên kênh, gồm bài Lead hẹn từ máy khác
        if r["id"] not in seen:
            out.append((r["id"] or f"video {r['video_id']}", r["title"]))
    return out                                               # đã ở trên kênh thì kể cả cùng id cũng là trùng


def content_errors(rid: str, spec: dict) -> list[str]:
    from audio_script_rules import comma_ending
    e, pk, lines = [], spec.get("packaging"), spec["lines"]
    if not isinstance(pk, dict):
        return ["thiếu packaging {title, description_first_line, seo_keywords, hashtags, sources}"]
    title, desc = str(pk.get("title", "")).strip(), str(pk.get("description_first_line", "")).strip()
    kws, tags, src = pk.get("seo_keywords"), pk.get("hashtags"), pk.get("sources")
    known = {s["id"] for s in json.loads(STYLES.read_text(encoding="utf-8"))["styles"]}
    if spec.get("style") not in known:
        e.append("style phải là một id trong ex-styles")
    if not 1 <= len(title) <= rules.TITLE_MAX:
        e.append(f"tiêu đề 1–{rules.TITLE_MAX} ký tự (đang {len(title)})")
    if not isinstance(kws, list) or not kws or not all(isinstance(k, str) and len(k.split()) >= 2 for k in kws):
        return [*e, "seo_keywords: ít nhất một cụm từ hai tiếng trở lên, cụm đầu là tên sự kiện/di tích chính"]
    if not rules.has_phrase(title, kws[0]):
        e.append(f"tiêu đề phải chứa cụm từ khoá chính “{kws[0]}”")
    if not rules.has_phrase(desc[:150], kws[0]):
        e.append(f"150 ký tự đầu mô tả phải chứa “{kws[0]}”")
    if not isinstance(tags, list) or not 2 <= len(tags) <= 6 or not all(isinstance(t, str) and re.fullmatch(r"#[a-z0-9]{3,30}", t) for t in tags):
        e.append("hashtags: 2–6 thẻ, chữ thường không dấu, có # ở đầu")
    if not isinstance(src, list) or not src or not all(isinstance(s, str) and len(s.strip()) > 8 for s in src):
        e.append("sources: ít nhất một dòng nguồn thật")
    for i, t in enumerate(lines):
        if comma_ending(t):
            e.append(f"câu {i}: kết bằng dấu phẩy")
        if len(t.split()) > rules.WORDS_MAX:
            e.append(f"câu {i}: {len(t.split())} tiếng, quá {rules.WORDS_MAX}")
        if re.search(r"https?://|[{}\[\]*_#]", t):
            e.append(f"câu {i}: có ký hiệu không đọc được")
    blob = "\n".join([*lines, title, desc])
    e += [f"có cụm cấm “{t}”" for t in rules.blocked_terms(blob)]
    e += [f"nhắc năm {y} (kênh chỉ làm chuyện trước {rules.CUTOFF_YEAR})" for y in rules.late_years(blob)]
    sc = P._seo_check()
    if bad := sc.ad_block_reason(sc.ad_lint({"tiêu đề": title, "mô tả": "\n".join(map(str, [desc, *(tags if isinstance(tags, list) else []), *(src if isinstance(src, list) else [])]))})):
        e.append(f"cổng quảng cáo: {bad}")
    try:
        facts = ngoai.read(home() / rid / "facts.md", 40_000)
        if miss := sorted(set(range(len(lines))) - fact_rows(facts)):
            e.append(f"facts.md thiếu dòng nguồn cho câu {miss} (mỗi câu một dòng bảng: | 0 ... | nguồn |)")
        if not re.search(r"https?://", facts):
            e.append("facts.md chưa có đường dẫn nguồn nào")
    except (ValueError, OSError) as exc:
        e.append(f"facts.md: {exc}")
    if kenh.book()[0] is None:
        e.append(kenh.stale_note())
    prior = prior_topics(rid)
    for i, t in prior:
        if rules.has_phrase(t, kws[0]):
            e.append(f"trùng đề với {i}: “{t}” [{kenh.fate(i)}]")
    for r in json.loads(STYLES.read_text(encoding="utf-8"))["da_dung"]:      # bài mẫu đăng ngoài hàng đợi: so theo tên sự kiện
        if any(all(rules.has_phrase("\n".join([title, desc, *kws]), k) for k in cum) for cum in r["tu_khoa"]):
            e.append(f"trùng đề với {r['id']}: “{r['title']}” [{kenh.fate(r['id'])}]")
    same = {i for i in [*(i for i, _ in prior), *(str(x.get("id")) for x in P.upload_ledger()), *(p.stem for p in (EXPLAINER / "specs").glob("*.json"))]
            if bare(i) == bare(rid)}
    if same:
        e.append(f"id trùng với {sorted(same)} [{'; '.join(kenh.fate(i) for i in sorted(same))}]")
    return e


def notes(spec: dict) -> list[str]:
    """Điều nên biết, không chặn."""
    out = [n for n in [kenh.stale_note()] if n and kenh.book()[0] is not None]
    if B.is_loop(spec) and len(spec["lines"]) > 1 and not rules._bigrams(spec["lines"][0]) & rules._bigrams(spec["lines"][-1]):
        out.append("bài lặp vòng: câu cuối chưa nhắc lại cụm nào của câu đầu, nghe lại từ đầu có thể bị hẫng")
    return out


def check(rid: str) -> tuple[dict, list[str]]:
    """(spec, lỗi). Lỗi hình dạng/lint thì dừng ở đó, các lỗi sau gộp một lần."""
    try:
        spec, _ = ngoai.load(home(), rid)
    except ValueError as exc:
        return {}, str(exc).split(" | ")
    if B.is_part(spec):
        return {}, ["loai chuong là chương của Long: viết ở work/long/, dùng lệnh long-*"]
    B.HOME = home()
    errs = B.spec_errors(spec)
    a = spec["audio"]
    import hf_music
    if a.get("bgm") is not None and a["bgm"] not in hf_music.SHORT_POOL["vsd"]:
        errs.append(f"audio.bgm phải là một trong {hf_music.SHORT_POOL['vsd']}")
    return spec, errs + content_errors(rid, spec)


def safe_errors(texts: dict[str, list], wide: bool = False) -> list[str]:
    """Chữ tràn vùng an toàn, đo từ hộp chữ thật trên khung. Dòng chú thích nhỏ (≤ 30 px) được nằm sát đáy."""
    bad: dict[str, str] = {}
    (left, top, right, low), (w, h) = (SAFE_WIDE, (1920, 1080)) if wide else (SAFE, (1080, 1920))
    for t, boxes in sorted(texts.items(), key=lambda kv: float(kv[0])):
        for s, x0, y0, x1, y1, size, alpha in boxes:
            if alpha < .35 or not str(s).strip():
                continue
            where = []
            if x0 < (10 if size <= 30 else left) or x1 > (w - 10 if size <= 30 else right):
                where.append("tràn mép ngang")
            if y0 < (20 if size <= 30 else top):
                where.append("sát mép trên")
            if y1 > (h - 8 if size <= 30 else low):
                where.append("sát mép dưới" if wide else "đè vùng giao diện 18% đáy")
            if not wide and size > 30 and x1 > BUTTONS[0] and y1 > BUTTONS[1]:
                where.append("đè cột nút bên phải")
            if where:
                bad.setdefault(str(s), f"giây {t}: “{s}” {', '.join(where)} (hộp {x0:.0f},{y0:.0f}–{x1:.0f},{y1:.0f})")
    return list(bad.values())


# ---------------- QA sau render ----------------
def frames(mp4: Path, fps: float = 5, w: int = 108, h: int = 192):
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-vf", f"fps={fps},scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype("float32")


def picture_checks(f, fps: float = 5) -> dict:
    """f: khung xám nhỏ. Bỏ dải phụ đề (chữ nhảy từng tiếng) khi đo hình đứng yên."""
    import numpy as np
    keep = np.r_[0:128, 160:192]                             # y 1280–1600 là phụ đề
    body = f[:, 40:128]                                      # phần hình giữa khung, dưới tiêu đề, trên phụ đề
    first = float(f[0].std()), float(np.abs(np.diff(body[0], axis=1)).mean())
    flat = [round(i / fps, 1) for i in range(len(f)) if f[i].std() < 8]
    move = np.abs(np.diff(f[:, keep], axis=0)).mean(axis=(1, 2))
    run = best = at = 0
    for i, m in enumerate(move):
        run = run + 1 if m < STILL else 0
        if run > best:
            best, at = run, i + 1 - run
    return {"khung_0": {"ok": first[0] >= 18 and first[1] >= 1.5, "do_tuong_phan": round(first[0], 1), "chi_tiet": round(first[1], 2)},
            "khung_trong": {"ok": not flat, "giay": flat[:10]},
            "dung_hinh": {"ok": best / fps <= STILL_MAX, "dai_nhat_s": round(best / fps, 1), "tu_giay": round(at / fps, 1)}}


STILL = .12                                                  # độ đổi trung bình mỗi điểm ảnh (0–255) dưới mức này là đứng yên


def loudness(mp4: Path) -> dict:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(mp4), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    tail = out[out.rfind("Summary:"):]
    i, pk = re.search(r"I:\s+(-?[\d.]+) LUFS", tail), re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail)
    lufs, peak = (float(i[1]) if i else None), (float(pk[1]) if pk else None)
    return {"ok": lufs is not None and -16 <= lufs <= -12.5 and peak is not None and peak <= -.3, "lufs": lufs, "dinh_db": peak}


def text_check(texts: dict) -> dict:
    big = [b for b in texts.get("0.00", []) if b[5] >= 60 and b[6] >= .6]
    bad = [] if big else ["giây 0 chưa có chữ lớn nêu câu hỏi"]
    if len(texts) < 20:
        bad.append(f"sổ chữ chỉ có {len(texts)} mốc, cần 20: capture.py chưa ghi đủ, render lại")
    bad += safe_errors(texts)[:12]
    return {"ok": not bad, "loi": bad or None}


SEAM_MIN, SEAM_STEPS = 1.5, 2.5                              # như cổng BUD: khung cuối -> khung 0 không nhảy quá mức này


def seam_check(mp4: Path, jpg: Path) -> dict:
    """Bài lặp vòng: khung cuối có nối vào khung 0 không. Đo mọi khung, bỏ dải phụ đề; ghi ảnh khung cuối | khung 0 | phần chênh.
    Không có khoá "ok" nên không chặn: đang thử, agent tự nhìn ảnh mà quyết."""
    import numpy as np
    from PIL import Image, ImageDraw
    w, h, last = 270, 480, None
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(mp4), "-fps_mode", "passthrough", "-vf", f"scale={w}:{h}", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
                         stdout=subprocess.PIPE)
    keep, first, steps = np.r_[0:320, 400:480], None, []     # y 1280–1600 là phụ đề
    while len(buf := p.stdout.read(w * h * 3)) == w * h * 3:
        f = np.frombuffer(buf, np.uint8).reshape(h, w, 3).astype("int16")
        if last is None:
            first = f
        else:
            steps.append(float(np.abs(f - last)[keep].mean()))
        last = f
    p.stdout.close()
    if p.wait() or len(steps) < 2:
        raise RuntimeError("không đọc được khung để đo mối nối")
    gap, step = float(np.abs(first - last)[keep].mean()), float(np.mean(steps))
    limit = max(SEAM_MIN, SEAM_STEPS * step)
    im = Image.fromarray(np.concatenate([last, first, np.clip(np.abs(first - last) * 4, 0, 255)], axis=1).astype("uint8")).resize((1620, 960))
    d = ImageDraw.Draw(im)
    for i, s in enumerate(("khung cuối", "khung 0", "chênh x4")):
        d.rectangle((i * 540, 0, i * 540 + 190, 40), fill="#000")
        d.text((i * 540 + 8, 6), s, font=font(26), fill="#fff")
    jpg.unlink(missing_ok=True)
    im.save(jpg, quality=88)
    return {"chenh": round(gap, 2), "buoc_khung": round(step, 2), "nguong": round(limit, 2), "anh": str(jpg),
            **({"canh_bao": "khung cuối chưa về khung 0: mở loop.jpg, phần sáng ở ô phải là chỗ nhảy"} if gap > limit else {})}


def qa(rid: str, spec: dict, mp4: Path) -> dict:
    import numpy  # noqa: F401
    rep = {**picture_checks(frames(mp4)), "chu": text_check(P._json(job(rid) / "texts.json", {})), "am_luong": loudness(mp4)}
    if B.is_loop(spec):
        rep["moi_noi"] = seam_check(mp4, out_dir(home() / rid / "qa") / "loop.jpg")
    P._atomic_json(job(rid) / "qa.json", rep)
    P.qa_render({**spec, "id": rid}, mp4)                    # cùng cổng với bài thường: qa.json, 1080x1920, có tiếng, 15–90 s
    return rep


def font(size: int):
    from PIL import ImageFont
    ttf = P.ROOT / "creator_v2/motion/long/fonts/BeVietnamPro-Black.ttf"
    return ImageFont.truetype(str(ttf), size) if ttf.is_file() else ImageFont.load_default(size)


def sheet(pics: list[tuple[str, Path]], out: Path, w: int = 360, cols: int = 5, code: str | None = None, wide: bool = False) -> None:
    from PIL import Image, ImageDraw
    h, bar = w * 9 // 16 if wide else w * 16 // 9, 74 if code else 0
    im = Image.new("RGB", (cols * w, -(-len(pics) // cols) * h + bar), "#111")
    d = ImageDraw.Draw(im)
    for i, (lab, p) in enumerate(pics):
        x, y = i % cols * w, i // cols * h
        im.paste(Image.open(p).convert("RGB").resize((w, h)), (x, y))
        d.rectangle((x, y, x + 96, y + 34), fill="#000")
        d.text((x + 6, y + 3), lab, font=font(22), fill="#fff")
    if code:
        d.text((16, im.height - bar + 12), f"mã soát: {code}", font=font(40), fill="#ffd36b")
    out.unlink(missing_ok=True)
    im.save(out, quality=86)


def review_sheets(rid: str, mp4: Path, dst: Path) -> list[str]:
    """Tờ khung mỗi 1,2 giây, mỗi tờ in một mã. Mã chỉ nằm trên ảnh; sổ giữ mã băm: có mở ảnh mới ghi được mã vào soat.md."""
    tmp = job(rid) / "qa_khung"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    # round=up: khung i đúng là hình ở giây i*1,2. Mặc định (near) lấy hình ở (i + 0,5)*1,2, nhãn sớm hơn hình 0,6 giây.
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-vf", "fps=1/1.2:round=up,scale=540:-1", "-q:v", "3", str(tmp / "%03d.jpg")], check=True)
    pics = [(f"{i * 1.2:.1f}s", p) for i, p in enumerate(sorted(tmp.glob("*.jpg")))]
    out_dir(dst)
    codes = []
    for old in dst.glob("to_*.jpg"):
        old.unlink()
    for k in range(0, len(pics), 15):
        codes.append("".join(secrets.choice("23456789ABCDEFGHKMNPQRSTUVWXYZ") for _ in range(5)))
        sheet(pics[k:k + 15], dst / f"to_{k // 15 + 1}.jpg", code=codes[-1])
    sheet(pics, job(rid) / "qa_sheet.jpg", w=180, cols=10)   # tool.py items đọc đường dẫn này
    shutil.rmtree(tmp, ignore_errors=True)
    return [hashlib.sha256(f"{rid}:{c}".encode()).hexdigest() for c in codes]


def out_dir(d: Path) -> Path:
    """Thư mục kết quả nằm trong chỗ agent ghi được: không đi theo liên kết ra ngoài."""
    if d.is_symlink() or d.parent.is_symlink():
        raise SystemExit(f"{d.name} không được là liên kết")
    d.mkdir(exist_ok=True)
    return d


# ---------------- các bước ----------------
def bench(rid: str, name: str | None = None, src: Path | None = None) -> dict:
    """Vào chỗ làm riêng (jobs/<id>/<name>/, None = chỗ render) với bản đóng băng của cảnh và spec lấy từ `src` (mặc định: work/ex).
    Trả mã băm."""
    B.JOBS = job(rid) / name if name else P.JOBS
    B.HOME = (B.JOBS if name else job(rid)) / "src"
    (B.JOBS / rid).mkdir(parents=True, exist_ok=True)
    return ngoai.freeze(src or home(), rid, B.HOME)


def flags(spec: dict) -> list[str]:
    no_gpu = B.near("cdp").no_gpu
    return ["--workers", "0", *(["--light"] if spec["webgl"] and no_gpu() else [])]


def voice(rid: str, src: Path | None = None) -> None:
    """Đọc lời ở jobs/<id>/giong/ (có sẵn đúng lời thì dùng lại), rồi chép sang chỗ đang gọi nếu có `src` là bản đóng băng của nó."""
    here = B.JOBS, B.HOME
    with owning(rid, wait=True, name=".tts.lock"):
        try:
            bench(rid, "giong", src)                         # có src: đúng lời của bản đang render, không phải bản agent vừa sửa
            B.tts(rid)
            got = B.JOBS / rid
        finally:
            B.JOBS, B.HOME = here
        if src:
            for f in ("vo.wav", "vo.json"):
                shutil.copyfile(got / f, B.JOBS / rid / f)


def tts(rid: str) -> int:
    if state(rid).get("state") == "da_nop":
        raise SystemExit("bài đã nộp")
    voice(rid)
    return 0


def snap(rid: str, at: str) -> int:
    spec, errs = check(rid)
    if not spec:
        raise SystemExit("\n".join(errs))
    times = sorted({round(float(x), 2) for x in at.split(",") if x.strip()})
    if not 1 <= len(times) <= MAX_SNAP:
        raise SystemExit(f"mỗi lần chụp 1–{MAX_SNAP} mốc giây")
    with owning(rid, name=".snap.lock"):
        bench(rid, "thu")
        try:                                                 # giọng đang đọc dở thì không chờ: chụp theo giờ ước lượng
            with owning(rid, name=".tts.lock"):
                for f in ("vo.wav", "vo.json"):
                    src = job(rid) / "giong" / rid / f
                    if src.is_file():
                        shutil.copyfile(src, B.JOBS / rid / f)
        except SystemExit:
            pass
        guess = not B.voiced(rid)
        tm = B.estimate(rid) if guess else B.tts(rid)
        if times[0] < 0 or times[-1] > tm["duration"]:
            raise SystemExit(f"mốc giây từ 0 tới {tm['duration']}")
        B.capture(rid, "snap", "--at", ",".join(map(str, times)), *flags(spec))
        dst, src = out_dir(home() / rid / "snap"), B.JOBS / rid / "snap"
        from PIL import Image
        pics = []
        for t in times:
            p = dst / f"{t:06.2f}.jpg"
            p.unlink(missing_ok=True)
            Image.open(src / f"{t:06.2f}.jpg").resize((720, 1280)).save(p, quality=88)
            pics.append((f"{t:g}s", p))
        sheet(pics, dst / "to.jpg", cols=min(4, len(pics)))
        texts = P._json(src / "texts.json", {})
    print(json.dumps({"to_ghep": str(dst / "to.jpg"), "khung_lon": [str(p) for _, p in pics], "dai": tm["duration"],
                      "moc_cau": [[i, ln["start"]] for i, ln in enumerate(tm["lines"])],
                      "gio": "ƯỚC LƯỢNG, giọng chưa đọc xong" if guess else "theo giọng thật",
                      "chu_ngoai_vung": safe_errors(texts), "con_phai_sua": errs, "luu_y": notes(spec)}, ensure_ascii=False))
    return 0


def render(rid: str) -> int:
    """Chạy ở unit nền. Mọi kết cục đều ghi vào ex_state.json, trừ khi bị giết cứng (status()/tool.py nhận ra qua khoá)."""
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    with owning(rid):
        if state(rid).get("state") == "da_nop" or in_line(rid):
            print("bài đã nộp hoặc đang ở hàng đợi: không render lại")
            return 1
        try:
            return _render(rid)
        except BaseException as exc:
            put(rid, state="hong", reason=f"{type(exc).__name__}: {exc}"[-1500:])
            P.log_event("ex_render", rid, "failed", f"{type(exc).__name__}: {exc}"[-800:])
            if isinstance(exc, (Exception, SystemExit)):
                print(f"hỏng: {exc}")
                return 1
            raise


def _render(rid: str) -> int:
    spec, errs = check(rid)
    if errs:
        raise SystemExit("chưa đạt ex-check: " + " | ".join(errs))
    code = bench(rid)
    put(rid, state="cho_khoa", reason=None, sha=code, style=spec["style"], qa=None, ma=None, mp4_sha=None)
    P.QUEUED.mkdir(parents=True, exist_ok=True)
    end = time.monotonic() + WAIT_SLOT
    while True:                                              # cùng khoá với next-render của n8n: một render một lúc trên máy
        with P.render_slot() as free:
            if free:
                put(rid, state="dang_render")
                t0 = time.monotonic()
                voice(rid, B.HOME)
                signal.signal(signal.SIGALRM, _too_long)
                signal.alarm(RENDER_MAX)
                raw, dst = job(rid) / "moi.mp4", mp4_path(rid)
                try:
                    sec = B.render(rid, flags(spec), raw)
                finally:
                    signal.alarm(0)
                rep = qa_or_fail(rid, spec, raw)
                ma = review_sheets(rid, raw, out_dir(home() / rid / "qa"))
                dst.parent.mkdir(parents=True, exist_ok=True)
                os.replace(raw.with_suffix(".render.json"), dst.with_suffix(".render.json"))
                os.replace(raw, dst)                         # bản chính chỉ đổi khi đã đạt QA, và chỉ dưới .render.lock
                put(rid, state="xong", qa=rep, ma=ma, mp4_sha=file_sha(dst), sandbox=sec.get("sandbox"), giay=round(time.monotonic() - t0))
                P.log_event("ex_render", rid, "ok")
                print("xong")
                return 0
        if time.monotonic() > end:
            raise SystemExit("chờ khoá render quá lâu")
        time.sleep(15)


def file_sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def _too_long(*_):
    raise TimeoutError(f"render quá {RENDER_MAX} giây")


def qa_or_fail(rid: str, spec: dict, mp4: Path) -> dict:
    try:
        return qa(rid, spec, mp4)
    except RuntimeError as exc:
        bad = {k: v for k, v in P._json(job(rid) / "qa.json", {}).items() if not v.get("ok", True)}
        raise SystemExit("QA không đạt: " + (json.dumps(bad, ensure_ascii=False) if bad else str(exc))) from None


def status(rid: str | None = None) -> list[dict]:
    rows = []
    for d in sorted(P.JOBS.glob("ex_*")) if not rid else [job(rid)]:
        st = settle(d.name)
        if not st:
            continue
        try:
            same = ngoai.sha(home(), st["id"]) == st.get("sha")
        except (ValueError, OSError):
            same = False
        rows.append({k: st.get(k) for k in ("id", "state", "at", "reason", "style", "giay", "sandbox", "qa")}
                    | {"sua_sau_render": not same, "to_soat": sorted(map(str, (home() / st["id"] / "qa").glob("to_*.jpg")))})
    return rows


def brief(rows: list[dict]) -> str:
    """Bản in cho agent: một dòng một bài, bài chưa nộp rồi mới nhất đứng trước, vì màn hình của nó chỉ hiện khoảng 2 KB đầu.
    Bài đã nộp chỉ còn tên và giờ. Bài khác: lý do, cảnh báo, QA không đạt đứng đầu dòng; chương chỉ kể chương chưa dựng."""
    out, nop = [], ("da_nop", "cho_lead")
    rows = sorted(rows, key=lambda r: r.get("at") or "", reverse=True)
    for r in sorted(rows, key=lambda r: r.get("state") in nop):
        dau = {k: r.get(k) for k in ("id", "state", "at")}
        if r.get("state") not in nop:
            r = dict(r)
            if isinstance(r.get("qa"), dict):
                r["qa"] = {k: v for k, v in r["qa"].items() if k == "moi_noi" or not (isinstance(v, dict) and v.get("ok"))}
            if "chuong" in r:
                r["chua_dung"] = " ".join(k for k, v in r.pop("chuong").items() if not isinstance(v, dict))
            if "to_soat" in r:
                r["to_soat"] = " ".join(Path(f).name for f in r.pop("to_soat"))
            dau |= {k: r[k] for k in ("reason", "canh_bao", "qa") if k in r} | r
            dau = {k: v for k, v in dau.items() if v not in (None, [], {}, "")}
        out.append(json.dumps(dau, ensure_ascii=False))
    return "\n".join(out)


def reviewed(rid: str, codes: list[str]) -> list[str]:
    """soat.md phải có mọi mã in trên các tờ khung, và nhận xét thật."""
    try:
        text = ngoai.read(home() / rid / "soat.md", 40_000)
    except (ValueError, OSError):
        return ["thiếu soat.md: mở từng tờ trong qa/, ghi nhận xét và mã soát in ở đáy mỗi tờ"]
    seen = {hashlib.sha256(f"{rid}:{w}".encode()).hexdigest() for w in re.findall(r"\b[2-9A-Z]{5}\b", text)}
    e = []
    if not codes or set(codes) - seen:
        e.append(f"soat.md thiếu mã của {len(set(codes) - seen)} tờ khung")
    if len(text.split()) < 60:
        e.append("soat.md quá ngắn: ghi từng cảnh thấy gì, khớp lời không, lỗi nào đã sửa")
    return e


def submit(rid: str) -> int:
    with owning(rid):                                        # đang render thì từ chối; đang nộp thì không ai render đè mp4
        return _submit(rid)


def _submit(rid: str) -> int:
    st = state(rid)
    if st.get("state") != "xong":
        raise SystemExit(f"chưa nộp được: trạng thái {st.get('state')} ({st.get('reason')})")
    mp4 = mp4_path(rid)
    spec, errs = check(rid)
    if spec and ngoai.sha(home(), rid) != st["sha"]:
        errs.append("scene.js hoặc spec.json đã sửa sau khi render: ex-render lại")
    errs += reviewed(rid, st.get("ma") or [])
    if errs:
        raise SystemExit("\n".join(errs))
    P.qa_render({"id": rid}, mp4)
    if file_sha(mp4) != st.get("mp4_sha"):
        raise SystemExit("file mp4 không còn là bản đã render và soát: ex-render lại")
    rec, pk = P._json(mp4.with_suffix(".render.json"), {}), spec["packaging"]
    import hf_music
    item = {"channel": "vsd", "id": rid, "lane": spec["lane"], "engine": "explainer", **({"loai": spec["loai"]} if "loai" in spec else {}), "style": spec["style"], "lines": spec["lines"],
            "out": os.path.relpath(mp4, P.ROOT), "audio": {"pool": "vsd", "bgm": Path(rec["bgm"]).name}, "script_source": "claude (agent điều phối VSD)",
            "ai_realistic": False, "ai_faces": False,        # vẽ bằng mã, không ảnh/clip AI, không giống thật
            "packaging": {"title": pk["title"].strip(), "description_first_line": pk["description_first_line"].strip(),
                          "hashtags": list(dict.fromkeys([*pk["hashtags"], "#vansudia", "#shorts"])),
                          "sources": [*(s if s.startswith("Nguồn") else f"Nguồn: {s}" for s in map(str.strip, pk["sources"])), DRAWN_NOTE,
                                      f"Nhạc: {hf_music.title(rec['bgm'])} — Kevin MacLeod (incompetech.com), CC BY 4.0."],
                          "ab": "VSD-EX", "lot": "VSD explainer", "topic_id": rid, "seo_keywords": pk["seo_keywords"]}}
    with P.queue_lock():                                     # đếm trần, xếp hàng, ghi sổ trong một khoá: hai lệnh nộp song song không vượt trần
        if in_line(rid):
            raise SystemExit("bài đã ở trong hàng đợi hoặc đã đăng")
        if (day := submitted_today()) >= MAX_DAY:
            raise SystemExit(f"đã nộp {day} bài explainer trong ngày (trần {MAX_DAY}, tính theo giờ Việt Nam): để ngày mai")
        P._atomic_json(P.QUEUED / "rendered" / f"{rid}.json", item)
        put(rid, state="da_nop", nop_luc=now().isoformat(timespec="seconds"))
        P._atomic_json(book(), [*P._json(book(), []), {"style": spec["style"], "id": rid, "title": pk["title"], "at": now().isoformat(timespec="seconds")}])
    P.log_event("ex_submit", rid, "ok")
    print(f"đã xếp {rid} vào hàng đăng; n8n đăng vào khung trống kế tiếp")
    return 0


def main(argv: list[str]) -> int:
    cmd, args = (argv[0], argv[1:]) if argv else ("", [])
    if cmd == "styles" and len(args) <= 1:
        d = styles(*args)
        print(json.dumps({k: v for k, v in d.items() if k != "goi_y"}, ensure_ascii=False), *(json.dumps(s, ensure_ascii=False) for s in d["goi_y"]), sep="\n")
        return 0
    if cmd == "status" and (not args or len(args) == 1 and RID.fullmatch(args[0])):
        print(json.dumps(status(*args), ensure_ascii=False, indent=1) if args else brief(status()))
        return 0
    if not args or not RID.fullmatch(args[0]):
        print(__doc__)
        return 2
    rid = args[0]
    if cmd == "check" and len(args) == 1:
        spec, errs = check(rid)
        print("\n".join([*errs, *(f"LƯU Ý: {n}" for n in (notes(spec) if spec else []))] if errs else ["ĐẠT", *(f"LƯU Ý: {n}" for n in notes(spec))]))
        return 1 if errs else 0
    if cmd == "snap" and len(args) == 2 and re.fullmatch(r"[\d.,]+", args[1]):
        return snap(rid, args[1])
    if cmd in ("tts", "render", "submit") and len(args) == 1:
        return {"tts": tts, "render": render, "submit": submit}[cmd](rid)
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
