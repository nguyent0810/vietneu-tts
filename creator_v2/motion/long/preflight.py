"""Kiểm CHỈ ĐỌC cho Long: hỏi máy "còn lỗi nào đã biết không" trước khi tốn giờ dựng hay giờ upload (#983).

    python motion/long/build_long.py <topic> check [--json] [--allow-repeat-line]
    python motion/long/build_long.py <topic> verify [--json]
    python motion/long/publish_long.py <topic> <CH> <publishAt> --check

`check` chạy lại CHÍNH các hàm cổng đã có (floor, craft, toàn vẹn lời, mốc cảnh, plan_fields, opening, tham số cảnh,
đa dạng look/nhạc, kiểm đóng gói...) và gom MỌI lỗi trong một lần, không dừng ở lỗi đầu. Không cổng mới, không ngưỡng
mới, không ghi file/sổ/DB. Cổng nào ghi hoặc cần giải mã video thì không gọi; tên cổng đó nằm ở dòng "chưa gom được".
Chạy được trước `takes`: thiếu gì (spec.json, chương, output/) thì thành một dòng trong bảng, không văng lỗi.

`verify` tính lại render_key từng chương, so với silent.key, in KHỚP / CŨ / THIẾU / KHÔNG KIỂM ĐƯỢC. `tools/lead/state.py
--key-check` và `sync_topic_to_node.py --pull --verify` dùng chung hàm `verify_rows`.
  - CŨ: tính được khoá và khoá khác; hoặc video sai độ dài; hoặc thiếu silent.key.
  - KHÔNG KIỂM ĐƯỢC: không tính được khoá vì thiếu file mà render_key cần (ví dụ clip b-roll đã dọn sau khi đăng).
    Không khuyên render lại.
  - Mã thoát: 0 khi mọi chương KHỚP; 1 khi có CŨ hoặc THIẾU; 3 khi không có CŨ/THIẾU nhưng có KHÔNG KIỂM ĐƯỢC.
LƯU Ý (khoá chỉ đúng ở máy đã dựng): render_key băm cả byte của file engine. Trên máy Windows với core.autocrlf=true file
engine là CRLF, trên node Linux là LF; chương dựng ở máy khác hệ điều hành luôn lệch khoá khi so ở máy này dù nội dung
không đổi. Hãy chạy `verify` ở CHÍNH máy đã dựng chương. Cũng vì vậy `render` không chạy verify: một lần render_key đọc cả
voice.wav, ảnh và clip của chương.
`render` chỉ in bảng `check --for-render` (chế độ nhẹ) qua một TIẾN TRÌNH CON, xem `_render_precheck` ở build_long.

`publish_check` (cho `publish_long.py --check`) chạy các phép kiểm của lệnh đăng mà không gọi API, không mở
sổ để ghi: sổ upload_log mở bằng `mode=ro`.
"""
from __future__ import annotations

import contextlib
import copy
import difflib
import io
import json
import re
import sqlite3
import sys
import time
import warnings
from dataclasses import asdict, dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE_ROOT = HERE.parents[1]
for _p in (str(HERE), str(CODE_ROOT / "motion"), str(CODE_ROOT)):
    if _p not in sys.path:
        sys.path.append(_p)

BLOCK = "CHẶN"
WARN = "CẢNH BÁO"
STEPS = ("takes", "html", "render", "final", "publish")
ENGINE_FILES = ("casewide.js", "lab.js", "chart.js", "cine_v3_pre.js")


# ---------------------------------------------------------------- báo cáo
@dataclass
class Finding:
    level: str
    step: str
    source: str
    message: str
    auto: str | None = None


class Report:
    def __init__(self, topic: str, kind: str = "check"):
        self.topic, self.kind = topic, kind
        self.findings: list[Finding] = []
        self.skipped: list[dict] = []
        self.seconds = 0.0
        self.info: list[str] = []

    def add(self, level, step, source, message, auto=None) -> None:
        f = Finding(level, step, source, str(message).strip(), auto)
        if f not in self.findings:
            self.findings.append(f)

    def skip(self, source: str, reason: str) -> None:
        row = {"source": source, "reason": reason}
        if row not in self.skipped:
            self.skipped.append(row)

    @property
    def blocks(self) -> int:
        return sum(f.level == BLOCK for f in self.findings)

    @property
    def warns(self) -> int:
        return sum(f.level == WARN for f in self.findings)

    def to_dict(self) -> dict:
        return {"topic": self.topic, "kind": self.kind, "findings": [asdict(f) for f in self.findings],
                "not_gathered": self.skipped, "info": self.info,
                "counts": {"block": self.blocks, "warn": self.warns}, "seconds": round(self.seconds, 1)}

    def run(self, source, step, fn, *args, level=BLOCK, lvl=None, auto=None, **kw):
        """Chạy một cổng, thu mọi thông điệp. Trả giá trị hàm (None nếu hàm raise).
        - hàm raise SystemExit: mỗi dòng thụt đầu dòng của thông điệp là một dòng bảng;
        - hàm trả list[str]: mỗi phần tử là một dòng;
        - dòng in ra bắt đầu bằng "!" và `warnings.warn` thành CẢNH BÁO;
        - lỗi khác (lỗi chạy, không phải lỗi dữ liệu) thành dòng "chưa gom được"."""
        val, exc, out, warns = _call(fn, *args, **kw)
        for line in out:
            s = line.strip()
            if s.startswith("!"):
                self.add(WARN, step, source, re.sub(r"^!\s*(WARNING)?\s*:?\s*", "", s))
        for w in warns:
            self.add(WARN, step, source, w)
        use = lvl or level
        if isinstance(exc, SystemExit):
            for m in _explode(exc.code if isinstance(exc.code, str) else f"mã thoát {exc.code}"):
                self.add(use if not callable(use) else use(m), step, source, m, auto)
        elif exc is not None:
            self.skip(source, f"không chạy được: {type(exc).__name__}: {exc}")
            return None
        elif isinstance(val, (list, tuple)) and val and all(isinstance(x, str) for x in val):
            for m in val:
                self.add(use if not callable(use) else use(m), step, source, m, auto)
        return val

    def order(self) -> list[Finding]:
        return sorted(self.findings, key=lambda f: (STEPS.index(f.step) if f.step in STEPS else 9, f.level != BLOCK))

    def render_text(self, title: str | None = None, brief: bool = False) -> str:
        """brief=True (bảng in trước `render`): chỉ in dòng CHẶN và một dòng đếm, để log dựng không bị chèn cả trăm dòng."""
        out = [title or f"== {self.kind} {self.topic} =="]
        for f in self.order():
            if brief and f.level != BLOCK:
                continue
            out.append(f"{f.level:<9} {f.step:<8} {f.source}: {f.message}")
            if f.auto:
                out.append(f"{'':<18} (final tự xử lý được: {f.auto})")
        if not self.findings:
            out.append("Không thấy lỗi nào trong các cổng đã gom.")
        if brief:
            if self.warns or self.info or self.skipped:
                out.append(f"(không in {self.warns} cảnh báo và các ghi chú; xem đủ: python motion/long/build_long.py {self.topic} check)")
        else:
            for line in self.info:
                out.append(f"ghi chú: {line}")
            for s in self.skipped:
                out.append(f"chưa gom được: {s['source']} ({s['reason']})")
        out.append(f"Tổng: {len(self.findings)} dòng ({self.blocks} CHẶN, {self.warns} CẢNH BÁO), {self.seconds:.1f} giây, không ghi gì.")
        return "\n".join(out)


