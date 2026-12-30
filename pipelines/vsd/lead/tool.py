#!/usr/bin/env python3
"""Lệnh duy nhất agent điều phối VSD (Claude trên Oracle) được chạy. Không có lệnh xoá/ẩn video hay đọc token.

    tool.py status              số liệu vòng + báo động
    tool.py failed              đề trượt và lý do (không kể đề đã rút)
    tool.py used                đề đã có + mọi bài thật trên kênh, kể cả bài hẹn từ máy khác (để chống trùng)
    tool.py used <từ khoá>      chỉ đề/bài có từ khoá ấy (không cần dấu), kèm trạng thái: ngày hẹn/đăng, hàng đợi, todo/doing/done/failed, đang soạn (nháp ở work/ex)
    tool.py validate <file>     kiểm file đề trong thư mục nháp; nhắc khi chung từ khoá với đề đã có
    tool.py publish <file>      kiểm rồi chép vào pipelines/vsd/topics/ (không ghi đè)
    tool.py withdraw <id> <lý do>  rút đề todo do chính mình nạp (lead_*.json), vd lỡ trùng; tối đa 12 đề/24 giờ
    tool.py retry <id>...       đưa đề trượt về todo (không có --force; đề đã rút thì từ chối)
    tool.py run <bước>          chạy ngay một bước ở nền: compose (soạn+dựng) | render | upload
    tool.py items               từng bài trong hàng đợi, 12 bài đăng gần nhất, đường dẫn tờ khung để soát
    tool.py hold <mã>           giữ bài ở ready/rendered lại, chưa render/đăng
    tool.py release <mã>        thả bài đang giữ về đúng chỗ cũ
    tool.py retry-upload <mã>   bài hỏng ở bước đăng: quét kênh, chắc chắn chưa lên mới cho soạn lại
    tool.py stats               view, engagedViews, AVP, giây xem trung bình, loại của mọi Short đã công khai

  Bài explainer (hình vẽ bằng mã, file ở work/ex/<id>/, id dạng ex_...):
    tool.py ex-styles [loại]    gợi ý kiểu hình chưa dùng; loại: tran_danh, thanh_luy, kien_truc, giai_thoai...
    tool.py ex-check <id>       soát spec, cảnh, nguồn, đóng gói, trùng đề; đạt thì đọc lời ở nền
    tool.py ex-snap <id> 0,1.5  chụp thử tối đa 12 mốc giây vào work/ex/<id>/snap/ (mở to.jpg bằng Read)
    tool.py ex-render <id>      render + QA ở nền, chờ tới lượt nếu máy đang render bài khác
    tool.py ex-status           các bài explainer, mỗi bài một dòng, bài chưa nộp trước: trạng thái, lỗi QA, tờ khung để soát
    tool.py ex-submit <id>      xếp bài đã render, đã soát (soat.md) vào hàng đăng

  Long ngang vẽ bằng mã (file ở work/long/<id>/, id dạng long_..., mỗi chương một thư mục chNN):
    tool.py long-check <id>     soát long.json và mọi chương, ước tổng thời lượng
    tool.py long-snap <id> ch03 0,1.5   chụp thử một chương (mở chNN/snap/to.jpg)
    tool.py long-render <id> [ch03]     dựng ở nền các chương còn thiếu rồi ghép; đứt thì gọi lại, làm tiếp
    tool.py long-status         mỗi phim một dòng, phim chưa nộp trước: cảnh báo QA, chương chưa dựng, tờ khung để soát
    tool.py long-submit <id>    làm phiếu chờ Lead; Lead tải lên và hẹn giờ
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(os.environ.get("VSD_REPO", Path.home() / "vietneu-tts"))
WORK = Path(os.environ.get("VSD_LEAD_WORK", Path.home() / "vsd-lead" / "work"))
VSD = REPO / "pipelines" / "vsd"
NAME = re.compile(r"lead_\d{8}[a-z]?\.json")
NO_RETRY = ("agent rút đề: ", "Lead rút")       # = auto/topics.NO_RETRY
LOW_TODO = 14
STUCK = timedelta(minutes=70)      # hai lượt đăng (30 phút/lượt) mà vẫn kẹt
DRY = timedelta(hours=60)          # lịch đã hẹn còn ngắn hơn chừng này thì báo


def _rows(sql: str) -> list[tuple]:
    db = VSD / "autoloop" / "state.sqlite"
    if not db.is_file():
        return []
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return c.execute(sql).fetchall()
    finally:
        c.close()


def _ledger() -> list[dict]:
    try:
        return json.loads((VSD / "uploaded.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _dt(s) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


REAL_RESULTS = ("ok", "reconciled", "retry_allowed", "deferred", "failed", "system_error")


def _last_upload_event() -> dict:
    """Sự kiện reconcile/upload cuối cùng trong log pipeline."""
    try:
        lines = (VSD / "logs" / "vsd_pipeline.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    for line in reversed(lines):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        # "empty" và các dòng cảnh báo không chạm token: không được che lỗi token trước đó.
        if e.get("step") in ("reconcile", "upload") and e.get("result") in REAL_RESULTS:
            return e
    return {}


def status(now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    counts = dict(_rows("SELECT status, COUNT(*) FROM topics GROUP BY status"))
    future = sorted(d for d in (_dt(e.get("publish_at")) for e in _ledger()) if d and d > now)
    queue = {s: len([p for p in (VSD / "queue" / s).glob("*.json") if not p.name.endswith((".log.json", ".studio.json"))])
             for s in ("ready", "rendering", "rendered", "uploading")}
    last = _last_upload_event()
    alarms = []
    if last.get("result") in ("deferred", "failed", "system_error") and re.search(
            r"invalid_grant|access_token|refresh_token|chưa có credentials|VSD_CREDS", str(last.get("reason")), re.I):
        alarms.append("TOKEN: token YouTube của VSD hỏng, không đăng được. Chủ kênh phải cấp lại.")
    for p in (VSD / "queue" / "uploading").glob("*.json"):
        try:
            since = datetime.fromtimestamp(p.stat().st_mtime, timezone.utc)
        except FileNotFoundError:   # n8n vừa đăng xong
            continue
        if now - since > STUCK:
            alarms.append(f"KẸT ĐĂNG: {p.stem} nằm ở uploading quá lâu.")
    if not future or future[-1] - now < DRY:
        alarms.append(f"LỊCH CẠN: còn {len(future)} video đã hẹn, bài cuối {future[-1].isoformat() if future else 'không có'}.")
    if counts.get("todo", 0) < LOW_TODO:
        alarms.append(f"SẮP HẾT ĐỀ: còn {counts.get('todo', 0)} đề todo (ngưỡng {LOW_TODO}).")
    return {"now": now.isoformat(), "topics": counts, "queue": queue, "scheduled": len(future),
            "last_slot": future[-1].isoformat() if future else None, "explainer": explainer(now),
            "last_upload_event": {k: str(last.get(k))[:200] for k in ("ts", "step", "result", "reason")} if last else None,
            "alarms": alarms}


def _ex_state(p: Path) -> dict | None:
    """Trạng thái một bài. Sổ ghi đang render mà lấy được .render.lock (ex-render giữ khoá suốt đời nó) và ĐỌC LẠI trong khoá vẫn
    thế thì tiến trình đã chết: coi là hỏng. Chỉ đọc; ex-status mới ghi lại sổ."""
    try:
        r = json.loads(p.read_text(encoding="utf-8"))
        if r.get("state") in ("cho_khoa", "dang_render"):
            with p.with_name(".render.lock").open("a+") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                r = json.loads(p.read_text(encoding="utf-8"))
                if r.get("state") in ("cho_khoa", "dang_render"):
                    r["state"] = "hong"
        return r
    except BlockingIOError:                                 # đang chạy thật
        return r
    except (OSError, ValueError, AttributeError):
        return None


def long_todo() -> list[str]:
    """Chương Lead đã giao (work/long/<id>/GIAO.txt, vd "ch01 ch02") mà chưa xong. Xong = có scene.js và có mục
    `## chNN` trong soat.md: chỉ có scene.js thì có thể là file dở của lượt bị cắt. Lead duyệt xong chương nào mới ghi thêm chương sau."""
    out = []
    for p in sorted((WORK / "long").glob("long_*/GIAO.txt")):
        try:
            want = dict.fromkeys(t for t in re.split(r"[\s,;]+", p.read_text(encoding="utf-8")) if CHAPTER.fullmatch(t))
        except (OSError, ValueError):
            continue
        try:
            soat = (p.parent / "soat.md").read_text(encoding="utf-8")
        except (OSError, ValueError):
            soat = ""
        out += [f"{p.parent.name}/{c}" for c in want if not ((p.parent / c / "scene.js").is_file() and re.search(rf"^#+ *{c}\b", soat, re.M))]
    return out


VN = timezone(timedelta(hours=7))


def explainer(now: datetime) -> dict:
    """Bài explainer và Long: việc đang dở, số Short đã nộp trong ngày (giờ Việt Nam). Đọc file trạng thái do ex.py, long_ex.py ghi."""
    jobs = REPO / "hyperframes_short" / "jobs"
    rows = [r for p in sorted([*jobs.glob("ex_*/ex_state.json"), *jobs.glob("long_*/ex_state.json")]) if (r := _ex_state(p))]
    at = {r.get("id"): _dt(r.get("nop_luc")) for r in rows}
    of = lambda *s: [r.get("id") for r in rows if r.get("state") in s]  # noqa: E731
    busy = of("cho_khoa", "dang_render")                    # Long dựng cả ngày và tự nhường Short: để riêng, không làm ngừng lịch làm Short
    return {"cho_nop": of("xong"), "hong": of("hong"), "dang_render": [i for i in busy if not i.startswith("long_")],
            "long_dang_render": [i for i in busy if i.startswith("long_")],
            "long_cho_ve": long_todo(),
            "moc": sorted(f"{r.get('state')}:{r.get('id')}:{r.get('at')}" for r in rows if r.get("state") in ("xong", "hong")),
            "nop_hom_nay": sum(1 for i in of("da_nop") if at[i] and at[i].astimezone(VN).date() == now.astimezone(VN).date())}


def failed() -> list[dict]:
    return [{"id": i, "at": u, "reason": (r or "")[:900]} for i, u, r in
            _rows("SELECT id, updated_at, reason FROM topics WHERE status='failed' ORDER BY updated_at")
            if not (r or "").startswith(NO_RETRY)]           # đã rút không phải trượt: không gọi agent dậy, không mời retry


CHANNEL_TTL = timedelta(hours=6)                            # = pipeline.REMOTE_TTL: quét kênh tốn hạn mức search


def _channel_book() -> dict:
    try:
        d = json.loads((VSD / "kenh_da_dang.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and isinstance(d.get("rows"), list) else {}
    except (OSError, ValueError):
        return {}


def refresh_channel(now: datetime | None = None) -> str | None:
    """Quét lại kênh nếu bản lưu quá 6 giờ. Trả lời cảnh báo khi không quét được: bản lưu cũ vẫn dùng, thiếu bản lưu là KHÔNG BIẾT."""
    at = _dt(_channel_book().get("at"))
    if at and (now or datetime.now(timezone.utc)) - at < CHANNEL_TTL:
        return None
    if _in_repo(SCAN) == 0:
        return None
    return (f"KHÔNG quét được kênh lúc này; đang dùng bản lưu lúc {at.isoformat(timespec='minutes')}, có thể thiếu bài mới" if at
            else "KHÔNG quét được kênh và chưa có bản lưu nào: không biết bài nào đã đăng từ máy khác, đừng coi là chưa có bài")


def _on_channel() -> list[dict] | None:
    """Bài VSD trên kênh, mới trước. None = chưa biết. Cùng cách nhận với pipelines/vsd/kenh.py."""
    book = _channel_book()
    if not book:
        return None
    out = []
    for r in book["rows"]:
        tag = next((t[4:] for t in r.get("tags") or [] if isinstance(t, str) and t.startswith("vsd-") and len(t) > 4), None)
        m = re.search(r"#vsd:([a-z0-9_]+)", r.get("description") or "")
        when = r.get("publish_at") or r.get("published_at") or ""
        if tag or m or when >= "2026-11-15":
            out.append({"id": tag or (m[1] if m else None), "title": r.get("title"), "luc": when, "privacy": r.get("privacy")})
    return sorted(out, key=lambda r: r["luc"], reverse=True)


def used() -> dict:
    note = refresh_channel()
    topics = {}
    for p in sorted((VSD / "topics").glob("*.json")):
        if p.name == "schema.json":
            continue
        for t in json.loads(p.read_text(encoding="utf-8")).get("topics", []):
            topics[t.get("id")] = t.get("title_hint")
    on = _on_channel()
    ids = [e.get("id") for e in _ledger()]
    return {"canh_bao": note, "topics": topics, "uploaded": list(dict.fromkeys([*ids, *(r["id"] for r in on or [] if r["id"])])),
            "tren_kenh": on if on is not None else "CHƯA BIẾT", "quet_luc": _channel_book().get("at")}


def _draft(name: str) -> Path:
    """Chỉ nhận file thường nằm ngay trong thư mục nháp."""
    p = WORK / "drafts" / Path(name).name
    if not NAME.fullmatch(p.name):
        raise SystemExit("tên file phải là lead_YYYYMMDD[a-z].json")
    if p.is_symlink() or not p.is_file():
        raise SystemExit(f"không thấy file nháp {p.name} trong drafts/")
    return p


def _pipeline(*args: str) -> int:
    return subprocess.run([str(REPO / ".venv/bin/python"), "-m", "pipelines.vsd", *args], cwd=REPO).returncode


def retry(*args: str) -> int:
    """autoloop-retry thoát 0 cả khi từ chối; ở đây từ chối là lỗi."""
    p = subprocess.run([str(REPO / ".venv/bin/python"), "-m", "pipelines.vsd", "autoloop-retry", *args], cwd=REPO,
                       stdout=subprocess.PIPE, text=True)
    print(p.stdout.strip())
    try:
        res = json.loads(p.stdout.strip().splitlines()[-1])["result"]
    except (ValueError, KeyError, IndexError):
        return p.returncode or 1
    return p.returncode or int(not isinstance(res, dict) or not res or not all(res.values()))


def warn_clash(draft: Path) -> None:
    """Chỉ cảnh báo: trùng nhân vật hay từ khoá chưa chắc trùng chuyện. Chỉ đọc file nên không cần token."""
    if _in_repo(CLASH, str(draft), env=ex_env()):
        print("LƯU Ý: chưa so được với đề đã có; tự tra từng đề bằng used")


def withdraw(topic_id: str, reason: str) -> int:
    return _pipeline("autoloop-withdraw", topic_id, reason)


def publish(name: str) -> int:
    src = _draft(name)
    dst = VSD / "topics" / src.name
    if dst.exists():
        raise SystemExit(f"{dst.name} đã nạp; dùng tên khác")
    if _pipeline("autoloop-validate", str(src)):
        raise SystemExit("file đề chưa đạt, không nạp")
    ids = [t.get("id") for t in json.loads(src.read_text(encoding="utf-8"))["topics"]]
    if not ids:
        raise SystemExit("file không có đề nào")
    have = used()
    if have["canh_bao"]:
        print("LƯU Ý:", have["canh_bao"])
    warn_clash(src)
    known = set(have["topics"]) | {r[0] for r in _rows("SELECT id FROM topics")} | {
        str(i or "").removeprefix("al_") for i in have["uploaded"]}
    dup = sorted({i for i in ids if i in known or ids.count(i) > 1})
    if dup:
        raise SystemExit(f"id trùng: {dup}")
    tmp = dst.with_suffix(".tmp")
    shutil.copyfile(src, tmp)
    os.replace(tmp, dst)
    print(f"đã nạp {dst.name}")
    return _pipeline("autoloop-sync")


STEPS = {"compose": ["autoloop-step"], "render": ["next-render"], "upload": ["next-upload"]}
ITEM = re.compile(r"[a-z0-9_]{3,64}")
HOLD_FROM = ("rendered", "ready")


def run_env() -> dict[str, str]:
    """Cùng môi trường với n8n (đăng) và vsd-autoloop.service (soạn). Chỉ có đường dẫn token, không đọc nội dung."""
    env = {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HYPERFRAMES_BROWSER_PATH": "/usr/bin/chromium",
           "VSD_CREDS": str(Path.home() / "rock/.youtube_channels/rock.json"),
           "VSD_PUBLISH_SLOTS_UTC": "23:30,04:30,08:00,11:00,13:30"}
    engines = {"VIENEU_ENGINES_DIR": os.environ["VIENEU_ENGINES_DIR"]} if "VIENEU_ENGINES_DIR" in os.environ else {}
    return {**{k: os.environ.get(k, v) for k, v in env.items()}, **engines}


def run_step(step: str) -> int:
    """Chạy ở unit riêng: bước có thể dài hơn một lệnh của Claude, và không chết theo lượt điều phối."""
    if step == "compose":  # unit hệ thống có sẵn, đủ môi trường, tự chống chạy chồng
        cmd = ["sudo", "-n", "systemctl", "start", "--no-block", "vsd-autoloop.service"]
    else:
        sets = [f"--setenv={k}={v}" for k, v in run_env().items()]
        cmd = ["systemd-run", "--user", "--collect", f"--unit=vsd-lead-{step}", f"--working-directory={REPO}", *sets,
               str(REPO / ".venv/bin/python"), "-m", "pipelines.vsd", *STEPS[step]]
    rc = subprocess.run(cmd).returncode
    print(f"{step}: " + ("đã chạy ở nền, xem kết quả bằng status/items" if rc == 0 else "không khởi động được (đang chạy?)"))
    return rc


EX_ID = re.compile(r"ex_[a-z0-9_]{3,40}")
LONG_ID, CHAPTER, TIMES = re.compile(r"long_[a-z0-9_]{3,40}"), re.compile(r"ch\d\d"), re.compile(r"\d+(\.\d+)?(,\d+(\.\d+)?){0,11}")
EX_NOW = {"ex-styles": "styles", "ex-check": "check", "ex-snap": "snap", "ex-status": "status", "ex-submit": "submit"}


def ex_env() -> dict[str, str]:
    """Môi trường cho bước chạy mã cảnh của agent: chỉ vài biến cần dùng, không token, không đường dẫn token."""
    keep = {k: os.environ[k] for k in ("PATH", "HOME", "USER", "LANG", "TMPDIR", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS",
                                       "HYPERFRAMES_BROWSER_PATH", "VSX_NO_SANDBOX", "VSD_PIPELINE_HOME", "VSD_EX_MAX_DAY",
                                       "VIENEU_ENGINES_DIR") if k in os.environ}
    return {**keep, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "VSD_LEAD_WORK": str(WORK)}


def _ex(*args: str, mod: str = "ex") -> int:
    return subprocess.run([str(REPO / ".venv/bin/python"), "-m", f"pipelines.vsd.{mod}", *args], cwd=REPO, env=ex_env()).returncode


def _ex_background(step: str, item_id: str, *more: str, mod: str = "ex") -> int:
    """tts/render dài hơn một lệnh của Claude: chạy ở unit riêng, giới hạn bộ nhớ, ưu tiên thấp hơn việc của n8n."""
    ho = mod.removesuffix("_ex")                             # ex hoặc long: tên unit, thư mục, lệnh xem trạng thái
    cmd = [str(REPO / ".venv/bin/python"), "-m", f"pipelines.vsd.{mod}", step, item_id, *more]
    if shutil.which("systemd-run"):
        env = [f"--setenv={k}={v}" for k, v in ex_env().items() if k not in ("XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS")]
        rc = subprocess.run(["systemd-run", "--user", "--collect", f"--unit=vsd-lead-{ho}-{step}", f"--working-directory={REPO}",
                             "--property=MemoryMax=6G", "--property=Nice=5", f"--property=RuntimeMaxSec={'6h' if mod == 'ex' else '4d'}", *env, *cmd]).returncode
    else:                                                   # Mac: thử đường đi, không phải chỗ chạy thật
        log = (WORK / ho / item_id / f"{step}.log").open("w", encoding="utf-8")
        subprocess.Popen(cmd, cwd=REPO, env=ex_env(), stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        rc = 0
    print(f"{step} {item_id}: " + (f"đã chạy ở nền, xem {ho}-status" if rc == 0 else "không khởi động được (đang có bài khác chạy bước này?)"))
    return rc


def ex(cmd: str, args: list[str]) -> int | None:
    """None = sai cú pháp."""
    if cmd == "ex-styles" and len(args) <= 1 and all(re.fullmatch(r"[a-z_]{2,20}", a) for a in args):
        return _ex("styles", *args)
    if cmd == "ex-status" and not args:
        return _ex("status")
    if not args or not EX_ID.fullmatch(args[0]):
        return None
    if cmd in ("ex-check", "ex-render", "ex-submit") and len(args) == 1 and (note := refresh_channel()):
        print("LƯU Ý:", note)                               # bước ex-* không có token: nó so trùng với bản lưu mà lệnh này vừa làm mới
    if cmd == "ex-snap" and len(args) == 2 and TIMES.fullmatch(args[1]):
        return _ex("snap", *args)
    if cmd in ("ex-check", "ex-submit") and len(args) == 1:
        rc = _ex(EX_NOW[cmd], args[0])
        return rc or (_ex_background("tts", args[0]) and 0 if cmd == "ex-check" else 0)
    if cmd == "ex-render" and len(args) == 1:
        return _ex("check", args[0]) or _ex_background("render", args[0])
    return None


def long(cmd: str, args: list[str]) -> int | None:
    """None = sai cú pháp. Không lệnh nào ở đây tải lên hay hẹn giờ."""
    if cmd == "long-status" and not args:
        return _ex("status", mod="long_ex")
    if not args or not LONG_ID.fullmatch(args[0]):
        return None
    if cmd in ("long-check", "long-submit") and len(args) == 1:
        return _ex(cmd[5:], args[0], mod="long_ex")
    if cmd == "long-snap" and len(args) == 3 and CHAPTER.fullmatch(args[1]) and TIMES.fullmatch(args[2]):
        return _ex("snap", *args, mod="long_ex")
    if cmd == "long-render" and (len(args) == 1 or len(args) == 2 and CHAPTER.fullmatch(args[1])):
        return (len(args) == 1 and _ex("check", args[0], mod="long_ex")) or _ex_background("render", *args, mod="long_ex")
    return None


def _job(item_id: str) -> dict:
    sheet = REPO / "hyperframes_short" / "jobs" / item_id / "qa_sheet.jpg"
    return {"id": item_id, "qa_sheet": str(sheet) if sheet.is_file() else None}


def items() -> dict:
    out = {}
    for s in ("ready", "rendering", "rendered", "uploading", "failed"):
        out[s] = []
        for p in sorted((VSD / "queue" / s).glob("*.json")):
            if p.name.endswith((".log.json", ".studio.json")):
                continue
            row = {**_job(p.stem), "spec": str(p)}
            log = p.with_name(p.stem + ".log.json")
            if log.is_file():
                try:
                    why = json.loads(log.read_text(encoding="utf-8"))
                    row.update(step=why.get("step"), reason=str(why.get("reason"))[-500:])
                except (OSError, ValueError):
                    pass
            out[s].append(row)
    out["hold"] = [f"{p.parent.name}/{p.stem}" for p in sorted((VSD / "queue" / "hold_lead").glob("*/*.json"))]
    recent = sorted(_ledger(), key=lambda e: str(e.get("uploaded_at") or ""))[-12:]
    out["uploaded_recent"] = [{**_job(str(e.get("id"))), "video_id": e.get("video_id"), "publish_at": e.get("publish_at")}
                              for e in recent]
    return out


@contextmanager
def queue_lock(path: str = "queue/.pipeline.lock"):
    """Cùng file khoá với pipeline.queue_lock (hoặc next_upload): không giành mục với n8n."""
    lock_file = VSD / path
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    with lock_file.open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def _move(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        raise SystemExit(f"{dst.parent.name}/{dst.name} đã tồn tại, không ghi đè")
    os.replace(src, dst)


def _in_queue(item_id: str, states=("ready", "rendering", "rendered", "uploading", "uploaded")) -> bool:
    return any((VSD / "queue" / s / f"{item_id}.json").exists() for s in states)


def hold(item_id: str) -> int:
    with queue_lock():
        for s in HOLD_FROM:
            src = VSD / "queue" / s / f"{item_id}.json"
            if src.is_file():
                _move(src, VSD / "queue" / "hold_lead" / s / src.name)
                print(f"đã giữ {item_id} (từ {s})")
                return 0
    raise SystemExit(f"{item_id} không ở ready/rendered")


def release(item_id: str) -> int:
    with queue_lock():
        if item_id in {e.get("id") for e in _ledger()} or _in_queue(item_id):
            raise SystemExit(f"{item_id} đã đăng hoặc đang ở trong hàng đợi")
        for s in HOLD_FROM:
            src = VSD / "queue" / "hold_lead" / s / f"{item_id}.json"
            if src.is_file():
                _move(src, VSD / "queue" / s / src.name)
                print(f"đã thả {item_id} về {s}")
                return 0
    raise SystemExit(f"{item_id} không đang bị giữ")


def _in_repo(code: str, *args: str, env: dict | None = None) -> int:
    """Chạy đoạn cần thư viện của repo bằng venv của nó. Lỗi chỉ in tên loại lỗi ra stderr (stdout có thể là JSON), không in nội dung
    (có thể kèm token)."""
    wrapped = ("import sys\ntry:\n" + "\n".join("    " + x for x in code.strip().splitlines())
               + "\nexcept Exception as e:\n    print('LỖI', type(e).__name__, file=sys.stderr); sys.exit(1)\n")
    return subprocess.run([str(REPO / ".venv/bin/python"), "-c", wrapped, *args], cwd=REPO,
                          env=env or {**os.environ, **run_env()}).returncode


ABSENT = """
import os
from pipelines.vsd import pipeline as p
item = sys.argv[1]
rows = p.remote_snapshot(os.environ["VSD_CREDS"], force=True)   # như _reconcile_intents: luôn quét mới, quét sâu
hit = [r for r in rows if f"vsd-{item}" in (r.get("tags") or []) or f"#vsd:{item}" in (r.get("description") or "")]
print("đã có trên kênh" if hit else "chưa có trên kênh")
sys.exit(3 if hit else 0)
"""

STATS = """
import os
from pipelines.vsd import kenh
d = kenh.stats(os.environ["VSD_CREDS"])
print("analytics:", d["analytics"], "| canh_bao:", d["canh_bao"])
cot = ("published", "loai", "giay", "views", "engagedViews", "avp", "giay_xem_tb", "id")
print("|".join(cot))
for b in sorted(d["bai"], key=lambda b: b["published"], reverse=True):      # mỗi bài một dòng: kết quả dài quá 30 KB thì agent không đọc được
    b = {**b, "published": b["published"][:16], "avp": None if b["avp"] is None else round(b["avp"])}
    print("|".join("" if b[k] is None else str(b[k]) for k in cot))
