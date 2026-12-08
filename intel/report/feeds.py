"""`python -m intel feeds`: xuất Atom video đối thủ theo từng ngách cho FreshRSS trên Oracle.

Không đăng ký RSS kênh YouTube trực tiếp (robots.txt): chỉ dựng lại từ dữ liệu intel đã có (`competitor`, `ext_video`,
`ext_video_snapshot`). Mỗi kênh ngách một file `<out>/<kênh>.xml`, ghi file tạm rồi `os.replace` (FreshRSS không bao giờ
đọc phải file dở).

Mỗi feed: video của đối thủ ĐANG THEO DÕI (status = 'active') đăng trong 7 ngày, đã qua deny-list của kênh, tiêu đề qua
`topics.normalize`; tối đa 60 mục, xếp theo r bứt phá (đã áp sàn view của kênh, như `signal_v`) giảm dần rồi view/ngày.
Chỉ dữ liệu công khai của đối thủ: không đọc bảng nào của kênh mình (own_*), không có số riêng tư.
"""
from __future__ import annotations

import os
import re
import sqlite3
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

from .. import config, deny
from ..score import topics
from ..store import iso

ATOM = "http://www.w3.org/2005/Atom"
MEDIA = "http://search.yahoo.com/mrss/"
WINDOW = timedelta(days=7)
LIMIT = 60
FILE_MODE = 0o644                 # nginx (www-data) phải đọc được; mkstemp mặc định 0600

ET.register_namespace("", ATOM)
ET.register_namespace("media", MEDIA)


def out_dir(env: dict | None = None) -> Path:
    env = os.environ if env is None else env
    return Path(env["INTEL_FEEDS_DIR"]).expanduser() if env.get("INTEL_FEEDS_DIR") else config.home(env) / "feeds"


def _num(value: float) -> str:
    return f"{int(round(value)):,}".replace(",", ".")


def _age(hours: float) -> str:
    return f"{int(hours)} giờ" if hours < 48 else f"{int(hours // 24)} ngày"


def entries(conn: sqlite3.Connection, cfg: config.IntelConfig, now: datetime, ratios: dict, limit: int = LIMIT) -> list[dict]:
    """Các mục của feed một kênh, đã lọc và xếp."""
    rows = conn.execute(
        "SELECT v.video_id, v.title, v.published_at, v.format, MIN(c.name) AS name FROM ext_video v JOIN competitor c "
        "ON c.channel_id = v.channel_id AND c.kenh = ? AND c.status = 'active' WHERE v.title != '' "
        "AND v.published_at IS NOT NULL AND v.published_at >= ? AND v.published_at <= ? GROUP BY v.video_id",
        (cfg.kenh, iso(now - WINDOW), iso(now))).fetchall()
    out = []
    for row in rows:
        if deny.reason(row["title"], cfg):
            continue
        born = datetime.fromisoformat(row["published_at"].replace("Z", "+00:00"))
        age_h = max((now - born).total_seconds() / 3600.0, 1.0)
        snap = conn.execute("SELECT MAX(views) FROM ext_video_snapshot WHERE video_id = ? AND captured_at <= ?",
                            (row["video_id"], iso(now))).fetchone()[0]
        _, best = topics.signal_v([row["video_id"]], ratios, cfg.floors["ext_min_views"])
        out.append({"video_id": row["video_id"], "title": topics.normalize(xml_safe(row["title"]), cfg.kenh),
                    "channel": " ".join(xml_safe(row["name"] or "").split()), "published_at": row["published_at"], "format": row["format"],
                    "views": snap, "per_day": (snap / (age_h / 24.0)) if snap is not None else None, "age_h": age_h,
                    "r": best["r"] if best else None})
    # Chỉ video bứt phá thật (r > 1, cũng là điều kiện gắn [×r]) được ưu tiên; r <= 1 và chưa có r (video < ~22 giờ,
    # kênh chưa đủ nền) xếp chung theo view/ngày, để video tụt nền không đẩy video mới đang lên ra khỏi trần 60 mục.
    out.sort(key=lambda e: (-(e["r"] if (e["r"] or 0.0) > 1.0 else 0.0), -(e["per_day"] or 0.0), e["video_id"]))
    return out[:limit]


_XML_INVALID = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def xml_safe(value: object) -> str:
    """Bỏ ký tự XML 1.0 cấm (ElementTree không tự bỏ; một ký tự lọt là FreshRSS từ chối cả feed)."""
    return _XML_INVALID.sub("", str(value))


def _sub(parent: ET.Element, tag: str, text: str | None = None, ns: str = ATOM, **attrs) -> ET.Element:
    node = ET.SubElement(parent, f"{{{ns}}}{tag}", {k: xml_safe(v) for k, v in attrs.items()})
    if text is not None:
        node.text = xml_safe(text)
    return node


def build(kenh: str, items: list[dict], now: datetime) -> bytes:
    feed = ET.Element(f"{{{ATOM}}}feed")
    _sub(feed, "title", f"Đối thủ {kenh.upper()} — 7 ngày")
    _sub(feed, "id", f"urn:intel:feeds:{kenh}")
    _sub(feed, "updated", iso(now))
    _sub(_sub(feed, "author"), "name", "intel")
    _sub(feed, "generator", "vietneu intel feeds")
    for item in items:
        vid = item["video_id"]
        watch = f"https://www.youtube.com/watch?v={vid}"
        thumb = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
        tag = f"[×{item['r']:.1f}] " if item["r"] is not None and item["r"] > 1.0 else ""
        entry = _sub(feed, "entry")
        _sub(entry, "id", f"yt:video:{vid}")
        _sub(entry, "title", tag + item["title"])
        _sub(entry, "link", rel="alternate", type="text/html", href=watch)
        _sub(entry, "link", rel="enclosure", type="image/jpeg", href=thumb)
        _sub(_sub(entry, "author"), "name", item["channel"] or "?")
        _sub(entry, "published", item["published_at"])
        _sub(entry, "updated", item["published_at"])
        _sub(entry, "thumbnail", None, ns=MEDIA, url=thumb, width="480", height="360")
        parts = [f"{_num(item['views'])} view" if item["views"] is not None else "chưa có số view"]
        if item["per_day"] is not None:
            parts.append(f"{_num(item['per_day'])} view/ngày")
        parts += [_age(item["age_h"]), {"short": "short", "long": "long"}.get(item["format"] or "", "?")]
        parts.append(f"r ×{item['r']:.1f}" if item["r"] is not None else "r: chưa đủ nền")
        html = (f'<p><a href="{escape(watch)}"><img src="{escape(thumb)}" alt="{escape(item["title"])}"/></a></p>'
                f"<p>{escape(' · '.join(parts))}</p>")
        _sub(entry, "content", html, type="html")
    if hasattr(ET, "indent"):
        ET.indent(feed)
    return ET.tostring(feed, encoding="utf-8", xml_declaration=True)


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, FILE_MODE)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def run(conn: sqlite3.Connection, configs: dict, now: datetime, out: Path) -> dict[str, int]:
    """Ghi `<out>/<kênh>.xml` cho từng kênh; trả {kênh: số mục}."""
    ratios = topics.breakout_ratios(conn, now)
    counts = {}
    for kenh in sorted(configs):
        if not config._NAME.match(kenh):
            raise ValueError(f"tên kênh không hợp lệ cho tên file: {kenh!r}")
        items = entries(conn, configs[kenh], now, ratios)
        write_atomic(out / f"{kenh}.xml", build(kenh, items, now))
        counts[kenh] = len(items)
    return counts
