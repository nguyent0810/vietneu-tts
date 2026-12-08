"""intel/report/feeds.py: Atom video đối thủ 7 ngày theo kênh cho FreshRSS. DB mẫu, không mạng."""
from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intel import cli, config, store  # noqa: E402
from intel.report import feeds  # noqa: E402
from intel.store import iso  # noqa: E402

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)
NS = {"a": feeds.ATOM, "media": feeds.MEDIA}
CH_FS, CH_FS_OFF, CH_BUD = "UCfscompetitor000000000001", "UCfscompetitor000000000002", "UCbudcompetitor00000000001"


@pytest.fixture()
def conn(tmp_path):
    connection = store.open_db(tmp_path / "intel.sqlite", NOW)
    yield connection
    connection.close()


@pytest.fixture(scope="module")
def configs():
    return {kenh: config.load(kenh) for kenh in ("fs", "bud")}


def competitor(conn, kenh, channel, name, status="active"):
    conn.execute("INSERT INTO competitor (kenh, channel_id, name, origin, status, first_seen_at) VALUES (?, ?, ?, 'fixed', ?, ?)",
                 (kenh, channel, name, status, iso(NOW - timedelta(days=60))))


def video(conn, video_id, channel, born, shots=(), title="Video mẫu", fmt="long"):
    conn.execute("INSERT INTO ext_video (video_id, channel_id, title, published_at, format, source, first_seen_at) "
                 "VALUES (?, ?, ?, ?, ?, 'yt_api', ?)", (video_id, channel, title, iso(born), fmt, iso(born)))
    for age_h, views in shots:
        conn.execute("INSERT INTO ext_video_snapshot (video_id, captured_at, views, source) VALUES (?, ?, ?, 'yt_api')",
                     (video_id, iso(born + timedelta(hours=age_h)), views))


def seed(conn):
    competitor(conn, "fs", CH_FS, "Kênh <Tử Vi> & Phong Thủy")
    competitor(conn, "fs", CH_FS_OFF, "Kênh đã tắt", status="paused")
    competitor(conn, "bud", CH_BUD, "Pháp Âm")
    for i in range(6):                                   # nền: 3.000 view lúc 24 giờ, đăng 20–15 ngày trước
        video(conn, f"fsbase{i}", CH_FS, NOW - timedelta(days=20 - i), [(24, 3000 + i)])
    born = NOW - timedelta(hours=30)
    video(conn, "fshot", CH_FS, born, [(24, 9000), (30, 10000)], title="Tử vi tuổi Lợn \"2027\" <b>& lộc</b>")
    video(conn, "fswarm", CH_FS, born, [(24, 6000), (30, 7000)], title="Phong thủy bàn thờ")
    video(conn, "fsfast", CH_FS, NOW - timedelta(days=2), [(47, 4000)], title="Không có r, nhiều view/ngày", fmt="short")
    video(conn, "fsslow", CH_FS, NOW - timedelta(days=5), [(119, 500)], title="Không có r, ít view/ngày", fmt="short")
    video(conn, "fsold", CH_FS, NOW - timedelta(days=8), [(24, 99999)], title="Quá 7 ngày")
    video(conn, "fsdeny", CH_FS, NOW - timedelta(days=1), [(23, 50000)], title="Tin thiên tai miền Trung")
    video(conn, "fsoff", CH_FS_OFF, NOW - timedelta(days=1), [(23, 50000)], title="Của kênh đã tắt")
    video(conn, "budnew", CH_BUD, NOW - timedelta(days=3), [(70, 1200)], title="Lời Phật dạy")


def parse(path: Path) -> ET.Element:
    return ET.fromstring(path.read_bytes())


