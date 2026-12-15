"""Dựng một hồ sơ S-tier từ spec: giọng đọc -> mốc từng từ -> ảnh -> bản đồ -> HTML -> render -> âm thanh.

    python motion/stier/build.py <slug> [<slug> ...] [--no-render] [--draft]

Spec: data/stier/specs/<slug>.json (người viết), gồm
  title, description, tags, kicker, sub, accent?, acc[], lines[] (mỗi phần tử MỘT câu đọc),
  imgs {key: "File:....jpg"}, map? {countries, context, labels, bbox, pins}, scenes[],
  sources[] (link bài gốc để truy vết).
  say? {chữ: cách đọc} chỉ đổi lời đưa vào TTS (phụ đề giữ chữ gốc); khoá thường = không phân biệt
  hoa/thường, khoá "=ABC" = khớp đúng hoa/thường. Vd. {"=ELIZA": "Ê-li-dơ", "seoul": "Xơ-un"}.
Mốc thời gian trong scenes: số nguyên i = đầu câu i; [i, "từ"] = lúc đọc chữ đó;
[i, "từ", n] = lần thứ n; [i, "từ", n, lệch] cộng thêm giây; [i, null, 0, lệch] = đầu câu + lệch.
Sai chữ neo là LỖI CỨNG (bắt lỗi gõ trước khi tốn render).

Ra: output/stier/<slug>/{voice.wav, timing.json, sfx.wav, silent.mp4, final.mp4}.
"""
from __future__ import annotations

import io
import json
import os
import shutil
import re
import datetime
import subprocess
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HF = ROOT / "motion" / "hf"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motion"))
sys.path.insert(0, str(HERE))

import hf_align  # noqa: E402
import hf_geo  # noqa: E402
import sfx  # noqa: E402
import clips  # noqa: E402
import themes  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory.render_lock import render_lock  # noqa: E402
from motion.long.script_lines import FLOW_SOURCE_TERMS, SOURCE_PATTERN  # noqa: E402

SPECS = ROOT / "data" / "stier" / "specs"
OUT = ROOT / "output" / "stier"
# ffmpeg: FFMPEG_DIR, rồi bản vendor của máy sản xuất, rồi ffmpeg trong PATH (máy khác).
_FF_VENDOR = r"C:\Tools\Youtuber\video-editor\vendor\ffmpeg"
FF = (os.environ.get("FFMPEG_DIR") or (_FF_VENDOR if os.path.isdir(_FF_VENDOR) else None)
      or os.path.dirname(shutil.which("ffmpeg") or "") or _FF_VENDOR)
VOICE = "Anh Khôi"
UA = {"User-Agent": "yt-factory/1.0 (documentary research; contact via channel)"}
ANCHORS = {"at", "until", "cross", "reveal", "strike", "swap", "plusAt", "dayAt", "headAt", "signAt", "labelAt", "imgAt", "dimAt",
           "gapAt",   # gapAt: cảnh chart (CK) -- phần hụt của cột
           "pushAt", "panelAt", "textAt"}   # #733: escape / glass (mốc từ riêng của từng cảnh, mặc định theo t0)
ANCHOR_LISTS = {"groupAt", "headTimes"}
_engine = None


def norm(w: str) -> str:
    return re.sub(r"[^\w]", "", unicodedata.normalize("NFC", w.lower()))


# ---------------- bảng đọc (spec "say", như build_long.spoken) ----------------
def _core(tok: str) -> tuple[str, str, str]:
    m = re.match(r"^([\"“(]*)(.*?)([\"”)…,.;:?!]*)$", tok)
    return m.group(1), m.group(2), m.group(3)


def _say_tables(say: dict | None) -> tuple[dict, dict]:
    """spec "say": {"seoul": "Xơ-un"} khớp không phân biệt hoa/thường; {"=ELIZA": "Ê-li-dơ"} khớp ĐÚNG hoa/thường
    (tránh "di cư" thành "Đi cư" khi chỉ muốn đổi tên riêng "Di")."""
    exact, low = {}, {}
    for k, v in (say or {}).items():
        k = unicodedata.normalize("NFC", k)
        if k.startswith("="):
            exact[k[1:]] = v
        else:
            low[k.lower()] = v
    return exact, low


def spoken_word(tok: str, say: dict | None) -> str:
    """Cách đọc một chữ (giữ dấu câu/ngoặc quanh chữ). Không có trong bảng -> trả nguyên chữ."""
    if not say:
        return tok
    exact, low = _say_tables(say)
    a, c, z = _core(tok)
    c0 = unicodedata.normalize("NFC", c)
    r = exact.get(c0, low.get(c0.lower()))
    return tok if r is None else a + r + z


def spoken(text: str, say: dict | None) -> str:
    """Câu đưa vào TTS. Phụ đề/chữ trên màn hình vẫn dùng câu gốc. Câu không có chữ nào trong bảng -> trả
    NGUYÊN câu (kể cả khoảng trắng) để cache giọng cũ vẫn khớp."""
    if not say:
        return text
    toks = text.split()
    out = [spoken_word(x, say) for x in toks]
    return text if out == toks else " ".join(out)


def _has_say(tok: str, say: dict | None) -> bool:
    """`say` có một khoá thực sự khớp chữ TTS này (kể cả khoá `=ABC`)."""
    exact, low = _say_tables(say)
    _, core, _ = _core(tok)
    return core in exact or core.lower() in low


# HFS support policy: only devices with S-tier mode/frame handling are enabled.
HFS_SUPPORTED = frozenset({"wheel", "cycle_draw", "myth_strike", "split", "time_spine",
                           "calendar", "count_ring", "unit_grid", "list_build", "stamp"})


_REGISTRY_CACHE: dict = {}


