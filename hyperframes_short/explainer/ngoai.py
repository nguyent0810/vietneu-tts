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
import os
import re
import shutil
import stat
from pathlib import Path

from tts_core import key as tts_key      # build.py đã đặt gốc repo vào sys.path

MAX_SCENE, MAX_SPEC = 120_000, 40_000
MAX_BANDO_SO, MAX_BANDO, MAX_BANDO_ALL = 400_000, 2_000_000, 25_000_000   # gói bản đồ của Long: bando.json, một ảnh, cả gói
IMPORTS = {f"../lib/{x}.js" for x in ("stage", "three3d", "viet3d", "viet2d", "bando")}
SPEC_KEYS = {"id", "lane", "style", "webgl", "lines", "tail", "sfx_open", "audio", "packaging", "loai", "tts_engine", "lang", "chu_hien"}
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


def chu_hien_errors(d) -> list[str]:
    """Bảng đổi chữ trên phụ đề: mỗi bên đúng một từ, không dấu câu ở hai đầu (dấu câu lấy theo lời)."""
    tu = lambda x: isinstance(x, str) and 0 < len(x) <= 24 and not re.search(r"\s", x) and x[0].isalnum() and x[-1].isalnum()  # noqa: E731
    return [] if isinstance(d, dict) and all(tu(k) and tu(v) for k, v in d.items()) else ['chu_hien có dạng {"Ca-tê": "Katê"}: mỗi bên đúng một từ, không kèm dấu câu']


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
    e += chu_hien_errors(spec.get("chu_hien", {}))
    audio = spec.get("audio")
    if not isinstance(audio, dict) or set(audio) - AUDIO_KEYS or not isinstance(audio.get("cues", []), list) \
            or not all(isinstance(c, dict) and set(c) <= {"at", "sfx", "gain", "tre"} and isinstance(c.get("gain", 1), (int, float))
                       and type(c.get("tre", 0)) in (int, float) and 0 <= c.get("tre", 0) <= 5 for c in audio.get("cues", [])):
        e.append("audio chỉ gồm bgm, cues [{at, sfx, gain, tre (trễ thêm 0–5 giây)}], hush")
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


def _doc(d: Path, ten: str, limit: int, dfd: int | None) -> bytes:
    """Đọc một lần, không theo liên kết, không quá limit byte: thứ được soát đúng là thứ được chép."""
    if dfd is None and (d / ten).is_symlink():
        raise ValueError(f"không nhận liên kết: {ten}")
    co = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(d / ten, co) if dfd is None else os.open(ten, co, dir_fd=dfd), "rb") as h:
        if not stat.S_ISREG(os.fstat(h.fileno()).st_mode):
            raise ValueError(f"không phải file thường: {ten}")
        b = h.read(limit + 1)
    if len(b) > limit:
        raise ValueError(f"{ten} quá {limit // 1000} KB")
    return b


def bando_doc(home: Path) -> dict[str, bytes]:
    """Gói bản đồ của một Long: <home>/bando/bando.json và các ảnh JPEG ghi trong đó. Sai dạng hay quá cỡ thì ném ValueError."""
    d, dfd = Path(home) / "bando", None
    try:
        if d.is_symlink():
            raise ValueError("không nhận liên kết: bando")
        if os.open in os.supports_dir_fd:                    # giữ đúng thư mục đã mở: tráo bando/ giữa chừng cũng không đi ra ngoài
            dfd = os.open(d, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        goi = {"bando.json": _doc(d, "bando.json", MAX_BANDO_SO, dfd)}
        so = json.loads(goi["bando.json"])
        try:
            ten = [a["tep"] for a in so["anh"].values()]
            so["nuoc"]["dat"], so["nuoc"]["dao"]
        except (AttributeError, KeyError, TypeError):
            raise ValueError("bando.json sai dạng: cần anh: {tên: {tep: ...}} và nuoc: {dat, dao}") from None
        for x in ten:
            if not isinstance(x, str) or not re.fullmatch(r"[a-z0-9_]{1,40}\.jpg", x):
                raise ValueError(f"tên ảnh bản đồ phải là a-z 0-9 _ và .jpg: {x}")
            if x not in goi:
                goi[x] = _doc(d, x, MAX_BANDO, dfd)
                if not goi[x].startswith(b"\xff\xd8\xff"):
                    raise ValueError(f"ảnh bản đồ phải là JPEG: {x}")
                if sum(map(len, goi.values())) > MAX_BANDO_ALL:
                    raise ValueError(f"gói bản đồ quá {MAX_BANDO_ALL // 1_000_000} MB")
    except OSError as exc:
        raise ValueError(f"không đọc được gói bản đồ: {type(exc).__name__} {Path(exc.filename or '').name}") from None
    finally:
        if dfd is not None:
            os.close(dfd)
    return goi


def bando_key(goi: dict[str, bytes]) -> str:
    h = hashlib.sha256()
    for x in sorted(goi):
        h.update(f"{x}:{len(goi[x])}:".encode() + goi[x])
    return h.hexdigest()


def bando_copy(home: Path, job: Path, key: str) -> None:
    """Đặt gói bản đồ vào job/bando để máy chủ cục bộ đưa ra. key là mã băm lúc soát; rỗng (chương không dùng bản đồ) thì chỉ dọn gói cũ."""
    dst = Path(job) / "bando"
    shutil.rmtree(dst, ignore_errors=True)
    if not key:
        return
    goi = bando_doc(home)
    if bando_key(goi) != key:
        raise ValueError("gói bản đồ vừa bị đổi sau khi soát, chạy lại")
    dst.mkdir(parents=True)
    for x, b in goi.items():
        (dst / x).write_bytes(b)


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
