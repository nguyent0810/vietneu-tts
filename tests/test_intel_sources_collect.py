"""intel radar đầu-cuối trên fixture: thu nguồn qua PoliteClient giả lập, sổ quota, nguồn hỏng không chặn báo cáo (T2, #642)."""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intel import cli, config, quota, radar, store  # noqa: E402
from intel.report import tiers  # noqa: E402
from intel.sources import base, fixtures, registry, suggest, wiki, yt_api, yt_rss  # noqa: E402
from library.tools import channel_profile  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "intel"
NOW = datetime(2026, 12, 4, 16, 0, tzinfo=timezone.utc)
SIX = ["bud", "ck", "cl", "fs", "mim", "vsd"]


def make(tmp_path, directory: Path = FIX, **kwargs):
    conn = store.open_db(tmp_path / "intel.sqlite", NOW)
    log: list = []
    return fixtures.context(directory, conn, tmp_path / "raw", log=log, **kwargs), log


def by_name(results) -> dict:
    return {result.name: result for result in results}


def test_full_run_collects_every_source_and_writes_report(tmp_path):
    ctx, log = make(tmp_path)
    report = radar.run(ctx, tmp_path / "out")
    results = by_name(report["results"])
    assert {name: r.status for name, r in results.items()} == {
        "calendar": "ok", "competitors": "ok", "yt_api": "ok", "yt_rss": "skipped", "suggest": "ok", "gtrends": "ok",
        "news": "ok", "wiki": "ok", "trends_rising": "ok", "niche_scan": "ok"}
    assert results["yt_rss"].note == "tos_blocked" and results["news"].note == "partial"      # vài feed không có fixture: 503
    assert not any("/feeds/videos.xml" in url for url in log)                                 # nguồn tắt thì không gõ cửa
    count = lambda table: ctx.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]     # noqa: E731
    assert count("ext_video") == 72 and count("suggest_obs") > 70 and count("trend_obs") == 6
    assert count("news_item") >= 25 and count("calendar_event") > 5 and count("topic") > 30
    assert sorted(report["public"]["channels"]) == SIX
    for kenh, channel in report["public"]["channels"].items():
        assert channel["candidates"], kenh
        assert channel["candidates"] == sorted(channel["candidates"], key=lambda c: (-c["score"], c["label"]))
    paths = report["paths"]
    markdown = paths["md"].read_text(encoding="utf-8")
    assert paths["md"].name == "2026-12-04.md" and paths["md"].parent.parts[-4:] == ("public", "daily", "2026", "12")
    assert len(markdown.splitlines()) <= 300 and paths["json"].stat().st_size <= 200_000
    for heading in ("## FS", "## BUD", "## VSD", "## CL", "## MIM", "## CK", "## Đối thủ: 10 video bứt phá", "## Đã chặn (deny-list)",
                    "## Sức khoẻ nguồn", "## Ghi chú phương pháp", "## Việc cần Lead quyết hôm nay"):
        assert heading in markdown, heading
    assert sorted(p.stem for p in (tmp_path / "out" / "public" / "latest").glob("*.md")) == SIX
    tiers.assert_public(json.loads(paths["json"].read_text(encoding="utf-8")))