def engine_registry() -> tuple[set[str], dict[str, str]]:
    """Ask the actual JavaScript registrations; failure to inspect blocks preflight.
    Cache trong một tiến trình, khoá theo (đường dẫn, mtime, kích thước) của mọi .js engine -> sửa engine giữa chừng vẫn đọc lại."""
    engine = HF / "assets" / "engine"
    key = (str(engine), tuple((str(f), f.stat().st_mtime_ns, f.stat().st_size) for f in sorted(engine.rglob("*.js"))))
    if key in _REGISTRY_CACHE:
        types, devices = _REGISTRY_CACHE[key]
        return set(types), dict(devices)
    try:
        result = subprocess.run(["node", str(HERE / "scene_registry.cjs"), str(engine)],
                                capture_output=True, text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError as exc:
        raise RuntimeError("không đọc được registry engine: thiếu `node` trong PATH (hoặc thiếu scene_registry.cjs)") from exc
    if result.returncode:
        raise RuntimeError(f"không đọc được registry engine: {result.stderr[-1000:]}")
    try:
        registry = json.loads(result.stdout)
        types, devices = set(registry["scenes"]), registry["devices"]
        if not types or not HFS_SUPPORTED <= devices.keys():
            raise ValueError("registry thiếu loại cảnh hoặc thiết bị hỗ trợ")
        picked = {name: devices[name] for name in HFS_SUPPORTED}
    except (ValueError, TypeError, KeyError) as exc:
        raise RuntimeError(f"registry engine không hợp lệ: {exc}") from exc
    _REGISTRY_CACHE[key] = (frozenset(types), dict(picked))
    return set(types), picked


def hfs_devices() -> dict[str, str]:
    return engine_registry()[1]



def hypo_preflight_warnings(spec: dict) -> list[str]:
    '''Cảnh báo riêng, không ảnh hưởng mã thoát hay cổng build.'''
    warnings = []
    small = {"chart": ("title", "unit", "note"), "cards3d": ("title", "note"),
             "counter": ("sub",), "slam": ("sub",),
             "board": ("note",), "table": ("title", "note"),
             "ledger": ("title",) if spec.get("theme") == "ck" else ()}
    for i, scene in enumerate(spec.get("scenes", [])):
        hypo = scene.get("hypo")
        active = hypo is True or isinstance(hypo, str) and bool(hypo.strip())
        for field in small.get(scene.get("type"), ()):
            value = scene.get(field, "")
            if isinstance(value, dict):
                value = value.get("text", "")
            if not active and isinstance(value, str) and "giả định" in value.casefold():
                warnings.append(f"cảnh {i} ({scene.get('type')}): {field} chứa GIẢ ĐỊNH cỡ nhỏ; thêm hypo")
        title = scene.get("title")
        # B.board dùng fsz(title, 76, 840, CW), CW phụ thuộc look.
        if (not active and scene.get("type") == "board" and isinstance(title, str)
                and "giả định" in title.casefold() and len(title) * 0.5 * 62 > 840):
            warnings.append(f"cảnh {i} (board): title chứa GIẢ ĐỊNH cỡ nhỏ; thêm hypo")
        if active:
            css = (HF / "assets" / "engine" / "casefile.css").read_text(encoding="utf-8")
            cap = re.search(r"\.cap\s*\{[^}]*font-size:\s*var\(--caption-size\)", css)
            label = re.search(r"\.hypo-label\s+\.hypo-title\s*\{[^}]*font-size:\s*var\(--caption-size\)", css)
            size = re.search(r"--caption-size:\s*(\d+(?:\.\d+)?)px", css)
            if not (cap and label and size and float(size.group(1)) > 0):
                warnings.append(f"cảnh {i} ({scene.get('type')}): không xác nhận được cỡ nhãn ≥ subtitle trong CSS")
    return warnings


# Trường cần trước plan/SFX/engine; các mốc plan tự tạo không bắt ở spec.
def scene_schema_errors(spec: dict, soft: bool = False) -> list[str]:
    """Lỗi cứng: trường engine/SFX đọc bắt buộc. soft=True: trả về lỗi ở khối phụ (chỉ cảnh báo, vì engine
    chấp nhận khối phụ dạng chuỗi hoặc thiếu `at`; vd Short đã đăng cl-clifford-irving-hoi-ky có counter.sub không `at`)."""
    errors, optional = [], []
    def missing(obj, field, where):
        if not isinstance(obj, dict):
            errors.append(f"{where}: cần đối tượng chứa trường {field}")
        elif field not in obj or obj[field] is None:
            errors.append(f"{where}: thiếu trường {field}")

    def array(scene, field, fields, where, required=False, nonempty=False):
        if field not in scene or scene[field] is None:
            if required:
                suffix = ", không phải rows" if scene.get("type") == "timeline" and "rows" in scene else ""
                errors.append(f"{where}: cần {field}{suffix}")
            return
        value = scene[field]
        if not isinstance(value, list) or (nonempty and not value):
            errors.append(f"{where}: {field} phải là danh sách" + (" không rỗng" if nonempty else ""))
            return
        if fields:
            for j, item in enumerate(value):
                for key in fields:
                    missing(item, key, f"{where}, {field}[{j}]")

    for i, scene in enumerate(spec.get("scenes", [])):
        if not isinstance(scene, dict):
            errors.append(f"cảnh {i}: cần đối tượng có trường type")
            continue
        ty = scene.get("type")
        where = f"cảnh {i} ({ty})"
        if i:
            missing(scene, "at", where)
        for key in {
            "hero": ("img",), "date": ("date",), "doc": ("img",),
            "photo": ("img",), "counter": ("to",), "calendar": ("n",),
            "question": ("text",), "slam": ("text",), "evidence": ("img",),
            "split": ("a", "b"),
            "escape": ("img",), "glass": ("text",), "zoom": ("img",),   # #733: chỉ bật khi spec ghi rõ type
        }.get(ty, ()):
            missing(scene, key, where)
        if ty == "quote":
            missing(scene, "line" if scene.get("mode") == "karaoke" else "text", where)
        if ty == "escape" and not (spec.get("cuts") or {}).get(scene.get("img")):
            errors.append(f"{where}: ảnh {scene.get('img')!r} chưa có PNG cắt rời trong spec.cuts (motion/long/cutout.py)")
        if ty == "timeline":
            array(scene, "items", ("year", "text", "at"), where, True, True)
        elif ty == "kinetic":
            array(scene, "items", ("text", "at"), where, True, True)
        elif ty == "cards3d":
            array(scene, "cards", ("k", "v", "at"), where, True, True)
        elif ty == "chart":
            field = "points" if scene.get("kind") == "line" else "bars"
            array(scene, field, ("v", "at"), where, True, True)
        elif ty == "table":
            array(scene, "cols", (), where, True, True)
            array(scene, "rows", ("k", "v"), where, True, True)
            if isinstance(scene.get("rows"), list):
                for j, row in enumerate(scene["rows"]):
                    if isinstance(row, dict) and "v" in row and not isinstance(row["v"], list):
                        errors.append(f"{where}, rows[{j}]: v phải là danh sách")
            array(scene, "hl", ("at",), where)
        elif ty == "board":
            array(scene, "nodes", ("text", "x", "y", "at"), where)
            array(scene, "arrows", ("from", "to", "at"), where)
        elif ty == "ledger":
            array(scene, "rows", ("k", "v", "at"), where)
        elif ty == "evidence":
            array(scene, "callouts", ("x", "y", "text", "at"), where)
        elif ty == "photo":
            array(scene, "circles", ("x", "y", "at"), where)
        elif ty == "map":
            array(scene, "pins", ("name",), where)
            array(scene, "routes", ("from", "to", "at"), where)
        elif ty == "doc":
            array(scene, "moves", ("at", "x", "y", "z"), where)
        # Các khối tùy chọn khi xuất hiện vẫn cần trường engine/SFX dùng.
        nested = {
            "hero": {"tape": ("text", "at"), "shatter": ("at",)},
            "date": {"sub": ("text", "at"), "stamp": ("text", "at")},
            "doc": {"tag": ("text", "at")},
            "photo": {"label": ("text", "at"), "stamp": ("text", "at")},
            "counter": {"sub": ("text", "at")},
            "file": {"stamp": ("text", "at")},
            "crowd": {"label": ("text", "at")},
            "map": {"stamp": ("text", "at"), "bars": ("at",), "big": ("text", "at")},
            "mug": {"stamp": ("text", "at"), "bars": ("at",), "big": ("text", "at")},
            "chart": {"ref": ("v", "at"), "badge": ("text", "at")},
        }
        for name, fields in nested.get(ty, {}).items():
            if scene.get(name):
                hard, errors[:] = errors[:], []
                for key in fields:
                    missing(scene[name], key, f"{where}, {name}")
                optional.extend(errors); errors[:] = hard
        if ty == "split":
            for key in ("a", "b"):
                if key in scene and scene[key] is not None:
                    missing(scene[key], "img", f"{where}, {key}")
        if ty in ("map", "mug") and scene.get("mug"):
            for key in ("img", "at"):
                missing(scene["mug"], key, f"{where}, mug")
        if ty == "ledger" and scene.get("total"):
            for key in ("k", "v", "at"):
                missing(scene["total"], key, f"{where}, total")
    return optional if soft else errors


def scene_schema_warnings(spec: dict) -> list[str]:
    warnings = []
    for i, scene in enumerate(spec.get("scenes", [])):
        if isinstance(scene, dict) and scene.get("type") == "evidence":
            ignored = [key for key in ("code", "title", "desc") if key in scene]
            if ignored:
                warnings.append(f"cảnh {i} (evidence): engine bỏ qua các trường {', '.join(ignored)}; dùng tag hoặc callouts")
    return warnings + scene_schema_errors(spec, soft=True)


EAR_FROM = "2026-11-29"
PD_MARK = re.compile(r"\s*\{pd\}\s*$", re.I)
SOURCE_HEDGE = re.compile(r"(?<!\w)(?:theo\s+[^,.!?;:]+|(?:hồ sơ|sử|sách|báo|tài liệu|chuyên mục)\s+(?:ghi|chép|kể|nói|cho biết))(?!\w)", re.I)


def ear_applies(spec: dict) -> bool:
    return not spec.get("publish_at") or str(spec["publish_at"])[:10] >= EAR_FROM


def ear_issues(spec: dict) -> tuple[list[str], list[str]]:
    lines = [PD_MARK.sub("", line).replace("**", "").strip() for line in spec.get("lines", [])]
    commas = [f"câu {i}: câu bị tách giữa chừng (kết thúc dấu phẩy)" for i, line in enumerate(lines) if line.rstrip('"”’»\')').rstrip().endswith(",")]
    errors, warnings = (commas, []) if ear_applies(spec) else ([], commas)
    if not ear_applies(spec):
        return errors, warnings
    hits = [i for i, line in enumerate(lines) if any(term in line.casefold() for term in FLOW_SOURCE_TERMS)
            or SOURCE_PATTERN.search(line) or SOURCE_HEDGE.search(line)]
    if len(hits) > 1:
        note = f"{len(hits)} câu rào nguồn (câu {hits}), tối đa 1 câu cho Short truyện"
        (errors if spec.get("theme") == "case" or spec.get("story") is True or "short_type" in spec or "test_cell" in spec else warnings).append(note)
    return errors, warnings


def prepare_pd(spec: dict) -> dict:
    """Bỏ dấu khỏi lời đọc, giữ chỉ số câu cho nhãn theo thời gian thực."""
    if not ear_applies(spec):
        return spec
    spec = dict(spec)
    raw = spec.get("lines", [])
    spec["_pd_lines"] = [i for i, line in enumerate(raw) if PD_MARK.search(line)]
    spec["lines"] = [PD_MARK.sub("", line) for line in raw]
    return spec


def cut_errors(spec: dict) -> list[str]:
    """spec.cuts (#733, PNG cắt rời cho cảnh escape): báo ở preflight những lỗi mà build() chỉ gặp SAU khi đã gọi TTS."""
    out = []
    for key, file in (spec.get("cuts") or {}).items():
        if not str(file).startswith("local:"):
            out.append(f"cuts.{key}: cần dạng 'local:<png>', đang là {file!r}")
        elif not (ROOT / str(file)[6:]).is_file():
            out.append(f"cuts.{key}: không thấy file {str(file)[6:]} (cắt bằng motion/long/cutout.py)")
        elif key not in (spec.get("imgs") or {}):
            out.append(f"cuts.{key}: không có khoá ảnh {key!r} trong imgs")
    return out


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def required_key_errors(spec: dict) -> list[str]:
    """Trường cấp spec mà build() đọc thẳng spec[...] -- thiếu là KeyError sau khi đã tốn TTS (không phải luật nội dung)."""
    out = [f"thiếu trường {k} ở cấp spec" for k in ("title", "kicker", "lines", "scenes") if spec.get(k) in (None, "", [])]
    lines = spec.get("lines")
    if lines and (not isinstance(lines, list) or not all(isinstance(x, str) for x in lines)):
        out.append("lines phải là danh sách chuỗi (mỗi phần tử một câu đọc)")
    if spec.get("scenes") and (not isinstance(spec["scenes"], list) or not all(isinstance(x, dict) for x in spec["scenes"])):
        out.append("scenes phải là danh sách đối tượng")
    return out


def crash_class_errors(spec: dict) -> list[str]:
    """Kiểu dữ liệu/phạm vi mà plan, sfx hay engine sẽ làm sập (ZeroDivisionError, TypeError, IndexError). Không đặt ngưỡng nội dung."""
    out = []
    n_lines = len(spec["lines"])
    for i, sc in enumerate(spec.get("scenes", [])):
        ty, where = sc.get("type"), f"cảnh {i} ({sc.get('type')})"
        if ty == "date":
            date = sc.get("date")
            ng = len("".join(c if c.isdigit() else " " for c in date).split()) if isinstance(date, str) else 0
            if ng < 1:
                out.append(f"{where}: date {date!r} không có chữ số nào (engine đọc groupAt[0])")
            elif sc.get("groupAt") is not None and (not isinstance(sc["groupAt"], list) or len(sc["groupAt"]) < ng):
                out.append(f"{where}: groupAt cần {ng} mốc (một mốc cho mỗi nhóm chữ số của date {date!r}), đang có "
                           f"{len(sc['groupAt']) if isinstance(sc['groupAt'], list) else sc['groupAt']!r}")
        elif ty == "calendar" and not (_is_num(sc.get("n")) and sc["n"] >= 1):
            out.append(f"{where}: n phải là số >= 1, đang là {sc.get('n')!r}")
        elif ty == "counter":
            for key in ("to", "from"):
                if key in sc and not _is_num(sc[key]):
                    out.append(f"{where}: {key} phải là số, đang là {sc[key]!r}")
        elif ty == "quote" and sc.get("mode") == "karaoke":
            ln = sc.get("line")
            if isinstance(ln, bool) or not isinstance(ln, int) or not 0 <= ln < n_lines:
                out.append(f"{where}: line {ln!r} ngoài 0..{n_lines - 1}")
    for j, b in enumerate(spec.get("beats") or []):
        if not isinstance(b, dict) or isinstance(b.get("after"), bool) or not isinstance(b.get("after"), int) or not 0 <= b["after"] < n_lines:
            out.append(f"beats[{j}].after phải là chỉ số câu 0..{n_lines - 1}")
        elif not _is_num(b.get("s")):
            out.append(f"beats[{j}].s phải là số giây")
    return out


def static_asset_errors(spec: dict) -> list[str]:
    """File/tên mà build() chỉ gặp SAU TTS: look lạ, nhạc nền, wav ambience."""
    out = []
    try:
        th = themes.theme(spec)
    except SystemExit as exc:
        return [str(exc)]
    if th.get("sound") == "music":
        explicit, pool = themes.available_music(spec, th)
        if not pool and not explicit:
            out.append(f"không có file nhạc nền hợp mood trong {themes.MUSIC_DIR}")
        elif spec.get("music") and not explicit:
            print(f"CẢNH BÁO: music {spec['music']!r} không có trong pool -- build sẽ dùng bài khác", flush=True)
    if spec.get("mix") and spec.get("look"):
        import looks
        if spec["look"] not in looks.LOOKS:
            out.append(f"look lạ {spec['look']!r} (có: {', '.join(looks.LOOKS)})")
    amb = spec.get("ambience") or {}
    amb = {"bed": amb} if isinstance(amb, str) else amb
    kinds = []
    if isinstance(amb, dict):
        if amb.get("bed"):
            kinds.append(("ambience.bed", amb["bed"]))
        for j, h in enumerate(amb.get("hits") or []):
            if not isinstance(h, dict) or not _is_num(h.get("at")):
                out.append(f"ambience.hits[{j}] cần at (số giây)")
            else:
                kinds.append((f"ambience.hits[{j}].kind", h.get("kind", "bell")))
    else:
        out.append("ambience phải là chuỗi hoặc đối tượng")
    kinds += [(f"beats[{j}].sfx", b["sfx"]) for j, b in enumerate(spec.get("beats") or []) if isinstance(b, dict) and b.get("sfx")]
    if spec.get("end_sfx"):
        kinds.append(("end_sfx", spec["end_sfx"]))
    for where, kind in kinds:
        if not isinstance(kind, str) or not (sfx.AMB_DIR / f"{kind}.wav").is_file():
            out.append(f"{where}: không thấy motion/stier/ambience/{kind}.wav")
    return out


def anchor_errors(spec: dict, lines: list[dict]) -> list[str]:
    """Bộ duyệt mốc độc lập với schema và plan(): chỉ số câu, chữ có trong câu, kiểu của `at`.
    Chạy kể cả khi schema đã có lỗi, và không bao giờ ném ngoại lệ."""
    out, L = [], len(lines)

    def check(a, where):
        if a is None or isinstance(a, bool):
            return
        if isinstance(a, str):
            if where.endswith(".at"):   # khoá khác (vd. photo.reveal: "wipe") có thể là chuỗi chế độ, không phải mốc
                out.append(f"{where}: mốc là chuỗi {a!r} -- cần số giây, chỉ số câu hoặc [câu, \"chữ\"]")
        elif isinstance(a, int):
            if not 0 <= a < L:
                out.append(f"{where}: mốc câu {a} ngoài 0..{L - 1}")
        elif isinstance(a, float):
            if a < 0:
                out.append(f"{where}: mốc {a} là số âm")
        elif isinstance(a, list):
            i = a[0] if a else None
            if isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < L:
                out.append(f"{where}: mốc {a!r} -- chỉ số câu phải trong 0..{L - 1}")
                return
            w = a[1] if len(a) > 1 else None
            n = a[2] if len(a) > 2 else 0
            if w is not None and not isinstance(w, str):
                out.append(f"{where}: mốc {a!r} -- chữ phải là chuỗi")
            elif isinstance(n, bool) or not isinstance(n, int) or n < 0 or (len(a) > 3 and not _is_num(a[3])):
                out.append(f"{where}: mốc {a!r} -- lần thứ n phải là số nguyên >= 0, lệch phải là số")
            elif w is not None and sum(1 for x in lines[i]["words"] if norm(x["w"]) == norm(w)) <= n:
                out.append(f"{where}: câu {i} không có chữ {w!r} (lần {n}): {lines[i]['text']}")
        else:
            out.append(f"{where}: mốc lạ {a!r}")

    def walk(obj, where):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k in ANCHORS:
                    check(v, f"{where}.{k}")
                elif k in ANCHOR_LISTS:
                    if v is not None and not isinstance(v, list):
                        out.append(f"{where}.{k}: cần danh sách mốc, đang là {v!r}")
                    for j, x in enumerate(v if isinstance(v, list) else []):
                        check(x, f"{where}.{k}[{j}]")
                else:
                    walk(v, f"{where}.{k}")
        elif isinstance(obj, list):
            for j, x in enumerate(obj):
                walk(x, f"{where}[{j}]")

    scenes = spec.get("scenes")
    for i, sc in enumerate(scenes if isinstance(scenes, list) else []):
        if isinstance(sc, dict):
            if i:
                check(sc.get("at"), f"cảnh {i} ({sc.get('type')}).at")
            walk({k: v for k, v in sc.items() if k != "at"}, f"cảnh {i} ({sc.get('type')})")
    return out


def cached_word_lines(slug: str, lines_txt: list[str]) -> tuple[list[dict], float] | None:
    """Mốc đo thật từ lần dựng trước (assets/cases/<slug>/data.js), nếu còn khớp lời hiện tại; không thì None."""
    p = HF / "assets" / "cases" / slug / "data.js"
    try:
        case = json.loads(p.read_text(encoding="utf-8").split("=", 1)[1].rstrip().rstrip(";"))
        lines = case["lines"]
        if [x["text"] for x in lines] != list(lines_txt) or not all(x.get("words") for x in lines):
            return None
        return lines, float(case["dur"])
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return None


def sfx_plan_errors(spec: dict, scenes: list[dict], dur: float) -> list[str]:
    """Chạy kế hoạch âm thanh ở chế độ dry (không tạo mẫu, không ghi file) để groupAt/s[...] sai lộ ra ở preflight."""
    try:
        th = themes.theme(spec)
        sfx.build({"dur": dur, "seed": 1, "scenes": scenes}, None, drone=th["sound"] == "drone", dry=True)
    except SystemExit:
        return []   # theme lạ đã được static_asset_errors báo
    except Exception as exc:  # noqa: BLE001 -- mọi lỗi dữ liệu spec đều phải thành một dòng LỖI đọc được
        return [f"kế hoạch âm thanh (sfx) sẽ sập: {type(exc).__name__}: {exc}"]
    return []


def spec_preflight_errors(slug: str, spec: dict) -> list[str]:
    """Các cổng tĩnh phải qua trước khi gọi TTS/render.

    Hàm này dùng chung cho `build()` và `--preflight`; không tự đặt lại ngưỡng
    của build, mix hay BUD.
    """
    ear_errors, ear_warnings = ear_issues(spec)
    for warning in hypo_preflight_warnings(spec) + scene_schema_warnings(spec) + ear_warnings:
        print(f"CẢNH BÁO {slug}: {warning}", flush=True)
    out_clips = []
    for i, scene in enumerate(spec.get("scenes", [])):
        if isinstance(scene, dict) and scene.get("clip"):
            try:
                err = clips.check_local(scene["clip"]) if str(scene["clip"]).startswith("local:") else (clips.parse(scene["clip"]) and None)
            except ValueError as exc:
                err = str(exc)
            if err:
                out_clips.append(f"cảnh {i}: {err}")
    out_clips += cut_errors(spec)
    lines_txt = spec["lines"]
    nw = sum(len(line.split()) for line in lines_txt)
    contem = spec.get("profile") == "chiem-nghiem"
    bangtra = spec.get("profile") == "bang-tra"
    out = scene_schema_errors(spec) + ear_errors + out_clips
    if not scene_schema_errors(spec):
        out += crash_class_errors(spec)
    allowed, devices = engine_registry()
    if spec.get("theme") == "bud":
        allowed |= {"hf_" + name for name in devices}
    for i, scene in enumerate(spec.get("scenes", [])):
        scene_type = scene.get("type")
        if not isinstance(scene_type, str) or scene_type not in allowed:
            out.append(f"cảnh {i}: loại cảnh lạ {scene_type!r}")
    if not (20 if bangtra else 55) <= nw <= (400 if contem else 135):
        out.append(f"{nw} từ — ngoài {20 if bangtra else 55}-{400 if contem else 135}")
    if spec.get("rules") == 2 and lines_txt[-1].rstrip().endswith("?"):
        out.append(f"Short rules-2 không kết bằng câu hỏi: {lines_txt[-1]!r}")
    if spec.get("theme") in ("mim", "ck", "gridcard"):
        shown = json.dumps(spec.get("scenes", []), ensure_ascii=False)
        tilde = re.findall(r"~\s*\d[\d.,]*", shown)
        tilde += [f"{scene.get('prefix')}{scene.get('to')}" for scene in spec.get("scenes", [])
                  if scene.get("type") == "counter" and "~" in str(scene.get("prefix", ""))]
        if tilde:
            out.append(f"dấu ~ trước số dễ đọc thành dấu trừ: {tilde} -- dùng ≈")
    # TTS nhận từng token, vì vậy một khoá nhiều chữ như "TRM Labs" không thay
    # được cách đọc của token "TRM". Chỉ xét ký hiệu/viết tắt, không bắt tên riêng.
    abbrev = re.compile(r"\b(?:[A-Z]{2,}|[A-Z]+\d+|[a-z]+[A-Z][A-Za-z]*)\b")
    for i, line in enumerate(lines_txt):
        for tok in abbrev.findall(line):
            if not _has_say(tok, spec.get("say")):
                out.append(f"câu {i}: ký hiệu/viết tắt {tok!r} chưa có say")
    return out


def estimated_word_lines(lines_txt: list[str], say: dict | None = None) -> tuple[list[dict], float]:
    """Mốc tạm cho preflight: 3,3 từ/giây, không cần audio hay mạng."""
    cur, lines = 0.0, []
    for text in lines_txt:
        toks = text.split()
        step = 1 / 3.3
        words = [{"w": tok, "t": round(cur + j * step, 3), "d": round(step, 3)} for j, tok in enumerate(toks)]
        end = round(cur + len(toks) * step, 3)
        lines.append({"text": text, "start": round(cur, 3), "end": end, "words": words})
        cur = end
    return lines, round(cur, 3)


# ---------------- giọng đọc ----------------
def _old_takes(wav: Path, tjson: Path, voice: str) -> dict:
    """{câu đọc: audio} lấy lại từ voice.wav cũ cùng giọng -- đổi bảng "say" chỉ đọc lại câu có cách đọc đổi."""
    if not (tjson.exists() and wav.exists()):
        return {}
    try:
        import soundfile as sf
        t = json.loads(tjson.read_text(encoding="utf-8"))
        if t.get("voice", VOICE) != voice:
            return {}
        a, sr = sf.read(str(wav), dtype="float32")
        if sr != t.get("sample_rate", sr) or getattr(a, "ndim", 1) != 1:
            return {}
        return {s.get("say", s["text"]): a[int(round(s["start"] * sr)):int(round(s["end"] * sr))] for s in t["segments"]}
    except Exception:
        return {}


def speak(lines: list[str], wav: Path, tjson: Path, voice: str = VOICE, gap: float = 0.0, say: dict | None = None,
          tts: dict | None = None) -> dict:
    """Đọc từng câu, ghép wav + mốc câu. Cache theo CẢ lời lẫn giọng (Grok: đổi giọng mà
    lời giữ nguyên thì trước đây vẫn trả wav giọng cũ). timing.json cũ không ghi giọng
    là của VOICE mặc định (Anh Khôi) -- cache CL cũ vẫn dùng được.
    gap: giây lặng chèn SAU mỗi câu (trừ câu cuối) -- theme "ck" (giọng nhanh, kênh 'người bạn' cần chỗ thở).
    0 = như cũ; timing.json chỉ ghi "gap" khi khác 0, nên cache cũ không đổi.
    say: bảng đọc của spec (xem spoken()). TTS đọc câu đã thay; segment vẫn ghi "text" = câu GỐC (phụ đề, mốc chữ)
    và chỉ thêm "say" khi cách đọc khác -- spec không có "say" giữ nguyên timing.json/cache. Lỡ cache thì câu
    nào có cách đọc (và giọng) y như bản cũ được cắt lại từ voice.wav cũ, chỉ câu đổi cách đọc mới đọc lại."""
    global _engine
    spk = [spoken(ln, say) for ln in lines]
    if tjson.exists() and wav.exists():
        t = json.loads(tjson.read_text(encoding="utf-8"))
        if ([s["text"] for s in t["segments"]] == lines and [s.get("say", s["text"]) for s in t["segments"]] == spk
                and t.get("voice", VOICE) == voice and t.get("gap", 0.0) == gap and t.get("tts") == (tts or None)):
            return t
    import numpy as np
    import soundfile as sf
    from factory import integrity, speak as SP
    for sp in spk:                        # cả hồ sơ, trước khi đọc câu nào (đúng chuỗi sắp đưa vào TTS)
        integrity.require_speakable(sp)
    # tts (spec "tts", Short kiểu mới 12/10/2026): {"temperature": .., "pauses": {"<chỉ số câu>": giây nghỉ SAU câu đó}} --
    # nghỉ dài ngắn khác nhau như người nói (trước câu chốt nghỉ lâu hơn), thay cho khoảng nghỉ đều tăm tắp.
    kw = {k: v for k, v in (tts or {}).items() if k in ("temperature", "top_k", "top_p")}
    pauses = {int(k): float(v) for k, v in ((tts or {}).get("pauses") or {}).items()}
    old = _old_takes(wav, tjson, voice) if say and not tts else {}
    if _engine is None and any(sp not in old for sp in spk):
        _engine = SP._load_engine()
    chunks, segs, cur = [], [], 0.0
    for i, (ln, sp) in enumerate(zip(lines, spk)):
        a = old[sp] if sp in old else _engine.infer(sp, voice=voice, **kw)
        d = len(a) / SP.SAMPLE_RATE
        segs.append({"index": i, "text": ln, **({"say": sp} if sp != ln else {}),
                     "start": round(cur, 3), "end": round(cur + d, 3)})
        chunks.append(a); cur += d
        g = pauses.get(i, gap)
        if g and i < len(lines) - 1:
            chunks.append(np.zeros(int(round(g * SP.SAMPLE_RATE)), dtype=a.dtype)); cur += int(round(g * SP.SAMPLE_RATE)) / SP.SAMPLE_RATE
    wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(wav), np.concatenate(chunks), SP.SAMPLE_RATE)
    t = {"sample_rate": SP.SAMPLE_RATE, "duration": round(cur, 3), "voice": voice, "segments": segs}
    if gap:
        t["gap"] = gap
    if tts:
        t["tts"] = tts
    tjson.write_text(json.dumps(t, ensure_ascii=False, indent=1), encoding="utf-8")
    return t