def _call(fn, *args, **kw):
    """(giá trị, ngoại lệ, dòng in ra, cảnh báo). Chặn mọi thứ hàm in ra; KeyboardInterrupt vẫn đi qua."""
    buf = io.StringIO()
    val = exc = None
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with contextlib.redirect_stdout(buf):
            try:
                val = fn(*args, **kw)
            except (Exception, SystemExit) as e:   # noqa: BLE001
                exc = e
    return val, exc, buf.getvalue().splitlines(), [str(w.message) for w in caught]


def _explode(text) -> list[str]:
    """SystemExit("đầu đề:\\n  dòng a\\n  dòng b\\ngợi ý") -> ["dòng a", "dòng b"]. Không có dòng thụt thì giữ đầu đề."""
    lines = str(text).splitlines()
    if not lines:
        return []
    body = [x.strip() for x in lines[1:] if x[:1] in (" ", "\t") and x.strip()]
    return body or [lines[0].strip()]


# ---------------------------------------------------------------- đọc dữ liệu
def _read_json(path: Path, rep: Report, label: str, step: str = "takes"):
    if not path.is_file():
        rep.add(BLOCK, step, label, f"thiếu {path.name}")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        rep.add(BLOCK, step, label, f"{path.name} không đọc được ({e})")
        return None


def engine_scene_types(bl) -> set[str]:
    """Loại cảnh engine dựng được: mọi `B.<tên> =` trong các file engine Long, cộng bộ style #258.
    Engine ném "loại cảnh lạ" ở các tên còn lại (casewide.js, B[s.type])."""
    names: set[str] = set(getattr(bl, "STYLE_VISUAL_TYPES", ()))
    eng = bl.HF / "assets" / "engine"
    for f in ENGINE_FILES:
        try:
            text = (eng / f).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        names |= set(re.findall(r"\bB\.([A-Za-z0-9_]+)\s*=[^=]", text))
    return names


def unknown_scene_types(chs, known: set[str]) -> list[str]:
    out = []
    for name, ch in chs:
        for i, s in enumerate(ch.get("scenes") or []):
            if not isinstance(s, dict):
                continue
            t = s.get("type")
            if not isinstance(t, str) or not t:
                out.append(f"{name} cảnh {i}: thiếu `type`")
            elif t not in known:
                near = difflib.get_close_matches(t, sorted(known), n=1, cutoff=0.6)
                hint = f"; gợi ý: `{near[0]}`" if near else ""
                out.append(f"{name} cảnh {i}: loại cảnh lạ `{t}` (engine ném lỗi khi dựng){hint}")
    return out


# ---------------------------------------------------------------- đa dạng look/nhạc
def _ro_connect(db_path: Path | None):
    """Mở state.sqlite chỉ đọc; None khi không có sổ hay không mở được."""
    if not db_path or not Path(db_path).is_file():
        return None
    try:
        conn = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True, timeout=2)
        conn.row_factory = sqlite3.Row
        return conn
    except sqlite3.Error:
        return None


def _published_slugs(conn) -> set[str]:
    if conn is None:
        return set()
    try:
        return {r[0][5:] for r in conn.execute("SELECT slug FROM upload_log WHERE state = 'done' AND slug LIKE 'long-%'")}
    except sqlite3.Error:
        return set()