def test_api_key_never_reaches_disk_and_quota_is_booked(tmp_path):
    ctx, log = make(tmp_path)
    results = by_name(base.run_all(ctx, radar.SOURCES, {"competitors", "yt_api"}))
    assert results["yt_api"].status == "ok" and results["yt_api"].items == 144
    key = ctx.env["INTEL_YT_API_KEY"]
    assert any(key in url for url in log)                                        # khoá chỉ nằm trên đường truyền
    for table, column in (("raw_blob", "url"), ("http_cache", "url"), ("job_run", "message"), ("import_log", "message")):
        assert not ctx.conn.execute(f"SELECT 1 FROM {table} WHERE {column} LIKE ?", (f"%{key}%",)).fetchone(), table
    for path in (tmp_path / "raw").rglob("*.gz"):
        assert key.encode() not in path.read_bytes()
    booked = {row["method"]: (row["calls"], row["units"]) for row in ctx.conn.execute(
        "SELECT method, SUM(calls) AS calls, SUM(units) AS units FROM quota_ledger GROUP BY method")}
    calls = lambda part: sum(1 for url in log if f"/youtube/v3/{part}?" in url)   # noqa: E731
    assert booked["search.list"] == (8, 800) and calls("search") == 8            # 4 truy vấn × 2 độ dài, một kênh/ngày
    assert booked["playlistItems.list"] == (calls("playlistItems"), calls("playlistItems"))
    assert booked["videos.list"] == (calls("videos"), calls("videos")) and calls("videos") == 2      # 72 video / 50
    # Hạt giống T6 chỉ có handle: hỏi channels.list đúng một lần mỗi handle (fixture trả rỗng -> chờ, mai mới hỏi lại).
    handles = sum(1 for cfg in ctx.configs.values() for item in cfg.competitors.fixed if "channel_id" not in item)
    assert booked["channels.list"] == (handles, handles) and calls("channels") == handles
    assert ctx.conn.execute("SELECT COUNT(*) FROM competitor_pending").fetchone()[0] == handles
    assert ctx.ledger.used(NOW) == sum(units for _, units in booked.values()) <= 900 + handles
    discovered = ctx.conn.execute("SELECT kenh, COUNT(*) FROM competitor WHERE origin = 'auto' AND first_seen_at = ? GROUP BY kenh",
                                  (ctx.stamp,)).fetchall()
    assert len(discovered) == 1 and discovered[0][1] == 1                        # đúng một kênh tới lượt, kênh mẫu cùng ngách có >= 2 video
    assert discovered[0][0] == "mim" and ctx.conn.execute(
        "SELECT status FROM competitor WHERE channel_id = 'UCFIXTUREMIM200000000000'").fetchone()[0] == "active"   # qua bộ lọc liên quan
    # Thứ tự: việc P0 (playlistItems, videos) được gọi TRƯỚC lượt search.list đầu tiên; lượt kiểm ứng viên (part=snippet) đi SAU.
    api_calls = [url.split("/youtube/v3/")[1].split("?")[0] + (":vet" if "part=snippet&playlistId" in url else "")
                 for url in log if "/youtube/v3/" in url]
    assert api_calls.index("search") > max(i for i, name in enumerate(api_calls) if name in ("playlistItems", "videos"))
    assert api_calls.count("playlistItems:vet") == 1 and api_calls.index("playlistItems:vet") > api_calls.index("search")
    # Vòng 2 cùng buổi: chỉ liệt kê thêm đối thủ vừa dò ra (1 đơn vị); vòng 3: không gọi gì, không tốn quota.
    used = ctx.ledger.used(NOW)
    assert by_name(base.run_all(ctx, radar.SOURCES, {"yt_api"}))["yt_api"].items == 0 and ctx.ledger.used(NOW) == used + 1
    seen = len(log)
    assert by_name(base.run_all(ctx, radar.SOURCES, {"yt_api"}))["yt_api"].items == 0 and ctx.ledger.used(NOW) == used + 1
    assert log[seen:] == []


def test_yt_api_stays_off_without_key(tmp_path):
    ctx, log = make(tmp_path, env={})
    report = radar.run(ctx)
    result = by_name(report["results"])["yt_api"]
    assert (result.status, result.note) == ("skipped", "no_api_key")
    assert not any("googleapis.com" in url for url in log) and ctx.ledger.used(NOW) == 0
    assert sorted(report["public"]["channels"]) == SIX and "yt_api (no_api_key)" in report["markdown"]


def test_quota_cap_stops_api_but_not_the_report(tmp_path):
    ctx, log = make(tmp_path)
    ctx.ledger = quota.QuotaLedger(ctx.conn, daily_cap=3)
    report = radar.run(ctx)
    result = by_name(report["results"])["yt_api"]
    assert (result.status, result.note) == ("failed", "quota") and ctx.ledger.used(NOW) <= 3
    assert sum(1 for url in log if "googleapis.com" in url) <= 3
    assert all(report["public"]["channels"][kenh]["candidates"] for kenh in ("fs", "bud"))


def test_yt_rss_is_refused_by_robots_even_if_someone_enables_it(tmp_path, monkeypatch):
    ctx, log = make(tmp_path)
    real = registry.endpoint
    monkeypatch.setattr(registry, "endpoint", lambda name: {**real(name), "tos_status": "ok"} if name == "yt_rss" else real(name))
    results = by_name(base.run_all(ctx, radar.SOURCES, {"competitors", "yt_rss"}))
    assert (results["yt_rss"].status, results["yt_rss"].note) == ("failed", "robots_blocked")
    assert any(url.endswith("youtube.com/robots.txt") for url in log) and not any("/feeds/videos.xml" in url for url in log)
    assert yt_rss.store(ctx, yt_rss.parse_feed((FIX / "yt_rss_feed.xml").read_bytes()), "yt_rss") == 3      # parser + ghi DB vẫn đúng
    assert ctx.conn.execute("SELECT COUNT(*) FROM ext_video_snapshot WHERE source = 'yt_rss'").fetchone()[0] == 3