def test_feeds_per_channel_filter_order_and_markup(conn, configs, tmp_path):
    seed(conn)
    out = tmp_path / "feeds"
    counts = feeds.run(conn, configs, NOW, out)
    assert counts == {"bud": 1, "fs": 4}
    assert sorted(p.name for p in out.iterdir()) == ["bud.xml", "fs.xml"]        # không còn file tạm

    root = parse(out / "fs.xml")
    assert root.find("a:title", NS).text == "Đối thủ FS — 7 ngày"
    assert root.find("a:id", NS).text == "urn:intel:feeds:fs"
    assert root.find("a:updated", NS).text == "2026-12-08T12:00:00Z"
    ids = [e.find("a:id", NS).text for e in root.findall("a:entry", NS)]
    # r giảm dần (fshot > fswarm), rồi video chưa có r theo view/ngày; ngoài 7 ngày, bị chặn, kênh tắt: loại
    assert ids == ["yt:video:fshot", "yt:video:fswarm", "yt:video:fsfast", "yt:video:fsslow"]

    hot = root.find("a:entry", NS)
    title = hot.find("a:title", NS).text
    assert title.startswith("[×3.0] ") and "tuổi Hợi" in title and '"2027" <b>& lộc</b>' in title   # normalize FS + giữ nguyên ký tự
    assert hot.find("a:author/a:name", NS).text == "Kênh <Tử Vi> & Phong Thủy"
    assert hot.find("a:link[@rel='alternate']", NS).get("href") == "https://www.youtube.com/watch?v=fshot"
    thumb = "https://i.ytimg.com/vi/fshot/hqdefault.jpg"
    assert hot.find("media:thumbnail", NS).get("url") == thumb
    assert hot.find("a:link[@rel='enclosure']", NS).get("href") == thumb
    assert hot.find("a:published", NS).text == iso(NOW - timedelta(hours=30))
    content = hot.find("a:content", NS)
    assert content.get("type") == "html"
    html = content.text
    assert f'<a href="https://www.youtube.com/watch?v=fshot"><img src="{thumb}"' in html
    assert "&lt;b&gt;&amp; lộc&lt;/b&gt;" in html and "<b>" not in html          # HTML trong tiêu đề bị thoát
    assert "10.000 view" in html and "30 giờ" in html and "long" in html and "r ×3.0" in html

    raw = (out / "fs.xml").read_bytes()
    assert raw.startswith(b"<?xml") and 'xmlns:media="http://search.yahoo.com/mrss/"' in raw.decode("utf-8")
    assert b"<b>" not in raw                                                     # mọi ký tự đặc biệt đã thoát trong XML
    slow = root.findall("a:entry", NS)[-1]
    assert not slow.find("a:title", NS).text.startswith("[")                     # không có r: không gắn thẻ
    assert "r: chưa đủ nền" in slow.find("a:content", NS).text and "5 ngày" in slow.find("a:content", NS).text

    bud = parse(out / "bud.xml")
    assert [e.find("a:id", NS).text for e in bud.findall("a:entry", NS)] == ["yt:video:budnew"]
    assert bud.find("a:entry/a:author/a:name", NS).text == "Pháp Âm"


def test_cap_60_and_rewrite_is_atomic(conn, configs, tmp_path):
    competitor(conn, "fs", CH_FS, "FS")
    for i in range(75):
        video(conn, f"v{i:03d}", CH_FS, NOW - timedelta(hours=10 + i), [(5, 100 * (i + 1))])
    out = tmp_path / "feeds"
    out.mkdir()
    (out / "fs.xml").write_text("cũ")
    feeds.run(conn, {"fs": configs["fs"]}, NOW, out)
    entries = parse(out / "fs.xml").findall("a:entry", NS)
    assert len(entries) == feeds.LIMIT == 60
    assert sorted(p.name for p in out.iterdir()) == ["fs.xml"]
    assert (out / "fs.xml").stat().st_mode & 0o777 == 0o644                      # nginx đọc được


def test_write_failure_leaves_old_file_and_no_temp(tmp_path, monkeypatch):
    target = tmp_path / "fs.xml"
    target.write_bytes(b"old")

    def boom(*args):
        raise OSError("đĩa đầy")

    monkeypatch.setattr(feeds.os, "replace", boom)
    with pytest.raises(OSError):
        feeds.write_atomic(target, b"new")
    assert target.read_bytes() == b"old" and [p.name for p in tmp_path.iterdir()] == ["fs.xml"]


def test_feeds_do_not_read_own_channel_tables():
    source = (ROOT / "intel" / "report" / "feeds.py").read_text(encoding="utf-8")
    tables = set(re.findall(r"\b(?:FROM|JOIN) ([a-z_]+)\b", source))
    assert tables == {"ext_video", "competitor", "ext_video_snapshot"}, tables


