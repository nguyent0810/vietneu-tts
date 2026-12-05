"""ops_scorecard + cửa sổ d28 của analytics_pull_183. Dữ liệu GIẢ, không mạng, không số thật của kênh."""
import importlib.util
import json
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


sc = _load("ops_scorecard")
END = date(2030, 1, 31)


def test_d28_theo_end():
    pull = _load("analytics_pull_183")
    w = pull.windows(END)
    assert w["d28"] == ("2030-01-04", "2030-01-31")
    assert (date.fromisoformat(w["d28"][1]) - date.fromisoformat(w["d28"][0])).days == 27
    assert w["d7"][0] == "2030-01-25" and w["d365"][0] == (END - timedelta(days=364)).isoformat()


def test_duration():
    assert sc.duration_s("PT10M5S") == 605 and sc.duration_s("PT1H") == 3600 and sc.duration_s("PT59S") == 59


def test_ypp_ledger_va_ngay_du_kien():
    start = END - timedelta(days=364)
    daily = {start + timedelta(days=i): 10.0 for i in range(365)}  # 3650 giờ, mỗi ngày 10 giờ
    y = sc.ypp_ledger(daily, END, 123)
    assert y["hours_365"] == 3650 and y["falling_30d"] == 300 and y["rate_4w_per_week"] == 70
    # tốc độ = tốc độ rơi nên giữ nguyên 3650: không bao giờ tới 4000
    assert y["eta"][4000] is None
    daily2 = dict(daily)
    for i in range(28):
        daily2[END - timedelta(days=i)] = 20.0  # 28 ngày gần nhất tăng gấp đôi
    y2 = sc.ypp_ledger(daily2, END, 1)
    assert y2["eta"][4000]["days"] > 0 and y2["eta"][8000] is None or y2["eta"][8000]["days"] > y2["eta"][4000]["days"]
    assert sc.ypp_ledger({start: 5000.0, END: 4000.0}, END, 0)["eta"][4000]["days"] == 0


def _fixture(tmp):
    d = tmp / "data" / "analytics" / "ZZ" / "183"
    d.mkdir(parents=True)
    days = [(END - timedelta(days=i)).isoformat() for i in range(364, -1, -1)]
    by_day = [{"day": x, "creatorContentType": "videoOnDemand", "estimatedMinutesWatched": 600, "views": 10} for x in days]
    ts = lambda t, s, v: {"creatorContentType": t, "insightTrafficSourceType": s, "views": v}  # noqa: E731
    win = {"d365": {"by_day_type": {"ok": True, "rows": by_day}},
           "d28": {"by_type": {"ok": True, "rows": [
               {"creatorContentType": "shorts", "subscribersGained": 4, "views": 900},
               {"creatorContentType": "videoOnDemand", "subscribersGained": 9, "views": 300}]}},
           "d7": {"type_x_source": {"ok": True, "rows": [ts("shorts", "SHORTS_CONTENT_LINKS", 7), ts("videoOnDemand", "END_SCREEN", 3)]}}}
    pub = END - timedelta(days=20)
    vids = [{"id": f"v{i}", "title": "t", "privacy": "public", "duration": "PT12M",
             "published_at": (pub - timedelta(days=i)).isoformat() + "T10:00:00Z"} for i in range(3)]
    vids.append({"id": "s1", "title": "s", "privacy": "public", "duration": "PT30S", "published_at": pub.isoformat() + "T10:00:00Z"})
    vday = {}
    for i, v in enumerate(vids[:3]):
        p = pub - timedelta(days=i)
        vday[v["id"]] = {"ok": True, "rows": [{"day": (p + timedelta(days=k)).isoformat(), "views": 10 * (i + 1)} for k in range(8)]}
    for n, o in (("channel_windows.json", win), ("videos.json", vids), ("video_x_day.json", vday),
                 ("channel.json", {"statistics": {"subscriberCount": "321"}}),
                 ("meta.json", {"end": END.isoformat()})):
        (d / n).write_text(json.dumps(o), encoding="utf-8")


def test_scorecard_end_to_end(tmp_path):
    _fixture(tmp_path)
    rc = sc.main(["--channel", "ZZ", "--end", END.isoformat(), "--analytics-dir", str(tmp_path / "data/analytics"),
                  "--out", str(tmp_path / "output/ops")])
    assert rc == 0
    md = (tmp_path / "output/ops" / END.isoformat() / "scorecard.md").read_text(encoding="utf-8")
    assert "| Sub (API) | 321 |" in md and "3,650.0" in md
    assert "SHORTS_CONTENT_LINKS | 7 (0 / 7)" in md and "END_SCREEN | 3 (3 / 0)" in md
    assert "| 72 giờ | 60.0 | 3 |" in md and "| 7 ngày | 140.0 | 3 |" in md  # mỗi video 3 ngày = 30/60/90, 7 ngày = 70/140/210
    assert "| shorts | 4 | 900 |" in md and "Chưa có dữ liệu Studio" in md


def test_thieu_du_lieu_khong_vo(tmp_path):
    sc.main(["--channel", "ZZ", "--end", END.isoformat(), "--analytics-dir", str(tmp_path / "a"), "--out", str(tmp_path / "o")])
    assert "chưa có dữ liệu API" in (tmp_path / "o" / END.isoformat() / "scorecard.md").read_text(encoding="utf-8")