def test_every_source_failing_still_yields_a_report(tmp_path):
    broken = tmp_path / "fx"
    broken.mkdir()
    manifest = fixtures.load_manifest(FIX)
    (broken / "manifest.json").write_text(json.dumps({**manifest, "routes": [], "seed": None, "robots": {}}), encoding="utf-8")
    ctx, log = make(tmp_path, directory=broken)
    report = radar.run(ctx, tmp_path / "out")
    statuses = {name: (r.status, r.note) for name, r in by_name(report["results"]).items()}
    assert statuses["calendar"] == ("ok", "") and statuses["competitors"] == ("ok", "")
    for name in ("yt_api", "suggest", "gtrends", "news", "wiki"):
        assert statuses[name][0] == "failed", (name, statuses[name])
    assert sorted(report["public"]["channels"]) == SIX and report["paths"]["md"].is_file()
    assert report["public"]["channels"]["fs"]["candidates"] and report["public"]["channels"]["bud"]["candidates"]   # lịch vẫn ra đề
    assert "Chưa có đề nào đủ tín hiệu hôm nay." in report["markdown"]                                                # kênh không có lịch
    open_hosts = [r[0] for r in ctx.conn.execute("SELECT host FROM http_host WHERE open_until > 0")]
    assert "suggestqueries.google.com" in open_hosts                           # 3 lượt hỏng liên tiếp: ngắt mạch, thôi gõ cửa
    assert sum(1 for url in log if "suggestqueries" in url and "robots.txt" not in url) == 3     # 3 seed × 1 lượt (không thử lại, #856) rồi dừng
    assert ctx.conn.execute("SELECT reason FROM source_halt WHERE source = 'suggest'").fetchone()[0] == "http_error"  # dừng cả ngày


def test_one_broken_parser_does_not_stop_other_sources(tmp_path, monkeypatch):
    ctx, _ = make(tmp_path)
    monkeypatch.setattr(suggest, "parse", lambda payload: (_ for _ in ()).throw(ValueError("khuôn lạ")))
    sources = [(name, suggest.collect if name == "suggest" else fn) for name, fn in radar.SOURCES]
    monkeypatch.setattr(radar, "SOURCES", sources)
    report = radar.run(ctx)
    results = by_name(report["results"])
    assert (results["suggest"].status, results["suggest"].note) == ("failed", "parse_error")
    assert results["news"].status == "ok" and results["wiki"].status == "ok" and results["yt_api"].status == "ok"
    row = ctx.conn.execute("SELECT status, note, message FROM job_run WHERE job = 'source:suggest'").fetchone()
    assert (row["status"], row["note"]) == ("failed", "parse_error") and "khuôn lạ" in row["message"]
    assert "| suggest | failed | parse_error |" in report["markdown"] and "khuôn lạ" not in report["markdown"]      # thông điệp lỗi là riêng tư


def test_rerun_respects_pacing_and_adds_no_duplicates(tmp_path):
    ctx, log = make(tmp_path)
    radar.run(ctx)
    radar.run(ctx)                              # vòng 2 còn liệt kê đối thủ vừa dò ra ở vòng 1; từ vòng 3 là im hẳn
    before = {t: ctx.conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("ext_video", "ext_video_snapshot", "suggest_obs", "news_item", "trend_obs", "wiki_obs", "topic", "topic_score", "calendar_event")}
    seen = len(log)
    again = radar.run(ctx)
    after = {t: ctx.conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in before}
    assert after == before
    retried = [url for url in log[seen:] if "robots.txt" not in url]
    assert [url for url in retried if any(h in url for h in ("suggestqueries", "thanhnien.vn", "trends.google", "googleapis", "wikimedia"))] == []
    first = ctx.conn.execute("SELECT topic_id, label FROM topic ORDER BY topic_id").fetchall()
    assert [c["topic_id"] for c in again["public"]["channels"]["fs"]["candidates"]][0] in {row[0] for row in first}