def _weight(tok: str, say: dict | None) -> float:
    """Trọng số thời lượng của MỘT chữ gốc: chữ có cách đọc riêng thì tính theo cách đọc ("Ê-li-dơ" = 3 âm tiết)."""
    sp = spoken_word(tok, say)
    if sp == tok:
        return hf_align.token_weight(tok)
    return sum(hf_align.token_weight(y) for y in re.split(r"[\s\-‐–]+", sp) if y)


def word_lines(t: dict, wav: Path, say: dict | None = None) -> list[dict]:
    """Mốc từng chữ GỐC (phụ đề, karaoke, neo [i, "chữ"] dùng chữ trên màn hình, không dùng cách đọc)."""
    env, hop = hf_align.energy_envelope(wav)
    out = []
    for seg in t["segments"]:
        toks = seg["text"].split()
        times = hf_align.word_times(env, hop, seg["start"], seg["end"], [_weight(x, say) for x in toks])
        out.append({"text": seg["text"], "start": seg["start"], "end": seg["end"],
                    "words": [{"w": x, "t": a, "d": d} for x, (a, d) in zip(toks, times)]})
    return out


# ---------------- ảnh (Commons theo giấy phép của kênh; NASA) ----------------
def license_ok(lic: str, mode: str = "pd") -> bool:
    """mode "pd": chỉ phạm vi công cộng / CC0 (kênh Hình Sự, như cũ). mode "by": thêm CC BY (mọi phiên bản),
    KHÔNG BY-SA (share-alike: ghi công trong mô tả không đủ), không NC/ND (themes.py, kênh MIM)."""
    if re.search(r"public domain|^pd|cc0|no restrictions", lic, re.I):
        return True
    return mode == "by" and bool(re.fullmatch(r"cc[ -]by(?:[ -]\d(?:\.\d)?)?", lic.strip(), re.I))


def _plain(html: str) -> str:
    import html as H
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", html or ""))).strip()


def _drop_stale(dst: Path, source: str) -> None:
    """Spec đổi nguồn ảnh nhưng giữ tên khoá -> bỏ ảnh cache cũ để tải lại.

    Sidecar cũ không có "source" (tải trước khi có kiểm tra này) được giữ nguyên.
    """
    meta = dst.with_suffix(".json")
    if not (dst.exists() and meta.exists()):
        return
    try:
        old = json.loads(meta.read_text(encoding="utf-8")).get("source")
    except (ValueError, OSError):
        return
    if old is not None and old != source:
        dst.unlink()
        meta.unlink(missing_ok=True)


def fetch_nasa(nasa_id: str, dst: Path) -> dict:
    """Ảnh NASA Image Library (không có bản quyền ở Mỹ; không dùng logo NASA). Ghi công NASA/<trung tâm>."""
    from PIL import Image
    meta = dst.with_suffix(".json")
    _drop_stale(dst, "NASA:" + nasa_id)
    if not dst.exists():
        def get(url, timeout=60):
            for k in range(4):
                try:
                    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                        return r.read()
                except Exception:
                    if k == 3:
                        raise
                    time.sleep(3 * (k + 1))
        q = urllib.parse.urlencode({"nasa_id": nasa_id})
        items = json.loads(get(f"https://images-api.nasa.gov/search?{q}"))["collection"]["items"]
        if not items:
            raise SystemExit(f"NASA:{nasa_id}: không có ảnh này")
        m = items[0]["data"][0]
        # tên file thật lấy từ danh sách asset (không phải ảnh nào cũng có ~large)
        hrefs = [i["href"] for i in json.loads(get(f"https://images-api.nasa.gov/asset/{urllib.parse.quote(nasa_id)}"))["collection"]["items"]]
        url = next((h for tag in ("~large.jpg", "~orig.jpg", "~medium.jpg") for h in hrefs if h.endswith(tag)), None)
        if not url:
            raise SystemExit(f"NASA:{nasa_id}: không có bản jpg")
        raw = get(url.replace("http://", "https://"), timeout=120)
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        dst.parent.mkdir(parents=True, exist_ok=True)
        im.save(dst, quality=90)
        who = "NASA/" + m["center"] if m.get("center") else "NASA"
        meta.write_text(json.dumps({"credit": f"Ảnh: {m.get('title', nasa_id)} — {who} (images.nasa.gov)",
                                    "source": "NASA:" + nasa_id}, ensure_ascii=False), encoding="utf-8")
    with Image.open(dst) as im:
        return {"w": im.size[0], "h": im.size[1]}


def fetch_local(rel: str, dst: Path) -> dict:
    """Ảnh của CHÍNH kênh trong máy (vd. "local:output/channels/CK/logo.png"): chép sang jpg, không ghi công."""
    from PIL import Image
    src = ROOT / rel
    if not src.exists():
        raise SystemExit(f"local:{rel}: không có file")
    im = Image.open(src)
    if im.mode in ("RGBA", "LA", "P"):
        bg = Image.new("RGB", im.size, (10, 20, 38)); im = im.convert("RGBA"); bg.paste(im, mask=im.split()[-1]); im = bg
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(dst, quality=92)
    dst.with_suffix(".json").write_text(json.dumps({"credit": "", "license": "own", "source": "local:" + rel}), encoding="utf-8")
    with Image.open(dst) as im2:
        return {"w": im2.size[0], "h": im2.size[1]}


def fetch_img(file: str, dst: Path, mode: str = "pd") -> dict:
    from PIL import Image
    if file.startswith("NASA:"):
        return fetch_nasa(file[5:], dst)
    if file.startswith("local:"):
        return fetch_local(file[6:], dst)
    _drop_stale(dst, file)
    if not dst.exists():
        def info(width=None):
            prm = {"action": "query", "prop": "imageinfo", "titles": file, "iiprop": "url|size|extmetadata",
                   "format": "json", "formatversion": "2"}
            if width:
                prm["iiurlwidth"] = width
            q = urllib.parse.urlencode(prm)
            with urllib.request.urlopen(urllib.request.Request(f"https://commons.wikimedia.org/w/api.php?{q}", headers=UA), timeout=60) as r:
                return json.loads(r.read())["query"]["pages"][0]["imageinfo"][0]
        for k in range(6):
            try:
                ii = info()
                # upload.wikimedia.org chặn tải bản gốc (429) -> luôn xin ảnh thu nhỏ CỠ CHUẨN, nhỏ hơn bản gốc
                W = next((w for w in (1920, 1280, 960, 500, 330) if w < ii["width"]), None)
                if W is None and (file.lower().endswith(".svg") or str(ii.get("url", "")).lower().endswith(".svg")):
                    W = 1280  # SVG nhỏ: bản gốc không đọc được bằng PIL -> luôn xin PNG thu nhỏ (Commons vẽ lại ở mọi cỡ)
                if W:
                    ii = info(W)
                em = ii.get("extmetadata", {})
                lic = em.get("LicenseShortName", {}).get("value", "")
                if not license_ok(lic, mode):
                    raise SystemExit(f"{file}: giấy phép '{lic}' không dùng được cho kênh này ({mode})")
                artist = _plain(em.get("Artist", {}).get("value", ""))[:80] or "không rõ tác giả"
                lic_url = em.get("LicenseUrl", {}).get("value", "")
                url = ii.get("thumburl") or ii["url"]
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                    raw = r.read()
                break
            except SystemExit:
                raise
            except Exception as e:
                if k == 5:
                    raise
                time.sleep(4 * (k + 1) + (10 if "429" in str(e) else 0))
        im = Image.open(io.BytesIO(raw))
        if im.mode in ("RGBA", "LA", "P"):
            bg = Image.new("RGB", im.size, (255, 255, 255)); im = im.convert("RGBA"); bg.paste(im, mask=im.split()[-1]); im = bg
        im = im.convert("RGB")
        if max(im.size) > 2400:
            im.thumbnail((2400, 2400))
        dst.parent.mkdir(parents=True, exist_ok=True)
        im.save(dst, quality=90)
        name = file.removeprefix("File:").rsplit(".", 1)[0]
        page = "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(file.replace(" ", "_"))
        dst.with_suffix(".json").write_text(json.dumps(
            {"credit": f"Ảnh: {name} — {artist}, {lic}{' (' + lic_url + ')' if lic_url else ''}, via Wikimedia Commons: {page}",
             "license": lic, "source": file}, ensure_ascii=False), encoding="utf-8")
        time.sleep(1.0)
    with Image.open(dst) as im:
        return {"w": im.size[0], "h": im.size[1]}


