"""File chủ đề VSD (schema: pipelines/vsd/topics/schema.json) + sổ trạng thái sqlite.

File chủ đề nằm ở `pipelines/vsd/topics/*.json` (chỉ cấp gốc; `examples/` không được nạp), mỗi file một đợt:
    {"batch": "2027-01", "topics": [ {đề}, ... ]}
Trạng thái KHÔNG ghi vào file chủ đề (file là dữ liệu Lead soạn, đi qua PR); nó nằm ở <state_dir>/state.sqlite:
    todo -> doing (stage: write|check|media|spec|layout|queued) -> done (có video_id) | failed (có lý do)
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import rules

ID_RE = re.compile(r"^[a-z0-9_]{3,48}$")
LANES = ("su", "dia", "van")
STATUSES = ("todo", "doing", "done", "failed")
LEAD_FILE = re.compile(r"lead_\d{8}[a-z]?\.json")            # = tool.NAME: file do agent VSD nạp
WITHDRAWN = "agent rút đề: "                               # đầu lý do của đề agent tự rút; = tool.WITHDRAWN
NO_RETRY = (WITHDRAWN, "Lead rút")                         # đề đã rút, kể cả Lead sửa sổ bằng tay: retry từ chối; = tool.NO_RETRY
WITHDRAW_MAX_DAY = 12                                      # = số đề tối đa agent nạp mỗi lượt
VISUAL_SOURCES = ("library_tag", "commons", "commons_query", "draw")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _str(v, n=1) -> bool:
    return isinstance(v, str) and len(v.strip()) >= n


def _visual_issues(v, where: str, need_key: bool) -> list[str]:
    if not isinstance(v, dict):
        return [f"{where}: phải là object"]
    out = []
    if need_key and not (isinstance(v.get("key"), str) and ID_RE.match(v["key"]) and not v["key"].startswith("_")):
        out.append(f"{where}.key: chữ thường/số/_ (3–48), không bắt đầu bằng _ (dành cho khung 0 __hook__)")
    if not _str(v.get("what"), 5):
        out.append(f"{where}.what: tả hình bằng lời (agy đọc để viết câu khớp hình)")
    if not any(_str(v.get(k), 3) for k in VISUAL_SOURCES):
        out.append(f"{where}: cần ít nhất một nguồn {VISUAL_SOURCES}")
    if "commons" in v and not str(v["commons"]).startswith("File:"):
        out.append(f"{where}.commons: dạng 'File:Tên.jpg'")
    return out


def validate_topic(t) -> list[str]:
    """Lỗi hình dạng + luật nội dung của một đề. [] = hợp lệ."""
    if not isinstance(t, dict):
        return ["đề phải là object"]
    tid = t.get("id")
    out = []
    if not (isinstance(tid, str) and ID_RE.match(tid)):
        out.append("id: chữ thường/số/_ (3–48)")
    if t.get("lane") not in LANES:
        out.append(f"lane: một trong {LANES}")
    if not isinstance(t.get("era_year"), int) or isinstance(t.get("era_year"), bool):
        out.append("era_year: số nguyên (năm sự kiện; âm = trước Công nguyên)")
    for k, n in (("title_hint", 5), ("angle", 10)):
        if not _str(t.get(k), n):
            out.append(f"{k}: bắt buộc")
    srcs = t.get("sources")
    src_ids = set()
    if not isinstance(srcs, list) or not srcs:
        out.append("sources: ít nhất 1 nguồn {id, name, where}")
    else:
        for i, s in enumerate(srcs):
            if not (isinstance(s, dict) and _str(s.get("id")) and _str(s.get("name"), 3) and _str(s.get("where"), 3)):
                out.append(f"sources[{i}]: cần id, name (tên sách), where (quyển/đoạn)")
            else:
                src_ids.add(s["id"])
    facts = t.get("facts")
    if not isinstance(facts, list) or len(facts) < 5:
        out.append("facts: ít nhất 5 dữ kiện đã kiểm")
    else:
        seen = set()
        for i, f in enumerate(facts):
            if not (isinstance(f, dict) and _str(f.get("id")) and _str(f.get("text"), 10)):
                out.append(f"facts[{i}]: cần id, text")
                continue
            if f["id"] in seen:
                out.append(f"facts[{i}]: id trùng {f['id']}")
            seen.add(f["id"])
            if f.get("kind", "su_lieu") not in rules.FACT_KINDS:
                out.append(f"facts[{i}].kind: một trong {rules.FACT_KINDS}")
            if f.get("source") not in src_ids:
                out.append(f"facts[{i}].source: phải trỏ tới id trong sources")
    vis = t.get("visuals")
    if not isinstance(vis, dict):
        out.append("visuals: {hook, items}")
    else:
        out += _visual_issues(vis.get("hook"), "visuals.hook", need_key=False)
        items = vis.get("items")
        if not isinstance(items, list) or len(items) < 3:
            out.append("visuals.items: ít nhất 3 hình (bản đồ/vùng, tư liệu Commons, cảnh cần vẽ)")
        else:
            keys = set()
            for i, v in enumerate(items):
                out += _visual_issues(v, f"visuals.items[{i}]", need_key=True)
                if isinstance(v, dict) and v.get("key") in keys:
                    out.append(f"visuals.items[{i}].key trùng")
                if isinstance(v, dict):
                    keys.add(v.get("key"))
    kw = t.get("seo_keywords")
    if not (isinstance(kw, list) and len(kw) >= 2 and all(_str(k, 3) for k in kw)):
        out.append("seo_keywords: ít nhất 2 cụm người xem gõ tìm")
    if not out:
        for f in t["facts"]:
            f.setdefault("kind", "su_lieu")
        out += rules.topic_issues(t)
    return out


def load_file(path: Path) -> tuple[str, list[dict], list[str]]:
    """(batch, đề hợp lệ, lỗi). Đề lỗi bị bỏ riêng, đề khác trong file vẫn nạp."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return path.stem, [], [f"{path.name}: không đọc được JSON ({type(exc).__name__})"]
    if not isinstance(data, dict) or not isinstance(data.get("topics"), list):
        return path.stem, [], [f"{path.name}: cần {{batch, topics: [...]}}"]
    batch = str(data.get("batch") or path.stem)
    good, errs = [], []
    for i, t in enumerate(data["topics"]):
        bad = validate_topic(t)
        if bad:
            errs.append(f"{path.name} đề {i} ({t.get('id') if isinstance(t, dict) else '?'}): " + "; ".join(bad))
        else:
            good.append(t)
    return batch, good, errs


