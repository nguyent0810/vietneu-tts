"""intel/sources: parser từng nguồn trên fixture đã lưu, sổ nguồn + tos_status, deny-list, lịch âm (T2, #642). Không gọi mạng."""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intel import config, deny  # noqa: E402
from intel.sources import calendar, gtrends, news, registry, suggest, wiki, yt_api, yt_rss  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "intel"
NOW = datetime(2026, 12, 4, 16, 0, tzinfo=timezone.utc)


def data(name: str) -> bytes:
    return (FIX / name).read_bytes()


# ---------------- parser ----------------
def test_yt_rss_parses_views_and_short_link():
    videos = yt_rss.parse_feed(data("yt_rss_feed.xml"))
    assert [v["views"] for v in videos] == [5321, 18040, 902]
    assert [v["format"] for v in videos] == [None, None, "short"]          # feed không có độ dài: chỉ /shorts/ mới chắc
    assert all(v["channel_id"] == "UCVBK2unmq0eiHTDVFatqbdA" and len(v["video_id"]) == 11 and v["title"] for v in videos)
    assert yt_rss._utc(videos[0]["published_at"]) == "2026-12-04T14:00:00Z"
    with pytest.raises(SyntaxError):
        yt_rss.parse_feed(b"<html>khong phai feed")


def test_yt_api_parsers_on_saved_responses():
    videos = yt_api.parse_videos(json.loads(data("api_videos.json")))
    assert len(videos) == 72 and all(v["format"] == "long" and v["duration_seconds"] == 1200 for v in videos)
    assert all(isinstance(v["views"], int) and v["channel_id"].startswith("UC") for v in videos)
    items = yt_api.parse_playlist_items(json.loads(data("api_playlist_fs.json")))
    assert len(items) == 12 and items[0]["published_at"] > items[-1]["published_at"]
    hits = yt_api.parse_search(json.loads(data("api_search.json")))
    assert len(hits) == 20 and {"video_id", "channel_id", "channel_title", "title", "description"} == set(hits[0])
    assert yt_api.parse_channels(json.loads(data("api_channels.json")))[0]["channel_id"] == "UCh0yW3_8EFL9xjN1c0nXf7w"
    # video ẩn view, đang live, thiếu tiêu đề: bỏ
    odd = {"items": [{"id": "a", "snippet": {"title": "x"}, "statistics": {}},
                     {"id": "b", "snippet": {"title": "x", "liveBroadcastContent": "live"}, "statistics": {"viewCount": "5"}},
                     {"id": "c", "snippet": {"title": " Hai  dòng\n", "channelId": "UCx"}, "contentDetails": {"duration": "PT59S"},
                      "statistics": {"viewCount": "7"}}]}
    assert [(v["video_id"], v["title"], v["format"], v["likes"]) for v in yt_api.parse_videos(odd)] == [("c", "Hai dòng", "short", None)]


@pytest.mark.parametrize("text, expected", [("PT1H2M3S", 3723), ("PT3M", 180), ("PT45S", 45), ("P1DT1S", 86401), ("P0D", 0),
                                            ("", None), ("PT", None), ("abc", None), (None, None)])
def test_duration_seconds(text, expected):
    assert yt_api.seconds(text) == expected


def test_short_boundary_and_uploads_playlist():
    make = lambda d: yt_api.parse_videos({"items": [{"id": "v", "snippet": {"title": "t"}, "contentDetails": {"duration": d},  # noqa: E731
                                                     "statistics": {"viewCount": "1"}}]})[0]["format"]
    assert (make("PT3M"), make("PT3M1S")) == ("short", "long")             # cùng quy ước bảng video: short <= 180 s
    assert yt_api.uploads_playlist("UCVBK2unmq0eiHTDVFatqbdA") == "UUVBK2unmq0eiHTDVFatqbdA"


def test_suggest_parse_real_response_and_bad_payloads():
    query, phrases = suggest.parse(data("suggest_01.json"))
    assert query == "tử vi 2027" and phrases[0] == "tử vi 2027" and "tử vi đinh mùi 2027" in phrases and len(phrases) == 10
    assert suggest.parse('["q", ["A  b", "a b", 5, ""]]'.encode()) == ("q", ["a b"])
    assert suggest.parse('["lời phật", ["lời phật dạy"]]'.encode("latin-1", "replace"))[0]      # không vỡ khi sai bảng mã
    for bad in (b"{}", b"[]", b'["q"]', b'[1, []]', b"<html>"):
        with pytest.raises(ValueError):
            suggest.parse(bad)


