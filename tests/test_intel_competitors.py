"""Danh sách đối thủ sạch theo ngách (T6, ticket 183, #642): bộ lọc liên quan khi dò, lệnh Lead mute/add, dọn lần đầu,
ưu tiên dò kênh còn rỗng. Mọi lượt gọi YouTube đi qua fixture (không mạng)."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intel import cli, config, quota, store  # noqa: E402
from intel.score import topics  # noqa: E402
from intel.sources import competitors, fixtures, yt_api  # noqa: E402
from library.tools import channel_profile  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "intel"
NOW = datetime(2026, 12, 4, 16, 0, tzinfo=timezone.utc)
TV = "UCVBK2unmq0eiHTDVFatqbdA"            # Tử Vi Việt Nam: đối thủ cố định của FS, có video trong seed.json
MIM2 = "UCFIXTUREMIM200000000000"           # kênh mẫu mà api_search.json trả cho MIM


def block(kenh: str, **competitor_changes) -> config.IntelConfig:
    data = json.loads(json.dumps(channel_profile.load(kenh)["intel"]))
    data["competitors"].update(competitor_changes)
    return config.parse_block(kenh, data)


def fixture_dir(tmp_path, routes_first: list) -> Path:
    directory = tmp_path / "fx"
    directory.mkdir(exist_ok=True)
    manifest = fixtures.load_manifest(FIX)
    absolute = [{**route, "file": str(FIX / route["file"])} if "file" in route else route for route in manifest["routes"]]
    robots = {host: str(FIX / name) for host, name in manifest["robots"].items()}
    (directory / "manifest.json").write_text(json.dumps({**manifest, "routes": routes_first + absolute, "robots": robots,
                                                         "seed": str(FIX / manifest["seed"])}), encoding="utf-8")
    return directory


def playlist(tmp_path, name: str, titles: list[str]) -> str:
    items = [{"snippet": {"title": t, "resourceId": {"videoId": f"{name}{i:03d}"}}} for i, t in enumerate(titles)]
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps({"items": items}, ensure_ascii=False), encoding="utf-8")
    return str(path)


def make(tmp_path, *, directory: Path = FIX, configs: dict | None = None, now: datetime = NOW):
    conn = store.open_db(tmp_path / "intel.sqlite", now)
    log: list = []
    ctx = fixtures.context(directory, conn, tmp_path / "raw", log=log, now=now, configs=configs)
    return ctx, log


def status(ctx, kenh: str, channel_id: str):
    row = ctx.conn.execute("SELECT status, note FROM competitor WHERE kenh = ? AND channel_id = ?", (kenh, channel_id)).fetchone()
    return tuple(row) if row else None


# ---------------- bộ lọc liên quan (thuần) ----------------
MUSIC = ["Kha Mộc Lan - Nỗi Buồn Hoa Phượng | Nhạc Trữ Tình", "Liên Khúc Bolero Hay Nhất", "LK Nhạc Vàng Karaoke",
         "Official MV - Duyên Phận", "Nhạc trữ tình quê hương", "Lời Phật dạy về nhân duyên"]
GAME = ["Free Fire: leo rank thách đấu", "Chơi game kinh dị lúc nửa đêm", "Minecraft sinh tồn tập 12",
        "Vụ án trong game Among Us", "Gameplay Liên Quân mùa mới"]
DHARMA = ["Lời Phật dạy về buông bỏ", "Nhân quả báo ứng trong đời", "Kinh Pháp Cú giảng giải", "Thiền định cho người mới",
          "Tâm an thì đời an", "Chuyện tiền thân Đức Phật", "Sân hận thiêu đốt phước đức", "Một ngày ở Đà Lạt"]


def test_music_channel_is_rejected_with_reason():
    score = competitors.relevance(config.load("bud"), MUSIC, "Kha Mộc Lan")
    assert not score["ok"] and score["n"] == 6
    assert "khớp ngách 1/6" in score["reason"]


def test_game_channel_is_rejected_for_banned_words_even_if_titles_mention_the_niche():
    cl = config.load("cl")
    score = competitors.relevance(cl, GAME + ["Hồ sơ vụ án mạng", "Trùm mafia ngoài đời thật"], "Kênh Mẫu")
    assert not score["ok"] and score["reason"].startswith("từ cấm") and "%" in score["reason"]


def test_news_portal_and_anime_names_are_rejected_by_name():
    ck = config.load("ck")
    titles = ["Giá vàng hôm nay tăng mạnh", "Lãi suất tiết kiệm tháng 12", "Tỷ giá USD"] * 3
    assert competitors.relevance(ck, titles, "Báo Điện Tử VnExpress")["reason"] == "tên kênh dính từ cấm: báo điện tử, vnexpress"
    assert competitors.relevance(ck, titles, "VTC NEWS")["reason"] == "tên kênh dính từ cấm: vtc, news"
    assert "anime" in competitors.relevance(config.load("cl"), titles, "POPS Anime")["reason"]
    assert competitors.relevance(ck, titles, "Kênh Tài Chính Nhỏ")["ok"]


def test_on_niche_channel_is_accepted_and_scoring_is_deterministic():
    bud = config.load("bud")
    first = competitors.relevance(bud, DHARMA, "Phật Pháp Mỗi Ngày")
    assert first == {"n": 8, "match": 7, "off": 0, "ok": True, "reason": "khớp 7/8, cấm 0/8"}
    assert competitors.relevance(bud, list(DHARMA), "Phật Pháp Mỗi Ngày") == first


def test_relevance_uses_at_most_20_titles_and_skips_placeholders():
    bud = config.load("bud")
    titles = ["Private video", "Deleted video", ""] + DHARMA * 2 + MUSIC * 3
    score = competitors.relevance(bud, titles)
    assert score["n"] == competitors.VET_TITLES == 20 and score["match"] == 14     # 16 tiêu đề Phật pháp (14 khớp) + 4 nhạc
    assert competitors.relevance(bud, [])["reason"] == "không có tiêu đề nào để chấm"


def test_filter_thresholds_match_the_ticket():
    assert (competitors.MIN_MATCH, competitors.MAX_OFF) == (0.40, 0.20)
    mim = config.load("mim")
    on, off = "Trí tuệ nhân tạo là gì", "Một ngày ở Đà Lạt"
    assert competitors.relevance(mim, [on] * 2 + [off] * 3)["ok"]                    # 40% khớp: nhận
    assert not competitors.relevance(mim, [on] * 2 + [off] * 4)["ok"]                # 33%: loại
    assert competitors.relevance(mim, [on] * 4 + ["AI viết nhạc"])["ok"]             # 20% từ cấm: nhận
    assert not competitors.relevance(mim, [on] * 3 + ["AI viết nhạc"] * 1)["ok"]     # 25%: loại


# ---------------- dò đối thủ có lọc ----------------
def test_discover_rejects_off_niche_candidate_and_never_vets_it_again(tmp_path):
    music = playlist(tmp_path, "vetmusic", MUSIC)
    directory = fixture_dir(tmp_path, [{"match": "playlistItems\\?part=snippet&playlistId=UUFIXTUREMIM2", "file": music}])
    ctx, log = make(tmp_path, directory=directory, configs={"mim": config.load("mim")})
    api = yt_api.Api(ctx, ctx.env["INTEL_YT_API_KEY"])
    assert yt_api.discover(ctx, api) == 0
    state, note = status(ctx, "mim", MIM2)
    assert state == "rejected" and "khớp ngách" in note and note.startswith("hits=3")
    assert MIM2 not in competitors.channel_ids(ctx)                                  # không được theo dõi
    vets = lambda: [u for u in log if "part=snippet&playlistId=UUFIXTUREMIM2" in u]  # noqa: E731
    assert len(vets()) == 1
    later, log2 = make(tmp_path, directory=directory, configs={"mim": config.load("mim")}, now=NOW + timedelta(days=6))
    yt_api.discover(later, yt_api.Api(later, later.env["INTEL_YT_API_KEY"]))
    assert later.conn.execute("SELECT COUNT(*) FROM job_run WHERE job = 'discover:mim'").fetchone()[0] == 2
    assert not [u for u in log2 if "part=snippet&playlistId" in u] and status(later, "mim", MIM2)[0] == "rejected"


def test_discover_accepts_on_niche_candidate(tmp_path):
    ctx, log = make(tmp_path, configs={"mim": config.load("mim")})
    assert yt_api.discover(ctx, yt_api.Api(ctx, ctx.env["INTEL_YT_API_KEY"])) == 1
    state, note = status(ctx, "mim", MIM2)
    assert state == "active" and "khớp 7/8" in note and MIM2 in competitors.channel_ids(ctx)


def test_discover_budget_includes_vetting_and_never_passes_the_cap(tmp_path):
    ctx, log = make(tmp_path, configs={"mim": config.load("mim")})
    need = 8 * 100 + yt_api.DISCOVER_KEEP
    ctx.ledger = quota.QuotaLedger(ctx.conn, daily_cap=need - 1)
    with pytest.raises(quota.QuotaExceeded):
        yt_api.discover(ctx, yt_api.Api(ctx, ctx.env["INTEL_YT_API_KEY"]))
    assert ctx.ledger.used(NOW) == 0 and not log
    ctx.ledger = quota.QuotaLedger(ctx.conn, daily_cap=need)
    yt_api.discover(ctx, yt_api.Api(ctx, ctx.env["INTEL_YT_API_KEY"]))
    assert ctx.ledger.used(NOW) <= need and ctx.ledger.calls("playlistItems.list", NOW) <= yt_api.DISCOVER_KEEP


def test_never_discovered_channels_go_first_and_only_one_discovery_per_day(tmp_path):
    configs = {k: config.load(k) for k in ("bud", "ck", "cl", "fs", "mim", "vsd")}
    ctx, _ = make(tmp_path, configs=configs)
    for kenh in ("bud", "ck", "cl"):                                                 # như DB thật 08/12: ba kênh đã dò
        ctx.conn.execute("INSERT INTO job_run (job, started_at, finished_at, status, exit_code, note) VALUES (?, ?, ?, 'ok', 0, '')",
                         (f"discover:{kenh}", "2026-11-20T00:00:00Z", "2026-11-20T00:00:00Z"))
    picked = []
    for day in range(3):
        moment = NOW + timedelta(days=day)
        day_ctx = fixtures.context(FIX, ctx.conn, tmp_path / "raw", now=moment, configs=configs)
        kenh = yt_api._pick_kenh(day_ctx)
        picked.append(kenh)
        day_ctx.conn.execute("INSERT INTO job_run (job, started_at, finished_at, status, exit_code, note) VALUES (?, ?, ?, 'ok', 0, '')",
                             (f"discover:{kenh}", day_ctx.stamp, day_ctx.stamp))
        assert yt_api._pick_kenh(day_ctx) is None                                    # đã dò hôm nay: không dò kênh thứ hai
    assert sorted(picked) == ["fs", "mim", "vsd"]


# ---------------- mute / add ----------------
def test_mute_hides_competitor_from_feeds_radar_and_breakouts_without_deleting(tmp_path):
    ctx, _ = make(tmp_path, configs={"fs": config.load("fs")})
    competitors.sync_fixed(ctx)
    fs = ctx.configs["fs"]
    v_items = lambda: [i for i in topics.collect_items(ctx.conn, fs, NOW) if i.kind == "V"]      # noqa: E731
    assert TV in competitors.channel_ids(ctx) and v_items()
    videos = ctx.conn.execute("SELECT COUNT(*) FROM ext_video WHERE channel_id = ?", (TV,)).fetchone()[0]
    assert competitors.set_status(ctx.conn, "fs", TV, "muted", ctx.stamp) == 1
    assert TV not in competitors.channel_ids(ctx) and not competitors.active(ctx, "fs") and not v_items()
    assert all(b["kenh"] != "fs" for b in topics.top_breakouts(ctx.conn, ctx.configs, NOW))
    assert ctx.conn.execute("SELECT COUNT(*) FROM ext_video WHERE channel_id = ?", (TV,)).fetchone()[0] == videos
    competitors.sync_fixed(ctx)                                                      # hồ sơ khai cố định vẫn không bật lại
    assert status(ctx, "fs", TV)[0] == "muted"
    competitors.set_status(ctx.conn, "fs", TV, "active", ctx.stamp)
    assert TV in competitors.channel_ids(ctx) and v_items()
    with pytest.raises(competitors.NotFound):
        competitors.set_status(ctx.conn, "fs", "UCkhongco0000000000000AA", "muted", ctx.stamp)


def test_add_handle_waits_for_resolve_then_becomes_fixed(tmp_path):
    vsd = block("vsd", fixed=[{"handle": "@bandosuviet08", "name": "Bản Đồ Sử Việt"}])
    ctx, log = make(tmp_path, configs={"vsd": vsd})
    ctx.conn.execute("DELETE FROM competitor")
    assert competitors.add(ctx.conn, "vsd", "@khongtontai", "Kênh lạ", ctx.stamp) == "pending"
    assert competitors.table(ctx.conn, NOW, "vsd")[-1]["status"] == "pending"
    api = yt_api.Api(ctx, ctx.env["INTEL_YT_API_KEY"])
    assert yt_api.resolve_handles(ctx, api) == 1                                     # @bandosuviet08 thấy, @khongtontai không
    assert status(ctx, "vsd", "UCh0yW3_8EFL9xjN1c0nXf7w")[0] == "active"
    row = ctx.conn.execute("SELECT tries, note FROM competitor_pending WHERE handle = '@khongtontai'").fetchone()
    assert tuple(row) == (1, "channels.list không thấy handle")
    calls = ctx.ledger.calls("channels.list", NOW)
    assert yt_api.resolve_handles(ctx, api) == 0 and ctx.ledger.calls("channels.list", NOW) == calls      # không hỏi lại trong ngày
    tomorrow = fixtures.context(FIX, ctx.conn, tmp_path / "raw", now=NOW + timedelta(days=1, hours=1), configs={"vsd": vsd})
    yt_api.resolve_handles(tomorrow, yt_api.Api(tomorrow, tomorrow.env["INTEL_YT_API_KEY"]))
    assert ctx.conn.execute("SELECT tries FROM competitor_pending WHERE handle = '@khongtontai'").fetchone()[0] == 2


def test_add_channel_id_reactivates_muted_or_rejected_as_fixed(tmp_path):
    ctx, _ = make(tmp_path, configs={"mim": config.load("mim")})
    ctx.conn.execute("INSERT INTO competitor (kenh, channel_id, name, origin, status, first_seen_at, note) "
                     "VALUES ('mim', ?, 'Kênh mẫu', 'auto', 'rejected', ?, 'khớp ngách 0/5')", (MIM2, ctx.stamp))
    assert competitors.add(ctx.conn, "mim", MIM2, None, ctx.stamp) == "active"
    row = ctx.conn.execute("SELECT origin, status, name FROM competitor WHERE channel_id = ?", (MIM2,)).fetchone()
    assert tuple(row) == ("fixed", "active", "Kênh mẫu")
    with pytest.raises(ValueError):
        competitors.add(ctx.conn, "mim", "khong-hop-le", None, ctx.stamp)


def test_migration_keeps_rows_and_allows_new_statuses(tmp_path):
    conn = store.connect(tmp_path / "old.sqlite")
    for number, name, sql in store.migrations()[:3]:                                 # DB đang ở v3 như máy Oracle
        conn.executescript(sql)
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, name TEXT, sha256 TEXT, applied_at TEXT)")
    import hashlib
    for number, name, sql in store.migrations()[:3]:
        conn.execute("INSERT INTO schema_migrations VALUES (?, ?, ?, ?)", (number, name, hashlib.sha256(sql.encode()).hexdigest(), "x"))
    conn.execute("INSERT INTO competitor (kenh, channel_id, name, origin, status, first_seen_at, last_checked_at, note) "
                 "VALUES ('bud', 'UCold', 'Cũ', 'auto', 'active', '2026-11-01T00:00:00Z', '2026-12-01T00:00:00Z', 'hits=3')")
    assert store.migrate(conn) == list(range(4, len(store.migrations()) + 1))       # 0004 + các migration sau (0005 #856)
    row = conn.execute("SELECT * FROM competitor").fetchone()
    assert (row["status"], row["last_checked_at"], row["note"]) == ("active", "2026-12-01T00:00:00Z", "hits=3")
    conn.execute("UPDATE competitor SET status = 'muted'")
    conn.execute("UPDATE competitor SET status = 'rejected'")
    with pytest.raises(Exception):
        conn.execute("UPDATE competitor SET status = 'xoa'")


# ---------------- dọn lần đầu + CLI ----------------
def seed_noise(ctx):
    rows = [("bud", "UCnoisemusic000000000000", "Kha Mộc Lan", MUSIC), ("bud", "UCgoodbud000000000000000", "Phật Pháp Mỗi Ngày", DHARMA),
            ("ck", "UCnoisenews0000000000000", "Báo Điện Tử VnExpress", []), ("cl", "UCthin000000000000000000", "Kênh Ít Video", ["Một ngày ở Đà Lạt"])]
    for kenh, cid, name, titles in rows:
        ctx.conn.execute("INSERT INTO competitor (kenh, channel_id, name, origin, status, first_seen_at) VALUES (?, ?, ?, 'auto', 'active', ?)",
                         (kenh, cid, name, ctx.stamp))
        for i, title in enumerate(titles):
            ctx.conn.execute("INSERT INTO ext_video (video_id, channel_id, title, published_at, source, first_seen_at) VALUES (?, ?, ?, ?, 'yt_api', ?)",
                             (f"{cid}{i}", cid, title, f"2026-11-{10 + i:02d}T00:00:00Z", ctx.stamp))
            ctx.conn.execute("INSERT INTO ext_video_snapshot (video_id, captured_at, views, source) VALUES (?, ?, ?, 'yt_api')",
                             (f"{cid}{i}", ctx.stamp, 1000 * (i + 1)))


def test_cleanup_plan_mutes_noise_keeps_good_and_skips_thin(tmp_path):
    ctx, _ = make(tmp_path, configs=config.load_all())
    seed_noise(ctx)
    plan = {item["channel_id"]: item for item in competitors.cleanup_plan(ctx.conn, ctx.configs)}
    assert plan["UCnoisemusic000000000000"]["action"] == "mute"
    assert plan["UCnoisenews0000000000000"]["action"] == "mute"                      # tên báo: loại dù chưa có tiêu đề
    assert plan["UCgoodbud000000000000000"]["action"] == "keep"
    assert plan["UCthin000000000000000000"]["action"] == "skip"
    fetched = competitors.cleanup_plan(ctx.conn, ctx.configs, "cl", fetch=lambda cid: ["Hồ sơ vụ án"] * 6)
    assert {i["channel_id"]: i["action"] for i in fetched}["UCthin000000000000000000"] == "keep"


def test_cli_competitor_list_mute_add_and_cleanup_dry_run(tmp_path, capsys):
    db = tmp_path / "intel.sqlite"
    ctx, _ = make(tmp_path, configs=config.load_all())
    seed_noise(ctx)
    now = ["--now", "2026-12-04T16:00:00Z", "--db", str(db)]
    assert cli.main(["competitor", "cleanup", *now]) == 0
    out = capsys.readouterr().out
    assert "Kha Mộc Lan" in out and "chạy thử: chưa ghi gì" in out and "mute 2, giữ" in out
    assert status(ctx, "bud", "UCnoisemusic000000000000")[0] == "active"            # dry-run không ghi
    assert cli.main(["competitor", "cleanup", "--apply", *now]) == 0
    assert "đã mute 2 kênh" in capsys.readouterr().out
    assert status(ctx, "bud", "UCnoisemusic000000000000")[0] == "muted"
    assert cli.main(["competitor", "unmute", "bud", "UCnoisemusic000000000000", *now]) == 0
    assert cli.main(["competitor", "mute", "bud", "UCnoisemusic000000000000", *now]) == 0
    assert cli.main(["competitor", "mute", "bud", "UCkhongco0000000000000AA", *now]) == 1
    assert cli.main(["competitor", "add", "bud", "@kenhmoi_phatphap", "--name", "Kênh Mới", *now]) == 0
    capsys.readouterr()
    assert cli.main(["competitor", "list", "bud", *now]) == 0
    out = capsys.readouterr().out
    lines = out.splitlines()
    assert lines[0].split()[:3] == ["kenh", "tên", "channel_id"] and "video28" in lines[0] and "tv_view" in lines[0]
    good = next(line for line in lines if "Phật Pháp Mỗi Ngày" in line)
    assert " 8 " in good and "4500" in good                                         # 8 video 28 ngày, trung vị view 4.500
    assert any("pending" in line and "@kenhmoi_phatphap" in line for line in lines)
    assert cli.main(["competitor", "list", "khongco", *now]) == 2


# ---------------- vòng sửa sau review agy (T6) ----------------
@pytest.mark.parametrize("kenh, name, titles", [
    ("vsd", "Phim Tài Liệu Lịch Sử Việt", ["Phim tài liệu lịch sử: nhà Trần ba lần đánh Nguyên", "Phim tài liệu lịch sử Đại Việt thời Lý",
                                           "Phim tài liệu: kinh thành Thăng Long", "Trận Bạch Đằng năm 938", "Một ngày ở Đà Lạt"]),
    ("cl", "Phim Tài Liệu Vụ Án", ["Phim tài liệu vụ án: băng cướp ngân hàng", "Phim tài liệu vụ án mafia New York",
                                   "Hồ sơ vụ án vượt ngục", "Trùm ma túy Tam giác vàng", "Một ngày ở Đà Lạt"]),
    ("bud", "Nhân Quả Báo Ứng", ["Nhân quả báo ứng nhãn tiền", "Lời Phật dạy về quả báo", "Kinh Pháp Cú giảng giải", "Buông bỏ sân hận"]),
    ("cl", "Cảnh Báo", ["Cảnh báo lừa đảo qua mạng: hồ sơ vụ án", "Băng đảng xã hội đen Sài Gòn", "Vụ án chấn động Nhật Bản", "Cảnh báo chiêu lừa mới"]),
    ("cl", "Tình Báo Thế Giới", ["Điệp viên gián điệp KGB", "Hồ sơ gián điệp thế kỷ", "Vụ án gián điệp Mỹ", "Tình báo Mossad"]),
    ("fs", "Dự Báo Tử Vi", ["Tử vi 2027 tuổi Thìn", "Phong thủy nhà ở 2027", "Xem tuổi làm nhà", "Dự báo tử vi tuổi Mão 2027"]),
])
def test_documentary_and_bao_word_channels_are_not_rejected(kenh, name, titles):
    score = competitors.relevance(config.load(kenh), titles, name)
    assert score["ok"], (name, score["reason"])


def test_snapshot_skips_videos_of_muted_competitors(tmp_path):
    ctx, log = make(tmp_path, configs={"fs": config.load("fs")})
    competitors.sync_fixed(ctx)
    ctx.conn.execute("INSERT INTO competitor (kenh, channel_id, name, origin, status, first_seen_at) VALUES ('fs', ?, 'Tắt', 'auto', 'muted', ?)",
                     ("UCmuted00000000000000000", ctx.stamp))
    for vid, cid in (("vidmuted001", "UCmuted00000000000000000"), ("vidactive01", TV)):
        ctx.conn.execute("INSERT INTO ext_video (video_id, channel_id, title, published_at, source, first_seen_at) VALUES (?, ?, '', ?, 'yt_api', ?)",
                         (vid, cid, "2026-12-03T00:00:00Z", ctx.stamp))
    yt_api.snapshot(ctx, yt_api.Api(ctx, ctx.env["INTEL_YT_API_KEY"]))
    asked = " ".join(url for url in log if "/youtube/v3/videos?" in url)
    assert "vidactive01" in asked and "vidmuted001" not in asked


def test_add_handle_reactivates_muted_auto_competitor_after_resolve(tmp_path):
    vsd = block("vsd", fixed=[])                                                     # auto_discover vẫn bật
    ctx, _ = make(tmp_path, configs={"vsd": vsd})
    bds = "UCh0yW3_8EFL9xjN1c0nXf7w"
    ctx.conn.execute("INSERT INTO competitor (kenh, channel_id, name, origin, status, first_seen_at) VALUES ('vsd', ?, 'Bản Đồ', 'auto', 'muted', ?)",
                     (bds, ctx.stamp))
    assert competitors.add(ctx.conn, "vsd", "@bandosuviet08", None, ctx.stamp) == "pending"      # dòng auto chưa có handle
    assert yt_api.resolve_handles(ctx, yt_api.Api(ctx, ctx.env["INTEL_YT_API_KEY"])) == 1
    row = ctx.conn.execute("SELECT origin, status, handle FROM competitor WHERE channel_id = ?", (bds,)).fetchone()
    assert tuple(row) == ("fixed", "active", "@bandosuviet08")
    assert not ctx.conn.execute("SELECT 1 FROM competitor_pending").fetchone()


def test_profile_seed_handle_does_not_unmute_what_lead_muted(tmp_path):
    vsd = block("vsd", fixed=[{"handle": "@bandosuviet08", "name": "Bản Đồ Sử Việt"}])
    ctx, _ = make(tmp_path, configs={"vsd": vsd})
    bds = "UCh0yW3_8EFL9xjN1c0nXf7w"
    ctx.conn.execute("INSERT INTO competitor (kenh, channel_id, name, origin, status, first_seen_at) VALUES ('vsd', ?, 'Bản Đồ', 'auto', 'muted', ?)",
                     (bds, ctx.stamp))
    yt_api.resolve_handles(ctx, yt_api.Api(ctx, ctx.env["INTEL_YT_API_KEY"]))
    assert ctx.conn.execute("SELECT status FROM competitor WHERE channel_id = ?", (bds,)).fetchone()[0] == "muted"


def test_mute_by_handle_resolved_and_pending(tmp_path):
    ctx, _ = make(tmp_path, configs={"vsd": config.load("vsd")})
    competitors.sync_fixed(ctx)                                                      # Bản Đồ Sử Việt có sẵn handle
    assert competitors.set_status(ctx.conn, "vsd", "@BANDOSUVIET08", "muted", ctx.stamp) == 1
    assert status(ctx, "vsd", "UCh0yW3_8EFL9xjN1c0nXf7w")[0] == "muted"
    competitors.add(ctx.conn, "vsd", "@kenhcho_resolve", "Chờ", ctx.stamp)
    assert competitors.set_status(ctx.conn, "vsd", "@kenhcho_resolve", "muted", ctx.stamp) == 1
    assert not ctx.conn.execute("SELECT 1 FROM competitor_pending WHERE handle = '@kenhcho_resolve'").fetchone()
    with pytest.raises(competitors.NotFound):
        competitors.set_status(ctx.conn, "vsd", "@kenhcho_resolve", "active", ctx.stamp)


def test_cleanup_keeps_db_titles_when_fetch_fails_and_skips_fetch_for_name_hits(tmp_path):
    ctx, _ = make(tmp_path, configs=config.load_all())
    seed_noise(ctx)
    ctx.conn.execute("INSERT INTO competitor (kenh, channel_id, name, origin, status, first_seen_at) VALUES ('cl', ?, 'Ba Vụ Án', 'auto', 'active', ?)",
                     ("UCthree00000000000000000", ctx.stamp))
    for i, title in enumerate(["Hồ sơ vụ án A", "Hồ sơ vụ án B", "Trùm mafia C"]):
        ctx.conn.execute("INSERT INTO ext_video (video_id, channel_id, title, published_at, source, first_seen_at) VALUES (?, ?, ?, ?, 'yt_api', ?)",
                         (f"three{i}", "UCthree00000000000000000", title, f"2026-11-0{i + 1}T00:00:00Z", ctx.stamp))
    asked: list = []
    plan = {i["channel_id"]: i for i in competitors.cleanup_plan(ctx.conn, ctx.configs, fetch=lambda cid: asked.append(cid) or [])}
    assert plan["UCthree00000000000000000"]["action"] == "keep" and plan["UCthree00000000000000000"]["match"] == "3/3"
    assert "UCnoisenews0000000000000" not in asked and plan["UCnoisenews0000000000000"]["action"] == "mute"


def test_table_is_deterministic_for_now_and_ignores_untitled_rows(tmp_path):
    ctx, _ = make(tmp_path, configs=config.load_all())
    seed_noise(ctx)
    cid = "UCgoodbud000000000000000"
    ctx.conn.execute("INSERT INTO ext_video_snapshot (video_id, captured_at, views, source) VALUES (?, '2026-12-20T00:00:00Z', 999999, 'yt_api')",
                     (f"{cid}0",))                                                   # snapshot ở tương lai so với NOW
    ctx.conn.execute("INSERT INTO ext_video (video_id, channel_id, title, published_at, source, first_seen_at) VALUES ('untitled', ?, '', ?, 'yt_api', ?)",
                     (cid, "2026-11-30T00:00:00Z", ctx.stamp))
    row = next(r for r in competitors.table(ctx.conn, NOW, "bud") if r["channel_id"] == cid)
    assert (row["videos_28d"], row["median_views"]) == (8, 4500)
