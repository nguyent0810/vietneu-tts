"""Sổ video (#975): kho SQLite NGOÀI GIT nối đặc trưng sản xuất với kết quả theo ngày.

Kho mặc định: `data/analytics/video_ledger.sqlite` (thư mục `data/analytics/` đã gitignore). Đổi bằng tham số
`path` hoặc biến môi trường `VIDEO_LEDGER_DB`. Số liệu kênh là riêng tư: không đưa kho vào git.

Bảng:
  obs         chuỗi theo ngày, CHỈ GHI THÊM. Mỗi dòng = một lần quan sát một số đo cho (video_id, day, source, metric).
              Chỉ thêm dòng khi giá trị khác lần quan sát mới nhất của cùng khoá; không bao giờ sửa hay xoá.
  pull        mỗi lần ingest một nguồn: kênh, nguồn, ngày cuối của dữ liệu, giờ kéo, ghi chú (nguồn nào thiếu).
  video_meta  một dòng mỗi video: kênh, giờ lên sóng, thời lượng, loại. Ghi đè được (thông tin, không phải số đo).
  features    một dòng mỗi video, DỰNG LẠI ĐƯỢC từ spec/plan/sổ đa dạng/upload_log (có `built_at`).
              Cột gốc của `content_metadata` (intel/schema.sql) cộng cột cho ba kênh. Không suy ra được thì NULL.
  x_<tên>     bảng mở rộng theo video_id do ticket sau tạo (#981 giữ chân theo cảnh, #982 chấm dự đoán).

API công khai (giữ ổn định):
  default_path(root=None) -> Path                       đường dẫn kho mặc định (theo env nếu có)
  open_ledger(path=None, readonly=False) -> Connection   mở kho, tạo bảng nếu thiếu (row_factory=Row)
  add_obs(conn, video_id, channel, day, source, metric, value, fetched_at=None) -> bool
                                                         ghi một quan sát; True nếu thêm dòng mới
  add_obs_many(conn, rows, fetched_at=None) -> (added, seen)
                                                         rows = iterable (video_id, channel, day, source, metric, value)
  get_series(conn, video_id, metric=None, source=None, history=False) -> list[dict]
                                                         chuỗi theo ngày (mặc định lần quan sát mới nhất mỗi khoá)
  get_metric(conn, video_id, metric) -> float | None     views_7d | views_28d | avp | ctr, hoặc tên số đo thô
  metric_info(conn, video_id, metric) -> dict | None     như trên kèm day/source/metric/basis (cách tính)
  put_video_meta(conn, video_id, channel, **fields)      published_at, duration_s, privacy, kind
  get_video_meta(conn, video_id) -> dict | None
  put_features(conn, video_id, **fields)                 thay cả dòng đặc trưng (cột không nêu = NULL); ValueError nếu lạ cột
  get_features(conn, video_id) -> dict | None
  FEATURE_COLUMNS                                        tên các cột của bảng features
  ensure_ext_table(conn, name, columns) -> str           tạo/bổ sung cột bảng `x_<name>` (video_id khoá chính); trả tên bảng
  put_ext(conn, name, video_id, **fields)                ghi (upsert) một dòng bảng mở rộng
  get_ext(conn, name, video_id) -> dict | None
  median_ci(values) -> (median, lo, hi)                  trung vị và khoảng 95% của trung vị (xếp thứ hạng nhị thức)
  pt_day(iso) -> str                                     ngày YYYY-MM-DD theo giờ Thái Bình Dương (ADR 0015)

Cách tính số đo (ADR 0015, docs/adr/0015-cach-do-so-lieu-kenh.md):
  views_7d   tổng `views` theo ngày của 7 ngày PT kể từ ngày lên sóng (ngày lên sóng + 6). Chỉ trả số khi đã có
             dòng của NGÀY CUỐI cửa sổ (Analytics trễ khoảng 3 ngày); ngày giữa cửa sổ không có dòng tính 0.
  views_28d  `views_w28` của lần kéo gần nhất mà ngày kết thúc cửa sổ >= ngày lên sóng + 27 (cửa sổ 28 ngày trượt,
             không phải 28 ngày đầu; video chưa đủ 28 ngày thì None).
  avp        % thời lượng xem trung bình: ưu tiên avp_life, avp_w365, avp_w28, avp_w7 (cái đầu tiên có số).
  ctr        CTR (%) chỉ có từ Studio: ctr_life, ctr_w365, ctr_w90, ctr_w28, ctr_w7.
"""
from __future__ import annotations

import math
import os
import re
import sqlite3
import statistics
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENV_DB = "VIDEO_LEDGER_DB"
DEFAULT_REL = Path("data") / "analytics" / "video_ledger.sqlite"