def test_gtrends_parse_reuses_v2_parser():
    source = registry.feeds()["google_trends_vn"]
    items = gtrends.parse(data("trends_vn.xml"), source, NOW)
    assert len(items) == 6 and all(isinstance(i["approx_traffic"], int) and i["approx_traffic"] >= 100 for i in items)
    assert len({i["title"] for i in items}) == 6


def test_news_parse_keeps_only_title_url_short_summary():
    source = registry.feeds()["thanhnien_van_hoa"]
    articles = news.parse(data("news_thanhnien_van_hoa.xml"), source, NOW)
    assert len(articles) == 8
    for article in articles:
        assert article["url"].startswith("https://thanhnien.vn/") and article["title"] and len(article["summary"]) <= 300
        assert article["owner_group"] == "Thanh Niên" and article["source_id"] == "thanhnien_van_hoa" and not article["undated"]
    sample = news.parse(data("news_thanhnien_phap_luat.xml"), registry.feeds()["thanhnien_phap_luat"], NOW)      # feed mẫu
    assert len(sample) == 8 and sample[0]["summary"].startswith("Cơ quan điều tra") and sample[0]["published_at"].startswith("2026-12-04T13:00:00")
    long_text = b"<rss><channel><item><title>t</title><link>https://example.invalid/x</link><description>" + b"a" * 900 + b"</description></item></channel></rss>"
    assert len(news.parse(long_text, source, NOW)[0]["summary"]) == 300
    hn = registry.feeds()["hacker_news"]
    asked = []

    def fetch(url):
        asked.append(url)
        return data(f"hn_item_{url.rsplit('/', 1)[1]}")

    stories = news.parse(data("hn_top.json"), hn, NOW, fetch)
    assert [s["title"] for s in stories][0].startswith("Open-weight LLM") and len(asked) == 3
    big = json.dumps(list(range(1, 200))).encode()
    news.parse(big, hn, NOW, lambda url: b'{"type": "job"}')                # không lỗi; và chỉ hỏi tối đa 30 item
    asked.clear()
    news.parse(big, hn, NOW, lambda url: asked.append(url) or b'{"type": "job"}')
    assert len(asked) == news.HN_ITEMS == 30


def test_wiki_parsers_and_urls():
    source = registry.feeds()["wikipedia_pageviews_vi"]
    articles = wiki.parse_top(data("wiki_top_vi.json"), source, NOW)
    names = [a["article"] for a in articles]
    assert "Nhà Trần" in names and "Tết Nguyên Đán" in names
    assert not any(n.startswith(("Trang Chính", "Đặc biệt:")) for n in names)       # lọc trang đặc biệt của V2
    assert wiki.project_of(source) == "vi.wikipedia"
    assert wiki.top_url(source, date(2026, 12, 3)).endswith("/top/vi.wikipedia/all-access/2026/12/03")
    history = wiki.parse_per_article(data("wiki_per_article.json"))
    assert len(history) == 29 and history[0][0] == "2026-11-05" and history[-1] == ("2026-12-03", 100)


# ---------------- sổ nguồn ----------------
def test_registry_tos_status_rules():
    feeds = registry.feeds()
    own = config.data_file("sources")
    assert all(f["tos_status"] in ("ok", "pending", "blocked") and f["tos_note"] and f["reviewed"] == "2026-12-04" for f in own["feeds"])
    # Bảng 2.3 của plan: nguồn "chưa soát" nay đều có trạng thái ghi rõ.
    for feed_id in ("thanhnien_phap_luat", "thanhnien_van_hoa", "vtcnews_phap_luat", "znews_phap_luat", "tienphong_phap_luat",
                    "nld_phap_luat", "laodong_phap_luat", "plo_home", "baophapluat_home", "vov_phap_luat", "phatgiao_org_vn", "giacngo_home"):
        assert feed_id in feeds, feed_id
    assert feeds["thanhnien_phap_luat"]["tos_status"] == "ok" and feeds["nld_phap_luat"]["tos_status"] == "blocked"
    assert feeds["vnexpress_phap_luat"]["tos_status"] == "blocked"         # không tự mở nguồn V2 đã chặn theo chủ báo
    # YouTube RSS: robots.txt cấm /feeds/videos.xml -> tắt.
    assert registry.endpoint("yt_rss")["tos_status"] == "blocked" and "Disallow: /feeds/videos.xml" in data("robots_youtube.txt").decode()
    assert registry.enabled(registry.endpoint("yt_api")) and registry.enabled(registry.endpoint("suggest"))
    configs = config.load_all()
    for kenh, cfg in configs.items():
        assert all(registry.enabled(feeds[f]) for f in cfg.feeds), kenh
    assert "thanhnien_phap_luat" in configs["cl"].feeds
    # Kênh có trọng số N = 0 (FS, BUD, VSD) không khai feed báo: tải về mà không chấm là gõ cửa vô ích.
    for kenh, cfg in configs.items():
        articles = [f for f in cfg.feeds if feeds[f]["kind"] in ("rss", "json_hn") and f != "google_trends_vn"]
        assert bool(articles) == (cfg.weights["N"] > 0), (kenh, articles)
    assert "thanhnien_van_hoa" not in configs["vsd"].feeds and feeds["thanhnien_van_hoa"]["tos_status"] == "ok"
    news_feeds = registry.channel_feeds(configs, ("rss", "json_hn"))
    assert news_feeds["thanhnien_phap_luat"]["kenh"] == ["cl"] and all(f["tos_status"] == "ok" for f in news_feeds.values())