def sibling_conflicts(bl, topic: str, spec: dict, conn=None) -> list[str]:
    """Các topic KHÁC cùng kênh, có spec.look (hoặc nhạc) mà chưa đăng: sổ đa dạng chỉ ghi lúc đăng nên chúng không thấy nhau."""
    v = bl.variety
    base = bl.ROOT / "data" / "long"
    my_channel = spec.get("channel")
    my_look = spec.get("look") or "classic"
    theme = spec.get("theme") or v.CHANNEL_THEME.get(my_channel, "")
    try:
        legacy = set(json.loads((base / "_legacy_topics.json").read_text(encoding="utf-8")))
    except (OSError, ValueError):
        legacy = set()
    try:
        ledger_topics = {r.get("topic") for r in v.ledger()}
    except (OSError, ValueError):
        ledger_topics = set()
    live = _published_slugs(conn)
    try:
        mine = set(v.profile(topic)["bgm"])
    except Exception:   # noqa: BLE001
        mine = set()
    out = []
    for d in sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []:
        other = d.name
        if other == topic or other.startswith("_") or other in legacy or other in ledger_topics or other in live:
            continue
        try:
            sp = json.loads((d / "spec.json").read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        if not isinstance(sp, dict) or sp.get("channel") != my_channel:
            continue
        try:
            res = json.loads((bl.ROOT / "output" / "long" / other / "pub" / "result.json").read_text(encoding="utf-8"))
            if res.get("video_id"):
                continue      # đã đăng nhưng chưa vào sổ đa dạng
        except (OSError, ValueError, AttributeError):
            pass
        if sp.get("look") and sp["look"] == my_look and theme not in ("lab", "chart"):
            out.append(f"look '{my_look}' trùng với '{other}' cùng kênh (chưa đăng, đang có trong data/long): sổ đa dạng chưa thấy nhau, đổi một trong hai")
        try:
            theirs = set(v.profile(other)["bgm"])
        except Exception:   # noqa: BLE001
            continue
        if mine and theirs:
            j = len(mine & theirs) / max(1, len(mine | theirs))
            if j > v.MAX_BGM_OVERLAP:
                out.append(f"nhạc nền trùng {j:.0%} với '{other}' cùng kênh (chưa đăng) — ngưỡng {v.MAX_BGM_OVERLAP:.0%}")
    return out


# ---------------------------------------------------------------- verify (khoá chương)
NOCHECK = "KHÔNG KIỂM ĐƯỢC"
STATUSES = ("KHỚP", "CŨ", "THIẾU", NOCHECK)
ENGINE_NOTE = ("khoá chương băm cả byte của file engine trên máy này; chương dựng ở máy khác hệ điều hành (ví dụ node Linux) "
               "lệch khoá khi so ở máy Windows vì kiểu xuống dòng của file engine khác nhau; trường hợp đó hãy chạy `verify` "
               "ở chính máy đã dựng")


def _missing_name(e: BaseException) -> str:
    fn = getattr(e, "filename", None)
    return Path(str(fn)).name if fn else type(e).__name__


def chapter_status(bl, topic: str, name: str, od: Path, check_duration: bool = True) -> tuple[str, str]:
    """(KHỚP | CŨ | THIẾU | KHÔNG KIỂM ĐƯỢC, lý do). Cùng phép so với `chapter_problems` của build_long; không ghi gì.
    CŨ chỉ khi tính được khoá và khác, video sai độ dài, hoặc thiếu silent.key. Thiếu file đầu vào của render_key
    (clip đã dọn sau khi đăng...) thì KHÔNG KIỂM ĐƯỢC, không khuyên render lại."""
    video = od / name / "silent.mp4"
    if not video.is_file():
        return "THIẾU", "thiếu silent.mp4 (chưa render hoặc chưa kéo về)"
    kf = od / name / "silent.key"
    if not kf.is_file():
        return "CŨ", "thiếu silent.key: không chứng minh được video khớp nội dung hiện tại"
    try:
        current = bl.render_key(topic, name, od, False)
    except OSError as e:
        return NOCHECK, f"không tính được khoá hiện tại: thiếu file đầu vào `{_missing_name(e)}` (có thể đã dọn sau khi đăng)"
    except Exception as e:   # noqa: BLE001
        return NOCHECK, f"không tính được khoá hiện tại ({type(e).__name__}: {e})"
    try:
        saved = kf.read_text()
    except OSError as e:
        return NOCHECK, f"silent.key không đọc được ({type(e).__name__})"
    if saved != current:
        return "CŨ", (f"khoá lệch: silent.key {saved.strip()[:8]} khác render_key hiện tại {current[:8]} "
                      "(nội dung chương, composition, giọng hay engine đã đổi sau lần render)")
    if check_duration and not bl._chapter_duration_ok(video, od / name / "data.js"):
        return "CŨ", "video sai độ dài so với composition (data.js)"
    return "KHỚP", ""


def chapter_names(bl, topic: str) -> list[str] | None:
    sd = bl.paths(topic)[0]
    try:
        return list(json.loads((sd / "spec.json").read_text(encoding="utf-8-sig")).get("chapters") or [])
    except (OSError, ValueError, AttributeError):
        return None


def verify_rows(bl, topic: str, names: list[str] | None = None, check_duration: bool = True) -> list[dict]:
    names = names if names is not None else (chapter_names(bl, topic) or [])
    od = bl.paths(topic)[1]
    rows = []
    for n in names:
        status, reason = chapter_status(bl, topic, n, od, check_duration)
        rows.append({"chapter": n, "status": status, "reason": reason})
    return rows


def verify_counts(rows: list[dict]) -> dict:
    return {st: sum(r["status"] == st for r in rows) for st in STATUSES}


def verify_exit_code(rows: list[dict]) -> int:
    n = verify_counts(rows)
    if not rows or n["CŨ"] or n["THIẾU"]:
        return 1
    return 3 if n[NOCHECK] else 0


def has_key_mismatch(rows: list[dict]) -> bool:
    return any(r["status"] == "CŨ" and r["reason"].startswith("khoá lệch") for r in rows)


def render_verify(topic: str, rows: list[dict]) -> str:
    out = [f"== verify {topic} =="]
    for r in rows:
        out.append(f"  {r['chapter']:<6} {r['status']:<15} {r['reason']}".rstrip())
    n = verify_counts(rows)
    out.append(f"Tổng: {n['KHỚP']} khớp, {n['CŨ']} cũ, {n['THIẾU']} thiếu, {n[NOCHECK]} không kiểm được (chỉ đọc, không ghi gì).")
    if has_key_mismatch(rows):
        out.append(f"Ghi chú: {ENGINE_NOTE}.")
    return "\n".join(out)


def cli_verify(topic: str, rest, bl) -> int:
    as_json = "--json" in rest
    names = chapter_names(bl, topic)
    if names is None:
        msg = f"{topic}: không đọc được data/long/{topic}/spec.json"
        print(json.dumps({"topic": topic, "error": msg, "ok": False}, ensure_ascii=False) if as_json else msg)
        return 1
    rows = verify_rows(bl, topic, names)
    code = verify_exit_code(rows)
    if as_json:
        data = {"topic": topic, "chapters": rows, "ok": code == 0, "exit_code": code}
        if has_key_mismatch(rows):
            data["note"] = ENGINE_NOTE
        print(json.dumps(data, ensure_ascii=False, indent=1))
    else:
        print(render_verify(topic, rows))
    return code


# ---------------------------------------------------------------- đóng gói (dùng chung check và publish --check)
def packaging_static(topic: str, spec: dict, od: Path, rep: Report, step: str = "publish", level: str = BLOCK):
    """Tiêu đề, tag, mô tả theo giới hạn của Bundle. Trả (y, tiêu đề đã chọn) hoặc (None, None) khi thiếu khối youtube."""
    from factory import bundle as BU
    y = spec.get("youtube")
    if not isinstance(y, dict):
        rep.add(BLOCK, step, "đóng gói (spec.youtube)", "thiếu khối `youtube` trong spec.json (publish_long đọc spec[\"youtube\"])")
        return None, None
    tags = y.get("tags")
    if not isinstance(tags, list) or not tags:
        rep.add(BLOCK, step, "đóng gói (spec.youtube)", "thiếu `youtube.tags` (publish_long đọc y[\"tags\"])")
        tags = []
    titles = y.get("titles") or []
    title = titles[0] if titles and titles[0] else spec.get("title")
    if not title or not str(title).strip():
        rep.add(BLOCK, step, "đóng gói (tiêu đề)", "không có tiêu đề: thiếu youtube.titles và title")
    else:
        if len(title) > BU.MAX_TITLE_CHARS:
            rep.add(BLOCK, step, "đóng gói (tiêu đề)", f"tiêu đề {len(title)} ký tự > {BU.MAX_TITLE_CHARS}")
        if BU._ILLEGAL_TITLE.search(title):
            rep.add(BLOCK, step, "đóng gói (tiêu đề)", "tiêu đề chứa ký tự YouTube từ chối: < hoặc >")
    if not str(spec.get("title") or "").strip():
        rep.add(BLOCK, step, "đóng gói (thumbnail)", "long thiếu thumbnail_text (spec.title rỗng)")
    total = sum(len(t) for t in tags) + max(0, len(tags) - 1)
    if total > BU.MAX_TAGS_TOTAL_CHARS:
        rep.add(BLOCK, step, "đóng gói (tag)", f"tổng tag {total} ký tự > {BU.MAX_TAGS_TOTAL_CHARS}")
    if any(not str(t).strip() for t in tags):
        rep.add(BLOCK, step, "đóng gói (tag)", "có tag rỗng")
    dp = od / "description.txt"
    if dp.is_file():
        try:
            desc = dp.read_text(encoding="utf-8")
        except OSError as e:
            rep.add(BLOCK, step, "đóng gói (mô tả)", f"description.txt không đọc được ({e})")
            desc = ""
        if len(desc) > BU.MAX_DESCRIPTION_CHARS:
            rep.add(BLOCK, step, "đóng gói (mô tả)", f"mô tả {len(desc)} ký tự > {BU.MAX_DESCRIPTION_CHARS}")
        for m in BU.internal_note_issues(desc):
            rep.add(BLOCK, step, "đóng gói (mô tả)", f"mô tả {m}")
    return y, title


def packaging_files(pl, root: Path, topic: str, y: dict, sd: Path, od: Path, rep: Report, strict: bool, posted: bool = False):
    """Thumbnail + mô tả còn đúng nguồn (thumb_problems, describe.stale_problems, meta_lint) và tệp đăng còn thiếu.
    `pl` = module publish_long (None thì nạp lười). `posted`: video đã có video_id nên lệnh đăng thật không soát phần này."""
    pl = pl or _load_publish_long(rep)
    if pl is None:
        return None
    thumb = pl.find_thumb(od, y.get("thumb", "t1.jpg"))
    if not posted:
        if thumb.exists():
            bad, warn = pl.thumb_problems(od, thumb, topic)
            for m in bad:
                rep.add(BLOCK, "publish", "thumbnail", m)
            for m in warn:
                rep.add(WARN, "publish", "thumbnail", m)
        if (od / "description.txt").exists():
            import describe
            import meta_lint
            bad, warn = describe.stale_problems(topic, sd, od)
            for m in bad:
                rep.add(BLOCK, "publish", "mô tả (describe)", m)
            for m in warn:
                rep.add(WARN, "publish", "mô tả (describe)", m)
            errs, warns = meta_lint.lint_topic(topic, root)
            for m in errs:
                rep.add(BLOCK, "publish", "meta_lint", m)
            for m in warns:
                rep.add(WARN, "publish", "meta_lint", m)
    missing = [x for x in pl.preflight(od, thumb) if not (posted and x == "final.mp4")]
    if missing:
        rep.add(BLOCK if strict else WARN, "publish", "tệp đăng (preflight)", "chưa có " + ", ".join(missing)
                + ("" if strict else " (bình thường nếu chưa chạy final, thumb, describe)"))
    return thumb


_PL = {}


def _load_publish_long(rep: Report):
    """publish_long có import nặng (factory.publish...) nên nạp lười. Không nạp được thì ghi vào 'chưa gom được'."""
    if "m" not in _PL:
        try:
            import publish_long
            _PL["m"] = publish_long
        except Exception as e:   # noqa: BLE001
            _PL["m"] = None
            _PL["err"] = f"{type(e).__name__}: {e}"
    if _PL["m"] is None:
        rep.skip("đóng gói thumbnail/mô tả", f"không nạp được publish_long ({_PL.get('err')})")
    return _PL["m"]


# ---------------------------------------------------------------- check
def _estimated_level(est: bool):
    return WARN if est else BLOCK


def run_check(topic: str, bl, allow_repeat: bool = False, heavy: bool = True, light: bool = False) -> Report:
    """Gom lỗi của mọi cổng sẵn có. `heavy=False` bỏ phép đo đọc wav/ffprobe (dùng khi in kèm `render`, vốn tự chạy chúng)."""
    t0 = time.time()
    rep = Report(topic)
    try:
        _run_check(topic, bl, rep, allow_repeat, heavy and not light, light)
    finally:
        rep.seconds = time.time() - t0
    return rep


def _run_check(topic, bl, rep: Report, allow_repeat: bool, heavy: bool, light: bool = False) -> None:
    import floor
    import plan_fields
    import scene_params
    sd, od = bl.paths(topic)
    if not sd.is_dir():
        rep.add(BLOCK, "takes", "dữ liệu", f"thiếu thư mục data/long/{topic}/")
        return
    spec = _read_json(sd / "spec.json", rep, "spec.json")
    if spec is not None and not isinstance(spec, dict):
        rep.add(BLOCK, "takes", "spec.json", "spec.json phải là một object")
        spec = None
    names = None
    if spec is not None:
        names = spec.get("chapters")
        if not isinstance(names, list) or not names:
            rep.add(BLOCK, "takes", "spec.json", "thiếu `chapters` (danh sách chương)")
            names = None
    if names is None:
        names = sorted(p.stem for p in sd.glob("ch[0-9][0-9].json"))
    raw = []
    for n in names:
        data = _read_json(sd / f"{n}.json", rep, "chương")
        if isinstance(data, dict):
            raw.append((n, data))
        elif data is not None:
            rep.add(BLOCK, "takes", "chương", f"{n}.json phải là một object")
    for n, c in raw:
        if not isinstance(c.get("lines"), list) or not c.get("lines"):
            rep.add(BLOCK, "takes", "chương", f"{n}.json không có `lines` (lời đọc)")
        if not isinstance(c.get("scenes"), list):
            rep.add(BLOCK, "html", "chương", f"{n}.json không có `scenes`")
    chs, loaded = raw, False
    if spec is not None and raw:
        val, exc, _o, _w = _call(bl.load, topic)
        if exc is None:
            spec, chs, od = val
            loaded = True
        else:
            msg = exc.code if isinstance(exc, SystemExit) else f"{type(exc).__name__}: {exc}"
            rep.add(BLOCK, "takes", "spec (load)", f"không nạp được topic: {msg}")
    have_spec = spec is not None
    ok_lines = [(n, c) for n, c in chs if isinstance(c.get("lines"), list)]
    ok_scenes = [(n, c) for n, c in chs if isinstance(c.get("scenes"), list)]
    spec = spec or {}
    channel = spec.get("channel") or "CL"
    timed = [n for n, _ in chs if (od / n / "timing.json").is_file()]
    all_timed = bool(chs) and len(timed) == len(chs)
    comps = bl.HF / "compositions" / "long"
    has_html = any((comps / f"{topic}_{n}.html").is_file() for n, _ in chs)
    all_html = bool(chs) and all((comps / f"{topic}_{n}.html").is_file() for n, _ in chs)

    # --- trước takes/tts: lời và mốc cảnh
    if ok_lines:
        def _integrity():
            import script_lines
            return script_lines.gate([{"name": n, "lines": c["lines"]} for n, c in ok_lines], allow_repeat, spec)
        rep.run("integrity (lời đọc)", "takes", _integrity)
        rep.run("mốc cảnh trùng thẻ chương", "takes", bl.chapter_collisions, [(n, c) for n, c in ok_scenes if isinstance(c.get("lines"), list)])

    # --- cổng không cần trạng thái module của build_long
    rep.run("plan_fields", "html", plan_fields.problems, topic, bl.ROOT)
    rep.run("craft", "html", bl._refuse_craft, topic, spec, chs)
    known = engine_scene_types(bl) | set(scene_params.SCENE_KEYS)
    rep.run("loại cảnh lạ", "render", unknown_scene_types, ok_scenes, known)

    def _floor_level(m):
        return WARN if (m == "chưa có timing" or (not all_timed and m.startswith("visual_mix:"))) else BLOCK
    rep.run("floor (sàn nội dung)", "render", floor.problems, chs, channel, topic, bool(spec.get("idcards")), lvl=_floor_level)
    if not all_timed:
        rep.info.append("floor đo MIM/CK và visual_mix bằng timing ước lượng hoặc chưa có timing; mục đó tự đúng lại sau `tts`")
    for m in floor.style_warnings(chs):
        rep.add(WARN, "html", "floor (style)", m)
    bad_src = bl.ck_source_brands(spec)
    if bad_src:
        rep.add(BLOCK, "html", "nguồn CK", "nguồn trong mô tả là trang của công ty chứng khoán/ngân hàng: " + ", ".join(bad_src))
    rep.skip("nhạc nền theo mood (resolve_bgm)", "ghi bgm_picks.json nên không gọi")
    rep.skip("kiểm inline của html (label biểu đồ, counter prefix, dấu ~, thời lượng clip)", "nằm trong thân do_html, không tách được thành hàm")

    if loaded:
        # --- cổng dùng THEME/CHAN/VOICE do bl.load() đặt
        first_est = bool(chs) and not (od / chs[0][0] / "timing.json").is_file()
        if isinstance(spec.get("youtube"), dict) and (spec["youtube"].get("titles") or []):
            rep.run("opening", "html", bl._refuse_opening, topic, spec, False, lvl=_estimated_level(first_est))
            if first_est:
                rep.info.append("opening và nhịp cảnh đo bằng giọng ước lượng (chưa có timing.json); kết quả thật sau `tts`")
        else:
            rep.skip("opening", "cần spec.youtube.titles")

        def _source_params():
            chapters = [(n, list(c.get("scenes") or [])) for n, c in chs]
            names_ = spec.get("chapters") or []
            if spec.get("endcard") and spec.get("endcardBg") and chapters and names_ and chapters[-1][0] == names_[-1]:
                chapters[-1][1].append({"type": "endcard", "bg": spec["endcardBg"]})
            res = scene_params.validate_topic(chapters, spec.get("imgs") or {}, bl.THEME["name"], check_scenes=False, check_unused=True)
            for w in res["warnings"]:
                warnings.warn(f"tham số cảnh: {w}", stacklevel=1)
            return res["errors"]
        rep.run("tham số cảnh (spec.imgs)", "html", _source_params)
        advice = bl.beat2_advice(spec)
        if advice:
            rep.add(WARN, "html", "beat2", advice)
        if heavy:
            _planned_checks(bl, topic, spec, ok_lines, od, rep, scene_params)
        else:
            rep.skip("nhịp cảnh đã plan (late_first...)", "`render` tự chạy late_report ngay sau bảng này")
        bad, warn = _call_pair(bl.voice_problems, topic, chs, od)
        for m in bad:
            rep.add(BLOCK, "html", "giọng cũ (voice_problems)", m)
        for m in warn:
            rep.add(WARN, "html", "giọng cũ (voice_problems)", m)
        if has_html:
            bad, warn = _call_pair(bl.stale_html_problems, topic, [n for n, _ in chs])
            for m in bad:
                rep.add(BLOCK, "render", "html lệch nguồn", m)
            for m in warn:
                rep.add(WARN, "render", "html lệch nguồn", m)
            rep.run("soát asset (qa_clips, qa_imgs)", "render", _sheets, bl, topic)
            if light:
                rep.skip("mức nhạc", "chế độ nhẹ của `render` không băm mix.wav; chạy `check` đầy đủ")
            else:
                _music_level(bl, topic, chs, od, rep)
            if heavy and all_html and all_timed:
                rep.run("html lint", "html", bl.collect_html_lint, topic)
            elif not heavy:
                rep.skip("html lint", "`render` tự chạy ngay sau bảng này")
            else:
                rep.skip("html lint", "cần đủ html và giọng của mọi chương")
        else:
            rep.skip("html lint, soát asset, mức nhạc, html lệch nguồn", "chưa có html (chạy `html` trước)")

        # --- final: đa dạng look/nhạc
        def _variety():
            music, _tracks, other = bl.variety.audit_split(topic)
            for m in music:
                rep.add(WARN, "final", "variety (nhạc)", m, "chỉ lặp nhạc thì final chọn lại bgm_picks tối đa 3 lượt")
            return other
        rep.run("variety (look/nhạc so với sổ)", "final", _variety)
        conn = _ro_connect(bl.ROOT / "state.sqlite")
        try:
            for m in sibling_conflicts(bl, topic, spec, conn):
                rep.add(WARN, "final", "variety (topic chưa đăng cùng kênh)", m)
        except Exception as e:   # noqa: BLE001
            rep.skip("variety (topic chưa đăng cùng kênh)", f"{type(e).__name__}: {e}")
        finally:
            if conn is not None:
                conn.close()
        rep.run("factcheck", "final", bl._refuse_factcheck, topic, ())
        if light:
            rep.skip("khoá chương (verify)", "chế độ nhẹ của `render` không tính render_key (đọc cả voice, ảnh, clip)")
        elif any((od / n / "silent.mp4").is_file() for n, _ in chs):
            vrows = verify_rows(bl, topic, [n for n, _ in chs], check_duration=False)
            for r in vrows:
                if r["status"] == "CŨ":
                    rep.add(WARN, "final", "khoá chương (verify)", f"{r['chapter']}: final ở MÁY NÀY sẽ từ chối chương này: {r['reason']}")
            nocheck = [r["chapter"] for r in vrows if r["status"] == NOCHECK]
            if nocheck:
                rep.skip("khoá chương (verify)", f"{len(nocheck)} chương không kiểm được vì thiếu file đầu vào của render_key")
            if any(r["status"] == "CŨ" for r in vrows):
                rep.info.append("phép so khoá chương chỉ đúng ở máy đã dựng chương (engine CRLF/LF khác nhau giữa Windows và Linux): "
                                "chương dựng ở máy khác sẽ lệch khoá ở đây dù nội dung không đổi.")
    else:
        rep.skip("opening, tham số cảnh, nhịp cảnh, giọng cũ, html, đa dạng look/nhạc, factcheck",
                 "cần nạp topic (build_long.load) mà spec/chương chưa nạp được")
    if have_spec:
        _packaging_check(bl, topic, spec, sd, od, rep)


def _call_pair(fn, *args):
    val, exc, _o, _w = _call(fn, *args)
    if exc is not None or not isinstance(val, tuple):
        return [], []
    return val


def _sheets(bl, topic):
    """`_refuse_unreviewed_sheets` gọi clip_sheet.dark_clips, hàm này có thể chạy ffmpeg và ghi broll_luma.json.
    Ở đây thay bằng bản chỉ đọc cache có sẵn (measure luôn trả -1), phần còn lại của cổng giữ nguyên."""
    real = bl.clip_sheet.dark_clips

    def read_only(data, out, *a, **kw):
        kw["measure"] = lambda _src: -1.0
        return real(data, out, *a, **kw)
    bl.clip_sheet.dark_clips = read_only
    try:
        bl._refuse_unreviewed_sheets(topic)
    finally:
        bl.clip_sheet.dark_clips = real


def _music_level(bl, topic, chs, od, rep: Report) -> None:
    """Cùng phép kiểm mức nhạc như `_do_final_locked` (Long mới): chỉ khi đã có music_level.json."""
    import hashlib
    if bl.is_legacy_topic(topic):
        return
    for n, ch in chs:
        if not ch.get("bgm"):
            continue
        lv = od / n / "music_level.json"
        if not lv.is_file():
            continue
        try:
            level = json.loads(lv.read_text(encoding="utf-8"))
            if level.get("mix_sha256") != hashlib.sha256((od / n / "mix.wav").read_bytes()).hexdigest():
                raise ValueError("số đo không khớp mix.wav")
            problem = bl.check_mix_level(level)
        except (OSError, ValueError) as e:
            problem = f"không đo được mức nhạc: {e}; chạy lại html/mix"
        if problem:
            rep.add(BLOCK, "final", "mức nhạc", f"{n}: {problem}")


def _planned_checks(bl, topic, spec, ok_lines, od, rep: Report, scene_params) -> None:
    """Dựng thử cảnh bằng plan() với giọng thật (timing.json + voice.wav) hoặc giọng ước lượng, rồi chạy các hàm lint cảnh."""
    import opening_gate
    theme = bl.THEME["name"]
    for name, ch in ok_lines:
        if not isinstance(ch.get("scenes"), list):
            continue
        tj, wav = od / name / "timing.json", od / name / "voice.wav"
        est = True
        try:
            if tj.is_file() and wav.is_file():
                t = json.loads(tj.read_text(encoding="utf-8"))
                lines, dur, est = bl.word_lines(t, wav), float(t["duration"]), False
            else:
                lines, dur = opening_gate.estimated_lines(ch["lines"])
        except Exception as e:   # noqa: BLE001
            rep.skip(f"nhịp cảnh {name}", f"không đọc được giọng: {type(e).__name__}: {e}")
            continue
        lvl = _estimated_level(est)
        note = " (ước lượng, chưa có giọng)" if est else ""
        val, exc, _o, _w = _call(bl.plan, copy.deepcopy(ch), lines, dur, name)
        if exc is not None:
            if isinstance(exc, ValueError) and "quá ngắn" in str(exc):
                for m in str(exc).split("; "):
                    rep.add(lvl, "html", "mốc cảnh (plan)", f"{name}: {m}{note}")
            else:
                rep.skip(f"nhịp cảnh {name}", f"plan() lỗi: {type(exc).__name__}: {exc}")
            continue
        scenes = val
        for m in bl.late_first(scenes, name):
            rep.add(lvl, "html", "nhịp cảnh (late_first)", m + note)
        planned = scene_params.validate_topic([(name, scenes)], None, theme)
        for m in planned["errors"]:
            if est and "thời lượng" in m:
                continue      # thời lượng cảnh phụ thuộc giọng thật (autosplit/automerge); ước lượng không kết luận được
            rep.add(lvl, "html", "tham số cảnh (đã plan)", m + note)
        for m in planned["warnings"]:
            rep.add(WARN, "html", "tham số cảnh (đã plan)", m)
        for m in [f"{sc['type']}#{k}: mốc chưa đổi ra giây {c}" for k, sc in enumerate(scenes) for c in bl.unresolved_cues(sc, "")]:
            rep.add(lvl, "html", "mốc chưa đổi ra giây", f"{name} {m}{note}")
        for m in bl.ledger_overflow(scenes, theme):
            rep.add(lvl, "html", "thẻ sổ (ledger_overflow)", f"{name}: {m}")
        for m in bl.bars_collide(scenes):
            rep.add(lvl, "html", "biểu đồ (bars_collide)", f"{name}: {m}")


def _packaging_check(bl, topic, spec, sd, od, rep: Report) -> None:
    """Các phép kiểm đóng gói của lệnh đăng mà chưa cần video: ở đây phần lớn chỉ CẢNH BÁO (đăng mới chặn)."""
    y, _title = packaging_static(topic, spec, od, rep, "publish")
    if y is not None:
        packaging_files(None, bl.ROOT, topic, y, sd, od, rep, strict=False)
    if spec and not spec.get("approved"):
        rep.add(WARN, "publish", "duyệt (approved)", 'spec chưa có "approved": publish_long sẽ từ chối tới khi chủ kênh duyệt')
    try:
        import prediction_gate
        for m in prediction_gate.problems(topic, bl.ROOT):
            rep.add(WARN, "publish", "dự đoán (prediction_gate)", m)
    except Exception as e:   # noqa: BLE001
        rep.skip("prediction_gate", f"{type(e).__name__}: {e}")


def cli_check(topic: str, rest, bl) -> int:
    allow = "--allow-repeat-line" in rest
    if "--for-render" in rest:      # chế độ nhẹ cho hook của `render` (chạy ở tiến trình con); mã thoát không quan trọng
        rep = run_check(topic, bl, allow_repeat=allow, light=True)
        print(rep.render_text(f"== check trước render {topic} (chỉ in; render tự chặn theo cổng của nó) ==", brief=True), flush=True)
        return 0
    rep = run_check(topic, bl, allow_repeat=allow)
    if "--json" in rest:
        print(json.dumps(rep.to_dict(), ensure_ascii=False, indent=1))
    else:
        print(rep.render_text())
    return 1 if rep.blocks else 0



# ---------------------------------------------------------------- publish --check
def publish_check(topic: str, ch: str, publish_at: str, pl, db_path: Path | None = None) -> Report:
    """Mọi phép kiểm của `publish_long.py` mà không gọi API, không ghi sổ/file. `pl` = module publish_long."""
    t0 = time.time()
    rep = Report(topic, "publish --check")
    try:
        _publish_check(topic, ch, publish_at, pl, rep, db_path)
    except Exception as e:   # noqa: BLE001
        rep.add(BLOCK, "publish", "kiểm đăng", f"lỗi không lường trước: {type(e).__name__}: {e}")
    rep.seconds = time.time() - t0
    return rep


def _publish_check(topic, ch, publish_at, pl, rep: Report, db_path) -> None:
    import branch_gate
    import factcheck_lint
    import floor
    import long_output
    import prediction_gate
    root = pl.ROOT
    sd, od = root / "data" / "long" / topic, root / "output" / "long" / topic
    b = branch_gate.problem(root)
    if b:
        rep.add(BLOCK, "publish", "cổng nhánh (branch_gate)", b)
    spec = _read_json(sd / "spec.json", rep, "spec.json", "publish")
    if not isinstance(spec, dict):
        return
    res = {}
    rp = od / "pub" / "result.json"
    if rp.is_file():
        try:
            res = json.loads(rp.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            rep.add(BLOCK, "publish", "result.json", f"pub/result.json không đọc được ({e})")
    posted = bool(res.get("video_id"))
    if posted:
        rep.info.append("pub/result.json đã có video_id: lệnh đăng thật chỉ chạy bù các bước còn thiếu (thumbnail, phụ đề, playlist), "
                        "và sẽ dừng nếu video đã lên sóng")
    if spec.get("channel") and spec["channel"] != ch:
        rep.add(WARN, "publish", "kênh", f"đối số CH={ch} khác spec.channel={spec['channel']}")
    chs = []
    for n in spec.get("chapters") or []:
        data = _read_json(sd / f"{n}.json", rep, "chương", "publish")
        if isinstance(data, dict):
            chs.append((n, data))
    y, _t = packaging_static(topic, spec, od, rep, "publish")
    if chs and not posted:
        rep.run("floor (sàn nội dung)", "publish", floor.problems, chs, spec.get("channel", "CL"), topic)
    if not posted and not spec.get("approved"):
        rep.add(BLOCK, "publish", "duyệt (approved)", 'spec thiếu "approved": Lead chưa ghi ngày và lời duyệt (bước 8 của CLAUDE.md); agent sản xuất không tự điền')
    if not posted:
        for m in factcheck_lint.lint(topic):
            rep.add(BLOCK, "publish", "factcheck", m)
        for m in long_output.final_problems(od, full=True):
            rep.add(BLOCK, "publish", "final (manifest)", m)
        bad, warn = long_output.input_problems(od, sd)
        for m in bad:
            rep.add(BLOCK, "publish", "final (nguồn đã đổi)", m)
        for m in warn:
            rep.add(WARN, "publish", "final (nguồn đã đổi)", m)
    if y is not None:
        packaging_files(pl, root, topic, y, sd, od, rep, strict=True, posted=posted)
    if not posted:
        for m in prediction_gate.problems(topic, root):
            rep.add(BLOCK, "publish", "dự đoán (prediction_gate)", m)
        qa = od / "qa_ok"
        fin = od / "final.mp4"
        if qa.exists() and fin.is_file():
            import hashlib
            if qa.read_text(encoding="utf-8").strip() != hashlib.sha256(fin.read_bytes()).hexdigest():
                rep.add(BLOCK, "publish", "qa_ok", f"qa_ok không khớp final.mp4 hiện tại (đã dựng lại sau QA?); QA lại rồi chạy: python scripts/qa_mark.py {topic}")
        try:      # #979: QA kỹ thuật chỉ cảnh báo, không bao giờ CHẶN
            import qa_tech
            for m in qa_tech.publish_notes(od)[1]:
                rep.add(WARN, "publish", "QA kỹ thuật (qa_tech)", m)
        except Exception as e:   # noqa: BLE001
            rep.skip("QA kỹ thuật (qa_tech)", f"{type(e).__name__}: {e}")
    if y is not None and isinstance(y.get("tags"), list) and spec.get("chapters"):
        try:
            b = pl.long_bundle(topic, ch, publish_at, sd, od)
            b.validate()
        except FileNotFoundError:
            pass      # description.txt/chương thiếu đã báo ở trên
        except Exception as e:   # noqa: BLE001
            for m in str(e).split(": ", 1)[-1].split("; "):
                rep.add(BLOCK, "publish", "Bundle.validate", m)
    # sổ: mở chỉ đọc
    conn = _ro_connect(db_path if db_path is not None else root / "state.sqlite")
    if conn is None:
        rep.skip("trùng giờ, đã đăng chưa, trùng tiêu đề", "không mở được state.sqlite chỉ đọc")
    else:
        try:
            from factory import store
            hits = store.slot_conflicts(conn, ch, publish_at, exclude_slug=pl.long_slug(topic, spec))
            if hits:
                rep.add(BLOCK, "publish", "trùng giờ (store.slot_conflicts)", store.slot_conflict_message(store.norm_utc(publish_at) or publish_at, hits))
            sys.path.insert(0, str(CODE_ROOT / "scripts"))
            import topic_live_check
            live = topic_live_check.check(topic, conn=conn, data_dir=root / "data" / "long", titles_dir=root / "data" / "channel_titles")
            for m in live:
                rep.add(WARN if posted else BLOCK, "publish", "đã đăng/trùng tiêu đề (topic_live_check)", m)
        except Exception as e:   # noqa: BLE001
            rep.skip("trùng giờ, đã đăng chưa, trùng tiêu đề", f"{type(e).__name__}: {e}")
        finally:
            conn.close()
    rep.skip("giãn nhịp upload (Channel.next_upload_at)", "Channel.open ghi sổ")
    rep.skip("credential kênh và gọi API", "không đọc credentials, không gọi mạng")


def library_used_count(img_dir) -> int:
    """Số ảnh trong img/ có file phụ <khoá>.json mang `asset_id` (ảnh lấy từ kho chung). Chỉ đọc."""
    n = 0
    for f in sorted(Path(img_dir).glob("*.json")):
        try:
            if json.loads(f.read_text(encoding="utf-8")).get("asset_id"):
                n += 1
        except (OSError, ValueError, AttributeError):
            continue
    return n


def publish_check_cli(argv: list[str], pl) -> int:
    topic, ch, publish_at = argv[0], argv[1], argv[2]
    rep = publish_check(topic, ch, publish_at, pl)
    print(rep.render_text(f"== publish --check {topic} {ch} {publish_at} =="))
    try:      # #984: chỉ đếm, không ghi; lỗi ở đây không ảnh hưởng kết quả kiểm
        n = library_used_count(pl.ROOT / "output" / "long" / topic / "img")
        if n:
            print(f"Ảnh từ kho chung: sau khi đăng sẽ ghi 'đã dùng' cho {n} ảnh (mã tài sản trong file phụ).")
    except Exception as exc:      # noqa: BLE001
        print(f"! Không đếm được ảnh từ kho: {exc}")
    if rep.blocks:
        print(f"CHƯA SẴN SÀNG ĐĂNG: còn {rep.blocks} việc (ở trên). Không gọi API, không ghi sổ.")
        return 1
    print("SẴN SÀNG ĐĂNG: mọi phép kiểm của lệnh đăng đều qua (không gọi API, không ghi sổ).")
    return 0