def test_suggest_daily_cap_and_seed_gap(tmp_path, monkeypatch):
    ctx, log = make(tmp_path)
    monkeypatch.setattr(suggest, "DAILY_QUERY_CAP", 5)
    count, note = suggest.collect(ctx)
    asked = [url for url in log if "suggestqueries" in url and "robots.txt" not in url]
    assert note == "partial" and len(asked) == 5 and count > 0
    assert all("client=firefox" in url and "hl=vi" in url for url in asked)


def test_two_fresh_runs_give_identical_reports(tmp_path):
    first = radar.run_fixtures(FIX, tmp_path / "a")
    second = radar.run_fixtures(FIX, tmp_path / "b")
    assert first["markdown"] == second["markdown"] and first["public"] == second["public"]


def test_cli_radar_dry_run_on_fixtures(tmp_path, capsys):
    assert cli.main(["radar", "--fixtures", str(FIX), "--out", str(tmp_path / "out")]) == 0
    out = capsys.readouterr().out
    assert "skipped yt_rss" in out and "báo cáo 2026-12-04" in out
    for kenh in SIX:
        assert f"  {kenh}: " in out
    assert (tmp_path / "out" / "public" / "daily" / "2026" / "12" / "2026-12-04.json").is_file()
    assert cli.main(["radar", "--fixtures", str(FIX), "--now", "2026-12-04T16:00:00"]) == 2          # thời điểm thiếu múi giờ
    assert cli.main(["radar", "--only", "khong_co"]) == 2


def test_live_run_refuses_without_contact(tmp_path, monkeypatch, capsys):
    for name in ("INTEL_CONTACT", "TREND_CONTACT"):
        monkeypatch.delenv(name, raising=False)
    assert cli.main(["radar", "--db", str(tmp_path / "x.sqlite"), "--out", str(tmp_path / "out")]) == 2
    assert "INTEL_CONTACT" in capsys.readouterr().err and not (tmp_path / "out").exists()


def test_fixture_dir_is_self_contained():
    manifest = fixtures.load_manifest(FIX)
    for route in manifest["routes"]:
        assert (FIX / route["file"]).is_file(), route
    assert manifest["env"]["INTEL_YT_API_KEY"] == "fixture-key-not-real"
    seed = json.loads((FIX / manifest["seed"]).read_text(encoding="utf-8"))
    own = {row["channel_id"] for row in seed["channel"]}
    assert all(cid.startswith("UCFIXTURE") for cid in own)                      # kênh của mình trong fixture là id giả
    assert shutil.disk_usage(FIX).total and sum(p.stat().st_size for p in FIX.iterdir()) < 600_000


# ---------------- vòng sửa sau review (hồi quy) ----------------
def custom_fixture(tmp_path, routes_first: list, seed: bool = False) -> Path:
    """Thư mục fixture tạm: route mới đứng trước, route gốc trỏ tuyệt đối về file trong tests/fixtures/intel."""
    directory = tmp_path / "fx"
    directory.mkdir()
    manifest = fixtures.load_manifest(FIX)
    absolute = [{**route, "file": str(FIX / route["file"])} for route in manifest["routes"]]
    robots = {host: str(FIX / name) for host, name in manifest["robots"].items()}
    (directory / "manifest.json").write_text(json.dumps({**manifest, "routes": routes_first + absolute, "robots": robots,
                                                         "seed": str(FIX / manifest["seed"]) if seed else None}), encoding="utf-8")
    return directory


def with_block(kenh: str, **changes):
    block = json.loads(json.dumps(channel_profile.load(kenh)["intel"]))
    for key, value in changes.items():
        if key == "fixed":
            block["competitors"]["fixed"] = value
        else:
            block[key] = value
    return config.parse_block(kenh, block)


def wiki_top(tmp_path, count: int) -> Path:
    day = (NOW - timedelta(hours=30)).date()
    body = {"items": [{"project": "vi.wikipedia", "year": f"{day.year}", "month": f"{day.month:02d}", "day": f"{day.day:02d}",
                       "articles": [{"article": f"Lịch_sử_vùng_{chr(65 + i)}", "views": 9000 - i, "rank": i + 1} for i in range(count)]
                       + [{"article": "Bóng_đá", "views": 5, "rank": 99}]}]}
    path = tmp_path / "top.json"
    path.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    return path


def per_article_calls(log) -> list[str]:
    return [url for url in log if "/per-article/" in url]


