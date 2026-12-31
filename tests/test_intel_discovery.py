"""intel v3 (#856): gợi ý tìm kiếm bung chữ cái + trần/ngày, Trends "đang tăng", dò kênh/ngách tuần, mục báo cáo, free tier.

Mọi test chạy ngoại tuyến: tầng vận chuyển là bảng tra fixture (tests/fixtures/intel), đồng hồ giả, không gọi mạng thật.
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intel import budget, cli, config, quota, radar, store  # noqa: E402
from intel.report import brief, daily, tiers  # noqa: E402
from intel.score import rising, topics  # noqa: E402
from intel.sources import base, fixtures, niche_scan, suggest, trends_rising  # noqa: E402
from library.tools import channel_profile  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "intel"
NOW = datetime(2026, 12, 4, 16, 0, tzinfo=timezone.utc)
SUGGEST_HOST = "suggestqueries"


def block(kenh: str, **changes) -> config.IntelConfig:
    data = json.loads(json.dumps(channel_profile.load(kenh)["intel"]))
    data.update(changes)
    return config.parse_block(kenh, data)


def fixture_dir(tmp_path: Path, routes_first: list, files: dict | None = None) -> Path:
    """Thư mục fixture tạm: route mới đứng trước, route gốc trỏ tuyệt đối về tests/fixtures/intel; không nạp seed."""
    directory = tmp_path / "fx"
    directory.mkdir(exist_ok=True)
    for name, body in (files or {}).items():
        (directory / name).write_text(body if isinstance(body, str) else json.dumps(body, ensure_ascii=False), encoding="utf-8")
    manifest = fixtures.load_manifest(FIX)
    absolute = [{**route, "file": str(FIX / route["file"])} for route in manifest["routes"]]
    robots = {host: str(FIX / name) for host, name in manifest["robots"].items()}
    (directory / "manifest.json").write_text(json.dumps({**manifest, "routes": routes_first + absolute, "robots": robots, "seed": None}),
                                             encoding="utf-8")
    return directory


def make(tmp_path, configs: dict, directory: Path | None = None, now: datetime = NOW, conn=None):
    conn = conn or store.open_db(tmp_path / "intel.sqlite", now)
    log: list = []
    ctx = fixtures.context(directory or fixture_dir(tmp_path, []), conn, tmp_path / "raw", now=now, configs=configs, log=log)
    return ctx, log


def asked(log, host: str) -> list[str]:
    return [url for url in log if host in url and "robots.txt" not in url]


# ---------------------------------------------------------------- cấu hình
def test_discovery_block_is_optional_and_validated():
    cfg = config.load("fs")
    assert "tuổi 2027" in cfg.discovery.expand and cfg.discovery.trends and cfg.discovery.scan
    assert config.load("mim").discovery == config.Discovery()                      # kênh không khai: rỗng, không lỗi
    for bad, why in ((["x"], "object"), ({"expand": ["Tuổi 2027"]}, "viết thường"), ({"lạ": []}, "object"),
                     ({"trends": [f"t{i}" for i in range(6)]}, "tối đa"), ({"expand": ["a", "a"]}, "trùng")):
        with pytest.raises(config.ConfigError, match=why):
            block("fs", discovery=bad)


def test_fs_niche_regex_now_covers_the_seed_phrases():
    cfg = config.load("fs")
    for phrase in ("tuổi 2027 con gì", "2027 tuổi gì", "sao hạn la hầu", "ngày tốt tháng giêng", "giờ hoàng đạo hôm nay"):
        assert cfg.niche_match(phrase), phrase
    assert not cfg.niche_match("tuổi trẻ sài gòn") and config.load("vsd").niche_match("vì sao người việt ăn tết")
    for phrase in ("xem giờ tốt", "giờ tốt xuất hành mùng 1", "ngày tốt"):
        assert cfg.niche_match(phrase), phrase
    for noise_ in ("ngày tốt nghiệp của em", "chúc một ngày tốt lành", "khung giờ tốt nhất đăng TikTok", "giờ tốt uống nước",
                   "một ngày tốt đẹp", "ngày tốt nhất để đi biển"):
        assert not cfg.niche_match(noise_), noise_


# ---------------------------------------------------------------- gợi ý tìm kiếm
def test_plan_puts_seeds_first_merges_shared_queries_and_expands_letters():
    configs = {"fs": block("fs", seeds=["tử vi 2027"], discovery={"expand": ["tuổi 2027"]}),
               "bud": block("bud", seeds=["tử vi 2027", "phật dạy"], discovery={"expand": ["phật dạy"]})}
    plan = suggest.plan(configs)
    tiers_ = [q.tier for q in plan]
    assert tiers_ == sorted(tiers_, key=lambda t: t != "seed")                      # tầng seed đứng trước
    seeds = {q.text: q.kenhs for q in plan if q.tier == "seed"}
    assert seeds == {"tử vi 2027": ("bud", "fs"), "phật dạy": ("bud",), "tuổi 2027": ("fs",)}
    expand = [q.text for q in plan if q.tier == "expand"]
    assert len(expand) == 2 * len(suggest.LETTERS) and "tuổi 2027 đ" in expand and "phật dạy a" in expand
    size = suggest.daily_plan_size(configs)
    assert size == {"seed": 3, "expand": 46, "per_day": 49, "cap": 300, "expand_cycle_days": 1.0}


def test_real_config_plan_fits_the_daily_cap_with_rotation():
    size = suggest.daily_plan_size(config.load_all())
    assert size["seed"] < size["cap"] and size["per_day"] <= 300 and size["expand_cycle_days"] <= 2.0


def test_suggest_429_stops_the_source_for_the_whole_day(tmp_path):
    configs = {"fs": block("fs", seeds=["tử vi 2027", "phong thủy"], discovery={})}
    directory = fixture_dir(tmp_path, [{"match": "suggestqueries", "status": 429}])
    ctx, log = make(tmp_path, configs, directory)
    with pytest.raises(base.Skip) as stop:                                       # chưa thu gì: nguồn "không chạy", không phải OK
        suggest.collect(ctx)
    assert stop.value.note == "rate_limited" and len(asked(log, SUGGEST_HOST)) == 1   # không thử lại, không hỏi seed sau
    assert ctx.conn.execute("SELECT reason FROM source_halt WHERE source = 'suggest'").fetchone()[0] == "rate_limited"
    later, log2 = make(tmp_path, configs, directory, now=NOW + timedelta(minutes=30), conn=ctx.conn)   # vẫn ngày 04/12 giờ VN
    result = base.run_all(later, [("suggest", suggest.collect)])[0]
    assert (result.status, result.note) == ("skipped", "rate_limited") and asked(log2, SUGGEST_HOST) == []
    tomorrow, log3 = make(tmp_path, configs, fixture_dir(tmp_path, []), now=NOW + timedelta(days=1), conn=ctx.conn)
    assert suggest.collect(tomorrow)[0] > 0 and asked(log3, SUGGEST_HOST)        # sang ngày mới (giờ VN) thì hỏi lại


def test_suggest_rotates_expansions_across_days_within_the_cap(tmp_path, monkeypatch):
    configs = {"fs": block("fs", seeds=["tử vi 2027"], discovery={"expand": ["tuổi 2027"]})}
    monkeypatch.setattr(suggest, "DAILY_QUERY_CAP", 10)
    ctx, log = make(tmp_path, configs)
    count, note = suggest.collect(ctx)
    first = asked(log, SUGGEST_HOST)
    assert len(first) == 10 and note == ""                                      # tầng seed đủ; expand xoay vòng không phải sự cố
    assert "t%E1%BB%AD%20vi%202027" in first[0] and first[1].endswith("q=tu%E1%BB%95i%202027")
    again, log2 = make(tmp_path, configs, fixture_dir(tmp_path, []), now=NOW + timedelta(minutes=30), conn=ctx.conn)   # vẫn ngày 04/12 giờ VN
    assert suggest.collect(again) == (0, "") and asked(log2, SUGGEST_HOST) == []      # hết trần hôm nay: không gõ thêm
    tomorrow, log3 = make(tmp_path, configs, fixture_dir(tmp_path, []), now=NOW + timedelta(days=1), conn=ctx.conn)
    suggest.collect(tomorrow)
    second = asked(log3, SUGGEST_HOST)
    expanded_yesterday = {url.split("q=")[1] for url in first[2:]}
    expanded_today = [url.split("q=")[1] for url in second[2:]]
    assert expanded_today and not set(expanded_today) & expanded_yesterday        # chữ cái chưa hỏi đi trước
    used = ctx.conn.execute("SELECT day, COUNT(*) FROM source_call WHERE source = 'suggest' GROUP BY day").fetchall()
    assert all(n <= 10 for _, n in used)


def test_suggest_run_cap_and_spacing(tmp_path, monkeypatch):
    configs = {"fs": block("fs", seeds=["tử vi 2027"], discovery={"expand": ["tuổi 2027"]})}
    monkeypatch.setattr(suggest, "RUN_QUERY_CAP", 4)
    ctx, log = make(tmp_path, configs)
    suggest.collect(ctx)
    assert len(asked(log, SUGGEST_HOST)) == 4
    sleeps = ctx.client.clock.sleeps                                              # đồng hồ giả: mỗi lần chờ là một mục
    assert len(sleeps) >= 3 and min(sleeps) >= suggest.MIN_INTERVAL               # >= 2,5 giây giữa hai truy vấn


# ---------------------------------------------------------------- Trends đang tăng
def test_trends_parsers_read_the_saved_shapes():
    widget = trends_rising.parse_explore((FIX / "trends_explore.json").read_bytes())
    assert widget["token"] == "FIXTURE_TOKEN_RELATED" and widget["request"]["metric"] == ["TOP", "RISING"]
    rows = trends_rising.parse_rising((FIX / "trends_related.json").read_bytes())
    assert rows[0] == {"query": "tử vi tuổi tỵ 2027 nữ mạng", "value": 5000, "formatted": "Tăng đột biến"}
    assert "tử vi 2027" not in {r["query"] for r in rows}                         # danh sách "top" không lẫn vào "rising"
    with pytest.raises(ValueError):
        trends_rising.parse_explore(b")]}'\n{\"widgets\": [{\"id\": \"TIMESERIES\"}]}")
    with pytest.raises(ValueError):
        trends_rising.parse_rising(b")]}',\n{\"default\": {\"rankedList\": [{}]}}")


def test_trends_collect_writes_rising_per_channel_without_cookies(tmp_path):
    configs = {"fs": config.load("fs"), "bud": config.load("bud")}
    ctx, log = make(tmp_path, configs)
    seen_headers = []
    inner = ctx.client.transport

    def spy(url, headers, timeout, max_bytes):
        seen_headers.append(headers)
        return inner(url, headers, timeout, max_bytes)

    ctx.client.transport = spy
    count, note = trends_rising.collect(ctx)
    seeds = len(trends_rising.seeds(configs))
    assert note == "" and count == 5 * seeds and len(asked(log, "trends/api")) == 2 * seeds
    assert not any("cookie" in {k.lower() for k in h} for h in seen_headers)
    kenhs = {row[0] for row in ctx.conn.execute("SELECT DISTINCT kenh FROM trend_rising")}
    assert kenhs == {"fs", "bud"}
    assert trends_rising.collect(ctx) == (0, "")                                  # cùng ngày: không hỏi lại
    assert len(asked(log, "trends/api")) == 2 * seeds


def test_trends_429_skips_the_signal_for_the_day(tmp_path):
    configs = {"fs": config.load("fs")}
    directory = fixture_dir(tmp_path, [{"match": "trends/api/explore", "status": 429}])
    ctx, log = make(tmp_path, configs, directory)
    result = base.run_all(ctx, [("trends_rising", trends_rising.collect)])[0]
    assert (result.status, result.note) == ("skipped", "rate_limited") and len(asked(log, "trends/api")) == 1
    again = base.run_all(ctx, [("trends_rising", trends_rising.collect)])[0]
    assert again.note == "rate_limited" and len(asked(log, "trends/api")) == 1     # cả ngày không gõ lại


def test_trends_changed_format_skips_instead_of_guessing(tmp_path):
    directory = fixture_dir(tmp_path, [{"match": "trends/api/explore", "file": "bad.json"}], {"bad.json": ")]}'\n{\"widgets\": 3}"})
    ctx, log = make(tmp_path, {"fs": config.load("fs")}, directory)
    result = base.run_all(ctx, [("trends_rising", trends_rising.collect)])[0]
    assert (result.status, result.note) == ("skipped", "parse_error") and len(asked(log, "trends/api")) == 1


def test_trends_daily_cap_never_opens_a_pair_it_cannot_finish(tmp_path, monkeypatch):
    monkeypatch.setattr(trends_rising, "DAILY_REQUEST_CAP", 5)
    ctx, log = make(tmp_path, {"fs": config.load("fs")})
    count, note = trends_rising.collect(ctx)
    assert note == "partial" and len(asked(log, "trends/api")) == 4                 # 2 cặp trọn; cặp thứ 3 không bắt đầu


def test_rising_trend_feeds_score_t_only_when_the_channel_weights_t():
    assert topics.signal_rising(5000, "Tăng đột biến") == 1.0 and topics.signal_rising(None, "Breakout") == 1.0
    assert topics.signal_rising(250, "+250%") == 0.4 and topics.signal_rising(0, "+0%") == 0.25


def test_rising_trend_item_reaches_candidates_and_evidence(tmp_path):
    weights = {"V": 0.3, "A": 0.1, "S": 0.2, "W": 0.1, "T": 0.05, "N": 0.0, "C": 0.25}
    cfg = block("fs", weights=weights)
    ctx, _ = make(tmp_path, {"fs": cfg})
    trends_rising.collect(ctx)
    result = topics.score_channel(ctx.conn, cfg, NOW, persist=False)
    with_t = [c for c in result.candidates if c.components["T"] > 0]
    assert with_t and any(e["kind"] == "T" and e.get("rising") for c in with_t for e in c.evidence)
    text = daily._evidence(next(e for c in with_t for e in c.evidence if e["kind"] == "T"))
    assert text.startswith("Trends VN đang tăng “") and "(từ “" in text
    zero = topics.score_channel(ctx.conn, config.load("fs"), NOW, persist=False)        # FS hiện T = 0: không đổi điểm
    assert all(c.components["T"] == 0 for c in zero.candidates)


# ---------------------------------------------------------------- cụm mới 7/28 ngày
def at(days: float) -> str:
    return store.iso(NOW - timedelta(days=days))


def test_novelty_flags_windows():
    first = at(60)
    assert rising.novelty_flags([at(0)], first, NOW)["new28"] is True                              # chưa từng thấy
    assert rising.novelty_flags([at(0)], at(0), NOW)["new7"] is False                              # lần hỏi đầu: không tính
    seen_10_days_ago = rising.novelty_flags([at(10), at(0)], first, NOW)
    assert seen_10_days_ago["new7"] and not seen_10_days_ago["new28"]                              # vắng 10 ngày: mới 7, không mới 28
    back_after_30 = rising.novelty_flags([at(40), at(3), at(0)], first, NOW)
    assert back_after_30["new28"] and back_after_30["since"] == "2026-12-01"
    steady = rising.novelty_flags([at(d) for d in range(0, 20, 2)], first, NOW)
    assert not steady["new7"]                                                                      # có mặt đều: không "mới"
    assert rising.novelty_flags([at(3)], first, NOW) is None                                       # đã biến mất
    assert rising.novelty_flags([at(0)], at(5), NOW)["tracked_days"] == 5


def seed_channel(conn, env_home: Path):
    conn.execute("INSERT INTO channel (kenh, channel_id, updated_at) VALUES ('fs', 'UCFIXTUREFS0000000000000', ?)", (store.iso(NOW),))
    conn.execute("INSERT INTO video (video_id, channel_id, title, duration_seconds, privacy_status) VALUES "
                 "('pub00000001', 'UCFIXTUREFS0000000000000', 'tử vi tuổi tý 2027 nam mạng', 600, 'public')")
    (env_home / "manifest.jsonl").write_text(json.dumps({"kenh": "fs", "title": "tử vi tuổi dần 2027 nữ mạng"}, ensure_ascii=False) + "\n",
                                             encoding="utf-8")
    first = store.iso(NOW - timedelta(days=40))
    for phrase in ("tuổi 2027 con gì", "tử vi tuổi tý 2027 nam mạng", "tử vi tuổi dần 2027 nữ mạng", "phong thủy tử vi", "xổ số tử vi"):
        conn.execute("INSERT INTO suggest_obs (kenh, seed, phrase, rank, observed_at) VALUES ('fs', 'tuổi 2027', ?, 1, ?)",
                     (phrase, store.iso(NOW - timedelta(hours=1))))
    for days in (12, 8, 4):                                         # có mặt đều từ 12 ngày trước: không "mới"
        conn.execute("INSERT INTO suggest_obs (kenh, seed, phrase, rank, observed_at) VALUES ('fs', 'tuổi 2027', 'phong thủy tử vi', 2, ?)",
                     (store.iso(NOW - timedelta(days=days)),))
    conn.execute("INSERT INTO source_call (source, day, query, called_at, status) VALUES ('suggest', '2026-10-25', 'tuổi 2027', ?, 200)",
                 (first,))


def test_channel_rising_marks_own_coverage_and_hides_unpublished_plans(tmp_path):
    conn = store.open_db(tmp_path / "intel.sqlite", NOW)
    seed_channel(conn, tmp_path)
    env = {"INTEL_HOME": str(tmp_path)}
    cfg = config.load("fs")
    out = rising.channel(conn, cfg, NOW, env=env)
    by = {item["phrase"]: item for item in out["items"]}
    assert by["tuổi 2027 con gì"]["own"] == "chưa" and by["tuổi 2027 con gì"]["new28"]
    assert by["tử vi tuổi tý 2027 nam mạng"]["own"] == "có: https://youtu.be/pub00000001"
    assert "tử vi tuổi dần 2027 nữ mạng" not in by and out["hidden"] == 1          # trùng plan chưa đăng: chỉ đếm
    assert "phong thủy tử vi" not in by                                             # có mặt đều 12 ngày: không mới
    assert list(by)[0] == "tuổi 2027 con gì"                                        # chưa có bài đứng trước


def test_cluster_seen_in_suggest_and_trends_lists_both_sources(tmp_path):
    conn = store.open_db(tmp_path / "intel.sqlite", NOW)
    seed_channel(conn, tmp_path)
    seen = store.iso(NOW - timedelta(hours=1))
    for seed, value, formatted in (("tử vi 2027", 300, "+300%"), ("tuổi 2027", 5000, "Tăng đột biến")):   # 2 seed, cùng lượt
        conn.execute("INSERT INTO trend_rising (kenh, seed, query, value, formatted, observed_at) VALUES ('fs', ?, 'tuổi 2027 con gì', ?, ?, ?)",
                     (seed, value, formatted, seen))
    out = rising.channel(conn, config.load("fs"), NOW, env={"INTEL_HOME": str(tmp_path)})
    item = {i["phrase"]: i for i in out["items"]}["tuổi 2027 con gì"]
    assert item["sources"] == ["S", "T"] and item["trend"] == "Tăng đột biến"      # hoà observed_at: lấy value lớn nhất, tất định


def test_tied_observed_at_keeps_the_strongest_rising_signal(tmp_path):
    """Hai seed cùng lượt (cùng observed_at) trả cùng truy vấn: lấy tín hiệu mạnh nhất, không phụ thuộc thứ tự chữ cái seed."""
    assert topics.rising_pick_key("t", None, "Breakout", "a") > topics.rising_pick_key("t", 120, "+120%", "z")
    assert topics.rising_pick_key("t", 5000, "Tăng đột biến", "a") > topics.rising_pick_key("t", 120, "+120%", "z")
    assert topics.rising_pick_key("u", 0, "+0%", "a") > topics.rising_pick_key("t", None, "Breakout", "z")      # mới nhất trước
    weights = {"V": 0.3, "A": 0.1, "S": 0.2, "W": 0.1, "T": 0.05, "N": 0.0, "C": 0.25}
    cfg = block("fs", weights=weights)
    conn = store.open_db(tmp_path / "intel.sqlite", NOW)
    seen = store.iso(NOW - timedelta(hours=1))
    for seed, value, formatted in (("phong thủy", None, "Breakout"), ("tử vi 2027", 120, "+120%")):
        conn.execute("INSERT INTO trend_rising (kenh, seed, query, value, formatted, observed_at) VALUES "
                     "('fs', ?, 'tử vi tuổi mùi 2027', ?, ?, ?)", (seed, value, formatted, seen))
    item = {i["phrase"]: i for i in rising.trend_items(conn, cfg, NOW)}["tử vi tuổi mùi 2027"]
    assert item["trend"] == "Breakout"                                              # value NULL nhưng là nhãn mạnh nhất
    result = topics.score_channel(conn, cfg, NOW, persist=False)
    with_t = [c for c in result.candidates if any(e["kind"] == "T" for e in c.evidence)]
    assert with_t and all(c.components["T"] == 1.0 for c in with_t)                 # không tụt xuống 0.4 vì seed "tử vi 2027"
    assert {e.get("rising") for c in with_t for e in c.evidence if e["kind"] == "T"} == {"Breakout"}


def test_expand_phrase_survives_a_48h_rotation_gap(tmp_path):
    conn = store.open_db(tmp_path / "intel.sqlite", NOW)
    conn.execute("INSERT INTO source_call (source, day, query, called_at, status) VALUES ('suggest', '2026-10-25', 'tuổi 2027 đ', ?, 200)",
                 (at(40),))
    for phrase, hours in (("tuổi 2027 đinh mùi", 40), ("tuổi 2027 đổi vận", 50)):
        conn.execute("INSERT INTO suggest_obs (kenh, seed, phrase, rank, observed_at) VALUES ('fs', 'tuổi 2027 đ', ?, 1, ?)",
                     (phrase, store.iso(NOW - timedelta(hours=hours))))
    phrases = {i["phrase"] for i in rising.suggest_items(conn, config.load("fs"), NOW)}
    assert "tuổi 2027 đinh mùi" in phrases                                          # truy vấn xoay vòng chưa hỏi lại: vẫn có mặt
    assert "tuổi 2027 đổi vận" not in phrases                                       # quá 48 giờ: coi như biến mất
    assert rising.novelty_flags([store.iso(NOW - timedelta(hours=40))], at(40), NOW) is None   # trends giữ cửa sổ 26 giờ


def test_merged_s_t_takes_tracked_days_from_the_source_that_says_new28(tmp_path):
    conn = store.open_db(tmp_path / "intel.sqlite", NOW)
    seed_channel(conn, tmp_path)
    conn.execute("INSERT INTO suggest_obs (kenh, seed, phrase, rank, observed_at) VALUES ('fs', 'tuổi 2027', 'tuổi 2027 con gì', 1, ?)",
                 (at(10),))                                                         # S: vắng 10 ngày -> mới 7, KHÔNG mới 28 (theo dõi 40)
    conn.execute("INSERT INTO trend_rising (kenh, seed, query, value, formatted, observed_at) VALUES "
                 "('fs', 'tử vi 2027', 'xem tuổi khác', 200, '+200%', ?)", (at(3),))   # T: seed mới theo dõi 3 ngày
    conn.execute("INSERT INTO trend_rising (kenh, seed, query, value, formatted, observed_at) VALUES "
                 "('fs', 'tử vi 2027', 'tuổi 2027 con gì', 300, '+300%', ?)", (store.iso(NOW - timedelta(hours=1)),))
    s_item = {i["phrase"]: i for i in rising.suggest_items(conn, config.load("fs"), NOW)}["tuổi 2027 con gì"]
    t_item = {i["phrase"]: i for i in rising.trend_items(conn, config.load("fs"), NOW)}["tuổi 2027 con gì"]
    assert (s_item["new28"], s_item["tracked_days"]) == (False, 40) and (t_item["new28"], t_item["tracked_days"]) == (True, 3)
    item = {i["phrase"]: i for i in rising.channel(conn, config.load("fs"), NOW, env={"INTEL_HOME": str(tmp_path)})["items"]}
    assert item["tuổi 2027 con gì"]["new28"] and item["tuổi 2027 con gì"]["tracked_days"] == 3   # không mượn 40 ngày của S


# ---------------------------------------------------------------- dò kênh/ngách tuần
UNKNOWN, KNOWN, FOREIGN = "UCnewchannel0000000000001", "UCknownchannel00000000002", "UCforeign000000000000003"


def niche_files() -> dict:
    def hit(video, channel, title):
        return {"id": {"kind": "youtube#video", "videoId": video}, "snippet": {"channelId": channel, "channelTitle": f"Kênh {channel[-1]}",
                                                                                "title": title, "description": ""}}

    def video(video_id, channel, title, views):
        return {"id": video_id, "snippet": {"publishedAt": "2026-12-02T10:00:00Z", "channelId": channel, "title": title,
                                            "liveBroadcastContent": "none"},
                "contentDetails": {"duration": "PT12M"}, "statistics": {"viewCount": str(views)}}

    titles = {"nv1": (UNKNOWN, "Tử vi tuổi Mùi 2027: năm bản lề", 60_000), "nv2": (KNOWN, "Phong thủy bàn thờ ngày Tết", 90_000),
              "nv3": (FOREIGN, "Feng shui 2027 tips for wealth", 500_000), "nv4": (UNKNOWN, "Công thức nấu phở bò", 80_000)}
    return {
        "search.json": {"items": [hit(v, c, t) for v, (c, t, _) in titles.items()]},
        "videos.json": {"items": [video(v, c, t, n) for v, (c, t, n) in titles.items()]},
        "channels.json": {"items": [
            {"id": UNKNOWN, "snippet": {"title": "Kênh Lạ Tử Vi"}, "statistics": {"subscriberCount": "1500", "hiddenSubscriberCount": False}},
            {"id": KNOWN, "snippet": {"title": "Kênh Đã Biết"}, "statistics": {"subscriberCount": "800"}},
            {"id": FOREIGN, "snippet": {"title": "Foreign"}, "statistics": {"hiddenSubscriberCount": True}}]},
    }


def niche_ctx(tmp_path, **kwargs):
    routes = [{"match": "/youtube/v3/search\\?", "file": "search.json"}, {"match": "/youtube/v3/videos\\?", "file": "videos.json"},
              {"match": "/youtube/v3/channels\\?", "file": "channels.json"}]
    cfg = block("fs", discovery={"scan": ["tử vi 2027", "phong thủy"]})
    ctx, log = make(tmp_path, {"fs": cfg}, fixture_dir(tmp_path, routes, niche_files()), **kwargs)
    ctx.conn.execute("INSERT INTO competitor (kenh, channel_id, name, origin, status, first_seen_at) VALUES "
                     "('fs', ?, 'Kênh Đã Biết', 'auto', 'muted', ?)", (KNOWN, store.iso(NOW)))
    return ctx, log


def test_niche_scan_books_quota_first_and_only_proposes(tmp_path):
    ctx, log = niche_ctx(tmp_path)
    before = ctx.conn.execute("SELECT COUNT(*) FROM competitor").fetchone()[0]
    count, note = niche_scan.collect(ctx)
    assert note == "" and count == 2                                                # 2 video tiếng Việt khớp ngách (2 truy vấn trùng kết quả)
    assert ctx.ledger.calls("search.list", NOW) == 2 and ctx.ledger.calls("videos.list", NOW) == 1
    assert ctx.ledger.calls("channels.list", NOW) == 1
    assert len([u for u in log if "/youtube/v3/search?" in u]) == 2
    assert ctx.conn.execute("SELECT COUNT(*) FROM competitor").fetchone()[0] == before          # KHÔNG tự thêm đối thủ
    rows = {r["video_id"]: r for r in ctx.conn.execute("SELECT * FROM niche_hit")}
    assert set(rows) == {"nv1", "nv2"} and rows["nv1"]["ratio"] == 40.0 and rows["nv2"]["known"] == 1
    scan = niche_scan.proposals(ctx.conn, ctx.configs, NOW)
    assert scan["scan_date"] == "2026-12-04" and [e["channel_id"] for e in scan["channels"]["fs"]] == [UNKNOWN]
    entry = scan["channels"]["fs"][0]
    assert entry["r"] == 40.0 and entry["ext_subs"] == 1500 and entry["videos"] == 1     # nv4 (nấu phở) lệch ngách: bỏ
    tiers.assert_public(scan)
    # trong tuần: không dò lại, không tốn quota
    assert niche_scan.collect(ctx) == (0, "not_modified") and ctx.ledger.calls("search.list", NOW) == 2


@pytest.mark.parametrize("route, note", [({"status": 429}, "rate_limited"), ({"status": 403}, "http_error"), (None, "circuit_open")])
def test_niche_scan_halts_at_once_on_429_403_or_open_circuit(tmp_path, route, note):
    """search.list bị giới hạn/chặn ở truy vấn đầu: dừng ngay, không thử lại, không gọi (không ghi sổ quota) truy vấn sau."""
    routes = [{"match": "/youtube/v3/search\\?", **route}] if route else []
    cfg = block("fs", discovery={"scan": ["tử vi 2027", "phong thủy", "ngày tốt"]})
    files = niche_files()
    ctx, log = make(tmp_path, {"fs": cfg}, fixture_dir(tmp_path, routes + [
        {"match": "/youtube/v3/search\\?", "file": "search.json"}, {"match": "/youtube/v3/videos\\?", "file": "videos.json"},
        {"match": "/youtube/v3/channels\\?", "file": "channels.json"}], files))
    if route is None:
        ctx.conn.execute("INSERT OR IGNORE INTO http_host (host) VALUES ('www.googleapis.com')")
        ctx.conn.execute("UPDATE http_host SET open_until = ?, fail_count = 3, last_error = 'x' WHERE host = 'www.googleapis.com'",
                         (ctx.client.clock() + 3600,))
    with pytest.raises(base.SourceError) as stop:
        niche_scan.collect(ctx)
    assert stop.value.note == note                                                  # giữ đúng mã, không ép http_error
    sent = [u for u in log if "/youtube/v3/search?" in u]
    assert len(sent) == (0 if route is None else 1)                                 # 429/403: một request, không thử lại
    assert ctx.ledger.calls("search.list", NOW) == 1 and ctx.ledger.used(NOW) == 100     # chỉ lượt đã gọi bị trừ
    assert not [u for u in log if "/youtube/v3/videos?" in u or "/youtube/v3/channels?" in u]
    assert ctx.conn.execute("SELECT COUNT(*) FROM job_run WHERE job = ?", (niche_scan.JOB,)).fetchone()[0] == 0   # tuần này dò lại


def test_niche_scan_keeps_hits_and_stops_when_a_later_query_is_rate_limited(tmp_path):
    cfg = block("fs", discovery={"scan": ["tử vi 2027", "phong thủy", "ngày tốt"]})
    ctx, log = make(tmp_path, {"fs": cfg}, fixture_dir(tmp_path, [
        {"match": "/youtube/v3/search\\?.*q=phong", "status": 429}, {"match": "/youtube/v3/search\\?", "file": "search.json"},
        {"match": "/youtube/v3/videos\\?", "file": "videos.json"}, {"match": "/youtube/v3/channels\\?", "file": "channels.json"}],
        niche_files()))
    count, note = niche_scan.collect(ctx)
    assert note == "partial" and count == 2 and ctx.ledger.calls("search.list", NOW) == 2     # "ngày tốt" không bị gọi
    assert len([u for u in log if "/youtube/v3/search?" in u]) == 2


NICHE_ROUTES = [{"match": "/youtube/v3/search\\?", "file": "search.json"}, {"match": "/youtube/v3/videos\\?", "file": "videos.json"},
                {"match": "/youtube/v3/channels\\?", "file": "channels.json"}]


def sent(log, method: str) -> list[str]:
    return [u for u in log if f"/youtube/v3/{method}?" in u]


@pytest.mark.parametrize("method", ["videos", "channels"])
def test_niche_scan_429_on_videos_or_channels_is_one_request_and_halts_the_day(tmp_path, method):
    cfg = block("fs", discovery={"scan": ["tử vi 2027", "phong thủy"]})
    directory = fixture_dir(tmp_path, [{"match": f"/youtube/v3/{method}\\?", "status": 429}] + NICHE_ROUTES, niche_files())
    ctx, log = make(tmp_path, {"fs": cfg}, directory)
    with pytest.raises(base.SourceError) as stop:
        niche_scan.collect(ctx)
    assert stop.value.note == "rate_limited" and len(sent(log, method)) == 1            # attempts=1: không thử lại khi 429
    assert ctx.conn.execute("SELECT reason FROM source_halt WHERE source = 'niche_scan'").fetchone()[0] == "rate_limited"
    later, log2 = make(tmp_path, {"fs": cfg}, directory, now=NOW + timedelta(minutes=30), conn=ctx.conn)
    result = base.run_all(later, [("niche_scan", niche_scan.collect)])[0]
    assert (result.status, result.note) == ("skipped", "rate_limited") and not sent(log2, "search")
    assert later.ledger.calls("search.list", NOW) == 2                                   # không đốt lại 12 lượt search.list


def test_niche_scan_does_not_repeat_search_the_same_pt_day_after_a_429(tmp_path):
    cfg = block("fs", discovery={"scan": ["tử vi 2027", "phong thủy"]})
    directory = fixture_dir(tmp_path, [{"match": "/youtube/v3/search\\?", "status": 429}] + NICHE_ROUTES, niche_files())
    ctx, log = make(tmp_path, {"fs": cfg}, directory)
    with pytest.raises(base.SourceError):
        niche_scan.collect(ctx)
    later, log2 = make(tmp_path, {"fs": cfg}, directory, now=NOW + timedelta(minutes=30), conn=ctx.conn)
    assert base.run_all(later, [("niche_scan", niche_scan.collect)])[0].status == "skipped" and not sent(log2, "search")
    assert ctx.ledger.calls("search.list", NOW) == 1


def test_niche_scan_error_on_videos_does_not_rerun_search_the_same_pt_day(tmp_path):
    cfg = block("fs", discovery={"scan": ["tử vi 2027", "phong thủy"]})
    broken = fixture_dir(tmp_path, [{"match": "/youtube/v3/videos\\?", "status": 500}] + NICHE_ROUTES, niche_files())
    ctx, log = make(tmp_path, {"fs": cfg}, broken)
    with pytest.raises(base.SourceError):
        niche_scan.collect(ctx)
    assert len(sent(log, "videos")) == 1 and not ctx.conn.execute("SELECT 1 FROM source_halt").fetchone()   # 500: không dừng cả ngày
    later, log2 = make(tmp_path, {"fs": cfg}, broken, now=NOW + timedelta(hours=3), conn=ctx.conn)          # cùng ngày PT
    result = base.run_all(later, [("niche_scan", niche_scan.collect)])[0]
    assert (result.status, result.note) == ("skipped", "quota") and not sent(log2, "search")
    assert ctx.ledger.calls("search.list", NOW) == 2
    tomorrow, log3 = make(tmp_path, {"fs": cfg}, fixture_dir(tmp_path, NICHE_ROUTES, niche_files()), now=NOW + timedelta(days=1),
                          conn=ctx.conn)
    assert niche_scan.collect(tomorrow)[0] > 0 and len(sent(log3, "search")) == 2    # ngày PT mới: dò lại


def test_niche_scan_stops_before_videos_when_a_later_search_hits_an_open_circuit(tmp_path, monkeypatch):
    ctx, log = niche_ctx(tmp_path)
    real = niche_scan.yt_api.Api.call

    def call(self, method, params, attempts=None):
        if method == "search.list" and params["q"] == "phong thủy":
            raise base.SourceError("host đang ngắt mạch", "circuit_open")
        return real(self, method, params, attempts=attempts)

    monkeypatch.setattr(niche_scan.yt_api.Api, "call", call)
    with pytest.raises(base.SourceError) as stop:
        niche_scan.collect(ctx)
    assert stop.value.note == "circuit_open" and len(sent(log, "search")) == 1
    assert not sent(log, "videos") and not sent(log, "channels") and ctx.ledger.calls("videos.list", NOW) == 0
    assert ctx.conn.execute("SELECT reason FROM source_halt WHERE source = 'niche_scan'").fetchone()[0] == "circuit_open"


def test_niche_scan_skips_without_spending_when_quota_is_short(tmp_path):
    ctx, log = niche_ctx(tmp_path)
    ctx.ledger = quota.QuotaLedger(ctx.conn, daily_cap=1000)
    result = base.run_all(ctx, [("niche_scan", niche_scan.collect)])[0]
    assert (result.status, result.note) == ("skipped", "quota") and ctx.ledger.used(NOW) == 0
    assert not [u for u in log if "googleapis" in u]
    ctx.ledger = quota.QuotaLedger(ctx.conn, call_caps={"search.list": 1})
    assert base.run_all(ctx, [("niche_scan", niche_scan.collect)])[0].note == "quota"           # trần lượt search.list


def test_niche_scan_needs_the_api_key(tmp_path):
    ctx, _ = niche_ctx(tmp_path)
    ctx.env = {}
    assert base.run_all(ctx, [("niche_scan", niche_scan.collect)])[0].note == "no_api_key"


# ---------------------------------------------------------------- báo cáo + bản tin
def test_daily_report_and_brief_carry_rising_and_niche_sections(tmp_path):
    ctx, _ = niche_ctx(tmp_path)
    niche_scan.collect(ctx)
    seed_channel(ctx.conn, tmp_path)
    env = {"INTEL_HOME": str(tmp_path)}
    report = daily.build(ctx.conn, {"fs": config.load("fs")}, NOW, env=env)
    md = report["markdown"]
    assert "### Từ khoá đang lên" in md and "| tuổi 2027 con gì | S | 04/12 | 28 ngày" in md
    assert "## Kênh/ngách mới (dò tuần 04/12, đề xuất: Lead duyệt)" in md and f"(`{UNKNOWN}`)" in md
    assert "Free tier hôm nay: Data API" in md and "python3 -m intel competitor add" in md
    assert "tử vi tuổi dần 2027 nữ mạng" not in md and "tử vi tuổi dần 2027 nữ mạng" not in json.dumps(report["public"], ensure_ascii=False)
    fs = report["public"]["channels"]["fs"]
    assert fs["rising"][0]["phrase"] == "tuổi 2027 con gì" and fs["rising_hidden"] == 1
    assert report["public"]["free_tier"]["search_calls"] == 2
    tiers.assert_public(report["public"])
    text = brief.build(report["public"], date(2026, 12, 4), brief.settings_from_env({}), log=lambda _: None)
    assert "**Người xem mới gõ:** “tuổi 2027 con gì”" in text and "## Kênh/ngách mới (dò tuần 04/12" in text and UNKNOWN in text
    later = brief.build(report["public"], date(2026, 12, 5), brief.settings_from_env({}), log=lambda _: None, shown={"2026-12-04": text})
    assert "## Kênh/ngách mới" not in later                     # dò mỗi tuần, in một lần: không lặp cả tuần
    missed = brief.build(report["public"], date(2026, 12, 5), brief.settings_from_env({}), log=lambda _: None, shown={"2026-12-04": "bản sáng, trước lượt dò"})
    assert "## Kênh/ngách mới (dò tuần 04/12" in missed         # lượt dò chạy sau 06:00: bản tin hôm sau phải in
    junk = dict(report["public"], niche_scan={"scan_date": "2026-12-04", "channels": {"fs": [{"channel_id": 1}]}})
    assert "## Kênh/ngách mới" in brief.build(junk, date(2026, 12, 4), brief.settings_from_env({}), log=lambda _: None)


def test_full_fixture_run_lists_new_sources_and_stays_under_300_lines(tmp_path):
    report = radar.run_fixtures(FIX, tmp_path / "out")
    results = {r.name: (r.status, r.note) for r in report["results"]}
    assert results["suggest"][0] == "ok" and results["trends_rising"] == ("ok", "") and results["niche_scan"][0] == "ok"
    lines = report["markdown"].splitlines()
    # Báo cáo bị cắt ở đúng MAX_LINES nên "<= 300" luôn đúng; điều cần giữ là KHÔNG bị cắt (mục cuối vẫn còn) và còn chỗ.
    assert not any("đã cắt bớt" in line for line in lines) and len(lines) < daily.MAX_LINES - 50
    assert "## Ghi chú phương pháp" in report["markdown"] and "## Kênh/ngách mới" in report["markdown"]
    assert sum(1 for line in lines if line.startswith("### Từ khoá đang lên")) == 6
    assert any(item["sources"] == ["T"] for item in report["public"]["channels"]["fs"]["rising"])


# ---------------------------------------------------------------- free tier
def test_budget_estimate_stays_inside_free_tier_and_warns_when_inflated(monkeypatch):
    rows = budget.estimate(config.load_all())
    assert budget.warnings(rows) == []
    by = {row["resource"]: row for row in rows}
    assert by["YouTube Data API"]["estimate"] <= 4000 and by["YouTube Data API"]["hard_cap"] == 8000
    assert by["Gợi ý tìm kiếm YouTube"]["estimate"] <= 300 and by["Google Trends (đang tăng)"]["estimate"] <= 30
    assert by["Cloudflare Workers AI"]["estimate"] <= 10_000
    monkeypatch.setattr(budget, "BRIEF_CALLS", 200)
    assert any("Cloudflare" in w for w in budget.warnings(budget.estimate(config.load_all())))
    assert budget.warnings(rows, {"data_api": 9999, "suggest": 0, "trends": 0})[0].startswith("YouTube Data API: hôm nay")


def test_status_prints_the_free_tier_table(tmp_path, capsys):
    db = tmp_path / "intel.sqlite"
    assert cli.main(["migrate", "--db", str(db)]) == 0
    assert cli.main(["status", "--db", str(db)]) == 0
    out = capsys.readouterr().out
    assert "free tier (ước lượng/ngày theo cấu hình kênh):" in out and "| Gợi ý tìm kiếm YouTube |" in out


def test_hard_caps_are_unchanged():
    assert quota.DEFAULT_DAILY_CAP == 8000 and quota.DEFAULT_CALL_CAPS == {"search.list": 60}
    assert suggest.DAILY_QUERY_CAP == 300 and trends_rising.DAILY_REQUEST_CAP == 30


# ---------------------------------------------------------------- vòng sửa sau review (#856)
def test_status_with_old_schema_and_with_broken_channel_config(tmp_path, capsys, monkeypatch):
    db = tmp_path / "old.sqlite"
    conn = store.connect(db)
    for number, name, sql in store.migrations()[:4]:                       # DB dừng ở v4 (trước #856)
        conn.executescript(sql)
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, name TEXT, sha256 TEXT, applied_at TEXT)")
    conn.close()
    assert cli.main(["status", "--db", str(db), "--json"]) == 0
    info = json.loads(capsys.readouterr().out)
    assert "free_tier" in info and "free_tier_used" not in info
    assert "circuit_open" not in info and info["free_tier_warnings"] == []
    assert cli.main(["status", "--db", str(db)]) == 0
    assert "schema cũ" in capsys.readouterr().out
    fresh = tmp_path / "new.sqlite"
    assert cli.main(["migrate", "--db", str(fresh)]) == 0
    capsys.readouterr()
    assert cli.main(["status", "--db", str(fresh), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["circuit_open"] == []         # schema mới: luôn có, không phụ thuộc free tier

    def broken(kenh):
        raise config.ConfigError(f"{kenh}: khối intel sai khoá discovery")

    # Hồ sơ vẫn CÓ khối intel (channel_ids trả kênh) nhưng nội dung parse hỏng: phải in lỗi, không che bằng danh sách kênh.
    monkeypatch.setattr(config, "channel_ids", lambda: ["fs"])
    monkeypatch.setattr(config, "load", broken)
    assert cli.main(["status", "--db", str(fresh)]) == 1
    out = capsys.readouterr().out
    assert "kênh có khối intel: fs: khối intel sai khoá discovery" in out and "free tier (ước lượng" not in out
    assert cli.main(["status", "--db", str(fresh), "--json"]) == 1
    info = json.loads(capsys.readouterr().out)
    assert "channels" not in info and "sai khoá discovery" in info["channels_error"]


def test_budget_warns_when_yaml_outgrows_trends_suggest_or_niche():
    many = {f"k{i}": block("fs", seeds=[f"hạt {i} {j}" for j in range(60)],
                           discovery={"trends": [f"xu hướng {i} {j}" for j in range(4)], "scan": ["a", "b", "c", "d"]})
            for i in range(6)}
    found = budget.warnings(budget.estimate(many))
    assert any(w.startswith("Google Trends") for w in found)                 # 24 từ × 2 = 48 > 30
    assert any(w.startswith("Gợi ý tìm kiếm") for w in found)                # 360 seed hỏi mỗi ngày > 300
    assert any(w.startswith("Dò ngách tuần") for w in found)                 # 24 + 3 > 12 lượt search
    none = {"fs": block("fs", discovery={})}
    assert niche_scan.weekly_units(none) == {"search_calls": 0, "demand_calls": 0, "peak_day": 0, "per_day": 0}


def test_niche_proposals_drop_channels_added_after_the_scan(tmp_path):
    ctx, _ = niche_ctx(tmp_path)
    niche_scan.collect(ctx)
    assert [e["channel_id"] for e in niche_scan.proposals(ctx.conn, ctx.configs, NOW)["channels"]["fs"]] == [UNKNOWN]
    ctx.conn.execute("INSERT INTO competitor (kenh, channel_id, name, origin, status, first_seen_at) VALUES "
                     "('fs', ?, 'Kênh Lạ Tử Vi', 'fixed', 'active', ?)", (UNKNOWN, store.iso(NOW)))       # Lead vừa `competitor add`
    assert niche_scan.proposals(ctx.conn, ctx.configs, NOW)["channels"] == {}


def test_brief_and_daily_reject_badly_typed_rising_and_niche_rows():
    good = {"phrase": "tuổi 2027 con gì", "sources": ["S"], "since": "2026-12-04", "new7": True, "new28": True,
            "tracked_days": 40, "trend": "", "own": "chưa"}
    bad = [dict(good, sources="S"), dict(good, sources=[1]), dict(good, tracked_days=True), dict(good, tracked_days="5"),
           dict(good, trend=5), dict(good, new28=1), dict(good, new7="yes"), "chuỗi", None]
    report = {"channels": {"fs": {"rising": [good] + bad, "rising_hidden": True}},
              "niche_scan": {"scan_date": "2026-12-04", "channels": {"fs": "không phải list", "bud": [{"channel_id": 1}],
                                                                       "vsd": [None]}}}
    assert daily.rising_lines({"items": [good], "hidden": True})[3] == "| tuổi 2027 con gì | S | 04/12 | 28 ngày | chưa |"
    brief.build(report, date(2026, 12, 4), brief.settings_from_env({}), log=lambda _: None)      # mục sai kiểu không làm hỏng bản tin
    assert "không có kênh lạ nào" in "\n".join(brief.niche_section(report, date(2026, 12, 4)))
    assert daily.rising_window({"new28": 1, "new7": 1, "tracked_days": False}) == "—"
    assert daily.rising_source({"sources": "ST", "trend": 3}) == ""
    assert daily.rising_lines({"items": "x", "hidden": True}) == [daily.rising_lines({})[0], "- chưa có cụm mới so với 7 ngày qua"]
    assert "không có kênh lạ" in "\n".join(daily.niche_lines({"scan_date": "2026-12-04", "channels": {"fs": [1, "x"]}}))


def test_expand_queries_are_not_scored_as_topics(tmp_path):
    cfg = block("fs", seeds=["tử vi 2027"], discovery={"expand": ["tuổi 2027"]})
    conn = store.open_db(tmp_path / "intel.sqlite", NOW)
    for phrase in ("tuổi 2027", "tuổi 2027 con gì"):
        conn.execute("INSERT INTO suggest_obs (kenh, seed, phrase, rank, observed_at) VALUES ('fs', 'tuổi 2027', ?, 1, ?)",
                     (phrase, store.iso(NOW - timedelta(hours=1))))
    assert {item.text for item in topics._suggest_items(conn, cfg, NOW)} == {"tuổi 2027 con gì"}


def test_suggest_stops_without_logging_when_nothing_was_sent(tmp_path):
    configs = {"fs": block("fs", seeds=["tử vi 2027", "phong thủy"], discovery={})}
    ctx, log = make(tmp_path, configs)
    ctx.conn.execute("INSERT OR IGNORE INTO http_host (host) VALUES ('suggestqueries.google.com')")
    ctx.conn.execute("UPDATE http_host SET open_until = ?, fail_count = 3, last_error = 'x' WHERE host = 'suggestqueries.google.com'",
                     (ctx.client.clock() + 3600,))
    result = base.run_all(ctx, [("suggest", suggest.collect)])[0]
    assert (result.status, result.note) == ("skipped", "circuit_open") and asked(log, SUGGEST_HOST) == []
    assert ctx.conn.execute("SELECT COUNT(*) FROM source_call").fetchone()[0] == 0
    assert ctx.conn.execute("SELECT reason FROM source_halt WHERE source = 'suggest'").fetchone()[0] == "circuit_open"


def test_trends_requests_are_at_least_six_seconds_apart(tmp_path):
    ctx, log = make(tmp_path, {"fs": config.load("fs")})
    trends_rising.collect(ctx)
    pairs = len(config.load("fs").discovery.trends)
    assert len(asked(log, "trends/api")) == 2 * pairs
    sleeps = ctx.client.clock.sleeps
    assert len(sleeps) >= 2 * pairs - 1 and min(sleeps) >= trends_rising.MIN_INTERVAL


def test_niche_scan_also_searches_the_strongest_rising_phrases(tmp_path):
    ctx, log = niche_ctx(tmp_path)
    ctx.conn.execute("INSERT INTO source_call (source, day, query, called_at, status) VALUES ('suggest', '2026-10-01', 'tuổi 2027', ?, 200)",
                     (store.iso(NOW - timedelta(days=60)),))
    ctx.conn.execute("INSERT INTO suggest_obs (kenh, seed, phrase, rank, observed_at) VALUES ('fs', 'tuổi 2027', 'tuổi 2027 con gì', 1, ?)",
                     (store.iso(NOW - timedelta(hours=1)),))
    assert rising.scan_candidates(ctx.conn, ctx.configs, NOW) == [("tuổi 2027 con gì", "fs")]
    assert niche_scan.queries(ctx.conn, ctx.configs, NOW) == [("tử vi 2027", "fs"), ("phong thủy", "fs"), ("tuổi 2027 con gì", "fs")]
    niche_scan.collect(ctx)
    searched = [u for u in log if "/youtube/v3/search?" in u]
    assert len(searched) == 3 and "q=tu%E1%BB%95i+2027+con+g%C3%AC" in searched[-1]
