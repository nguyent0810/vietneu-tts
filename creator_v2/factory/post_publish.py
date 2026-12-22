"""Lõi lượt quét sau giờ hẹn (#985): so sổ `upload_log` với YouTube theo ID, chỉ đọc.

Không phụ thuộc kênh: nhận danh sách `Entry` (kênh, video_id, giờ hẹn, tiêu đề, slug) và một hàm `fetch(kênh, ids)`
trả các video YouTube thấy được (dạng `videos.list`). Phần gọi mạng NẰM SAU hàm `fetch` nên test thay bằng hàm giả.

Một dòng cho mỗi lệch (`Finding`):
  QUA_GIO    quá giờ hẹn cộng khoảng chờ mà chưa công khai
  TU_CHOI    YouTube từ chối hoặc xử lý hỏng (kèm lý do)
  LECH_GIO   giờ trên kênh khác giờ trong sổ
  TRUNG_GIO  hai video cùng kênh trùng giờ
  KHONG_THAY `video_id` có trong sổ mà YouTube không trả (đã xoá?)
  KENH_IM    kênh có lịch trong N giờ qua mà không video nào lên
Tiêu đề khác sổ chỉ là thông tin (`infos`), và bỏ qua khi video có trong nhật ký đổi tiêu đề.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from factory import store, timeutil

BATCH = 50                      # videos.list nhận tối đa 50 ID mỗi lần, tốn 1 đơn vị quota
PARTS = "snippet,status,processingDetails"
GRACE_MIN = 30


@dataclass
class Entry:
    channel: str
    video_id: str
    publish_at: str             # UTC chuẩn
    slug: str = ""
    title: str | None = None


@dataclass
class Finding:
    channel: str
    video_id: str | None
    slug: str
    code: str
    message: str

    def line(self) -> str:
        who = f"{self.channel} {self.video_id or '-'}"
        return f"{self.code:<10} {who}: {self.message}"


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)
    infos: list[Finding] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)       # kênh không hỏi được
    calls: int = 0
    checked: dict[str, int] = field(default_factory=dict)  # số video đã hỏi theo kênh

    @property
    def quota_units(self) -> int:
        return self.calls           # videos.list = 1 đơn vị mỗi lần gọi

    def exit_code(self) -> int:
        return 2 if self.errors else (1 if self.findings else 0)

    def to_json(self) -> dict:
        return {"findings": [asdict(f) for f in self.findings], "infos": [asdict(f) for f in self.infos],
                "errors": self.errors, "calls": self.calls, "quota_units": self.quota_units,
                "checked": self.checked, "exit_code": self.exit_code()}


_PATHISH = re.compile(r"(?:[A-Za-z]:)?[\\/][^\s'\"]+|https?://\S+")


def short_error(exc: BaseException) -> str:
    """Tên lỗi kèm lời ngắn, đã che đường dẫn và URL (lỗi đọc credential hay gọi API không được lộ đường dẫn máy)."""
    msg = _PATHISH.sub("<...>", str(exc)).strip()[:160]
    return type(exc).__name__ + (f": {msg}" if msg else "")


def read_entries(conn, now: datetime, days_before: float = 7, days_after: float = 7) -> list[Entry]:
    """video_id trong `upload_log` (đã xong) có giờ hẹn trong [now - days_before, now + days_after]."""
    lo, hi = timeutil.to_utc_z(now - timedelta(days=days_before)), timeutil.to_utc_z(now + timedelta(days=days_after))
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'upload_log'").fetchone() is None:
        return []
    out, seen = [], set()
    for r in conn.execute("SELECT channel, slug, title, video_id, publish_at FROM upload_log "
                          "WHERE state = 'done' AND video_id IS NOT NULL AND video_id != '' "
                          "AND publish_at IS NOT NULL ORDER BY channel, publish_at, slug"):
        at = store.norm_utc(r["publish_at"])
        if not at or not (lo <= at <= hi) or (r["channel"], r["video_id"]) in seen:
            continue
        seen.add((r["channel"], r["video_id"]))
        out.append(Entry(r["channel"], r["video_id"], at, r["slug"], r["title"]))
    return out


def retitled_ids(paths: list[Path]) -> set[str]:
    """video_id đã đổi tiêu đề có chủ ý: `output/retitle/applied.jsonl` và nhật ký thao tác (retitle, hoặc edit có title)."""
    ids: set[str] = set()
    for p in paths:
        try:
            lines = Path(p).read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for ln in lines:
            try:
                d = json.loads(ln)
            except ValueError:
                continue
            if not isinstance(d, dict) or not d.get("video_id"):
                continue
            action = d.get("action")
            if action is None or action == "retitle" or (action == "edit" and "title" in (d.get("after") or {})):
                ids.add(d["video_id"])
    return ids


def _problem_reason(v: dict) -> str | None:
    st = v.get("status") or {}
    pd = v.get("processingDetails") or {}
    up = st.get("uploadStatus")
    if up == "rejected":
        return f"bị từ chối ({st.get('rejectionReason') or 'không rõ lý do'})"
    if up == "failed":
        return f"upload hỏng ({st.get('failureReason') or 'không rõ lý do'})"
    if up == "deleted":
        return "đã bị xoá khỏi kênh"
    if pd.get("processingStatus") == "failed":
        return f"xử lý hỏng ({pd.get('processingFailureReason') or 'không rõ lý do'})"
    return None


def _lech(e: Entry, at_live: str | None) -> str:
    t = timeutil.parse_iso(e.publish_at)[0]
    live = "không có giờ hẹn" if not at_live else timeutil.both(timeutil.parse_iso(at_live)[0])
    return f"sổ {timeutil.both(t)}; kênh {live}"


def check(entries: list[Entry], fetch: Callable[[str, list[str]], list[dict]], *, now: datetime | None = None,
          grace_min: float = GRACE_MIN, silent_hours: float = 24, retitled: set[str] | None = None) -> Report:
    """Quét. `fetch(kênh, ids)` gọi mỗi lần tối đa 50 ID; ném lỗi thì kênh đó vào `errors` và quét kênh khác."""
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    retitled = retitled or set()
    rep = Report()
    by_ch: dict[str, list[Entry]] = {}
    for e in entries:
        by_ch.setdefault(e.channel, []).append(e)
    grace = timedelta(minutes=grace_min)
    for ch, ents in by_ch.items():
        ids = list(dict.fromkeys(e.video_id for e in ents))
        live: dict[str, dict] = {}
        failed = False
        for i in range(0, len(ids), BATCH):
            try:
                rep.calls += 1
                for v in fetch(ch, ids[i:i + BATCH]) or []:
                    live[v["id"]] = v
            except Exception as exc:      # noqa: BLE001  lỗi mạng, token, credential: báo, đi tiếp kênh khác
                rep.errors.append(f"{ch}: không hỏi được YouTube ({short_error(exc)})")
                failed = True
                break
        if failed:
            continue
        rep.checked[ch] = len(ids)
        for e in ents:
            v = live.get(e.video_id)
            due = timeutil.parse_iso(e.publish_at)[0]
            if v is None:
                rep.findings.append(Finding(ch, e.video_id, e.slug, "KHONG_THAY",
                                            f"có trong sổ (hẹn {timeutil.both(due)}) mà YouTube không trả: đã xoá hoặc sai ID"))
                continue
            st = v.get("status") or {}
            bad = _problem_reason(v)
            if bad:
                rep.findings.append(Finding(ch, e.video_id, e.slug, "TU_CHOI", bad))
            privacy = st.get("privacyStatus")
            at_live = store.norm_utc(st.get("publishAt")) if st.get("publishAt") else None
            overdue = not bad and privacy != "public" and now > due + grace
            if overdue:
                late = int((now - due).total_seconds() // 60)
                rep.findings.append(Finding(ch, e.video_id, e.slug, "QUA_GIO",
                                            f"quá giờ hẹn {late} phút ({timeutil.both(due)}) mà vẫn {privacy}"))
            if privacy == "private" and at_live != e.publish_at and not (overdue and at_live is None):
                rep.findings.append(Finding(ch, e.video_id, e.slug, "LECH_GIO", _lech(e, at_live)))
            elif privacy == "public" and due > now + grace:
                rep.findings.append(Finding(ch, e.video_id, e.slug, "LECH_GIO",
                                            f"đã công khai trước giờ hẹn trong sổ ({timeutil.both(due)})"))
            title = (v.get("snippet") or {}).get("title")
            if e.title and title and title != e.title and e.video_id not in retitled:
                rep.infos.append(Finding(ch, e.video_id, e.slug, "LECH_TIEU_DE", f"tiêu đề kênh {title!r} khác sổ {e.title!r}"))
        # hai video trùng giờ: dùng giờ thật trên kênh nếu có, không thì giờ sổ
        slot: dict[str, list[str]] = {}
        for e in ents:
            v = live.get(e.video_id)
            if v is None:
                continue
            st = v.get("status") or {}
            at = store.norm_utc(st.get("publishAt")) if st.get("publishAt") else e.publish_at
            slot.setdefault(at, [])
            if e.video_id not in slot[at]:
                slot[at].append(e.video_id)
        for at, vids in slot.items():
            if len(vids) > 1:
                rep.findings.append(Finding(ch, vids[0], "", "TRUNG_GIO",
                                            f"{len(vids)} video cùng giờ {timeutil.both(timeutil.parse_iso(at)[0])}: {', '.join(vids)}"))
        # theo đầu ra: có lịch trong silent_hours qua mà không video nào lên
        win = [e for e in ents if now - timedelta(hours=silent_hours) <= timeutil.parse_iso(e.publish_at)[0] <= now - grace]
        if win and not any(((live.get(e.video_id) or {}).get("status") or {}).get("privacyStatus") == "public" for e in win):
            rep.findings.append(Finding(ch, None, "", "KENH_IM",
                                        f"kênh {ch} có lịch mà {int(silent_hours)} giờ qua không video nào lên ({len(win)} video hẹn)"))
    return rep


def http_fetch_factory(channels_mod=None) -> Callable[[str, list[str]], list[dict]]:
    """`fetch` thật: HttpYouTube của kênh, GET videos.list theo lô. Credential đọc lười, mỗi kênh một client.
    Test KHÔNG gọi hàm này."""
    from factory import channels as channels_default
    from factory.publish import API
    from factory.youtube_api import HttpYouTube
    import urllib.parse
    channels_mod = channels_mod or channels_default
    clients: dict[str, HttpYouTube] = {}

    def fetch(ch: str, ids: list[str]) -> list[dict]:
        if ch not in clients:
            path = channels_mod.creds_path(ch)
            if not path.is_file():
                raise FileNotFoundError(f"máy này không có credential kênh {ch}")
            clients[ch] = HttpYouTube(json.loads(path.read_text(encoding="utf-8")))
        url = f"{API}/videos?{urllib.parse.urlencode({'part': PARTS, 'id': ','.join(ids)})}"
        return clients[ch].get_json(url).get("items") or []
    return fetch