def test_wiki_backfill_survives_a_bad_article_and_resumes_next_run(tmp_path):
    top = wiki_top(tmp_path, 12)
    directory = custom_fixture(tmp_path, [{"match": "per-article/vi\\.wikipedia/.*v%C3%B9ng_B/", "status": 404},
                                          {"match": "pageviews/top/vi\\.wikipedia/", "file": str(top)}])
    ctx, log = make(tmp_path, directory=directory, configs={"vsd": config.load("vsd")})
    count, note = wiki.collect(ctx)
    first = per_article_calls(log)
    assert len(first) == wiki.BACKFILL_PER_RUN == 10 and note == "partial"          # bài B trả 404: ghi nhận, KHÔNG chặn 9 bài sau
    day = (NOW - timedelta(hours=30)).date()
    enough = lambda name: wiki.history_days(ctx, "vi.wikipedia", name, day) >= 7      # noqa: E731
    assert enough("Lịch sử vùng A") and enough("Lịch sử vùng J") and not enough("Lịch sử vùng B") and not enough("Lịch sử vùng K")
    assert count == 13 + 9 * 28                                                     # 13 dòng top + 28 ngày lịch sử × 9 bài
    seen = len(log)
    count2, note2 = wiki.collect(ctx)                                               # vòng sau: không tải lại top, làm nốt phần dở
    again = per_article_calls(log[seen:])
    assert not any("/top/" in url for url in log[seen:]) and len(again) == 3        # B (thử lại) + K + L vượt trần vòng trước
    assert enough("Lịch sử vùng K") and enough("Lịch sử vùng L") and count2 == 2 * 28 and note2 == "partial"
    assert not any("B%C3%B3ng" in url for url in log)                               # bài ngoài ngách không backfill


def test_wiki_backfill_counts_history_in_the_scoring_window(tmp_path):
    top = wiki_top(tmp_path, 2)
    directory = custom_fixture(tmp_path, [{"match": "pageviews/top/vi\\.wikipedia/", "file": str(top)}])
    ctx, log = make(tmp_path, directory=directory, configs={"vsd": config.load("vsd")})
    day = (NOW - timedelta(hours=30)).date()
    for back in range(1, 7):                                                        # bài A: mới có 6 ngày lịch sử trong cửa sổ
        ctx.conn.execute("INSERT INTO wiki_obs VALUES ('vi.wikipedia', 'Lịch sử vùng A', ?, 100)", ((day - timedelta(days=back)).isoformat(),))
    for back in range(40, 50):                                                      # bài B: 10 dòng nhưng đều cũ hơn 28 ngày
        ctx.conn.execute("INSERT INTO wiki_obs VALUES ('vi.wikipedia', 'Lịch sử vùng B', ?, 100)", ((day - timedelta(days=back)).isoformat(),))
    wiki.collect(ctx)
    asked = per_article_calls(log)
    # Trước: 6 dòng cũ + dòng hôm nay = 7 nên bỏ qua A, và 10 dòng quá hạn khoá B vĩnh viễn; bước chấm điểm lại đòi >= 7 dòng TRƯỚC hôm nay.
    assert len(asked) == 2 and any("v%C3%B9ng_A/" in url for url in asked) and any("v%C3%B9ng_B/" in url for url in asked)
    assert wiki.history_days(ctx, "vi.wikipedia", "Lịch sử vùng A", day) >= 7 == wiki.MIN_HISTORY_DAYS
    from intel.score import topics
    assert wiki.MIN_HISTORY_DAYS == topics.WIKI_MIN_HISTORY and wiki.HISTORY_DAYS == 28


def test_discover_counts_each_video_once():
    cfg = config.load("mim")
    hit = lambda vid, cid, title="Trí tuệ nhân tạo là gì": {"video_id": vid, "channel_id": cid, "channel_title": cid, "title": title, "description": ""}   # noqa: E731
    hits = [hit("v1", "UCone"), hit("v1", "UCone"), hit("v1", "UCone"),             # MỘT video khớp ba truy vấn gần nghĩa
            hit("v2", "UCtwo"), hit("v3", "UCtwo"), hit("v2", "UCtwo")]
    assert yt_api.rank_discovered(cfg, hits) == [{"channel_id": "UCtwo", "name": "UCtwo", "hits": 2}]