# ---------------- mốc thời gian ----------------
class Anchors:
    def __init__(self, lines):
        self.L = lines

    def __call__(self, a):
        if isinstance(a, bool):
            raise ValueError(f"mốc lạ {a!r}")
        if isinstance(a, int):
            return self.L[a]["start"]
        if isinstance(a, float):
            return a
        if isinstance(a, list):
            i, w = a[0], a[1] if len(a) > 1 else None
            n = a[2] if len(a) > 2 else 0
            off = a[3] if len(a) > 3 else 0.0
            if w is None:
                return round(self.L[i]["start"] + off, 3)
            c = 0
            for x in self.L[i]["words"]:
                if norm(x["w"]) == norm(w):
                    if c == n:
                        return round(x["t"] + off, 3)
                    c += 1
            raise ValueError(f"câu {i} không có chữ {w!r} (lần {n}): {self.L[i]['text']}")
        raise ValueError(f"mốc lạ {a!r}")


def resolve(obj, A):
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in ANCHORS and isinstance(v, (int, float, list)) and not isinstance(v, bool):
                out[k] = A(v)
            elif k in ANCHOR_LISTS and v is not None:
                out[k] = [A(x) for x in v]
            else:
                out[k] = resolve(v, A)
        return out
    if isinstance(obj, list):
        return [resolve(x, A) for x in obj]
    return obj


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from beatfx import apply_sync, assign_beats  # noqa: E402  (motion/beatfx.py — dùng chung với video dài)


# Luật phối cảnh cho Short MIM/CK (chủ kênh, 12/10/2026): video không được thuần chữ hay thuần ảnh -- chữ động, ảnh/video
# cộng đồng, số liệu (biểu đồ/bộ đếm) và sơ đồ (bảng trắng/thẻ 3D/bản đồ) phải đan nhau. Spec ghi "mix": true để bật.
MODE = {"kinetic": "T", "slam": "T", "question": "T", "quote": "T",
        "photo": "M", "doc": "M", "hero": "M", "evidence": "M", "mug": "M", "split": "M", "file": "M", "crowd": "M",
        "escape": "M", "glass": "M", "zoom": "M",   # #733
        "chart": "D", "counter": "D", "ledger": "D", "timeline": "D", "calendar": "D", "clock": "D", "date": "D", "table": "D",
        "map": "G", "board": "G", "cards3d": "G", "source": "G", "ucard": "G",
        # BUD v2.1: thiết bị Shorts Studio (tiền tố hf_ để không đụng split/calendar của MIM/CK)
        "hf_wheel": "G", "hf_cycle_draw": "G", "hf_myth_strike": "G", "hf_split": "G", "hf_list_build": "D",
        "hf_time_spine": "D", "hf_calendar": "D", "hf_count_ring": "D", "hf_unit_grid": "D", "hf_stamp": "T"}


def scene_mode(r: dict) -> str:
    """T = chữ, M = ảnh/video, D = số liệu, G = sơ đồ/3D. Cảnh chữ có clip nền tính là M."""
    m = MODE.get(r["type"], "T")
    return "M" if m == "T" and (r.get("clip") or r.get("vid")) else m


# Bảng tra tự dò (cảnh "table", khuôn mới chủ kênh duyệt 20/10/2026): bảng phải đứng yên lâu để người xem dừng hình dò ô
# của mình (khuôn bảng ở repo vietneu-tts: bảng 8–15 s cuối video). Nên riêng cảnh table được dài tới 20 s và kiểu D chứa
# bảng được chiếm tới 80% thời lượng (bảng hiện sớm từ giây 2 để giữ chân, rồi quay lại cuối video để dừng hình); mọi luật khác (phải có M, D, G; chữ ≤ 35%; không 3 cảnh liền cùng kiểu) giữ nguyên.
TABLE_MAX_S, TABLE_MAX_SHARE = 20, 0.8


def mix_lint(sc: list[dict]) -> list[str]:
    modes = [scene_mode(r) for r in sc]
    dur = sc[-1]["t1"] - sc[0]["t0"]
    share = {m: sum(r["t1"] - r["t0"] for r, x in zip(sc, modes) if x == m) / dur for m in "TMDG"}
    out = []
    for m, name in (("M", "ảnh/video cộng đồng"), ("D", "số liệu (biểu đồ/bộ đếm/bảng)"), ("G", "sơ đồ (board/cards3d/map)")):
        if share[m] <= 0:
            out.append(f"thiếu cảnh {name}")
    if share["T"] > 0.35:
        out.append(f"cảnh thuần chữ chiếm {share['T']:.0%} thời lượng (> 35%)")
    top = max(share, key=share.get)
    cap = TABLE_MAX_SHARE if top == "D" and any(r["type"] == "table" for r in sc) else 0.6
    if share[top] > cap:
        out.append(f"một kiểu cảnh chiếm {share[top]:.0%} thời lượng (> {cap:.0%})")
    for i in range(len(modes) - 2):
        if modes[i] == modes[i + 1] == modes[i + 2]:
            out.append(f"3 cảnh liền cùng kiểu {modes[i]} (cảnh {i}–{i + 2})")
            break
    for r in sc:
        lim = TABLE_MAX_S if r["type"] == "table" else 11
        if r["t1"] - r["t0"] > lim:
            out.append(f"cảnh {r['type']} dài {r['t1'] - r['t0']:.1f}s (> {lim}s): tách ra")
            break
    return out


# ---- BUD v2 (Shorts Studio port, 14/10/2026): luật bố cục/hướng chuyển động (studio.py variety) -- chỉ theme bud ----
# framing = cách chiếm khung; axis = hướng chuyển động chính khi vào. Hai cảnh liền nhau không cùng framing, không cùng axis;
# >= 3 framing khác nhau mỗi video. Spec "v2": true -> lỗi chặn; Short bud cũ -> chỉ cảnh báo.
BUD_FRAME = {"kinetic": ("full-media", "Y"), "slam": ("center-hero", "Z"), "quote": ("card", "in-glyph"),
             "source": ("card-on-field", "X"), "board": ("card", "draw"), "cards3d": ("stack-3d", "3D"),
             "counter": ("center-hero", "count"), "question": ("center-hero", "Y"),
             # meta từ devices/*.js (Shorts Studio engine 1.0)
             "hf_wheel": ("center-hero", "3D"), "hf_cycle_draw": ("center-hero", "draw"), "hf_myth_strike": ("center-hero", "X"),
             "hf_split": ("stacked-split", "mask"), "hf_time_spine": ("world-camera", "draw"), "hf_calendar": ("card-on-field", "3D"),
             "hf_count_ring": ("center-hero", "count"), "hf_unit_grid": ("grid", "Z"), "hf_list_build": ("grid", "X"), "hf_stamp": ("edge-band", "X")}
BUD_CIRCLE = {"hf_wheel", "hf_cycle_draw", "hf_count_ring"}   # tối đa 1 cơ chế tròn / video



def hfs_tags(spec: dict, sc: list[dict]) -> str:
    """Nạp bridge + file thiết bị chỉ khi bud có cảnh hf_* (MIM/CK không đổi một byte)."""
    if spec.get("theme") != "bud":
        return ""
    devices = hfs_devices()
    files = sorted({devices[r["type"][3:]] for r in sc if r["type"].startswith("hf_")})
    if not files:
        return ""
    return "".join(f'<script src="assets/engine/hfs/{f}.js"></script>\n' for f in ["bridge"] + files)


def _is_anchor(v, n):
    return (isinstance(v, list) and 2 <= len(v) <= 4 and isinstance(v[0], int) and not isinstance(v[0], bool)
            and 0 <= v[0] < n and isinstance(v[1], str))


def resolve_hf(node, A, n):
    """Thiết bị hf_*: mọi [câu, "từ"(, lần, lệch)] ở bất kỳ độ sâu -> giây (mốc từ đo từ giọng)."""
    if isinstance(node, dict):
        return {k: (A(v) if _is_anchor(v, n) else resolve_hf(v, A, n)) for k, v in node.items()}
    if isinstance(node, list):
        return [A(v) if _is_anchor(v, n) else resolve_hf(v, A, n) for v in node]
    return node


def bud_layout_lint(sc: list[dict]) -> list[str]:
    fr = [BUD_FRAME.get(r["type"], (r["type"], r["type"])) for r in sc if not r.get("loop")]
    fr = [("text-hero", "Y") if r["type"] == "kinetic" and not (r.get("clip") or r.get("vid")) else f
          for r, f in zip([r for r in sc if not r.get("loop")], fr)]
    out = []
    for i in range(1, len(fr)):
        if fr[i][0] == fr[i - 1][0]:
            out.append(f"cảnh {i - 1}-{i} cùng bố cục {fr[i][0]}")
        if fr[i][1] == fr[i - 1][1]:
            out.append(f"cảnh {i - 1}-{i} cùng hướng chuyển động {fr[i][1]}")
    if sum(r["type"] in BUD_CIRCLE for r in sc) > 1:
        out.append("quá 1 cơ chế tròn (wheel/cycle_draw/count_ring)")
    if len({f[0] for f in fr}) < 3:
        out.append(f"chỉ {len({f[0] for f in fr})} kiểu bố cục (< 3)")
    return out