def test_cli_feeds_writes_to_env_dir(conn, tmp_path, monkeypatch, capsys):
    seed(conn)
    out = tmp_path / "srv"
    monkeypatch.setenv("INTEL_FEEDS_DIR", str(out))
    monkeypatch.setattr(config, "load_all", lambda: {"fs": config.load("fs")})
    db = tmp_path / "intel.sqlite"
    assert cli.main(["feeds", "--db", str(db), "--now", "2026-12-08T12:00:00Z"]) == 0
    assert (out / "fs.xml").is_file() and "fs: 4 video" in capsys.readouterr().out
    assert feeds.out_dir({"INTEL_HOME": str(tmp_path / "h")}) == tmp_path / "h" / "feeds"


# ---------------- vòng sửa sau review (agy) ----------------
def test_weak_r_does_not_outrank_fresh_video(conn, configs, tmp_path):
    competitor(conn, "fs", CH_FS, "FS")
    for i in range(6):
        video(conn, f"base{i}", CH_FS, NOW - timedelta(days=20 - i), [(24, 3000 + i)])
    video(conn, "weak", CH_FS, NOW - timedelta(hours=30), [(24, 2400), (30, 2500)])     # r ≈ 0,8 (trên sàn 2.000 view)
    video(conn, "fresh", CH_FS, NOW - timedelta(hours=6), [(5, 9000)])                  # mới 6 giờ: chưa có r
    items = feeds.entries(conn, configs["fs"], NOW, feeds.topics.breakout_ratios(conn, NOW))
    weak = next(e for e in items if e["video_id"] == "weak")
    assert 0 < weak["r"] <= 1.0
    assert [e["video_id"] for e in items][:2] == ["fresh", "weak"]
    feeds.run(conn, {"fs": configs["fs"]}, NOW, tmp_path)
    titles = [e.find("a:title", NS).text for e in parse(tmp_path / "fs.xml").findall("a:entry", NS)]
    assert not any(t.startswith("[") for t in titles)                                   # r <= 1: không gắn thẻ


def test_control_chars_are_stripped(conn, configs, tmp_path):
    competitor(conn, "fs", CH_FS, "Kênh\x0bxấu\x00")
    video(conn, "ctrl", CH_FS, NOW - timedelta(days=1), [(20, 100)], title="Tiêu\x08 đề\x01 lạ\x0c￾")
    feeds.run(conn, {"fs": configs["fs"]}, NOW, tmp_path)
    entry = parse(tmp_path / "fs.xml").find("a:entry", NS)                             # parse được = XML hợp lệ
    assert entry.find("a:author/a:name", NS).text == "Kênhxấu"
    assert entry.find("a:title", NS).text == "Tiêu đề lạ"
    assert "\x08" not in entry.find("a:content", NS).text


def test_empty_niche_writes_valid_empty_feed(conn, configs, tmp_path):
    assert feeds.run(conn, {"bud": configs["bud"]}, NOW, tmp_path) == {"bud": 0}
    root = parse(tmp_path / "bud.xml")
    assert root.find("a:id", NS).text == "urn:intel:feeds:bud" and root.findall("a:entry", NS) == []


def test_video_without_snapshot(conn, configs, tmp_path):
    competitor(conn, "fs", CH_FS, "FS")
    video(conn, "nosnap", CH_FS, NOW - timedelta(hours=3), title="Chưa chụp số")
    feeds.run(conn, {"fs": configs["fs"]}, NOW, tmp_path)
    content = parse(tmp_path / "fs.xml").find("a:entry/a:content", NS).text
    assert "chưa có số view" in content and "view/ngày" not in content and "3 giờ" in content


def test_cli_errors_return_2(tmp_path, capsys):
    db = tmp_path / "intel.sqlite"
    store.open_db(db, NOW).close()
    assert cli.main(["feeds", "--db", str(db), "--now", "2026-12-08T12:00:00", "--out", str(tmp_path / "o")]) == 2
    assert cli.main(["feeds", "--db", str(tmp_path / "khong_co.sqlite"), "--out", str(tmp_path / "o")]) == 2
    err = capsys.readouterr().err
    assert "múi giờ" in err and "chưa có DB" in err and not (tmp_path / "o").exists()