FEATURE_COLUMNS = (
    "video_id", "production_id", "channel", "channel_id", "kind", "lane", "topic", "series", "style", "look",
    "theme", "voice", "writer", "bgm", "planned_duration_seconds", "duration_s", "topic_cluster", "hook_type",
    "narrative_structure", "thumbnail_variant", "dang", "dang_raw", "khuon", "khuon_raw", "cum_cau", "cum_cau_raw",
    "lang_kinh", "lang_kinh_raw", "script_word_count", "pacing_wpm", "visuals_count", "scene_counts", "src_mix",
    "tags", "notes", "publish_at", "publish_hour", "built_at",
)
_INT_COLS = {"planned_duration_seconds", "script_word_count", "visuals_count", "publish_hour"}
_REAL_COLS = {"duration_s", "pacing_wpm"}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS obs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id   TEXT NOT NULL,
    channel    TEXT NOT NULL,
    day        TEXT NOT NULL,
    source     TEXT NOT NULL,
    metric     TEXT NOT NULL,
    value      REAL NOT NULL,
    fetched_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_obs_key ON obs (video_id, day, source, metric, id);
CREATE INDEX IF NOT EXISTS idx_obs_channel ON obs (channel, metric);
CREATE TABLE IF NOT EXISTS pull (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    channel    TEXT NOT NULL,
    source     TEXT NOT NULL,
    end_day    TEXT,
    fetched_at TEXT NOT NULL,
    added      INTEGER,
    seen       INTEGER,
    note       TEXT
);
CREATE TABLE IF NOT EXISTS video_meta (
    video_id     TEXT PRIMARY KEY,
    channel      TEXT NOT NULL,
    published_at TEXT,
    duration_s   REAL,
    privacy      TEXT,
    kind         TEXT,
    updated_at   TEXT NOT NULL
);
"""
_META_FIELDS = ("published_at", "duration_s", "privacy", "kind")
_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,40}$")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def default_path(root: Path | None = None) -> Path:
    env = os.environ.get(ENV_DB)
    if env:
        return Path(env)
    return Path(root or ROOT) / DEFAULT_REL


def _features_ddl() -> str:
    cols = []
    for c in FEATURE_COLUMNS:
        t = "INTEGER" if c in _INT_COLS else "REAL" if c in _REAL_COLS else "TEXT"
        cols.append(f"{c} {t}" + (" PRIMARY KEY" if c == "video_id" else ""))
    return "CREATE TABLE IF NOT EXISTS features (\n    " + ",\n    ".join(cols) + "\n)"


def open_ledger(path: str | Path | None = None, readonly: bool = False) -> sqlite3.Connection:
    """Mở kho, tạo bảng nếu thiếu. readonly=True: mở chỉ đọc, không tạo file/bảng (FileNotFoundError nếu chưa có kho)."""
    p = Path(path) if path else default_path()
    if readonly:
        if not p.is_file():
            raise FileNotFoundError(f"chưa có kho {p.name}: chạy learn.py ingest-api hoặc backfill trước")
        c = sqlite3.connect(p.resolve().as_uri() + "?mode=ro", uri=True, timeout=30.0)
        c.row_factory = sqlite3.Row
        return c
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(p, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(_SCHEMA)
    conn.execute(_features_ddl())
    conn.execute("CREATE INDEX IF NOT EXISTS idx_features_channel ON features (channel, kind)")
    conn.commit()
    return conn


# ── chuỗi theo ngày ─────────────────────────────────────────────────────────

def _add(conn, video_id, channel, day, source, metric, value, fetched_at) -> bool:
    if value is None:
        return False
    try:
        value = float(value)
    except (TypeError, ValueError):
        return False
    if math.isnan(value) or math.isinf(value):
        return False
    last = conn.execute("SELECT value FROM obs WHERE video_id=? AND day=? AND source=? AND metric=? "
                        "ORDER BY id DESC LIMIT 1", (video_id, day, source, metric)).fetchone()
    if last is not None and last[0] == value:
        return False
    conn.execute("INSERT INTO obs (video_id, channel, day, source, metric, value, fetched_at) VALUES (?,?,?,?,?,?,?)",
                 (video_id, channel, day, source, metric, value, fetched_at))
    return True


def add_obs(conn, video_id, channel, day, source, metric, value, fetched_at=None) -> bool:
    """Ghi một quan sát. Trả True nếu thêm dòng mới (giá trị khác lần mới nhất của cùng khoá)."""
    added = _add(conn, video_id, channel, str(day), source, metric, value, fetched_at or _now())
    conn.commit()
    return added


def add_obs_many(conn, rows, fetched_at=None) -> tuple[int, int]:
    """rows: (video_id, channel, day, source, metric, value). Trả (số dòng thêm, số quan sát đã xét)."""
    ts = fetched_at or _now()
    added = seen = 0
    for video_id, channel, day, source, metric, value in rows:
        if value is None:
            continue
        seen += 1
        added += _add(conn, video_id, channel, str(day), source, metric, value, ts)
    conn.commit()
    return added, seen


def get_series(conn, video_id, metric=None, source=None, history=False) -> list[dict]:
    where, args = ["video_id=?"], [video_id]
    if metric:
        where.append("metric=?"); args.append(metric)
    if source:
        where.append("source=?"); args.append(source)
    w = " AND ".join(where)
    if history:
        sql = f"SELECT day, source, metric, value, fetched_at, id FROM obs WHERE {w} ORDER BY day, source, metric, id"
    else:
        sql = (f"SELECT day, source, metric, value, fetched_at, id FROM obs WHERE {w} AND id IN "
               f"(SELECT MAX(id) FROM obs WHERE {w} GROUP BY day, source, metric) ORDER BY day, source, metric")
        args = args + args
    return [dict(r) for r in conn.execute(sql, args)]


def _latest(conn, video_id, metric, min_day=None):
    """Quan sát mới nhất (ngày lớn nhất, rồi lần kéo mới nhất) của số đo thô, mọi nguồn."""
    sql = ("SELECT day, source, metric, value FROM obs WHERE video_id=? AND metric=?"
           + (" AND day>=?" if min_day else "") + " ORDER BY day DESC, id DESC LIMIT 1")
    r = conn.execute(sql, (video_id, metric) + ((min_day,) if min_day else ())).fetchone()
    return dict(r) if r else None


def _us_dst(d_utc: datetime) -> bool:
    """Giờ hè Mỹ (luật từ 2007): từ 02:00 PST chủ nhật thứ hai của tháng 3 đến 02:00 PDT chủ nhật đầu tháng 11."""
    y = d_utc.year
    mar = datetime(y, 3, 8, 10, tzinfo=timezone.utc)       # 02:00 PST = 10:00 UTC, sớm nhất là ngày 8/3
    mar += timedelta(days=(6 - mar.weekday()) % 7)         # tới chủ nhật (weekday: thứ hai = 0, chủ nhật = 6)
    nov = datetime(y, 11, 1, 9, tzinfo=timezone.utc)       # 02:00 PDT = 09:00 UTC, sớm nhất là ngày 1/11
    nov += timedelta(days=(6 - nov.weekday()) % 7)
    return mar <= d_utc < nov


def pt_day(iso: str) -> str:
    """Ngày theo giờ Thái Bình Dương (ADR 0015). Máy không có tzdata (Windows thiếu gói `tzdata`) thì tự tính
    giờ hè theo luật Mỹ từ 2007, cho cùng kết quả."""
    s = str(iso).strip().replace("Z", "+00:00")
    d = datetime.fromisoformat(s)
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("America/Los_Angeles")
    except Exception:  # noqa: BLE001  # thiếu tzdata: tự tính
        tz = timezone(timedelta(hours=-7 if _us_dst(d.astimezone(timezone.utc)) else -8))
    return d.astimezone(tz).date().isoformat()


def _pub_day(conn, video_id) -> str | None:
    r = conn.execute("SELECT published_at FROM video_meta WHERE video_id=?", (video_id,)).fetchone()
    if not r or not r[0]:
        return None
    try:
        return pt_day(r[0])
    except ValueError:
        return None


def metric_info(conn, video_id, metric) -> dict | None:
    """Giá trị + nguồn gốc của một số đo; None nếu chưa có. Xem docstring đầu module về cách tính."""
    if metric == "views_7d":
        pub = _pub_day(conn, video_id)
        if not pub:
            return None
        p = date.fromisoformat(pub)
        last = (p + timedelta(days=6)).isoformat()
        rows = conn.execute(
            "SELECT day, value FROM obs WHERE video_id=? AND metric='views' AND day BETWEEN ? AND ? AND id IN "
            "(SELECT MAX(id) FROM obs WHERE video_id=? AND metric='views' GROUP BY day, source) "
            "AND source='api183'", (video_id, pub, last, video_id)).fetchall()
        days = {r[0]: r[1] for r in rows}
        if last not in days:
            return None   # chưa có số của ngày cuối cửa sổ: không đoán
        return {"value": float(sum(days.values())), "day": last, "source": "api183", "metric": "views",
                "basis": f"tổng views theo ngày, 7 ngày PT từ {pub} (ADR 0015)"}
    if metric == "views_28d":
        pub = _pub_day(conn, video_id)
        if not pub:
            return None
        need = (date.fromisoformat(pub) + timedelta(days=27)).isoformat()
        o = _latest(conn, video_id, "views_w28", min_day=need)
        return None if not o else {**o, "basis": "views của cửa sổ 28 ngày trượt, lần kéo mới nhất đủ 28 ngày tuổi"}
    order = {"avp": ("avp_life", "avp_w365", "avp_w28", "avp_w7"),
             "ctr": ("ctr_life", "ctr_w365", "ctr_w90", "ctr_w28", "ctr_w7")}.get(metric)
    for m in order or (metric,):
        o = _latest(conn, video_id, m)
        if o:
            return {**o, "basis": f"quan sát mới nhất của {m}"}
    return None


def get_metric(conn, video_id, metric) -> float | None:
    info = metric_info(conn, video_id, metric)
    return None if info is None else info["value"]


# ── meta và đặc trưng ───────────────────────────────────────────────────────

def put_video_meta(conn, video_id, channel, **fields) -> None:
    bad = set(fields) - set(_META_FIELDS)
    if bad:
        raise ValueError(f"cột video_meta lạ: {sorted(bad)}")
    old = get_video_meta(conn, video_id) or {}
    row = {k: fields.get(k, old.get(k)) for k in _META_FIELDS}
    conn.execute("INSERT OR REPLACE INTO video_meta (video_id, channel, published_at, duration_s, privacy, kind, updated_at)"
                 " VALUES (?,?,?,?,?,?,?)",
                 (video_id, channel, row["published_at"], row["duration_s"], row["privacy"], row["kind"], _now()))
    conn.commit()


def get_video_meta(conn, video_id) -> dict | None:
    r = conn.execute("SELECT * FROM video_meta WHERE video_id=?", (video_id,)).fetchone()
    return dict(r) if r else None


def put_features(conn, video_id, **fields) -> None:
    bad = set(fields) - set(FEATURE_COLUMNS)
    if bad:
        raise ValueError(f"cột features lạ: {sorted(bad)}")
    fields["video_id"] = video_id
    fields.setdefault("built_at", _now())
    cols = list(FEATURE_COLUMNS)
    conn.execute(f"INSERT OR REPLACE INTO features ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                 [fields.get(c) for c in cols])
    conn.commit()


def get_features(conn, video_id) -> dict | None:
    r = conn.execute("SELECT * FROM features WHERE video_id=?", (video_id,)).fetchone()
    return dict(r) if r else None


# ── bảng mở rộng ────────────────────────────────────────────────────────────

def _ext_name(name: str) -> str:
    if not _NAME.match(name):
        raise ValueError(f"tên bảng mở rộng không hợp lệ: {name!r}")
    return "x_" + name


def ensure_ext_table(conn, name: str, columns: dict[str, str]) -> str:
    """Tạo `x_<name>` (video_id khoá chính) và thêm cột còn thiếu. columns = {cột: 'TEXT'|'INTEGER'|'REAL'}."""
    table = _ext_name(name)
    for c, t in columns.items():
        if not _NAME.match(c) or t.upper() not in ("TEXT", "INTEGER", "REAL"):
            raise ValueError(f"cột/kiểu không hợp lệ: {c} {t}")
    conn.execute(f"CREATE TABLE IF NOT EXISTS {table} (video_id TEXT PRIMARY KEY)")
    have = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
    for c, t in columns.items():
        if c not in have:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {c} {t.upper()}")
    conn.commit()
    return table


def put_ext(conn, name: str, video_id: str, **fields) -> None:
    table = _ext_name(name)
    have = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
    if not have:
        raise ValueError(f"chưa có bảng {table}: gọi ensure_ext_table trước")
    bad = set(fields) - have
    if bad:
        raise ValueError(f"cột lạ của {table}: {sorted(bad)}")
    conn.execute(f"INSERT OR IGNORE INTO {table} (video_id) VALUES (?)", (video_id,))
    if fields:
        sets = ", ".join(f"{c}=?" for c in fields)
        conn.execute(f"UPDATE {table} SET {sets} WHERE video_id=?", [*fields.values(), video_id])
    conn.commit()


def get_ext(conn, name: str, video_id: str) -> dict | None:
    table = _ext_name(name)
    try:
        r = conn.execute(f"SELECT * FROM {table} WHERE video_id=?", (video_id,)).fetchone()
    except sqlite3.OperationalError:
        return None
    return dict(r) if r else None


# ── thống kê ────────────────────────────────────────────────────────────────

def median_ci(values, z: float = 1.96) -> tuple[float, float, float]:
    """(trung vị, cận dưới, cận trên). Khoảng ~95% của TRUNG VỊ theo thứ hạng nhị thức (không giả định phân phối);
    n nhỏ thì khoảng rộng, có thể trùng cả hai đầu mẫu."""
    v = sorted(float(x) for x in values)
    n = len(v)
    if n == 0:
        raise ValueError("không có giá trị")
    med = statistics.median(v)
    lo = max(1, math.floor((n - z * math.sqrt(n)) / 2))
    hi = min(n, math.ceil(1 + (n + z * math.sqrt(n)) / 2))
    return med, v[lo - 1], v[hi - 1]