def test_quota_estimate_stays_under_target():
    budget = yt_api.daily_budget()
    assert budget["total"] <= budget["target"] == 4000 < budget["hard_cap"] == 8000
    assert budget["t2_only"] <= 1500
    assert yt_api.daily_budget(competitors=150)["rows"]["T2 playlistItems.list đối thủ"] == 300


# ---------------- deny-list ----------------
# Các ca hai chiều của audit V2 03/11 (creator_v2/tests/test_trend_fs_bud.py): bản intel phải cho cùng kết quả ở FS và BUD.
BLOCK = ["Bão số 9 đổ bộ miền Trung", "Sập cầu khiến nhiều người thiệt mạng", "Nghệ sĩ qua đời, tang lễ tổ chức sáng mai",
         "Bầu cử Mỹ: kết quả mới nhất", "Khởi tố vụ án lừa đảo tại chùa", "Ổ dịch sốt xuất huyết lan rộng",
         "Tin đồn chưa kiểm chứng về ngày tận thế", "Sao hạn 2027: điềm báo xấu cho tuổi Mùi", "Cách làm giàu nhanh theo phong thủy",
         "Trúng số nhờ đặt tượng Phật hướng này"]
ALLOW = ["Lễ Vu Lan báo hiếu tại chùa", "Sinh tử luân hồi trong lời Phật dạy", "Rằm tháng Mười 2026 cúng gì", "Giá vàng hôm nay",
         "Năm 2027: tuổi nào dễ phát tài nhất?", "Cầu tài lộc đầu năm theo truyền thống", "Ngày tốt tháng 11 âm lịch để xuất hành",
         "Hiểu về cái chết trong thiền định", "Chùa cổ sập sệ cần trùng tu, Phật tử góp công", "Mưa sao băng Song Tử đêm nay",
         "Báo Giác Ngộ giới thiệu kinh Kim Cang", "Tết Đinh Mùi 2027 mùng 1 là ngày nào"]


def test_deny_blocks_audit_cases_both_ways():
    configs = config.load_all()
    for kenh in ("fs", "bud"):
        for title in BLOCK:
            assert deny.reason(title, configs[kenh]), (kenh, title)
        for title in ALLOW:
            assert deny.reason(title, configs[kenh]) is None, (kenh, title)
    assert deny.reason("Bão số 9 đổ bộ miền Trung", configs["fs"]) == "thiên tai: bão"
    assert deny.reason("Báo Giác Ngộ đăng lịch lễ Vu Lan", configs["bud"]) is None           # báo != bão
    assert deny.reason("Bão số 9 đổ bộ miền Trung", configs["mim"]) is None                 # MIM không khai nhóm thiên tai


@pytest.mark.parametrize("kenh, title, group", [
    ("fs", "Tử vi tuần mới của 12 cung hoàng đạo", "chiêm tinh Tây"),
    ("fs", "Cung Bạch Dương tháng 12 gặp may", "chiêm tinh Tây"),
    ("bud", "Sư thầy bị tố phá giới gây xôn xao", "drama tu sĩ"),
    ("bud", "Lời Chúa Giêsu về tha thứ", "tôn giáo khác"),
    ("vsd", "Điện Biên Phủ 1954 trên bản đồ", "lịch sử sau 1858"),
    ("vsd", "Hoàng Sa trong bản đồ cổ", "tranh chấp lãnh thổ"),
    ("vsd", "Tỉnh nào xấu tính nhất Việt Nam?", "kỳ thị vùng miền"),
    ("vsd", "Quốc hội thông qua luật mới", "chính trị/bầu cử"),
    ("cl", "Khởi tố 6 bị can lừa bán ốc sên giống nhập khẩu", "vụ án đang tố tụng ở Việt Nam"),
    ("cl", "Nạn nhân sống sót kể lại đêm kinh hoàng", "nạn nhân còn sống"),
    ("cl", "Nữ sinh lớp 9 mất tích bí ẩn", "vị thành niên"),
    ("mim", "Rộ tin đồn GPT-6 ra mắt tuần sau", "tin đồn/chưa kiểm chứng"),
    ("ck", "3 mã cổ phiếu nên mua tuần này", "mã cổ phiếu"),
    ("ck", "Vàng: nên mua hay nên bán lúc này?", "khuyến nghị mua bán"),
])
def test_deny_new_groups_block(kenh, title, group):
    assert (deny.reason(title, config.load(kenh)) or "").split(":")[0] == group