"""

SCAN = """
import os
from pipelines.vsd import pipeline as p
p.remote_snapshot(os.environ["VSD_CREDS"])
"""

FIND = """
import json
from pipelines.vsd import kenh
print(json.dumps({"canh_bao": kenh.stale_note(), "khop": kenh.find(sys.argv[1])}, ensure_ascii=False, indent=1))
"""

CLASH = """
from pipelines.vsd import kenh
for x in kenh.clashes(sys.argv[1]) + kenh.overlaps(sys.argv[1]):
    print("LƯU Ý:", x)
"""


def retry_upload(item_id: str) -> int:
    """Quét kênh thật; chắc chắn chưa lên thì cho đề soạn lại từ đầu qua autoloop-retry, sổ và hàng đợi luôn khớp.
    Bài explainer (ex_...) đã có sẵn mp4: chỉ đưa về lại hàng đăng."""
    tid, failed_dir = item_id.removeprefix("al_"), VSD / "queue" / "failed"
    with queue_lock(".upload.lock"):        # n8n không đăng trong lúc kiểm và quét
        try:
            step = json.loads((failed_dir / f"{item_id}.log.json").read_text(encoding="utf-8")).get("step")
        except (OSError, ValueError):
            step = None
        if step != "upload" or not item_id.startswith(("al_", "ex_", "vsd_ex_")):
            raise SystemExit(f"{item_id} không phải bài của vòng tự động hoặc explainer hỏng ở bước đăng")
        if not (failed_dir / f"{item_id}.json").is_file() or _in_queue(item_id) or _in_queue(
                item_id, ("hold_lead/ready", "hold_lead/rendered")):
            raise SystemExit(f"{item_id} đang ở trạng thái khác, không đăng lại")
        if item_id.startswith(("ex_", "vsd_ex_")):
            if item_id in {e.get("id") for e in _ledger()} or _in_repo(ABSENT, item_id):
                raise SystemExit("đã có trên kênh hoặc không quét được kênh: không đăng lại")
            with queue_lock():                              # hold/release/ex-submit/n8n không chen vào giữa kiểm và chuyển
                src, dst = failed_dir / f"{item_id}.json", VSD / "queue" / "rendered" / f"{item_id}.json"
                if not src.is_file() or _in_queue(item_id) or _in_queue(item_id, ("hold_lead/ready", "hold_lead/rendered")):
                    raise SystemExit(f"{item_id} vừa đổi trạng thái, không đăng lại")
                item, tmp = json.loads(src.read_text(encoding="utf-8")), src.with_suffix(".tmp")
                run = ("lease", "attempts", "attempt", "upload_attempt", "started_at", "marker", "publish_at", "path")    # dấu vết của lượt đăng cũ
                tmp.write_text(json.dumps({k: v for k, v in item.items() if k not in run}, ensure_ascii=False, indent=2), encoding="utf-8")
                _move(tmp, dst)
                old, stamp = VSD / "queue" / "failed_retried", f"{datetime.now(timezone.utc):%Y%m%dT%H%M%S}"
                old.mkdir(parents=True, exist_ok=True)
                for suffix in (".json", ".log.json"):       # như autoloop-retry: giữ lại để tra, không nằm ở failed nữa
                    if (f := failed_dir / f"{item_id}{suffix}").is_file():
                        os.replace(f, old / f"{item_id}.{stamp}{suffix}")
            print(f"đã đưa {item_id} về hàng đăng")
            return 0
        if not any(r[0] == tid for r in _rows("SELECT id FROM topics WHERE status='failed'")):
            raise SystemExit("sổ đề chưa cập nhật bài này là trượt; đợi lượt soạn kế (30 phút) rồi thử lại")
        if item_id in {e.get("id") for e in _ledger()} or _in_repo(ABSENT, item_id):
            raise SystemExit("đã có trên kênh hoặc không quét được kênh: không đăng lại")
        return retry("--force", tid)


def main(argv: list[str]) -> int:
    cmd, args = (argv[0], argv[1:]) if argv else ("", [])
    if cmd in ("status", "failed", "used") and not args:
        print(json.dumps({"status": status, "failed": failed, "used": used}[cmd](), ensure_ascii=False, indent=1))
        return 0
    if cmd == "used" and len(phrase := " ".join(args).strip()) <= 60 and re.search(r"\w", phrase):
        if note := refresh_channel():
            print("LƯU Ý:", note, file=sys.stderr)
        return _in_repo(FIND, phrase, env=ex_env())          # chỉ đọc file: không cần token
    if cmd == "validate" and len(args) == 1:
        rc = _pipeline("autoloop-validate", str(_draft(args[0])))
        if rc:
            return rc
        if note := refresh_channel():
            print("LƯU Ý:", note)
        warn_clash(_draft(args[0]))
        return 0
    if cmd == "publish" and len(args) == 1:
        return publish(args[0])
    if cmd == "withdraw" and len(args) >= 2 and re.fullmatch(r"[a-z0-9_]{3,48}", args[0]) \
            and re.fullmatch(r"\w.{4,299}", why := " ".join(" ".join(args[1:]).split())):
        return withdraw(args[0], why)
    if cmd == "retry" and args and all(re.fullmatch(r"[a-z0-9_]{3,48}", a) for a in args):
        return retry(*args)
    if cmd == "items" and not args:
        print(json.dumps(items(), ensure_ascii=False, indent=1))
        return 0
    if cmd == "stats" and not args:
        return _in_repo(STATS)
    if cmd == "run" and len(args) == 1 and args[0] in STEPS:
        return run_step(args[0])
    if cmd.startswith("ex-") and (rc := ex(cmd, args)) is not None:
        return rc
    if cmd.startswith("long-") and (rc := long(cmd, args)) is not None:
        return rc
    if cmd in ("hold", "release", "retry-upload") and len(args) == 1 and ITEM.fullmatch(args[0]):
        return {"hold": hold, "release": release, "retry-upload": retry_upload}[cmd](args[0])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
