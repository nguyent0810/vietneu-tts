#!/usr/bin/env python3
"""Lệnh duy nhất agent điều phối VSD (Claude trên Oracle) được chạy. Không có lệnh xoá/ẩn video hay đọc token.

    tool.py status              số liệu vòng + báo động
    tool.py failed              đề trượt và lý do
    tool.py used                đề và tiêu đề đã có (để chống trùng)
    tool.py validate <file>     kiểm file đề trong thư mục nháp
    tool.py publish <file>      kiểm rồi chép vào pipelines/vsd/topics/ (không ghi đè)
    tool.py retry <id>...       đưa đề trượt về todo (không có --force)
    tool.py run <bước>          chạy ngay một bước ở nền: compose (soạn+dựng) | render | upload
    tool.py items               từng bài trong hàng đợi, 12 bài đăng gần nhất, đường dẫn tờ khung để soát
    tool.py hold <mã>           giữ bài ở ready/rendered lại, chưa render/đăng
    tool.py release <mã>        thả bài đang giữ về đúng chỗ cũ
    tool.py retry-upload <mã>   bài hỏng ở bước đăng: quét kênh, chắc chắn chưa lên mới cho soạn lại
    tool.py stats               lượt xem, thích, bình luận các Short đã công khai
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
            "last_slot": future[-1].isoformat() if future else None,
            "last_upload_event": {k: str(last.get(k))[:200] for k in ("ts", "step", "result", "reason")} if last else None,
            "alarms": alarms}


def failed() -> list[dict]:
    return [{"id": i, "at": u, "reason": (r or "")[:900]} for i, u, r in
            _rows("SELECT id, updated_at, reason FROM topics WHERE status='failed' ORDER BY updated_at")]


def used() -> dict:
    topics = {}
    for p in sorted((VSD / "topics").glob("*.json")):
        if p.name == "schema.json":
            continue
        for t in json.loads(p.read_text(encoding="utf-8")).get("topics", []):
            topics[t.get("id")] = t.get("title_hint")
    return {"topics": topics, "uploaded": [e.get("id") for e in _ledger()]}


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
    known = set(used()["topics"]) | {r[0] for r in _rows("SELECT id FROM topics")} | {
        str(e.get("id") or "").removeprefix("al_") for e in _ledger()}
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
    return {k: os.environ.get(k, v) for k, v in env.items()}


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


def _in_repo(code: str, *args: str) -> int:
    """Chạy đoạn cần thư viện của repo bằng venv của nó. Lỗi chỉ in tên loại lỗi, không in nội dung (có thể kèm token)."""
    wrapped = ("import sys\ntry:\n" + "\n".join("    " + x for x in code.strip().splitlines())
               + "\nexcept Exception as e:\n    print('LỖI', type(e).__name__); sys.exit(1)\n")
    return subprocess.run([str(REPO / ".venv/bin/python"), "-c", wrapped, *args], cwd=REPO,
                          env={**os.environ, **run_env()}).returncode


ABSENT = """
import os
from pipelines.vsd import pipeline as p
item = sys.argv[1]
p._remote_cache_path().unlink(missing_ok=True)   # như _reconcile_intents: cache làm lượt quét dừng sớm
rows = p.list_channel_uploads(os.environ["VSD_CREDS"])
hit = [r for r in rows if f"vsd-{item}" in (r.get("tags") or []) or f"#vsd:{item}" in (r.get("description") or "")]
print("đã có trên kênh" if hit else "chưa có trên kênh")
sys.exit(3 if hit else 0)
"""

STATS = """
import json, os
from youtube_catalog import VIDEOS_URL, _get
from pipelines.vsd.pipeline import upload_ledger
led = {e["video_id"]: e for e in upload_ledger() if e.get("video_id")}
ids, out = list(led), []
for i in range(0, len(ids), 50):
    r = _get(os.environ["VSD_CREDS"], VIDEOS_URL,
             {"part": "snippet,statistics,status", "id": ",".join(ids[i:i + 50])})
    for v in r.get("items", []):
        if v["status"]["privacyStatus"] == "public":
            s = v.get("statistics", {})
            out.append({"id": led[v["id"]]["id"], "video_id": v["id"], "title": v["snippet"]["title"],
                        "published": v["snippet"]["publishedAt"], "views": int(s.get("viewCount", 0)),
                        "likes": int(s.get("likeCount", 0)), "comments": int(s.get("commentCount", 0))})
out.sort(key=lambda x: -x["views"])
print(json.dumps(out, ensure_ascii=False, indent=1))
"""


def retry_upload(item_id: str) -> int:
    """Quét kênh thật; chắc chắn chưa lên thì cho đề soạn lại từ đầu qua autoloop-retry, sổ và hàng đợi luôn khớp."""
    tid, failed_dir = item_id.removeprefix("al_"), VSD / "queue" / "failed"
    with queue_lock(".upload.lock"):        # n8n không đăng trong lúc kiểm và quét
        try:
            step = json.loads((failed_dir / f"{item_id}.log.json").read_text(encoding="utf-8")).get("step")
        except (OSError, ValueError):
            step = None
        if step != "upload" or not item_id.startswith("al_"):
            raise SystemExit(f"{item_id} không phải bài của vòng tự động hỏng ở bước đăng")
        if not (failed_dir / f"{item_id}.json").is_file() or _in_queue(item_id) or _in_queue(
                item_id, ("hold_lead/ready", "hold_lead/rendered")):
            raise SystemExit(f"{item_id} đang ở trạng thái khác, không đăng lại")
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
    if cmd == "validate" and len(args) == 1:
        return _pipeline("autoloop-validate", str(_draft(args[0])))
    if cmd == "publish" and len(args) == 1:
        return publish(args[0])
    if cmd == "retry" and args and all(re.fullmatch(r"[a-z0-9_]{3,48}", a) for a in args):
        return retry(*args)
    if cmd == "items" and not args:
        print(json.dumps(items(), ensure_ascii=False, indent=1))
        return 0
    if cmd == "stats" and not args:
        return _in_repo(STATS)
    if cmd == "run" and len(args) == 1 and args[0] in STEPS:
        return run_step(args[0])
    if cmd in ("hold", "release", "retry-upload") and len(args) == 1 and ITEM.fullmatch(args[0]):
        return {"hold": hold, "release": release, "retry-upload": retry_upload}[cmd](args[0])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