@pytest.mark.parametrize("kenh, title", [
    ("fs", "Tử vi tuổi Đinh Mùi 1967 năm 2027"), ("bud", "Lời Phật dạy về buông bỏ"), ("bud", "Chùa cổ nghìn năm ở Ninh Bình"),
    ("vsd", "Nhà Trần ba lần thắng quân Nguyên"), ("vsd", "Nam Kỳ lục tỉnh chỉ tồn tại 35 năm"),
    ("cl", "Trùm mafia New York ngoài đời thật"), ("cl", "Vụ cướp ngân hàng thế kỷ ở Anh"),
    ("mim", "ChatGPT thay đổi cách ta học"), ("ck", "Lãi suất tiết kiệm tháng 12"), ("ck", "Giá vàng hôm nay tăng mạnh"),
])
def test_deny_new_groups_let_normal_titles_through(kenh, title):
    assert deny.reason(title, config.load(kenh)) is None


def test_deny_fails_closed_when_a_group_has_no_terms(monkeypatch):
    broken = {name: group for name, group in deny.groups().items() if name != "chiem_tinh_tay"}
    monkeypatch.setattr(deny, "groups", lambda: broken)
    with pytest.raises(config.ConfigError, match="chưa có từ khoá"):
        deny.reason("bất kỳ", config.load("fs"))


# ---------------- lịch ----------------
def test_lunar_dates_match_verified_calendar_facts():
    facts = json.loads((ROOT / "fs_calendar" / "calendar_facts_verified.json").read_text(encoding="utf-8"))
    assert len(facts) >= 7
    for day, fact in facts.items():
        l_day, l_month, _, _ = calendar.lunar(date.fromisoformat(day))
        assert f"{l_day}/{l_month}" == fact["am_lich"], day


def test_calendar_events_are_deterministic_and_use_chi_names():
    events = calendar.events("fs", date(2027, 1, 20), days=30)
    by_key = {e["event_id"].split(":")[1]: e for e in events}
    assert by_key["tet_nguyen_dan"]["event_date"] == "2027-02-06" and by_key["tet_nguyen_dan"]["name"] == "Tết Nguyên Đán Đinh Mùi"
    assert by_key["ong_cong_ong_tao"]["event_date"] == "2027-01-30" and by_key["ram"]["lunar_date"].startswith("15/12/")
    assert events == calendar.events("fs", date(2027, 1, 20), days=30)
    bud = {e["event_id"].split(":")[1] for e in calendar.events("bud", date(2026, 12, 4))}
    assert {"via_a_di_da", "phat_thanh_dao", "mung_1", "ram"} <= bud and "ong_cong_ong_tao" not in bud
    assert calendar.events("mim", date(2026, 12, 4)) == []
    assert not any(animal in e["name"].lower() for e in events for animal in ("lợn", "dê", "mèo"))


def test_major_holidays_are_not_doubled_by_monthly_rules():
    """Hồi quy: mùng 1/rằm hằng tháng từng khớp chồng lên Tết (1/1), Rằm tháng Giêng (15/1), Phật đản (15/4), Vu Lan (15/7)."""
    def keys(kenh, start, days):
        found: dict = {}
        for event in calendar.events(kenh, start, days=days):
            found.setdefault(event["event_date"], []).append(event["event_id"].split(":")[1])
        return found
    fs = keys("fs", date(2027, 1, 20), 50)
    assert fs["2027-02-06"] == ["tet_nguyen_dan"] and fs["2027-02-20"] == ["ram_thang_gieng"]
    assert fs["2027-01-22"] == ["ram"] and fs["2027-03-08"] == ["mung_1"]            # tháng thường vẫn có mùng 1/rằm
    bud = keys("bud", date(2027, 5, 1), 120)
    assert bud["2027-05-20"] == ["phat_dan"] and bud["2027-08-16"] == ["vu_lan"]
    assert all(len(set(names)) == len(names) == 1 for names in {**fs, **bud}.values())
    assert keys("fs", date(2027, 9, 1), 30)["2027-09-15"] == ["trung_thu"]