def plan(spec: dict, lines: list[dict], dur: float) -> list[dict]:
    A = Anchors(lines)
    sc = []
    for i, s in enumerate(spec["scenes"]):
        r = resolve({k: v for k, v in s.items() if k != "at"}, A)
        if s["type"].startswith("hf_"):
            if spec.get("theme") != "bud" or s["type"][3:] not in hfs_devices():
                raise SystemExit(f"cảnh {s['type']}: chỉ dùng cho theme bud, thiết bị: {sorted(hfs_devices())}")
            r = resolve_hf(r, A, len(lines))
        r["t0"] = 0.0 if i == 0 else A(s["at"])
        sc.append(r)
    for i, r in enumerate(sc):
        r["t1"] = sc[i + 1]["t0"] if i + 1 < len(sc) else dur
        if r["t1"] <= r["t0"] + 0.25:
            raise ValueError(f"cảnh {i} ({r['type']}) quá ngắn: {r['t0']:.2f}-{r['t1']:.2f}")
        t0, t1, ty = r["t0"], r["t1"], r["type"]
        if ty == "hero" and r.get("head") and not r.get("headTimes"):
            # tiêu đề đồng bộ với lời: từng chữ trên màn hình bật đúng lúc được đọc (nếu có trong cảnh)
            words = [w for ln in lines for w in ln["words"] if t0 - 0.05 <= w["t"] < t1]
            hs = r["head"].replace("\n", " ").split()
            times, j = [], 0
            for h in hs:
                hit = next((k for k in range(j, len(words)) if norm(words[k]["w"]) == norm(h)), None)
                if hit is None:
                    times.append((times[-1] + 0.14) if times else r.get("headAt", t0 + 0.25)); continue
                times.append(words[hit]["t"]); j = hit + 1
            r["headTimes"] = times
        if ty == "date":
            r.setdefault("dayAt", t0 + 0.1)
            ng = len("".join(c if c.isdigit() else " " for c in r["date"]).split())
            r.setdefault("groupAt", [t0 + 0.35 + 0.3 * g for g in range(ng)])
        if ty == "calendar":
            r.setdefault("at", t0 + 0.45)
            r.setdefault("step", round(min(0.1, 1.2 / r["n"]), 3))
        if ty == "quote" and r.get("mode") == "karaoke":   # BUD v2: karaoke theo mốc từng chữ đo từ giọng (studio quote)
            ln = lines[r["line"]]
            r.setdefault("text", ln["text"])
            if r["text"] != ln["text"]:
                raise ValueError(f"quote karaoke: text phải trùng câu {r['line']} (để khớp mốc chữ)")
            r["wt"] = [w["t"] for w in ln["words"]]
            r.setdefault("at", t0)
            r.setdefault("typeDur", 0.0)
        if ty == "source":
            r.setdefault("hlAt", round(t0 + (t1 - t0) * 0.45, 3)); r.setdefault("sealAt", round(t0 + (t1 - t0) * 0.7, 3))
        if ty == "quote":
            r.setdefault("at", t0 + 0.4)
            r.setdefault("typeDur", round(min(len(r["text"]) * 0.035, (t1 - r["at"]) * 0.75), 3))
        if ty == "counter":
            r.setdefault("at", t0 + 0.1)
            r.setdefault("until", round(r["at"] + min(1.6, (t1 - t0) * 0.7), 3))
        if ty == "clock":
            r.setdefault("swap", round(t0 + (t1 - t0) * 0.45, 3))
            r.setdefault("plusAt", round(r["swap"] + 0.3, 3))
        if ty == "map":
            for k, p in enumerate(r.get("pins") or []):
                p.setdefault("at", round(t0 + 0.35 + 0.3 * k, 3))
            for q in r.get("routes") or []:
                q.setdefault("until", round(q["at"] + 0.9, 3))
        if ty == "slam":
            r.setdefault("at", round(t0 + 0.12, 3))
        if ty == "split":
            r["a"].setdefault("at", t0 + 0.1); r["b"].setdefault("at", t0 + 0.4)
            if r.get("sign"):
                r.setdefault("signAt", t0 + 0.8)
    pools = themes.theme(spec)["pools"]
    # Khung 0 PHẢI có chữ (12/10/2026, quy tắc Short 1): dòng mở (at < 0,3 s) của cảnh kinetic đầu, kênh MIM/CK, chưa ghi
    # fx -> "hold" (hiện sẵn từ khung 0). Trước đây nó nhận rise/outline/scramble: khung 0 trống, và scramble đặt mốc ÂM
    # (at - 0,35) làm cảnh mở đè lên cảnh sau (ck-nha-dat-kho-ban). Spec "hold_open": false -> giữ cách cũ.
    if spec.get("theme") in ("mim", "ck", "bud", "gridcard"):   # "size" ghi tay vượt khung 980 px -> chữ bị cắt mép (100 ĐỒNG, NOBEL VẬT LÝ)
        from beatfx import text_em
        wide = [f'"{q["text"]}" size {q["size"]} ≈ {q["size"] * text_em(q["text"]):.0f}px'
                for r in sc if r["type"] == "kinetic" for q in r["items"]
                if q.get("size") and q["size"] * text_em(q["text"]) > 980]
        if wide:
            raise SystemExit("chữ kinetic rộng hơn khung (bỏ \"size\" để engine tự co): " + "; ".join(wide))
    # Retro 5 (14/10/2026): (a) dòng phụ của counter/slam là mono một dòng: engine tự co, nhưng dài quá 52 ký tự thì chữ nhỏ hơn
    # 22 px, không đọc được trên điện thoại ("…NEW YORK, 1" bị cắt mất năm); (b) "prefix" có chữ số + số đếm chạy -> khung giữa
    # chừng hiện "1 / 7.698" như một dữ kiện thật.
    long_sub = [f'cảnh {i} ({r["type"]}): "{t}" ({len(t)} ký tự)' for i, r in enumerate(sc)
                for t in [(r.get("sub") or {}).get("text") if r["type"] == "counter" else r.get("sub") if r["type"] == "slam"
                          else r.get("unit") if r["type"] == "chart" else None]   # chart.unit: "…KHÔNG PHẢI DỰ BÁO" từng bị cắt mép phải (14/10)
                if isinstance(t, str) and len(t) > 52]
    if long_sub:
        raise SystemExit("dòng phụ dài quá 52 ký tự (rút gọn hoặc đưa vào mô tả): " + "; ".join(long_sub))
    bad_pre = [f"cảnh {i}: prefix {r['prefix']!r}" for i, r in enumerate(sc)
               if r["type"] == "counter" and any(ch.isdigit() or ch in ("<>≈~" if spec.get("theme") in ("mim", "ck", "gridcard") else "<") for ch in str(r.get("prefix") or "")) and r.get("from", 0) != r["to"]]   # "<": "< 9 GIÂY" giữa chừng là sai chiều; ">"/"≈": "> 1.478 QUYẾT ĐỊNH" giữa chừng (retro 15/10)
    if bad_pre:
        raise SystemExit("counter có chữ số trong prefix: số trung gian sẽ đọc như dữ kiện thật (dùng kinetic/cards3d): " + "; ".join(bad_pre))
    # Cảnh chart cần khối CSS ".ch*" của theme (theme-ck.css, theme-mim.css). Theme chưa có khối ấy -> cột và chữ dồn lên
    # góc trên trái mà không lỗi nào báo (lô Short 3, 12/10/2026: 2 Short MIM đầu tiên dùng chart).
    if any(r["type"] == "chart" for r in sc):
        css = HF / "assets" / "engine" / f"theme-{spec.get('theme')}.css"
        if not (css.exists() and ".chbar" in css.read_text(encoding="utf-8")):
            raise SystemExit(f"cảnh chart: theme {spec.get('theme')!r} chưa có CSS biểu đồ (.chbar) trong {css.name}")
    if spec.get("theme") in ("mim", "ck", "bud", "gridcard") and spec.get("mix"):
        bad = mix_lint(sc)
        if bad:
            raise SystemExit("phối cảnh chưa đạt (luật mix 12/10/2026): " + "; ".join(bad))
    if spec.get("theme") == "bud":
        bad = bud_layout_lint(sc)
        if bad and spec.get("v2"):
            raise SystemExit("bố cục/hướng chuyển động chưa đạt (BUD v2): " + "; ".join(bad))
        for w in bad:
            print(f"  ! WARNING bố cục: {w}", flush=True)
    if spec.get("theme") in ("mim", "ck", "bud", "gridcard") and spec.get("hold_open", True) and sc and sc[0]["type"] == "kinetic":
        for q in sc[0]["items"]:
            if q["at"] < 0.3 and not q.get("fx"):
                q["fx"] = "hold"
    if pools and pools.get("sync"):   # Beat Text MIM: dòng chữ lớn được đọc trọn -> hiện từng chữ theo giọng
        apply_sync(sc, lines)
    if spec.get("mix"):   # dòng sync không phải dòng nhấn: chữ nằm trong "acc" của spec -> hộp màu quét sau chữ (beat.js q.emw; KHÔNG phải q.em của beat2 video dài)
        accs = {norm(a) for a in spec.get("acc", [])}
        for r in sc:
            for q in (r.get("items") or []) if r["type"] == "kinetic" else []:
                if q.get("fx") == "sync" and q.get("wt") and not q.get("acc") and not q.get("c"):
                    em = [k for k, w in enumerate(q["text"].split()) if norm(w) in accs][:2]
                    if em:
                        q["emw"] = em
    for scene in sc:
        scene["pd_ranges"] = [[max(scene["t0"], lines[i]["start"]), min(scene["t1"], lines[i]["end"])]
                              for i in spec.get("_pd_lines", [])
                              if lines[i]["start"] < scene["t1"] and lines[i]["end"] > scene["t0"]]
        if not scene["pd_ranges"]:
            del scene["pd_ranges"]
    assign_beats(sc, spec.get("title", ""), boxed_max=12,      # màn dọc hẹp: con dấu/băng dán chỉ cho dòng thật ngắn
                 pools=pools)
    return sc


HTML = """<!doctype html>
<html lang="vi" data-resolution="portrait">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1080, height=1920" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:ital,wght@0,400;0,600;0,700;0,800;0,900;1,600&family=Playfair+Display:ital,wght@0,700;0,900;1,700;1,900&family=JetBrains+Mono:wght@500;700;800&family=Patrick+Hand&display=swap" rel="stylesheet" />
<link rel="stylesheet" href="assets/engine/casefile.css" />
<link rel="stylesheet" href="assets/engine/beat.css" />
<link rel="stylesheet" href="assets/engine/theme-mim.css" />{css}
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<script src="assets/cases/{slug}/data.js"></script>
</head>
<body>
<!-- Hồ sơ S-tier: {title} — sinh bởi motion/stier/build.py, đừng sửa tay. -->
<div id="root" class="{cls}" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="1080" data-height="1920" data-fps="30">
  <div class="layer" id="bed"></div>
{videos}
  <div class="layer" id="motes"></div>
  <div class="layer" id="stage"></div>
  <div class="layer" id="leak"></div>
  <svg class="layer" id="grain" width="1080" height="1920"><filter id="gn"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="3" seed="7"/></filter><rect width="100%" height="100%" filter="url(#gn)"/></svg>
  <div class="layer" id="vig"></div>
  <div class="layer" id="scrims"></div>
  <div id="prog"><i></i></div>
  <div id="kicker"><div class="bar"></div><div class="t"></div></div>
  <div id="caps"></div>
  <div class="layer" id="flash"></div>
</div>
<script src="assets/engine/beat.js"></script>
{hfs}<script src="assets/engine/casefile.js"></script>
</body>
</html>
"""