class Refused(Exception):
    """Lệnh hợp lệ nhưng không được làm; sổ và file giữ nguyên."""


class Store:
    """Sổ trạng thái. Mọi chuyển trạng thái trong một giao dịch BEGIN IMMEDIATE (nhiều tiến trình an toàn)."""

    def __init__(self, db: Path):
        db.parent.mkdir(parents=True, exist_ok=True)
        self.db = db
        with self._tx() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS topics (
                id TEXT PRIMARY KEY, batch TEXT, file TEXT, pos INTEGER, lane TEXT, data TEXT,
                status TEXT NOT NULL DEFAULT 'todo', stage TEXT, reason TEXT, queue_id TEXT, video_id TEXT,
                attempts INTEGER NOT NULL DEFAULT 0, defers INTEGER NOT NULL DEFAULT 0,
                lease_pid INTEGER, created_at TEXT, updated_at TEXT)""")
            c.execute("CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT)")
            have = {r["name"] for r in c.execute("PRAGMA table_info(topics)")}
            for col in ("writer", "reviewer"):          # sổ cũ: thêm cột ghi bên viết / bên soát
                if col not in have:
                    c.execute(f"ALTER TABLE topics ADD COLUMN {col} TEXT")

    @contextmanager
    def _tx(self):
        c = sqlite3.connect(self.db, timeout=30, isolation_level=None)
        c.row_factory = sqlite3.Row
        try:
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.execute("COMMIT")
        except BaseException:
            c.execute("ROLLBACK")
            raise
        finally:
            c.close()

    # ---------------------------------------------------------------- kv (hạn chờ, mốc báo)
    def get(self, key: str, default=None):
        with self._tx() as c:
            r = c.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
        return json.loads(r["value"]) if r else default

    def put(self, key: str, value) -> None:
        with self._tx() as c:
            c.execute("INSERT OR REPLACE INTO kv(key, value) VALUES(?, ?)", (key, json.dumps(value, ensure_ascii=False)))

    # ---------------------------------------------------------------- nạp đề
    def sync_dir(self, topics_dir: Path) -> dict:
        """Nạp đề mới (todo). Đề đã có: chỉ cập nhật dữ liệu khi còn todo (Lead sửa dữ kiện trước khi chạy)."""
        added, updated, errors = 0, 0, []
        files = sorted(p for p in topics_dir.glob("*.json") if p.name != "schema.json")
        seen: dict[str, str] = {}
        for path in files:
            batch, good, errs = load_file(path)
            errors += errs
            with self._tx() as c:
                for pos, t in enumerate(good):
                    if t["id"] in seen:
                        errors.append(f"{path.name}: id {t['id']} trùng với {seen[t['id']]}")
                        continue
                    seen[t["id"]] = path.name
                    blob = json.dumps(t, ensure_ascii=False, sort_keys=True)
                    row = c.execute("SELECT status, data FROM topics WHERE id=?", (t["id"],)).fetchone()
                    if row is None:
                        c.execute("INSERT INTO topics(id, batch, file, pos, lane, data, status, created_at, updated_at)"
                                  " VALUES(?,?,?,?,?,?,'todo',?,?)",
                                  (t["id"], batch, path.name, pos, t["lane"], blob, now_iso(), now_iso()))
                        added += 1
                    elif row["status"] == "todo" and row["data"] != blob:
                        c.execute("UPDATE topics SET data=?, batch=?, file=?, pos=?, updated_at=? WHERE id=?",
                                  (blob, batch, path.name, pos, now_iso(), t["id"]))
                        updated += 1
        return {"added": added, "updated": updated, "errors": errors}

    # ---------------------------------------------------------------- vòng đời
    def claim(self, skip=()) -> dict | None:
        """Đề todo kế tiếp theo thứ tự file, bỏ qua các id trong `skip`."""
        with self._tx() as c:
            rows = c.execute("SELECT * FROM topics WHERE status='todo' ORDER BY batch, file, pos, id").fetchall()
            r = next((x for x in rows if x["id"] not in skip), None)
            if r is None:
                return None
            c.execute("UPDATE topics SET status='doing', stage='write', attempts=attempts+1, lease_pid=?, updated_at=?"
                      " WHERE id=?", (os.getpid(), now_iso(), r["id"]))
        return {**dict(r), "data": json.loads(r["data"]), "attempts": r["attempts"] + 1}

    def stage(self, tid: str, stage: str, **fields) -> None:
        sets = ", ".join(f"{k}=?" for k in fields)
        with self._tx() as c:
            c.execute(f"UPDATE topics SET stage=?, updated_at=?{', ' + sets if sets else ''} WHERE id=?",
                      (stage, now_iso(), *fields.values(), tid))

    def finish(self, tid: str, status: str, reason: str | None = None, video_id: str | None = None) -> None:
        assert status in STATUSES
        with self._tx() as c:
            c.execute("UPDATE topics SET status=?, reason=?, video_id=COALESCE(?, video_id), lease_pid=NULL,"
                      " stage=CASE WHEN ?='todo' THEN NULL ELSE stage END, updated_at=? WHERE id=?",
                      (status, reason, video_id, status, now_iso(), tid))

    def defer(self, tid: str, reason: str, max_defers: int, count: bool = True) -> str:
        """Trả đề về todo (lỗi tạm). Quá max_defers lần -> failed (không lặp vô hạn). count=False: lỗi không do đề
        (mọi nhà cung cấp lời đều hết lượt) -> không tính vào số lần hoãn."""
        with self._tx() as c:
            r = c.execute("SELECT defers FROM topics WHERE id=?", (tid,)).fetchone()
            n = (r["defers"] if r else 0) + (1 if count else 0)
            status = "failed" if n >= max_defers else "todo"
            c.execute("UPDATE topics SET status=?, stage=NULL, defers=?, reason=?, lease_pid=NULL, updated_at=?"
                      " WHERE id=?", (status, n, reason if status == "todo" else f"hoãn {n} lần, lần cuối: {reason}",
                                      now_iso(), tid))
        return status

    def rows(self, status: str | None = None) -> list[dict]:
        with self._tx() as c:
            q = "SELECT * FROM topics" + (" WHERE status=?" if status else "") + " ORDER BY batch, file, pos, id"
            return [dict(r) for r in c.execute(q, (status,) if status else ())]

    def counts(self) -> dict:
        with self._tx() as c:
            got = {r["status"]: r["n"] for r in c.execute("SELECT status, COUNT(*) n FROM topics GROUP BY status")}
        return {s: got.get(s, 0) for s in STATUSES}

    def retry(self, tid: str) -> bool:
        """failed -> todo (Lead sửa đề rồi cho chạy lại). Xoá đếm lần thử/hoãn. Đề đã rút thì không: nó đã bị gỡ khỏi file đề."""
        with self._tx() as c:
            cur = c.execute("UPDATE topics SET status='todo', stage=NULL, reason=NULL, attempts=0, defers=0,"
                            " queue_id=NULL, updated_at=? WHERE id=? AND status='failed'"
                            + " AND substr(COALESCE(reason, ''), 1, ?)<>?" * len(NO_RETRY),
                            (now_iso(), tid, *(x for p in NO_RETRY for x in (len(p), p))))
            return cur.rowcount == 1

    def withdraw(self, tid: str, reason: str, topics_dir: Path, backup_dir: Path) -> dict:
        """todo -> failed cho đề agent tự nạp, và gỡ đề khỏi file của nó. Không cần .step.lock (vòng giữ khoá ấy suốt lượt soạn):
        giao dịch này loại trừ claim() và lượt rút khác; sync_dir lỡ đọc file cũ thì vẫn thấy hàng failed nên không nạp lại."""
        with self._tx() as c:
            r = c.execute("SELECT status, file FROM topics WHERE id=?", (tid,)).fetchone()
            if r is None:
                raise Refused(f"{tid} không có trong sổ đề")
            if not LEAD_FILE.fullmatch(r["file"] or ""):
                raise Refused(f"{tid} nằm ở {r['file']}, không phải đề agent nạp")
            if r["status"] != "todo":
                raise Refused(f"{tid} đang là {r['status']}, chỉ rút được đề todo")
            since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat(timespec="seconds")
            n = c.execute("SELECT COUNT(*) FROM topics WHERE status='failed' AND substr(reason, 1, ?)=? AND updated_at>=?",
                          (len(WITHDRAWN), WITHDRAWN, since)).fetchone()[0]
            if n >= WITHDRAW_MAX_DAY:
                raise Refused(f"đã rút {n} đề trong 24 giờ (trần {WITHDRAW_MAX_DAY})")
            path = topics_dir / r["file"]
            if path.is_symlink() or not path.is_file():
                raise Refused(f"không thấy file đề {r['file']}")
            raw = path.read_bytes()
            data = json.loads(raw)
            keep = [t for t in data["topics"] if not (isinstance(t, dict) and t.get("id") == tid)]
            if c.execute("UPDATE topics SET status='failed', reason=?, updated_at=? WHERE id=? AND status='todo'",
                         (WITHDRAWN + reason, now_iso(), tid)).rowcount != 1:
                raise Refused(f"{tid} vừa đổi trạng thái")
            backup = None
            if len(keep) != len(data["topics"]):            # ghi file trước COMMIT: ghi hỏng thì sổ cũng trở lại như cũ
                backup_dir.mkdir(parents=True, exist_ok=True)
                backup = backup_dir / f"{path.stem}.{tid}.{datetime.now(timezone.utc):%Y%m%dT%H%M%S%f}.json"
                backup.write_bytes(raw)
                tmp = path.with_suffix(".tmp")
                tmp.write_text(json.dumps({**data, "topics": keep}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                os.replace(tmp, path)
        return {"id": tid, "file": r["file"], "con_lai": len(keep), "sao_luu": backup.name if backup else None}
