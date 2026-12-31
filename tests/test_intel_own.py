"""Số nhà: gom view công khai của kênh mình và in cạnh đề (intel/sources/own_stats.py, intel/report/own.py)."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from intel import config, store  # noqa: E402
from intel.report import own, tiers  # noqa: E402
from intel.sources import own_stats  # noqa: E402
from intel.sources.base import Ctx  # noqa: E402
from intel.store import iso  # noqa: E402

NOW = datetime(2027, 1, 1, tzinfo=timezone.utc)
CHANNEL = "UC" + "f" * 22


class Api:
    """videos.list giả: `live` = {video_id: (tiêu đề, view, ngày tuổi, giây, trạng thái)}."""

    def __init__(self, live):
        self.live, self.asked = live, []

    def call(self, method, params):
        assert method == "videos.list" and "status" in params["part"]
        ids = params["id"].split(",")
        self.asked += ids
        return {"items": [
            {"id": i, "snippet": {"title": t, "channelId": CHANNEL, "publishedAt": iso(NOW - timedelta(days=age))},
             "contentDetails": {"duration": f"PT{sec}S"}, "statistics": {"viewCount": str(views)}, "status": {"privacyStatus": privacy}}
            for i in ids if i in self.live for t, views, age, sec, privacy in [self.live[i]]]}


def vid(n: int) -> str:
    return f"v{n:010d}"


@pytest.fixture
def conn(tmp_path):
    db = store.open_db(tmp_path / "intel.sqlite", NOW)
    db.execute("INSERT INTO channel (kenh, channel_id, updated_at) VALUES ('fs', ?, ?)", (CHANNEL, iso(NOW)))
    yield db
    db.close()


def add(conn, video_id, privacy="public", title="chưa cập nhật"):
    conn.execute("INSERT INTO video (video_id, channel_id, title, duration_seconds, privacy_status) VALUES (?, ?, ?, 0, ?)",
                 (video_id, CHANNEL, title, privacy))


def ctx(conn, now=NOW):
    out = Ctx.__new__(Ctx)
    out.conn, out.now = conn, now
    return out


def fill(conn, live):
    for video_id in live:
        add(conn, video_id)
    assert own_stats.collect(ctx(conn), Api(live)) == len(live)


def test_only_public_videos_are_asked_and_a_hidden_one_loses_its_public_mark(conn):
    for n, privacy in enumerate(["public", "public", "public", "private", None]):
        add(conn, vid(n), privacy)
    api = Api({vid(0): ("Bàn thờ hai lọ hoa", 900, 5, 14, "public"), vid(1): ("Đã đổi thành không công khai", 10, 5, 14, "unlisted")})
    assert own_stats.collect(ctx(conn), api) == 1 and sorted(api.asked) == [vid(0), vid(1), vid(2)]
    state = {row[0]: tuple(row)[1:] for row in conn.execute("SELECT video_id, title, format, published_at, privacy_status FROM video")}
    assert state[vid(0)] == ("Bàn thờ hai lọ hoa", "short", iso(NOW - timedelta(days=5)), "public")
    assert [state[vid(n)][3] for n in (1, 2, 3)] == [None, None, "private"]
    assert conn.execute("SELECT video_id, views, privacy_status FROM own_video_snapshot").fetchall()[0][:] == (vid(0), 900, "public")


def test_an_empty_answer_does_not_hide_the_whole_channel(conn):
    add(conn, vid(0))
    assert own_stats.collect(ctx(conn), Api({})) == 0
    assert conn.execute("SELECT privacy_status FROM video").fetchone()[0] == "public"


def test_recent_videos_every_few_hours_old_ones_weekly(conn):
    live = {vid(0): ("Mới", 10, 3, 14, "public"), vid(1): ("Cũ", 10, 40, 14, "public")}
    fill(conn, live)
    due = lambda **gap: own_stats.due(ctx(conn, NOW + timedelta(**gap)))
    assert due(hours=3) == [] and due(hours=6) == [vid(0)] and due(days=7) == [vid(0), vid(1)]


def test_summary_and_lines_beside_a_topic(conn):
    live = {vid(n): (f"Bàn thờ Tết đặt lọ hoa bên nào {n}", 1000 * (n + 1), 5, 14, "public") for n in range(3)}
    live |= {vid(10 + n): (f"Tam Tai 2027 gồm những tuổi {n}", 100, 30, 14, "public") for n in range(3)}
    live |= {vid(20): ("Bàn thờ hôm nay", 9, 1, 14, "public"), vid(21): ("Bàn thờ năm ngoái", 999_999, 200, 14, "public")}
    fill(conn, live)
    add(conn, vid(30), "private", "Bàn thờ Tết đặt lọ hoa bên nào, bản chưa đăng")
    cfg = config.load("fs")
    data = own.summary(conn, cfg, NOW, {"x" * 11: "bàn thờ tết đặt lọ hoa bên nào", "y" * 11: "chuyện không liên quan gì",
                                         "z" * 11: "Bao sái trước Tết có cần xin phép"})
    tiers.assert_public(data)
    data = json.loads(json.dumps(data))
    assert "chưa đăng" not in json.dumps(data, ensure_ascii=False)
    whole, *groups = data["stats"]
    assert (whole["ten"], whole["format"], whole["n"], whole["new_median"], whole["old_median"]) == ("", "short", 6, 2000, 100)
    assert [(g["ten"], g["n"], g["median"]) for g in groups] == [("bàn thờ, cúng", 3, 2000), ("hạn năm: Tam Tai, Kim Lâu, Thái Tuế", 3, 100)]
    assert [v["views"] for v in data["best"]] == [3000, 2000, 1000] and list(data["same"]) == ["x" * 11, "z" * 11]
    line = own.entry_line(data, "x" * 11, "Bàn thờ Tết đặt lọ hoa bên nào", cfg)
    assert line.startswith("nhóm bàn thờ, cúng: Short 3 bài, trung vị 2.000 view; cùng đề ") and f"https://youtu.be/{vid(2)}" in line
    assert "cùng nhóm 3 bài, cao nhất [3.000 view]" in own.entry_line(data, "z" * 11, "Bao sái trước Tết", cfg)
    assert own.entry_line(data, "y" * 11, "Chuyện không liên quan", cfg) == ""
    text = "\n".join(own.section(data, lambda t, limit: t[:limit]))
    assert "Short 550 (6 bài, 14 ngày gần đây lên 2.000)" in text and "- bàn thờ, cúng, Short: 2.000 (3 bài)" in text


@pytest.mark.parametrize("junk", [None, [], {"stats": 3, "best": "x", "same": []}, {"stats": [{"ten": 1}], "best": [{"views": "9"}],
                                                                                   "same": {"x" * 11: {"top": [None]}}}])
def test_reports_without_own_numbers_print_nothing(junk):
    assert own.section(junk, lambda t, limit: t) == [] and own.entry_line(junk, "x" * 11, "Bàn thờ", config.load("fs")) == ""


@pytest.mark.parametrize("groups", ["x", [{"ten": "a"}], [{"ten": "a", "regex": "("}], [{"ten": "a", "regex": "b", "la": "c"}]])
def test_bad_own_groups_are_config_errors(groups):
    with pytest.raises(config.ConfigError):
        config._brief("fs", {"own_groups": groups})
