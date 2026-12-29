"""Cảnh NGOÀI repo (agent điều phối VSD viết): đọc file, soát mã, đóng băng bản sẽ chạy.

`scene.js` ngoài là mã KHÔNG tin cậy. Các lớp chắn, từ ngoài vào trong:
  1. lint ở đây: chỉ import bốn file của bộ vẽ, cấm mọi tên chạm mạng, DOM, bộ nhớ trình duyệt, sinh mã, đồng hồ;
  2. CSP do máy chủ gửi: không eval, không WebAssembly, không worker, không nguồn ngoài (capture.py);
  3. máy chủ cục bộ chỉ đưa ra đúng vài file, trình duyệt chặn mọi yêu cầu khác (capture.py, cdp.py);
  4. trình duyệt chạy với môi trường đã bỏ token, và có sandbox khi máy cho phép (cdp.py).
Lint chỉ để chặn sớm và báo rõ; lớp 2–4 mới là hàng rào thật.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

from tts_core import key as tts_key      # build.py đã đặt gốc repo vào sys.path

MAX_SCENE, MAX_SPEC = 120_000, 40_000
MAX_BANDO, MAX_BANDO_ALL = 2_000_000, 25_000_000             # ảnh nền bản đồ của Long: một ảnh, cả gói
IMPORTS = {f"../lib/{x}.js" for x in ("stage", "three3d", "viet3d", "viet2d", "bando")}
SPEC_KEYS = {"id", "lane", "style", "webgl", "lines", "tail", "sfx_open", "audio", "packaging", "loai", "tts_engine", "lang"}
AUDIO_KEYS = {"bgm", "cues", "hush"}
BANNED = ("fetch XMLHttpRequest WebSocket EventSource Worker SharedWorker importScripts eval Function constructor prototype __proto__ "
          "globalThis window location history opener self frames document navigator localStorage sessionStorage indexedDB caches cookie crypto WebAssembly "
          "SharedArrayBuffer Atomics postMessage BroadcastChannel RTCPeerConnection FileReader Blob URL setTimeout setInterval "
          "requestAnimationFrame queueMicrotask Date performance Reflect Proxy VSX fillText strokeText").split()


def read(p: Path, limit: int) -> str:
    """Chỉ nhận file thường, đủ nhỏ, UTF-8."""
    if p.is_symlink() or p.parent.is_symlink() or not p.is_file():
        raise ValueError(f"không thấy file {p.name}")
    if p.stat().st_size > limit:
        raise ValueError(f"{p.name} quá {limit // 1000} KB")
    return p.read_text(encoding="utf-8")


def scene_errors(js: str) -> list[str]:
    e = [f"cảnh dùng tên bị cấm: {w}" for w in BANNED if re.search(rf"(?<![\w$]){re.escape(w)}(?![\w$])", js)]
    if re.search(r"\\u|\\x[0-9a-fA-F]", js):
        e.append("cảnh có mã thoát \\u hoặc \\x: viết thẳng ký tự")
    if re.search(r"\bimport\s*[(.]", js):
        e.append("cấm import() và import.meta")
    if re.search(r"\b(?:top|parent|this)\s*\[", js):
        e.append("cấm top[...], parent[...], this[...]")
    if "Math.random" in js:
        e.append("cấm Math.random: dùng rng(seed) để mỗi lần vẽ ra y như nhau")
    code = re.sub(r"/\*.*?\*/|(?<![:\\])//[^\n]*", "", js, flags=re.S)
    if re.search(r"\bexport\b[^;'\"`=(]*\bfrom\b", code):
        e.append("cấm export ... from")
    froms = [m for _, m in re.findall(r"""^\s*import\s*(?:[^'"`;]*?\bfrom\s*)?(['"])([^'"]+)\1""", code, re.M)]
    e += [f"chỉ được import từ {', '.join(sorted(IMPORTS))}: {m}" for m in froms if m not in IMPORTS]
    if len(re.findall(r"\bimport\b", code)) != len(froms):      # kể cả import nấp sau dấu ; hay trong chữ
        e.append("mỗi import một dòng riêng, dạng: import { ... } from \"../lib/stage.js\"; và không dùng chữ import ở chỗ khác")
    if not re.search(r"export const fonts = \[[^\]]*\]", js):
        e.append('thiếu: export const fonts = ["Playfair Display"];')
    return e


def spec_shape(spec, rid: str) -> list[str]:
    if not isinstance(spec, dict):
        return ["spec.json phải là một đối tượng"]
    e = [f"spec có khoá lạ: {k}" for k in sorted(set(spec) - SPEC_KEYS)]
    try:
        tts_key.resolve(spec.get("tts_engine"))
    except (ValueError, TypeError) as exc:
        e.append(str(exc))
    if spec.get("id") != rid:
        e.append("id trong spec phải trùng tên thư mục")
    if spec.get("lane") not in ("vsd_su", "vsd_dia", "vsd_van"):
        e.append("lane phải là vsd_su, vsd_dia hoặc vsd_van")
    if not isinstance(spec.get("webgl"), bool):
        e.append("webgl phải là true/false")
    if not isinstance(spec.get("lines"), list) or not spec["lines"] or not all(isinstance(x, str) and x.strip() for x in spec["lines"]):
        e.append("lines phải là danh sách câu")
    if spec.get("loai", "explainer") not in ("explainer", "lap_vong", "chuong"):
        e.append("loai là explainer (bỏ trống cũng được) hoặc lap_vong")
    low = .2 if spec.get("loai") == "lap_vong" else .8       # bài lặp vòng: câu cuối nối gần như liền vào câu đầu
    if not isinstance(spec.get("tail", 1.6), (int, float)) or not low <= spec.get("tail", 1.6) <= 3:
        e.append(f"tail từ {low} tới 3 giây")
    lang = spec.get("lang", [])
    if not isinstance(lang, list) or not all(isinstance(x, list) and len(x) == 2 and type(x[0]) is int and type(x[1]) in (int, float) for x in lang):
        e.append("lang có dạng [[14, 2]]: nghỉ thêm 2 giây sau câu 14")
    audio = spec.get("audio")
    if not isinstance(audio, dict) or set(audio) - AUDIO_KEYS or not isinstance(audio.get("cues", []), list) \
            or not all(isinstance(c, dict) and set(c) <= {"at", "sfx", "gain"} and isinstance(c.get("gain", 1), (int, float)) for c in audio.get("cues", [])):
        e.append("audio chỉ gồm bgm, cues [{at, sfx, gain}], hush")
    if isinstance(audio, dict) and not (isinstance(audio.get("hush", []), list) and all(isinstance(x, list) and len(x) == 2 for x in audio.get("hush", []))):
        e.append('audio.hush có dạng [[[2, "từ đầu"], [3, "từ cuối"]]]')
    so = spec.get("sfx_open", [])
    if not isinstance(so, list) or not all(isinstance(x, list) and len(x) == 2 and isinstance(x[1], (int, float)) for x in so):
        e.append('sfx_open có dạng [["drum", 0.7]]')
    return e


def load(home: Path, rid: str) -> tuple[dict, str]:
    """(spec đã ép kênh vsd, mã cảnh). Ném ValueError kèm mọi lỗi hình dạng và lint."""
    d = Path(home) / rid
    try:
        spec, js = json.loads(read(d / "spec.json", MAX_SPEC)), read(d / "scene.js", MAX_SCENE)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"không đọc được: {exc}") from None
    bad = [*spec_shape(spec, rid), *scene_errors(js)]
    if bad:
        raise ValueError(" | ".join(bad))
    return {**spec, "channel": "vsd", "scene": rid}, js


def bando_files(home: Path) -> list[Path]:
    """Gói bản đồ của một Long: <home>/bando/bando.json và các ảnh JPEG ghi trong đó. Sai dạng hay quá cỡ thì ném ValueError."""
    d = Path(home) / "bando"
    so = json.loads(read(d / "bando.json", 400_000))
    try:
        ten = sorted({str(a["tep"]) for a in so["anh"].values()})
    except (AttributeError, KeyError, TypeError):
        raise ValueError("bando.json sai dạng: cần anh: {tên: {tep: ...}}") from None
    fs = [d / "bando.json"]
    for x in ten:
        f = d / x
        if not re.fullmatch(r"[a-z0-9_]{1,40}\.jpg", f.name) or f.parent != d or f.is_symlink() or not f.is_file() or f.stat().st_size > MAX_BANDO:
            raise ValueError(f"ảnh bản đồ hỏng tên, thiếu hoặc quá {MAX_BANDO // 1_000_000} MB: {x}")
        with f.open("rb") as h:
            if h.read(3) != b"\xff\xd8\xff":
                raise ValueError(f"ảnh bản đồ phải là JPEG: {f.name}")
        fs.append(f)
    if sum(f.stat().st_size for f in fs) > MAX_BANDO_ALL:
        raise ValueError(f"gói bản đồ quá {MAX_BANDO_ALL // 1_000_000} MB")
    return fs


def bando_key(home: Path) -> str:
    return hashlib.sha256(b"".join(f.name.encode() + f.read_bytes() for f in bando_files(home))).hexdigest()


def bando_copy(home: Path, job: Path, key: str) -> None:
    """Chép gói bản đồ vào job/bando để máy chủ cục bộ đưa ra. Bản chép phải đúng bản đã soát (key), không thì ném ValueError."""
    dst = Path(job) / "bando"
    shutil.rmtree(dst, ignore_errors=True)
    dst.mkdir(parents=True)
    for f in bando_files(home):
        shutil.copyfile(f, dst / f.name)
    if bando_key(job) != key:
        raise ValueError("gói bản đồ vừa bị đổi trong lúc chép, chạy lại")


def sha(home: Path, rid: str) -> dict:
    d = Path(home) / rid
    return {f: hashlib.sha256(read(d / f, n).encode()).hexdigest() for f, n in (("scene.js", MAX_SCENE), ("spec.json", MAX_SPEC))}


def freeze(home: Path, rid: str, dst: Path) -> dict:
    """Chép bản đang có sang chỗ agent không ghi được, để thứ được soát đúng là thứ được chạy. Trả mã băm."""
    d = Path(dst) / rid
    d.mkdir(parents=True, exist_ok=True)
    for f, n in (("scene.js", MAX_SCENE), ("spec.json", MAX_SPEC)):
        (d / f).write_text(read(Path(home) / rid / f, n), encoding="utf-8")
    return sha(dst, rid)
