"""Sổ lịch đọc một nguồn (#985): giờ hẹn theo `upload_log` trước, `item` sau; lưới ô Short; ô trống kế tiếp.

Vì sao: đổi giờ hoặc ẩn video chỉ cập nhật `upload_log.publish_at` (`Channel._set_private`), còn `item.publish_at`
giữ giờ cũ. Lưới ô đọc `item` sẽ sai sau mỗi lần đổi giờ. Ở đây, hàng nào đã có dòng `upload_log` (cùng kênh, cùng
slug) thì giờ trong sổ là chuẩn; sổ ghi NULL (đã ẩn hoặc gỡ lịch) thì hàng không còn chiếm ô nào. Hàng chưa vào
sổ giữ cách cũ (`item.publish_at`). Mọi giờ quy về UTC chuẩn bằng `store.norm_utc`.

`next_free_slot(kênh, loại)` chỉ hỗ trợ Short (ô lấy từ `data/shorts_slots.json`, giờ Việt Nam). Long: repo chưa có
quy tắc giờ nằm trong mã hoặc dữ liệu (nhịp Long chỉ ghi trong sổ quyết định của chủ kênh), nên hàm ném SlotsUnsupported
thay vì đoán. Kênh không có ô trong file (CL) cũng vậy. Hàm chỉ ĐỌC; không lệnh xếp lịch nào gọi nó trong #985.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from factory import store, timeutil

ROOT = Path(__file__).resolve().parents[1]
SLOTS_PATH = ROOT / "data" / "shorts_slots.json"
VN = timedelta(hours=7)


class SlotsUnsupported(ValueError):
    """Chưa có nguồn giờ rõ ràng cho (kênh, loại) này."""


def open_ro(db_path: Path | None = None) -> sqlite3.Connection:
    """Mở state.sqlite chỉ đọc. Không có file thì ném FileNotFoundError (không tự tạo sổ rỗng)."""
    path = Path(db_path or store.DB_PATH)
    if not path.is_file():
        raise FileNotFoundError(f"không thấy sổ: {path.name}")
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=30.0)
    conn.row_factory = sqlite3.Row
    return conn


def _has_ledger(conn: sqlite3.Connection) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'upload_log'").fetchone() is not None


def schedule_rows(conn: sqlite3.Connection, channel: str, kind: str | None = None) -> list[dict]:
    """Mọi hàng lịch của kênh, giờ một nguồn.

    Mỗi hàng: slug, kind, stage, video_id, title, publish_at (UTC chuẩn hoặc None), source ('ledger' | 'item'),
    ledger_state. `publish_at` None = sổ ghi đã ẩn hoặc gỡ lịch (không chiếm ô). Hàng `replaced` bị bỏ.
    Dòng sổ không có `item` được thêm với kind suy từ slug (`long-` là long, còn lại None)."""
    ledger = {}
    if _has_ledger(conn):
        ledger = {r["slug"]: r for r in conn.execute(
            "SELECT slug, title, state, video_id, publish_at FROM upload_log WHERE channel = ?", (channel,))}
    out, seen = [], set()
    for r in conn.execute("SELECT slug, kind, stage, video_id, publish_at FROM item WHERE channel = ? "
                          "AND stage != 'replaced' ORDER BY publish_at, slug", (channel,)):
        seen.add(r["slug"])
        led = ledger.get(r["slug"])
        if led is not None:
            at, src = store.norm_utc(led["publish_at"]) if led["publish_at"] else None, "ledger"
            vid = led["video_id"] or r["video_id"]
            title, state = led["title"], led["state"]
        else:
            at, src, vid, title, state = store.norm_utc(r["publish_at"]), "item", r["video_id"], None, None
        out.append({"slug": r["slug"], "kind": r["kind"], "stage": r["stage"], "video_id": vid, "title": title,
                    "publish_at": at, "source": src, "ledger_state": state})
    for slug, led in ledger.items():
        if slug in seen:
            continue
        out.append({"slug": slug, "kind": "long" if slug.startswith("long-") else None, "stage": None,
                    "video_id": led["video_id"], "title": led["title"],
                    "publish_at": store.norm_utc(led["publish_at"]) if led["publish_at"] else None,
                    "source": "ledger", "ledger_state": led["state"]})
    if kind:
        out = [r for r in out if r["kind"] == kind]
    return out


def load_config(path: Path | None = None) -> dict:
    return json.loads(Path(path or SLOTS_PATH).read_text(encoding="utf-8"))


def _mins(hhmm: str) -> int:
    return int(hhmm[:2]) * 60 + int(hhmm[3:])


def _vn_time(at_utc: str) -> datetime:
    return datetime.strptime(at_utc, timeutil.UTC_FMT) + VN


def build_grid(rows: list[dict], slots: list[str], d0: date, d1: date) -> dict[date, dict[str, str | None]]:
    """{ngày: {ô: slug | None}}. Short thừa ngoài các ô nằm ở khoá '+HH:MM'. Mỗi Short vào ô GẦN NHẤT còn trống."""
    out = {d0 + timedelta(days=i): {s: None for s in slots} for i in range((d1 - d0).days + 1)}
    for r in sorted((r for r in rows if r["publish_at"]), key=lambda r: (r["publish_at"], r["slug"])):
        try:
            t = _vn_time(r["publish_at"])
        except ValueError:      # giờ hỏng trong sổ: không xếp vào ô nào
            continue
        day = out.get(t.date())
        if day is None:
            continue
        free = [s for s in slots if day[s] is None]
        if free:
            day[min(free, key=lambda s: abs(_mins(s) - t.hour * 60 - t.minute))] = r["slug"]
        else:
            day[f"+{t:%H:%M}"] = r["slug"]
    return out


def next_free_slot(channel: str, kind: str, *, now: datetime | None = None, db_path: Path | None = None,
                   conn: sqlite3.Connection | None = None, config: dict | None = None,
                   lead: timedelta = timedelta(minutes=15), horizon_days: int = 30) -> datetime:
    """Ô trống kế tiếp (datetime UTC có tzinfo) cho Short của `channel`, không sớm hơn `now + lead`.

    Ô bị coi là có người khi lưới (xem build_grid) đã gán một Short vào đó, hoặc khi bất kỳ hàng nào của kênh
    (kể cả Long) hẹn đúng giờ UTC ấy. Chỉ đọc. SlotsUnsupported cho Long và cho kênh không có ô trong file."""
    if kind != "short":
        raise SlotsUnsupported(f"chưa có quy tắc giờ cho loại {kind!r} trong mã hoặc dữ liệu của repo; chỉ hỗ trợ 'short'")
    cfg = config if config is not None else load_config()
    slots = cfg.get(channel)
    if not isinstance(slots, list) or not slots:
        raise SlotsUnsupported(f"kênh {channel} chưa có ô giờ Short trong data/shorts_slots.json")
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    own = conn is None
    conn = conn or open_ro(db_path)
    try:
        rows = schedule_rows(conn, channel)
    finally:
        if own:
            conn.close()
    taken = {r["publish_at"] for r in rows if r["publish_at"]}
    d0 = (now + VN).date()
    grid = build_grid([r for r in rows if r["kind"] == "short"], slots, d0, d0 + timedelta(days=horizon_days))
    earliest = now + lead
    for d, day in grid.items():
        for s in slots:
            if day[s] is not None:
                continue
            t = datetime.combine(d, datetime.min.time()).replace(tzinfo=timezone.utc) + timedelta(minutes=_mins(s)) - VN
            if t >= earliest and timeutil.to_utc_z(t) not in taken:
                return t
    raise SlotsUnsupported(f"không còn ô trống cho {channel} trong {horizon_days} ngày tới")