def test_discover_does_not_burn_quota_it_cannot_finish_with(tmp_path):
    ctx, log = make(tmp_path)
    ctx.ledger = quota.QuotaLedger(ctx.conn, daily_cap=500)                         # đủ cho việc P0, không đủ 800 đơn vị dò đối thủ
    result = by_name(base.run_all(ctx, radar.SOURCES, {"competitors", "yt_api"}))["yt_api"]
    assert (result.status, result.note, result.items) == ("ok", "quota", 144)       # video vẫn được liệt kê và chụp đủ
    assert not any("/youtube/v3/search?" in url for url in log)                     # trước: đốt 500 đơn vị cho 5 lượt search rồi vứt kết quả
    handles = ctx.ledger.calls("channels.list", NOW)                                 # hạt giống T6 chỉ có handle (1 đơn vị/handle)
    assert ctx.ledger.used(NOW) == 8 + handles and ctx.conn.execute("SELECT COUNT(*) FROM competitor WHERE first_seen_at = ? AND origin = 'auto'", (ctx.stamp,)).fetchone()[0] == 0
    assert not ctx.conn.execute("SELECT 1 FROM job_run WHERE job LIKE 'discover:%'").fetchone()        # chưa dò xong: vòng sau thử lại
    ctx.ledger = quota.QuotaLedger(ctx.conn, daily_cap=8000, call_caps={"search.list": 7})             # trần LƯỢT cũng phải đủ trọn bộ 8
    assert by_name(base.run_all(ctx, radar.SOURCES, {"yt_api"}))["yt_api"].note == "quota" and ctx.ledger.calls("search.list", NOW) == 0


def test_resolve_handles_looks_up_a_handle_once(tmp_path):
    vsd = with_block("vsd", fixed=[{"handle": "@bandosuviet08", "name": "Bản Đồ Sử Việt"}])
    ctx, log = make(tmp_path, configs={"vsd": vsd})
    api = yt_api.Api(ctx, ctx.env["INTEL_YT_API_KEY"])
    assert yt_api.resolve_handles(ctx, api) == 1
    row = ctx.conn.execute("SELECT channel_id, name, handle, origin FROM competitor WHERE kenh = 'vsd'").fetchone()
    assert tuple(row) == ("UCh0yW3_8EFL9xjN1c0nXf7w", "Bản Đồ Sử Việt", "@bandosuviet08", "fixed")
    calls = [url for url in log if "/youtube/v3/channels?" in url]
    assert len(calls) == 1 and "forHandle=%40bandosuviet08" in calls[0] and ctx.ledger.calls("channels.list", NOW) == 1
    assert yt_api.resolve_handles(ctx, api) == 0 and len([url for url in log if "/youtube/v3/channels?" in url]) == 1      # đã biết: không hỏi lại


def test_suggest_reports_partial_when_a_seed_fails(tmp_path):
    bad = "suggestqueries.*[?&]q=" + "t%E1%BB%AD%20vi%202027$"                        # seed "tử vi 2027" trả 404
    directory = custom_fixture(tmp_path, [{"match": bad, "status": 404}])
    ctx, log = make(tmp_path, directory=directory, configs={"fs": config.load("fs")})
    count, note = suggest.collect(ctx)
    assert note == "partial" and count > 0                                          # trước: note rỗng, sự cố không hiện ở "Sức khoẻ nguồn"
    assert not ctx.conn.execute("SELECT 1 FROM suggest_obs WHERE seed = 'tử vi 2027'").fetchone()
    assert ctx.conn.execute("SELECT COUNT(*) FROM suggest_obs WHERE seed = 'tử vi tuổi mùi 2027'").fetchone()[0] == 10
    result = by_name(base.run_all(ctx, [("suggest", suggest.collect)]))["suggest"]
    assert (result.status, result.note) == ("ok", "partial")                        # lần sau vẫn thử lại seed hỏng và vẫn báo


def test_suggest_cap_does_not_cut_seeds_already_answered(tmp_path, monkeypatch):
    shared = ["tử vi 2027"]
    configs = {"fs": with_block("fs", seeds=shared), "bud": with_block("bud", seeds=shared + ["lời phật dạy"])}
    ctx, log = make(tmp_path, configs=configs)
    monkeypatch.setattr(suggest, "DAILY_QUERY_CAP", 1)
    count, note = suggest.collect(ctx)
    asked = [url for url in log if "suggestqueries" in url and "robots.txt" not in url]
    per_kenh = dict(ctx.conn.execute("SELECT kenh, COUNT(*) FROM suggest_obs WHERE observed_at = ? GROUP BY kenh", (ctx.stamp,)).fetchall())
    assert len(asked) == 1 and per_kenh == {"bud": 10, "fs": 10}                    # trước: BUD bị cắt dù seed chung đã có câu trả lời
    assert note == "partial" and count == 20                                        # "lời phật dạy" chưa hỏi được vì chạm trần