def run(cmd, **kw):
    env = os.environ.copy()
    env["PATH"] = FF + os.pathsep + env["PATH"]
    # hyperframes 0.8.75 huỷ render khi bất kỳ tiến trình tổ tiên nào thoát (render_cancelled_parent_exited); tắt cơ chế đó.
    env["HYPERFRAMES_RENDER_DETACHED"] = "1"
    return subprocess.run(cmd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


# HyperFrames 0.8.75 ghi pageerror ra stderr rồi vẫn thoát 0 khi root có data-duration > 0
# (timeline không được đăng ký, video đứng ở khung mở). Hai mốc này là lỗi JS của chính lần render.
_RENDER_JS_MARKS = ("[Browser:PAGEERROR]", "[HyperFrames] composition script error:")


def render_js_errors(stdout: str, stderr: str) -> list[str]:
    """Lỗi JavaScript mà chính lệnh `hyperframes render` đã in. Không nhìn cảnh báo font hay tài nguyên."""
    found, seen = [], set()
    for line in f"{stdout or ''}\n{stderr or ''}".splitlines():
        if not any(mark in line for mark in _RENDER_JS_MARKS):
            continue
        text = line.strip()
        if text and text not in seen:
            seen.add(text)
            found.append(text)
    return found


MIN_IMG_LUMA = 50   # độ sáng xám trung bình tối thiểu (0-255) của ảnh Short


def dark_image_errors(slug: str, spec: dict, assets_dir: Path | None = None) -> list[str]:
    """Ảnh quá tối (mean grayscale < MIN_IMG_LUMA): local: đo file gốc, ảnh Commons/NASA đo bản cache (chưa tải thì bỏ qua)."""
    from PIL import Image, ImageStat
    adir = assets_dir if assets_dir is not None else HF / "assets" / "cases" / slug
    out = []
    for key, file in (spec.get("imgs") or {}).items():
        if file.startswith("local:"):
            path = ROOT / file[6:]
        else:
            path = adir / f"{key}.jpg"
        if not path.exists():
            print(f"CẢNH BÁO {slug}: ảnh {key} chưa có để đo độ sáng ({file})", flush=True)
            continue
        with Image.open(path) as im:
            if im.mode in ("RGBA", "LA", "P"):   # đo đúng như lúc dựng (nền như fetch_local)
                bg = Image.new("RGB", im.size, (10, 20, 38)); im = im.convert("RGBA"); bg.paste(im, mask=im.split()[-1]); im = bg
            luma = ImageStat.Stat(im.convert("L")).mean[0]
        if luma < MIN_IMG_LUMA:
            out.append(f"ảnh {key} quá tối (độ sáng {luma:.0f} < {MIN_IMG_LUMA}): thay ảnh sáng hơn")
    return out


# ---------------- cổng 3 giây đầu (hook) ----------------
# CTR thumbnail 0,x-1,x% (09/11/2026): 3 giây đầu của Short phải có hình, chữ và lời đáng giữ người xem lại.
HOOK_MAX_WORDS = 9          # lời mở tối đa 9 từ
HOOK_TEXT_LATEST = 0.5      # chữ đầu tiên hiện chậm nhất 0,5 s
# Cảnh mở có hình/đồ hoạ sẵn. Cảnh chỉ có chữ (kinetic, slam, question, quote, timeline, ledger, date, calendar,
# clock, table, source) chỉ qua khi có img/bg/vid/clip.
from script_lint import HOOK_VISUAL_TYPES, HOOK_VISUAL_KEYS
# Chữ nằm trên màn hình ở t=0: kicker + sub của spec (engine vẽ #kicker ở MỌI theme) hoặc trường chữ của cảnh mở.
HOOK_TEXT_KEYS = ("head", "title", "text", "label", "name", "desc", "date", "prefix", "suffix", "sub", "k", "tag",
                  "items", "rows", "bars", "to")
HOOK_TIME_KEYS = ("headAt", "dayAt", "labelAt", "signAt")
# "Từ khoá" của tiêu đề: mọi chữ từ 2 chữ cái trở lên của title, trừ stop word dưới đây (không phân biệt hoa/thường).
HOOK_STOP = {"và", "của", "là", "có", "không", "cho", "với", "một", "những", "các", "này", "đó", "khi", "đã", "sẽ",
             "được", "bị", "trong", "ngoài", "trên", "dưới", "từ", "tới", "đến", "như", "nhưng", "hay", "hoặc",
             "để", "mà", "thì", "vì", "nên", "cũng", "vẫn", "rất", "quá", "nữa", "lại", "ra", "vào", "về", "sau",
             "trước", "còn", "ai", "gì", "sao", "nào", "the", "of", "and", "to", "in", "on", "for", "vụ", "án",
             "chuyện", "cách"}
HOOK_NUMBER_WORDS = {"không", "một", "hai", "ba", "bốn", "tư", "năm", "sáu", "bảy", "tám", "chín", "mười", "mươi",
                     "mốt", "lăm", "trăm", "nghìn", "ngàn", "triệu", "tỷ", "tỉ", "phẩy", "rưỡi"}


def _hook_title_keywords(title: str) -> set[str]:
    out = set()
    for tok in re.findall(r"[^\W_]+", unicodedata.normalize("NFC", title or "").lower()):
        if len(tok) >= 2 and tok not in HOOK_STOP:
            out.add(norm(tok))
    return out


def _hook_first_text_time(scene: dict, A) -> float:
    """Mốc chữ đầu tiên của cảnh mở: mốc ghi trong spec (headAt, dayAt, items/rows[].at...), mặc định 0."""
    times = []
    for key in HOOK_TIME_KEYS:
        if scene.get(key) is not None:
            times.append(A(scene[key]))
    for key in ("items", "rows", "bars"):
        for it in scene.get(key) or []:
            if isinstance(it, dict) and it.get("at") is not None:
                times.append(A(it["at"]))
    return min(times) if times else 0.0


def hook_errors(spec: dict, assets_dir: Path | None = None, slug: str = "") -> list[str]:
    """Cổng 3 giây đầu của Short: hình, độ sáng, lời mở, chữ trên màn hình, mốc thời gian."""
    out = []
    scenes = spec.get("scenes") or []
    if not scenes:
        return ["cảnh mở: spec không có cảnh nào"]
    s0 = scenes[0]
    ty = s0.get("type", "")
    visual = ty in HOOK_VISUAL_TYPES or any(s0.get(k) for k in HOOK_VISUAL_KEYS)
    if not visual:
        out.append(f"cảnh mở ({ty}) chỉ có chữ trên nền trống: dùng ảnh/clip/photo/split/counter hoặc thêm img/bg/vid")
    # (b) ảnh cảnh mở quá tối: chỉ đo ảnh mà cảnh mở dùng
    keys = [s0.get("img")] + [v.get("img") for v in (s0.get("a"), s0.get("b"), s0.get("mug")) if isinstance(v, dict)]
    keys += [v for v in (s0.get("a"), s0.get("b")) if isinstance(v, str)]
    imgs = {k: v for k, v in (spec.get("imgs") or {}).items() if k in keys}
    if imgs:
        out += ["cảnh mở: " + e for e in dark_image_errors(slug or spec.get("slug", ""), {"imgs": imgs}, assets_dir)]
    # (c) lời mở
    lines_txt = spec.get("lines") or []
    toks = (lines_txt[0] if lines_txt else "").split()
    if len(toks) > HOOK_MAX_WORDS and int(spec.get("rules") or 0) < 3:
        out.append(f"lời mở dài {len(toks)} từ (> {HOOK_MAX_WORDS}): rút gọn để vào thẳng điều gây tò mò")
    has_number = any(re.search(r"\d", t) or t.lower().strip(".,!?…\"“”:;") in HOOK_NUMBER_WORDS for t in toks)
    has_keyword = bool({norm(t) for t in toks} & _hook_title_keywords(spec.get("title", "")))
    if toks and not (has_number or has_keyword):
        out.append("lời mở không có con số hay từ khoá của tiêu đề: nói số hoặc tên chính ngay câu đầu")
    # (d) chữ trên màn hình ở t=0
    on_screen = bool(str(spec.get("kicker") or "").strip() or str(spec.get("sub") or "").strip())
    on_screen = on_screen or any(s0.get(k) not in (None, "", [], {}) for k in HOOK_TEXT_KEYS)
    if not on_screen:
        out.append("cảnh mở không có chữ hook trên màn hình (kicker/sub/head/text/label)")
    # (e) mốc thời gian của cảnh mở
    if lines_txt:
        lines, _ = estimated_word_lines(lines_txt, spec.get("say"))
        A = Anchors(lines)
        try:
            if s0.get("at") is not None and A(s0["at"]) > 0.0:
                out.append(f"cảnh mở bắt đầu lúc {A(s0['at']):.2f}s: phải bắt đầu ở 0,0s")
            t_text = _hook_first_text_time(s0, A)
            if t_text > HOOK_TEXT_LATEST:
                out.append(f"chữ đầu của cảnh mở hiện lúc {t_text:.2f}s (> {HOOK_TEXT_LATEST}s)")
        except (ValueError, IndexError, KeyError):
            pass   # mốc sai đã bị plan() bắt
    return out


def retention_hook_lint(spec: dict, slug: str, root: Path | None = None) -> tuple[list[str], list[str]]:
    """GH-337: lỗi cấu trúc; người duyệt kiểm ý nghĩa và khung thật."""
    root = Path(root) if root is not None else ROOT
    registry = root / "data" / "long" / "_legacy_topics.json"
    if registry.exists() and slug in json.loads(registry.read_text(encoding="utf-8")):
        return [], []
    # Short không nằm trong _legacy_topics.json (sổ đó của Long): luật hook chỉ áp cho spec đời mới `rules` >= 3,
    # để các spec Short đã viết/đang xếp hàng (rules 2) không bị chặn hồi tố (Lead, 13/11/2026).
    if int(spec.get("rules") or 0) < 3:
        return [], ["hooks: spec rules < 3, chưa áp luật hook #337"]
    lines = spec.get("lines") or []
    notes = []
    if lines and len(lines[0].split()) > HOOK_MAX_WORDS:
        notes.append(f"lời mở dài {len(lines[0].split())} từ (> {HOOK_MAX_WORDS})")
    hooks = spec.get("hooks")
    if not isinstance(hooks, list) or len(hooks) != 2 or any(not isinstance(h, str) or not h.strip() for h in hooks):
        return ["hooks: cần đúng 2 phương án văn bản không rỗng"], notes
    errors = [f"hooks: phương án {i} quá 9 chữ" for i, h in enumerate(hooks, 1) if len(h.split()) > 9]
    notes += ["hooks: người duyệt kiểm ít nhất một phương án có người và xung đột hoặc tiền và hệ quả",
             "khung 0: người duyệt kiểm chữ tối đa 5 từ, cùng ý hook đã chọn trên khung hình thật"]
    return errors, notes


def preflight(slug: str, allow_hook: bool = False) -> tuple[list[str], dict]:
    """Chạy cổng trước render không TTS, không tải media và không ghi output."""
    spec = json.loads((SPECS / f"{slug}.json").read_text(encoding="utf-8"))
    errors = required_key_errors(spec)   # title/kicker/lines/scenes: build() đọc thẳng spec[...] -> KeyError sau TTS
    if not isinstance(spec.get("lines"), list) or not spec["lines"]:
        return errors, {"words": 0, "duration": 0.0}   # không có lời thì các cổng sau không chạy được
    errors += spec_preflight_errors(slug, spec) + static_asset_errors(spec)   # file/tên chỉ gặp sau TTS: chỉ --preflight (CI không có output/music)
    hook_bad, hook_notes = retention_hook_lint(spec, slug)
    errors += hook_bad
    for note in hook_notes:
        print(f"CẢNH BÁO {slug}: {note}", flush=True)
    errors += dark_image_errors(slug, spec)
    if not allow_hook:
        errors += hook_errors(spec, slug=slug)
        import script_lint
        short_errors, short_warns = script_lint.short_retention(spec)
        for warning in short_warns:
            print(f"CẢNH BÁO {slug}: {warning}", flush=True)
        errors += short_errors
    spec = prepare_pd(spec)
    lines, dur = estimated_word_lines(spec["lines"], spec.get("say"))
    if not 25 <= dur <= 40:
        errors.append(f"thời lượng ước lượng {dur:.1f}s ngoài 25-40s (3,3 từ/giây)")
    from long.studio_lint import year_counter_issues
    errors += year_counter_issues(spec.get("scenes"))
    # Mốc đo thật của lần dựng trước (nếu còn khớp lời) chính xác hơn 3,3 từ/giây cho anchor/plan/sfx; cổng 25-40 s ở trên giữ nguyên trên ước lượng.
    plan_lines, plan_dur = cached_word_lines(slug, spec["lines"]) or (lines, dur)
    anchors = anchor_errors(spec, plan_lines)   # chạy cả khi schema lỗi: một lượt preflight báo hết
    errors += anchors
    try:
        # Không đưa cảnh sai schema/mốc vào plan: tránh KeyError che thông báo preflight.
        if spec.get("scenes") and not scene_schema_errors(spec) and not anchors and not crash_class_errors(spec):
            errors += sfx_plan_errors(spec, plan(spec, plan_lines, plan_dur), plan_dur)
    except (ValueError, SystemExit) as exc:
        errors.append(str(exc))
    except Exception as exc:  # noqa: BLE001 -- plan() sập vì dữ liệu spec: báo thành dòng LỖI, không để traceback
        errors.append(f"plan() sẽ sập: {type(exc).__name__}: {exc}")
    return errors, {"words": sum(len(line.split()) for line in spec["lines"]), "duration": dur}


def build(slug: str, render: bool = True, draft: bool = False) -> Path:
    spec = json.loads((SPECS / f"{slug}.json").read_text(encoding="utf-8"))
    hook_bad, hook_notes = retention_hook_lint(spec, slug)
    if hook_bad:
        raise SystemExit(f"{slug}: " + "; ".join(hook_bad))
    for note in hook_notes:
        print(f"CẢNH BÁO {slug}: {note}", flush=True)
    od = OUT / slug
    od.mkdir(parents=True, exist_ok=True)
    bangtra = spec.get("profile") == "bang-tra"      # 22/10/2026: bảng tra dừng hình 10–15 s (A/B từ AI Learning) -- lời đọc ngắn
    errs = spec_preflight_errors(slug, spec)
    if errs:
        raise SystemExit(f"{slug}: " + " | ".join(errs))
    spec = prepare_pd(spec)          # #441: gỡ {pd} khỏi lời đọc, giữ chỉ số câu cho chip PHỎNG DỰNG
    lines_txt = spec["lines"]
    # retro 15/10/2026: counter hiện năm "2007" thành "2.007" (dấu phân cách nghìn) -> năm dùng slam/kinetic/timeline.
    # 15/10/2026: counter hiện năm "2007" thành "2.007"; Short Turing (dựng trước luật) đếm 1950 -> 2000 hiện "1.996".
    # 26/10/2026: mọi theme khai "year" cho counter 1000-2100; "year": true thì engine không chấm nghìn (casefile/casewide.js).
    from long.studio_lint import year_counter_issues
    _yr = year_counter_issues(spec.get("scenes"))
    if _yr:
        raise SystemExit(f"{slug}: " + "; ".join(_yr))
    th = themes.theme(spec)
    if spec.get("theme") == "bud":   # BUD: luật đa dạng (format/hook/cảnh mở/nhạc/giọng) -- bud_variety.py
        import bud_variety
        spec = bud_variety.apply(slug, spec)
    _gap = spec.get("gap", th.get("gap", 0.0))
    if spec.get("beats"):   # beats [{after:i, s, sfx?}] -> nghỉ thở thật trong voice.wav (tts.pauses = gap + s)
        spec["tts"] = dict(spec.get("tts") or {})
        spec["tts"]["pauses"] = {str(b["after"]): round(_gap + float(b["s"]), 3) for b in spec["beats"]}
    t = speak(lines_txt, od / "voice.wav", od / "timing.json", voice=spec.get("voice", th["voice"]),
              gap=_gap, say=spec.get("say"), tts=spec.get("tts"))
    if spec.get("beats") or spec.get("end_sfx"):   # chuông/cồng đặt theo mốc giọng đo thật
        amb = spec.get("ambience") or {}
        amb = {"bed": amb} if isinstance(amb, str) else dict(amb)
        hits = [h for h in amb.get("hits") or [] if not h.get("auto")]
        for b in spec.get("beats") or []:
            if b.get("sfx"):
                hits.append({"at": round(t["segments"][b["after"]]["end"] + 0.25, 2), "kind": b["sfx"], "gain": b.get("gain", 0.8), "auto": True})
        if spec.get("end_sfx"):
            hits.append({"at": round(t["segments"][-1]["end"] + 0.15, 2), "kind": spec["end_sfx"], "gain": 0.6, "auto": True})
        amb["hits"] = hits
        spec["ambience"] = amb
    lines = word_lines(t, od / "voice.wav", spec.get("say"))
    dur = round(t["duration"] + float(spec.get("tail", 3.2 if bangtra else 0.6)), 2)   # 0.6s thở cuối cho vòng lặp; bảng tra: giữ khung cuối để dừng hình
    adir = HF / "assets" / "cases" / slug
    imgs, credits = {}, []
    for key, file in spec.get("imgs", {}).items():
        wh = fetch_img(file, adir / f"{key}.jpg", th.get("img_license", "pd"))
        imgs[key] = {"src": f"assets/cases/{slug}/{key}.jpg", **wh}
        meta = adir / f"{key}.json"
        if meta.exists():
            cr = json.loads(meta.read_text(encoding="utf-8"))["credit"]
            if cr:      # ảnh của chính kênh (local:, vd. logo) không cần ghi công
                credits.append({"kind": "image", "text": cr})
        elif th.get("img_license", "pd") != "pd":
            # ảnh tải trước khi có ghi công: CC BY mà thiếu dòng ghi công là vi phạm giấy phép -> tải lại cho có
            raise SystemExit(f"{slug}: ảnh {key} thiếu {meta.name} (ghi công) -- xoá {key}.jpg rồi dựng lại")
    for key, file in (spec.get("cuts") or {}).items():   # #733: PNG cắt rời (alpha) cho cảnh escape; không có spec.cuts thì không chạm gì
        src = ROOT / file[6:] if file.startswith("local:") else None
        if src is None or not src.is_file() or key not in imgs:
            raise SystemExit(f"{slug}: cuts.{key} cần 'local:<png>' có thật và khoá ảnh {key} trong imgs")
        dst = adir / f"{key}_cut.png"
        adir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        imgs[key]["cut"] = f"assets/cases/{slug}/{key}_cut.png"
    geo = None
    if spec.get("map"):
        hf_geo.BOX = (70, 330, 1010, 1330)
        mp = spec["map"]
        geo = hf_geo.bake({"countries": mp["countries"], "context": mp.get("context", []), "labels": mp.get("labels", {}),
                           "bbox": mp["bbox"], "pins": mp["pins"]})["_geo"]
    if spec.get("theme") == "bud":   # lint kịch bản (14/10/2026): 10 luật hook/vòng mở/móc lại/CTA/nhịp/TTS/lặp/nguồn -- v2 = lỗi
        import script_lint
        lerr, lwarn = script_lint.lint(slug, spec, lines, dur)
        for x in lwarn + ([] if spec.get("v2") else lerr):
            print(f"  ! script_lint: {x}", flush=True)
        if lerr and spec.get("v2"):
            raise SystemExit(f"{slug}: kịch bản chưa đạt script_lint -> " + " | ".join(lerr))
    loop_main = None
    if spec.get("theme") == "bud" and spec.get("loop"):   # BUD v2: khung cuối quay về móc (studio loop) -> xem lại liền mạch
        loop_main, dur = dur, round(dur + 0.5, 2)
    scenes = plan(spec, lines, dur)
    if loop_main is not None:
        s0 = scenes[0]
        if s0["type"] != "kinetic" or not s0.get("clip"):
            raise SystemExit(f"{slug}: loop cần cảnh 0 là kinetic có clip")
        scenes[-1]["t1"] = loop_main
        lp = json.loads(json.dumps(s0)); lp.update({"t0": loop_main, "t1": dur, "loop": True, "tr": "cut"})
        for q in lp["items"]:
            q["at"] = round(loop_main + 0.02, 3); q["fx"] = "hold"
        scenes.append(lp)
    if th["sound"] == "music":
        explicit_music, default_music = themes.available_music(spec, th)
        if not explicit_music and not default_music:
            raise SystemExit(f"không có file nhạc nền hợp mood trong {themes.MUSIC_DIR} -- kiểm tra trước khi render")
    look_cls, look = "", None
    if spec.get("mix"):   # thư viện look: mỗi Short một cách trình bày, xoay theo sổ (motion/stier/looks.py)
        import looks
        lname, look, lwarn = looks.resolve(spec, slug, spec["theme"].upper(), " ".join(scene_mode(r) for r in scenes))
        look_cls = f" look-{lname}"
        print(f"  look: {lname}", flush=True)
        for w in lwarn:
            print(f"  ! WARNING đa dạng: {w}", flush=True)
        # ảnh tràn khung mà lệch tỉ lệ nhiều -> ảnh in (hiện trọn hình) thay vì cắt mất chủ thể (motion/mediafit.py)
        import mediafit
        for s in scenes:
            if s["type"] == "photo" and s.get("mode", "full") == "full" and s.get("fit") != "cover":
                m = imgs[s["img"]]
                loss = mediafit.crop_loss(m["w"], m["h"], 1080, 1540)
                if loss > mediafit.MAX_LOSS_IMG:
                    s["mode"] = "print"
                    s["tone"] = s.get("tone", "color")
                    if s.get("label"):
                        s["label"].setdefault("y", 1290)
                    print(f"  mediafit: ảnh {s['img']} {m['w']}x{m['h']} tràn khung dọc sẽ cắt mất {loss:.0%} -> chuyển sang ảnh in", flush=True)
    cinfo = {}
    for s in scenes:
        if not s.get("clip"):
            continue
        slot = None
        if look is not None:
            wname = look.get("win", "top") if s.get("win") else None
            slot = {"name": f"win-{wname}", "box": looks.WIN[wname]} if wname else {"name": "full", "box": (0, 0, 1080, 1920)}
        s["ckey"] = s["clip"] + ("|" + slot["name"] if slot else "")
        if s["ckey"] not in cinfo:
            cinfo[s["ckey"]] = clips.ensure(s["clip"], ffmpeg=os.path.join(FF, "ffmpeg"), slot=slot,
                                         **({"credit_text": s["credit"]} if s.get("credit") else {}))
            if not any(c["text"] == cinfo[s["ckey"]]["credit"] for c in credits):
                credits.append({"kind": "clip", "text": cinfo[s["ckey"]]["credit"]})
    vtags, scenes = clips.video_tags(scenes, cinfo, dur)
    if loop_main is not None and vtags and scenes[-1].get("loop"):   # loop: clip móc vào ĐÚNG lúc cảnh loop (không sớm 0,2 s đè lên CTA)
        vtags[-1] = re.sub(r'data-start="[0-9.]+" data-duration="[0-9.]+"', f'data-start="{loop_main:.3f}" data-duration="{dur - loop_main:.3f}"', vtags[-1], count=1)
    for cr in sfx.ambience_credits(spec.get("ambience")):   # nen mua/nuoc/chuong CC0
        credits.append({"kind": "sound", "text": cr})
    (od / "credits.json").write_text(json.dumps(credits, ensure_ascii=False, indent=1), encoding="utf-8")
    seed = sum(ord(c) * (i + 1) for i, c in enumerate(slug)) % 100000 + 7
    case = {"slug": slug, "dur": dur, "seed": seed, "accent": spec.get("accent", th["accent"]), "kicker": spec["kicker"],
            "sub": spec.get("sub", ""), "acc": spec.get("acc", []), "lines": lines, "imgs": imgs, "geo": geo, "scenes": scenes,
            "theme": th["js"], **({"mix": True} if spec.get("mix") else {}),
            **({"ambience": spec["ambience"]} if spec.get("ambience") else {})}
    if look is not None:
        case["look"] = look
    adir.mkdir(parents=True, exist_ok=True)
    (adir / "data.js").write_text("window.CASE = " + json.dumps(case, ensure_ascii=False) + ";\n", encoding="utf-8")
    comp = HF / "compositions" / "cases" / f"{slug}.html"
    comp.parent.mkdir(parents=True, exist_ok=True)
    comp.write_text(HTML.replace("{hfs}", hfs_tags(spec, scenes)).replace("{slug}", slug).replace("{dur}", str(dur)).replace("{title}", spec["title"])
                    .replace("{cls}", th["js"].get("cls", "") + look_cls + (" " + spec["cls"] if spec.get("cls") else "")).replace("{videos}", "\n".join(vtags))
                    # CSS riêng của theme (CK: theme-ck.css); theme không khai báo -> HTML y hệt cũ
                    .replace("{css}", (f'\n<link rel="stylesheet" href="assets/engine/{th["js"]["css"]}" />' if th["js"].get("css") else "")
                             + (f'\n<link rel="stylesheet" href="assets/engine/{spec["extra_css"]}" />' if spec.get("extra_css") else "")),
                    encoding="utf-8")
    sfx.build(case, od / "sfx.wav", drone=th["sound"] == "drone")
    if spec.get("theme") == "bud" and spec.get("v2"):
        check_gate(slug, comp, scenes, od, strict=True)
    elif render:   # GH-145: theme khác cũng phải qua cổng lỗi JS/asset trước khi tốn thời gian render
        check_gate(slug, comp, scenes, od, strict=True, runtime_only=True)
    if not render:
        return comp
    silent = od / ("draft.mp4" if draft else "silent.mp4")
    cmd = ["npx.cmd", "-y", "-p", "node@22", "-p", "hyperframes@0.8.75", "hyperframes", "render", ".", "-c",
           f"compositions/cases/{slug}.html", "-o", str(silent), "--fps", "30", "--quiet"]
    cmd += ["-q", "draft"] if draft else ["--crf", "19"]
    with render_lock(f"short {slug}"):   # một render một lúc trên cả máy (retro mục 9)
        r = run(cmd, cwd=HF)
    if r.returncode != 0 or not silent.exists():
        raise SystemExit(f"{slug}: render hỏng\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}")
    js_errors = render_js_errors(r.stdout, r.stderr)
    if js_errors:
        silent.unlink(missing_ok=True)
        raise SystemExit(f"{slug}: render có lỗi JavaScript\n" + "\n".join(js_errors[:8]))
    freeze_gate(slug, silent, scenes)
    final = od / ("draft_av.mp4" if draft else "final.mp4")
    fc = ("[1:a]aresample=48000,pan=stereo|c0=c0|c1=c0,apad,asplit=2[v][vk];[2:a]volume=0.5[s0];"
          "[s0][vk]sidechaincompress=threshold=0.05:ratio=4:attack=20:release=300[s];"
          "[v][s]amix=inputs=2:weights='1 1':normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11,"
          "aresample=192000,alimiter=limit=0.78:level=0,aresample=48000[a]")   # 26/10/2026: chặn đỉnh thật (như build_long)
    music = []
    if th["sound"] == "music":
        # spec ghi "music" (BUD: bud_variety chọn) -> dùng đúng bài đó; không ghi -> như cũ (lâu chưa dùng nhất)
        track = themes.select_music(spec, th, slug)
        quiet = [(s["t0"], s["t1"]) for s in scenes if s["type"] == "question"]
        # spec "music_gain" / "music_duck": nhạc nền nghe được hơn cho Short kiểu mới (12/10/2026: đo -40 LUFS sau khi nén,
        # thấp hơn giọng 20 dB -> gần như không nghe thấy trên loa điện thoại). Không ghi -> mặc định theme như cũ.
        fc = themes.music_filter(spec.get("music_gain", th["music_gain"]), quiet, spec.get("music_duck", 6), spec.get("sfx_gain", 0.5))
        moff = themes.track_offset(slug, track, t["duration"] + 2) if spec.get("mix") else 0
        music = (["-ss", str(moff)] if moff else []) + ["-i", str(themes.MUSIC_DIR / track)]
        (od / "music.json").write_text(json.dumps({"file": track, "credit": themes.music_credit(track), **({"offset": moff} if moff else {})},
                                                  ensure_ascii=False), encoding="utf-8")
    if th.get("voice_fx"):   # 23/10/2026: chỉ theme "case" (CL): lọc giọng trước khi trộn (chống "sẹt sẹt"); theme khác giữ giọng thô như cũ
        fc = fc.replace("[1:a]aresample=48000,", f"[1:a]aresample=48000,{th['voice_fx']},", 1)
    r = run([FF + r"\ffmpeg.exe", "-v", "error", "-y", "-i", str(silent), "-i", str(od / "voice.wav"), "-i", str(od / "sfx.wav"),
             *music, "-filter_complex", fc, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
             "-shortest", "-movflags", "+faststart", str(final)])
    if r.returncode != 0:
        raise SystemExit(f"{slug}: mux hỏng {r.stderr[-2000:]}")
    try:
        audio_gate(slug, spec, th, od, final)
    except SystemExit:
        raise
    except Exception as e:      # noqa: BLE001 — lỗi công cụ đo: CL chặn (không biết giọng có sạch), kênh khác chỉ cảnh báo
        if spec.get("theme", "case") == "case":
            raise
        print(f"  ! WARNING audio_lint không chạy được: {e}", flush=True)
    if spec.get("grade"):   # 20/10/2026: chỉnh màu theo đoạn + hạt phim + vignette + light leak (re-encode hình)
        final = grade(final, spec["grade"], scenes, t, dur)
    if int(spec.get("rules") or 0) >= 3:
        from motion import first_frames
        try:
            frame_errors = first_frames.problems(final, [0.3, 1.0, 2.0])
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            raise SystemExit(f"LỖI khung đầu: không đo được: {exc}") from exc
        if frame_errors:
            raise SystemExit("LỖI khung đầu: " + "; ".join(frame_errors))
    for m in qa_short(final):
        print(f"  {m}", flush=True)
    return final


FREEZE_NOISE = "-60dB"   # freezedetect: hai khung liên tiếp "như nhau" khi sai khác trung bình < 0,1% thang sáng
FREEZE_MIN_S = 0.5      # freezedetect chỉ báo đoạn ≥ 0,5 s
# Đứng hình ≥ 5 s (ngoài cảnh bảng tra) = lỗi. Hiệu chỉnh 05/11/2026 trên 284 silent.mp4 đã dựng: đoạn đứng lâu nhất của video hợp lệ là
# 3,13 s (ck-bang-de-danh-den-2030), kế đó 2,7 / 2,3 / 2,1 s -> 5 s chừa dư mà vẫn bắt timeline chết giữa chừng (đứng tới hết video).
FREEZE_MAX_S = 5.0
STILL_SCENE_TYPES = frozenset({"table"})   # bảng tra được đứng yên có chủ đích (profile bang-tra dừng hình 10-15 s): bỏ phần đứng hình nằm trong cảnh này


def freeze_runs(video: Path, ffmpeg: str | None = None, noise: str = FREEZE_NOISE, min_s: float = FREEZE_MIN_S) -> list[tuple[float, float]]:
    """Các đoạn (đầu, cuối) giây mà MỌI điểm ảnh gần như không đổi. Đoạn đứng hình tới hết video không có freeze_end -> lấy hết thời lượng."""
    ff = ffmpeg or os.path.join(FF, "ffmpeg")
    r = subprocess.run([ff, "-hide_banner", "-v", "info", "-i", str(video), "-vf", f"freezedetect=n={noise}:d={min_s}", "-an", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg freezedetect lỗi: {r.stderr[-300:]}")
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr)
    total = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else None
    runs, start = [], None
    for key, val in re.findall(r"lavfi\.freezedetect\.freeze_(start|end): ([0-9.]+)", r.stderr):
        if key == "start":
            start = float(val)
        elif start is not None:
            runs.append((start, float(val))); start = None
    if start is not None:
        if total is None:
            raise RuntimeError("không đọc được thời lượng để chốt đoạn đứng hình cuối video")
        runs.append((start, total))
    return runs


def freeze_findings(runs: list[tuple[float, float]], scenes: list[dict], limit: float = FREEZE_MAX_S) -> list[str]:
    """Đoạn đứng hình ≥ limit giây, sau khi trừ phần nằm trong cảnh tĩnh hợp lệ (table). Mỗi dòng nêu giây và cảnh trùng."""
    still = [(float(sc["t0"]), float(sc["t1"])) for sc in scenes if sc.get("type") in STILL_SCENE_TYPES]
    out = []
    for a, b in runs:
        pieces = [(a, b)]
        for s0, s1 in still:
            pieces = [q for x, y in pieces for q in ((x, min(y, s0)), (max(x, s1), y)) if q[1] > q[0]]
        for x, y in pieces:
            if y - x >= limit:
                hit = [f"cảnh {i} ({sc.get('type')})" for i, sc in enumerate(scenes) if float(sc["t0"]) < y and float(sc["t1"]) > x]
                out.append(f"đứng hình {x:.1f}-{y:.1f}s ({y - x:.1f}s ≥ {limit:g}s), trùng " + (", ".join(hit) or "ngoài mọi cảnh"))
    return out


def freeze_gate(slug: str, video: Path, scenes: list[dict], limit: float = FREEZE_MAX_S, ffmpeg: str | None = None) -> None:
    """GH-145: `hyperframes render` thoát 0 dù video đứng hình (timeline không đăng ký, trang chết giữa chừng). Có đoạn đứng hình quá ngưỡng ->
    xoá video và chặn (fail closed). Không đo được -> cũng chặn: không biết có đứng hình hay không."""
    try:
        bad = freeze_findings(freeze_runs(video, ffmpeg), scenes, limit)
    except (RuntimeError, OSError) as exc:
        video.unlink(missing_ok=True)
        raise SystemExit(f"{slug}: không kiểm được đứng hình ({exc}); đã xoá {video.name}") from exc
    if bad:
        video.unlink(missing_ok=True)
        raise SystemExit(f"{slug}: video " + "; ".join(bad) + f"; đã xoá {video.name}")


LEAD_MIN_HOURS = 3.0


def pop_slot(argv: list[str]) -> tuple[list[str], str | None]:
    """Tách `--slot VALUE` hoặc `--slot=VALUE` khỏi argv. Thiếu giá trị hoặc giá trị rỗng/giống cờ khác -> SystemExit (không lờ im lặng)."""
    out, slot, i = [], None, 0
    while i < len(argv):
        a = argv[i]
        if a == "--slot" or a.startswith("--slot="):
            if slot is not None:
                raise SystemExit("--slot khai báo hai lần")
            if a == "--slot":
                i += 1
                val = argv[i] if i < len(argv) else ""
            else:
                val = a[len("--slot="):]
            if not val.strip() or val.startswith("--"):
                raise SystemExit("--slot cần giá trị giờ hẹn ISO, ví dụ --slot 2026-11-06T19:00+07:00")
            slot = val
        else:
            out.append(a)
        i += 1
    return out, slot


def lead_time_warning(slot: str, now: datetime.datetime | None = None, min_hours: float = LEAD_MIN_HOURS) -> str | None:
    """`--slot <giờ hẹn ISO>`: cảnh báo (không chặn) khi từ lúc dựng tới giờ hẹn < min_hours (retro 04/11: dựng sát giờ hẹn, hết thời gian soát).
    Giờ không có múi giờ hiểu là giờ máy."""
    try:
        at = datetime.datetime.fromisoformat(slot.strip().replace("Z", "+00:00"))
    except ValueError:
        raise SystemExit(f"--slot không đọc được ({slot!r}); dùng ISO, ví dụ 2026-11-06T19:00+07:00")
    now = now or datetime.datetime.now().astimezone()
    if at.tzinfo is None:
        at = at.astimezone()
    hours = (at - now).total_seconds() / 3600
    if hours < min_hours:
        return f"! WARNING lead time {hours:.1f} giờ tới giờ hẹn {slot} (< {min_hours:g} giờ): không đủ thời gian soát và đăng"
    return None


def audio_gate(slug: str, spec: dict, th: dict, od: Path, final: Path) -> None:
    """23/10/2026: lint âm thanh (motion/long/audio_lint.py, docs/pm/2026-10-22-cl-am-thanh-set-set.md S4) ngay sau khi trộn:
    xung buzz của giọng ĐÃ LỌC, true peak thành phẩm, chỗ "tách" trong sfx. Theme "case" (CL) vượt ngưỡng -> xoá final + chặn;
    theme khác chỉ cảnh báo."""
    if str(ROOT / "motion" / "long") not in sys.path:
        sys.path.append(str(ROOT / "motion" / "long"))   # append: không che module trùng tên của stier
    import audio_lint as AL
    ff = FF + r"\ffmpeg.exe"
    block = spec.get("theme", "case") == "case"
    verr, warn, vm = AL.check_voices([("voice", od / "voice.wav")], th.get("voice_fx"), ff)
    ferr, fm = AL.check_final(final, ff)
    j = AL.n_jumps(AL.load(od / "sfx.wav"))
    if j:
        warn.append(f"sfx.wav có {j} chỗ nhảy từ lặng (tiếng tách)")
    b = vm["voice"]
    print(f"  audio_lint: giọng HF nổi {b['prom']} dB · kurtosis {b['kurt']} · crest>6 {b['crest6']} % · TP {fm['tp']} dBTP", flush=True)
    if (verr or ferr) and block:
        final.unlink(missing_ok=True)
    AL.report(slug, verr + ferr, warn, block)


GRADES = {"amber": "colortemperature=temperature=4200:mix=0.55,eq=saturation=0.92:gamma=0.98",
          "blue": "colortemperature=temperature=9500:mix=0.6,eq=saturation=0.72",
          "gold": "colortemperature=temperature=3500:mix=0.6,eq=contrast=1.04"}

def grade(final: Path, g: dict, scenes: list[dict], t: dict, dur: float) -> Path:
    """g = {"arc": [[câu bắt đầu, "amber"|"blue"|"gold"], ...], "grain": 7, "leak": ["amber","gold"]}. Mốc theo câu (giọng đo thật)."""
    seg = t["segments"]
    arc = [(seg[i]["start"] - 0.2 if i else 0.0, name) for i, name in g["arc"]]
    ws = [(a, arc[k + 1][0] if k + 1 < len(arc) else dur + 1, n) for k, (a, n) in enumerate(arc)]
    chain = []
    for a, b, n in ws:
        for f in GRADES[n].split(","):
            chain.append(f"{f}:enable='between(t,{a:.2f},{b:.2f})'")
    leak = " + ".join(f"between(t,{a:.2f},{b:.2f})" for a, b, n in ws if n in g.get("leak", []))
    fc = (f"[0:v]{','.join(chain)},vignette=angle=PI/4.5,noise=alls={g.get('grain', 7)}:allf=t+u[g];"
          f"gradients=s=1080x1920:c0=0xff9a4a:c1=0x000000:x0=980:y0=60:x1=420:y1=900:nb_colors=2:speed=0.012:r=30:d={dur + 1:.2f}[lk];"
          f"[g][lk]blend=all_mode=screen:all_opacity={g.get('leak_opacity', 0.16)}" + (f":enable='{leak}'" if leak else ":enable=0") + ",format=yuv420p[v]")
    out = final.with_name(final.stem + "_graded.mp4")
    r = run([FF + r"\ffmpeg.exe", "-v", "error", "-y", "-i", str(final), "-filter_complex", fc, "-map", "[v]", "-map", "0:a",
             "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-c:a", "copy", "-movflags", "+faststart", "-shortest", str(out)])
    if r.returncode != 0:
        raise SystemExit(f"grade hỏng {r.stderr[-1500:]}")
    return out


RENDER_LINT_CODES = {"missing_local_asset"}   # lint mà renderer chỉ "lặng lẽ bỏ qua" (xem thông điệp của hyperframes check)


def check_gate(slug: str, comp: Path, scenes: list[dict], od: Path, strict: bool = True, runtime_only: bool = False) -> dict:
    """BUD v2 (Shorts Studio port): `hyperframes check` (runtime JS / layout / contrast WCAG AA) ở giữa mỗi cảnh, TRƯỚC render.
    check chỉ nhận thư mục dự án -> dựng thư mục tạm od/check (index.html + junction assets -> motion/hf/assets).
    runtime_only (GH-145, mọi theme): chỉ tính lỗi JS của trang (page_error, console_error, promise bị từ chối) và asset cục bộ
    thiếu (lint missing_local_asset). Renderer `hyperframes render` KHÔNG thoát khác 0 khi trang ném lỗi, nên đây là cổng thay thế."""
    cd = od / "check"
    cd.mkdir(parents=True, exist_ok=True)
    html = comp.read_text(encoding="utf-8")
    # khai báo __timelines nội tuyến (StaticGuard chỉ quét HTML) + cờ __HF_CHECK (engine thay <video> bằng khung giữ chỗ)
    (cd / "index.html").write_text(html.replace("</head>", "<script>window.__HF_CHECK = 1; window.__timelines = window.__timelines || {};</script>\n</head>", 1), encoding="utf-8")
    shutil.copy(HF / "hyperframes.json", cd / "hyperframes.json")
    # trình kiểm chạy script ngoài trước khi có DOM -> nhúng nội tuyến engine (chỉ trong bản sao kiểm)
    for nm in re.findall(r'<script src="assets/engine/([^"]+\.js)"></script>', html):
        js = (HF / "assets/engine" / nm).read_text(encoding="utf-8")
        html = html.replace(f'<script src="assets/engine/{nm}"></script>', "<script>\n" + js + "\n</script>")
    (cd / "index.html").write_text(html.replace("</head>", "<script>window.__HF_CHECK = 1; window.__timelines = window.__timelines || {};</script>\n</head>", 1), encoding="utf-8")
    for rel in ["assets/engine", f"assets/cases/{slug}"]:   # check không theo junction -> chép thật (nhỏ)
        shutil.rmtree(cd / rel, ignore_errors=True); shutil.copytree(HF / rel, cd / rel)
    with open(cd / f"assets/cases/{slug}/data.js", "a", encoding="utf-8") as f:   # cờ đặt trong data.js (script nội tuyến bị trình kiểm sắp lại)
        f.write("\nwindow.__HF_CHECK = 1;\n")
    for m in set(re.findall(r'src="(assets/clips/[^"]+)"', html)):   # clip: hard link (cùng ổ, không tốn chỗ)
        dst = cd / m; dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            if not (HF / m).exists():
                raise SystemExit(f"{slug}: thiếu clip {m} (check cần bản sao clip trong motion/hf/assets/clips)")
            try:
                os.link(HF / m, dst)
            except OSError:
                try:
                    shutil.copy(HF / m, dst)
                except OSError as exc:
                    raise SystemExit(f"{slug}: không chép được clip {m}: {exc}") from exc
    mids = ",".join(f"{(s['t0'] + s['t1']) / 2:.2f}" for s in scenes)
    r = subprocess.run(["npx.cmd", "-y", "-p", "node@22", "-p", "hyperframes@0.8.75", "hyperframes", "check", ".", "--json", "--at", mids],
                       cwd=cd, timeout=900, capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        cj = json.loads(r.stdout[r.stdout.find("{"):])
    except Exception:      # noqa: BLE001
        raise SystemExit(f"{slug}: check không đọc được JSON\n{(r.stdout + r.stderr)[-1500:]}")
    (od / "check.json").write_text(json.dumps(cj, ensure_ascii=False, indent=1), encoding="utf-8")
    def errs(k):
        sec = cj.get(k) or {}
        return [f for f in sec.get("findings", []) if f.get("severity") == "error"]
    rep = {k: errs(k) for k in ("lint", "runtime", "layout", "contrast")}
    if runtime_only:
        rep = {"lint": [f for f in rep["lint"] if f.get("code") in RENDER_LINT_CODES], "runtime": rep["runtime"], "layout": [], "contrast": []}
    # dòng chữ xếp tầng trong cùng cảnh kinetic: .rw chừa .3em trên cho dấu chồng (margin âm) -> hộp chồng nhau có chủ đích, không phải lỗi đọc
    def _sc(sel):
        m = re.match(r"#stage > div:nth-of-type\((\d+)\)", sel or "")
        return int(m.group(1)) - 1 if m else None
    keep = []
    for f in rep["layout"]:
        a, c = _sc(f.get("selector")), _sc(f.get("containerSelector"))
        if f.get("code") == "content_overlap" and a is not None and a == c and a < len(scenes) and scenes[a]["type"] == "kinetic":
            print(f"  check: bỏ qua chồng dòng kinetic (cảnh {a}, {f.get('text')!r})", flush=True); continue
        keep.append(f); print(f"  check layout: {f.get('selector')} vs {f.get('containerSelector')} t={f.get('time')} {f.get('text')!r}", flush=True)
    rep["layout"] = keep
    if not (cj.get("layout") or {}).get("duration"):   # cổng này chỉ ghi nhận lỗi, `check` vẫn phải đọc được timeline
        rep["runtime"].append({"code": "no_timeline", "message": "trình kiểm không đọc được timeline (duration 0)"})
    print(f"  check: lint {len(rep['lint'])} · runtime {len(rep['runtime'])} · layout {len(rep['layout'])} · contrast {len(rep['contrast'])} lỗi (ok={cj.get('ok')})", flush=True)
    bad = [f"{k}: {f.get('code') or f.get('rule')} {str(f.get('message') or f.get('selector') or '')[:120]}" for k, v in rep.items() for f in v]
    if bad and strict:
        raise SystemExit(f"{slug}: check chưa đạt -> " + " | ".join(bad[:8]))
    return rep


def qa_short(final: Path, ffmpeg: str | None = None) -> list[str]:
    """QA tự động sau MỖI Short (retro 2 mục 12: trước đây PM soát tay): scripts/qa_blank.py trên bản dựng + contact sheet
    `<final>_sheet.jpg` cạnh file (20 khung, mỗi 2 giây). KHÔNG chặn — trả về các dòng để in; lỗi công cụ cũng chỉ là cảnh báo."""
    ff = ffmpeg or os.path.join(FF, "ffmpeg")
    out = []
    try:
        if str(ROOT / "scripts") not in sys.path:
            sys.path.insert(0, str(ROOT / "scripts"))
        import qa_blank
        runs = qa_blank.scan(final, 1.0, 4.0, ffmpeg=ff)
        out.append(f"QA {final.name}: {len(runs)} đoạn trống ≥ 1.0s" + ("" if not runs else " — WARNING, xem lại neo chữ:"))
        out += [f"  ! {qa_blank.fmt(s, e)}" for s, e in runs]
    except Exception as e:      # noqa: BLE001 — QA không được làm hỏng bản dựng
        out.append(f"! WARNING qa_blank không chạy được: {e}")
    sheet = final.with_name(final.stem + "_sheet.jpg")
    try:
        r = subprocess.run([ff, "-v", "error", "-y", "-i", str(final), "-vf", "fps=1/2,scale=216:-1,tile=10x2:padding=4",
                            "-frames:v", "1", str(sheet)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        out.append(f"contact sheet: {sheet}" if r.returncode == 0 and sheet.exists() else f"! WARNING contact sheet hỏng: {r.stderr[-300:]}")
    except OSError as e:
        out.append(f"! WARNING contact sheet không chạy được: {e}")
    return out


if __name__ == "__main__":
    from factory.console import utf8_console  # noqa: E402
    utf8_console()  # console Windows cp1252 không in được tiếng Việt (retro 2 mục 7)
    argv, slot = pop_slot(sys.argv[1:])
    if slot is not None:
        warn = lead_time_warning(slot)
        if warn:
            print(warn, flush=True)
    if "--root" in argv:   # chạy cổng trên spec + media của một checkout khác (chỉ đọc): --root <creator_v2>
        i = argv.index("--root")
        ROOT = Path(argv[i + 1]).resolve()
        HF, SPECS = ROOT / "motion" / "hf", ROOT / "data" / "stier" / "specs"
        del argv[i:i + 2]
    args = [a for a in argv if not a.startswith("--")]
    if "--preflight" in sys.argv:
        rc = 0
        for s in args:
            try:
                errors, info = preflight(s, allow_hook="--allow-hook" in sys.argv)
            except Exception as exc:  # noqa: BLE001 -- spec hỏng không được làm preflight in traceback
                errors, info = [f"preflight không chạy được: {type(exc).__name__}: {exc}"], {}
            if errors:
                rc = 1
                for error in errors:
                    print(f"LỖI {s}: {error}", flush=True)
            else:
                print(f"{s}: OK — {info['words']} từ, ước lượng {info['duration']:.1f}s", flush=True)
        sys.exit(rc)
    for s in args:
        t0 = time.time()
        p = build(s, render="--no-render" not in sys.argv, draft="--draft" in sys.argv)
        print(f"{s}: {p}  ({time.time() - t0:.0f}s)", flush=True)
