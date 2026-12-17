"""intel/score: r theo tuổi, gom cụm, chuẩn hoá tên chi, chống trùng, công thức điểm, tầng công khai của báo cáo (T2, #642)."""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intel import config, radar, store  # noqa: E402
from intel.report import daily  # noqa: E402
from intel.score import novelty, topics  # noqa: E402
from intel.sources import fixtures  # noqa: E402
from intel.store import iso  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "intel"
NOW = datetime(2026, 12, 4, 16, 0, tzinfo=timezone.utc)
TITLES = json.loads((FIX / "titles_anon.json").read_text(encoding="utf-8"))
ANIMALS = ("lợn", "heo", "dê", "mèo", "chuột", "trâu", "hổ", "cọp", "rồng", "rắn", "ngựa", "khỉ", "gà", "chó")


@pytest.fixture()
def conn(tmp_path):
    connection = store.open_db(tmp_path / "intel.sqlite", NOW)
    yield connection
    connection.close()


@pytest.fixture(scope="module")
def report(tmp_path_factory):
    return radar.run_fixtures(FIX, tmp_path_factory.mktemp("radar"))


def add_video(conn, video_id, channel="UCcompetitor0000000000001", fmt="long", born=None, shots=(), title="Video mẫu"):
    born = born or NOW - timedelta(days=10)
    conn.execute("INSERT INTO ext_video (video_id, channel_id, title, published_at, format, source, first_seen_at) VALUES (?, ?, ?, ?, ?, 'yt_api', ?)",
                 (video_id, channel, title, iso(born), fmt, iso(born)))
    for age_h, views in shots:
        conn.execute("INSERT INTO ext_video_snapshot (video_id, captured_at, views, source) VALUES (?, ?, ?, 'yt_api')",
                     (video_id, iso(born + timedelta(hours=age_h)), views))


# ---------------- r theo tuổi ----------------
def test_views_at_age_interpolates_on_log_scale():
    assert topics.views_at_age([(12, 99), (36, 9999)], 24) == pytest.approx(math.sqrt(100 * 10000) - 1)      # trung điểm trên log
    assert topics.views_at_age([(24, 500)], 24) == 500
    assert topics.views_at_age([(22, 480)], 24) == 480                      # lệch tuổi <= 10%: lấy luôn
    assert topics.views_at_age([(30, 900)], 24) is None                     # lệch 25%, không có snapshot bên trái
    assert topics.views_at_age([(2, 10), (60, 5000)], 24) is None           # hai snapshot cách nhau > 36 giờ: không nội suy
    assert topics.views_at_age([(200, 5)], 24) is None and topics.views_at_age([], 24) is None
    assert topics.views_at_age([(150, 3000), (174, 3600)], 168) == pytest.approx(3440, rel=0.01)


def test_breakout_ratio_against_same_channel_same_format_baseline(conn):
    for index in range(6):                                                  # 6 video nền: 1.000 view lúc 24 giờ
        add_video(conn, f"base{index}", born=NOW - timedelta(days=10 - index), shots=[(12, 600), (24, 1000 + index), (36, 1200)])
    add_video(conn, "hot", born=NOW - timedelta(hours=30), shots=[(18, 2500), (30, 3900)])
    add_video(conn, "short1", fmt="short", born=NOW - timedelta(hours=30), shots=[(18, 90000), (30, 99000)])      # khác định dạng: không có nền
    add_video(conn, "other", channel="UCcompetitor0000000000002", born=NOW - timedelta(hours=30), shots=[(18, 50), (30, 60)])
    ratios = topics.breakout_ratios(conn, NOW)
    expected = math.exp((math.log(2501) + math.log(3901)) / 2) - 1
    assert ratios["hot"]["at"][24.0] == pytest.approx(expected)
    assert ratios["hot"]["r"][24.0] == pytest.approx(expected / 1002.5)     # trung vị của 1000…1005 (các video ĐĂNG TRƯỚC, tối đa 20)
    assert ratios["hot"]["best_age"] == 24.0 and 72.0 not in ratios["hot"]["at"]
    assert ratios["short1"]["r"] == {} and ratios["other"]["r"] == {}       # thiếu nền cùng kênh + cùng định dạng: không có r
    assert ratios["base4"]["r"] == {} and 24.0 in ratios["base5"]["r"]      # cần >= 5 video nền đăng trước
    score, best = topics.signal_v(["hot", "short1", "other"], ratios, floor=2000)
    assert best["video_id"] == "hot" and score == pytest.approx(1 - math.exp(-(best["r"] - 1) / 3))
    assert topics.signal_v(["hot"], ratios, floor=5000) == (0.0, None)      # dưới sàn view tuyệt đối: không tính
    assert topics.signal_v(["base5"], ratios, floor=0)[0] == pytest.approx(topics.squash(1005 / 1002 - 1, 3.0))


def test_acceleration_slope_and_past_peak(conn):
    born = NOW - timedelta(hours=80)
    add_video(conn, "up", born=born, shots=[(8 + 6 * k, int(100 * 1.5 ** k)) for k in range(12)])           # tăng tốc
    add_video(conn, "down", born=born, shots=[(8 + 6 * k, int(10000 * (1 - 0.6 ** (k + 1)))) for k in range(12)])   # chậm dần
    up, slope_up = topics.signal_a(conn, ["up"], NOW)
    down, slope_down = topics.signal_a(conn, ["down"], NOW)
    assert slope_up > 1 and 0 < up < 1 and slope_down < topics.PAST_PEAK_SLOPE and down == 0.0
    assert topics.signal_a(conn, [], NOW) == (0.0, None) and topics.signal_a(conn, ["missing"], NOW) == (0.0, None)


def test_bounded_signals():
    assert [topics.signal_c(d) for d in (-1, 0, 3, 10, 25, 61)] == [0.0, 0.0, 1.0, 1.0, 1.0, 0.0]          # quá hạn = 0
    assert 0 < topics.signal_c(2) < 1 and 0 < topics.signal_c(40) < topics.signal_c(30) < 1
    assert [topics.signal_n(n) for n in (0, 1, 2, 3, 7)] == [0.0, 0.3, 0.7, 1.0, 1.0]
    assert [topics.signal_t(t) for t in (None, 500, 1000, 20000, 200000)] == [0.2, 0.2, 0.4, 0.8, 1.0]
    assert topics.squash(-1, 3) == 0 and topics.squash(0, 3) == 0 and 0.63 < topics.squash(3, 3) < 0.64 and topics.squash(1e9, 3) <= 1
    new = {"rank": 1, "new": True, "n_seeds": 2, "days": 3}
    assert topics.suggest_strength(new) == pytest.approx(1.0 + 0.5 + 0.5)
    assert topics.suggest_strength({**new, "new": False, "n_seeds": 1, "days": 1, "rank": 10}) == pytest.approx(0.03)


# ---------------- tên chi + gom cụm ----------------
@pytest.mark.parametrize("raw, expected", [
    ("Tử vi tuổi Lợn năm 2027", "Tử vi tuổi Hợi năm 2027"), ("tuổi con Dê làm ăn ra sao", "tuổi Mùi làm ăn ra sao"),
    ("Năm con Mèo hợp màu gì", "Năm Mão hợp màu gì"), ("Tuổi Heo, tuổi Cọp, tuổi Gà", "Tuổi Hợi, tuổi Dần, tuổi Dậu"),
    ("12 con giáp Rồng lên ngôi", "12 con giáp Thìn lên ngôi"), ("Tuổi Mùi 2027", "Tuổi Mùi 2027"),
    ("Nuôi chó mèo trong nhà theo phong thủy", "Nuôi chó mèo trong nhà theo phong thủy"),         # không phải tên tuổi: giữ nguyên
])
def test_fs_uses_chi_names(raw, expected):
    assert topics.normalize(raw, "fs") == expected
    assert topics.normalize(raw, "bud") == raw                               # luật riêng của FS


def test_entities_keep_can_chi_topics_apart():
    assert topics.entities("Tử Vi Tuổi Đinh Mùi 1967 Nam Mạng 2027") == {"đinh mùi"}
    assert topics.entities("tử vi tuổi mùi 2027") == {"mùi"} and topics.entities("phong thủy nhà ở") == frozenset()
    generic = frozenset({"tử vi"})
    assert topics.same_topic("tử vi đinh mùi 2027", "Tử Vi Tuổi Đinh Mùi 1967 Nam Mạng 2027: Năm Tuổi Cần Biết", generic)
    assert not topics.same_topic("tử vi đinh mùi 2027", "tử vi kỷ mùi 2027", generic)           # Jaccard 0,6 nhưng khác can chi
    assert not topics.same_topic("tử vi tuổi mùi 2027", "tử vi tuổi đinh mùi 2027", generic)
    assert not topics.same_topic("tử vi đinh mùi 2027", "tử vi đinh mùi 2026", generic)         # lệch năm


def test_clustering_on_real_anonymised_titles():
    fs = [t for t in TITLES["fs"] if "2027" in t]
    assert len(fs) >= 10
    groups = topics.cluster(fs, frozenset({"tử vi", "vi tuổi", "nam mạng", "nữ mạng"}))
    by_entity: dict = {}
    for members in groups:
        kinds = {tuple(sorted(topics.entities(fs[i]))) for i in members}
        assert len(kinds) == 1, [fs[i] for i in members]                    # một cụm không trộn hai can chi
        by_entity.setdefault(kinds.pop(), []).append(members)
    paired = [key for key, value in by_entity.items() if key and len(value) == 1 and len(value[0]) == 2]
    assert len(paired) >= 5                                                 # bản Nam mạng + Nữ mạng của cùng tuổi về chung một đề
    bud = TITLES["bud"]
    assert sum(len(g) for g in topics.cluster(bud, frozenset())) == len(bud)
    assert topics.cluster([], frozenset()) == []


def test_exclusive_keys_never_share_a_cluster():
    texts = ["Mùng 1 tháng Chạp âm lịch 2027", "Rằm tháng Chạp âm lịch 2027", "rằm tháng chạp âm lịch 2027 cúng gì"]
    assert topics.cluster(texts, frozenset()) == [[0], [1, 2]]               # mùng 1 và rằm là hai thực thể: không cần khoá cũng tách
    assert topics.cluster(texts, frozenset(), ["e1", "e2", None]) == [[0], [1, 2]]      # "…cúng gì" về đúng cụm Rằm, không về Mùng 1
    same_text = ["Lễ hội đền Trần 2027", "Lễ hội đền Trần 2027"]
    assert topics.cluster(same_text, frozenset()) == [[0, 1]] and topics.cluster(same_text, frozenset(), ["a", "b"]) == [[0], [1]]


def test_fence_dimensions():
    fence = topics.fence("Tử vi tuổi Đinh Mùi 1967 năm 2027: mùng 1 và Rằm tháng Giêng")
    assert fence["chi"] == {"đinh mùi"} and fence["year"] == {"2027"} and fence["day"] == {"mùng 1", "rằm"}     # 1967 là năm sinh
    assert topics.fence("phong thủy nhà ở")["year"] == frozenset() and topics.fence("Mồng 05 tháng 5")["day"] == {"mùng 5"}
    assert topics.fence("x", lock="e1")["lock"] == {"e1"}
    conflict = lambda a, b: topics.fences_conflict(topics.fence(a), topics.fence(b))      # noqa: E731
    assert conflict("tử vi tuổi tý 2027", "tử vi tuổi sửu 2027") and conflict("mùng 1 tháng chạp", "rằm tháng chạp")
    assert conflict("tử vi 2026", "tử vi 2027") and not conflict("tử vi 2027", "tử vi tuổi mùi") and not conflict("sinh năm 1967", "sinh năm 1979")


def test_same_topic_needs_more_than_the_can_chi_itself():
    generic = frozenset()
    assert topics.same_topic("tử vi đinh mùi 2027", "Tử Vi Tuổi Đinh Mùi 1967 Nam Mạng 2027: Năm Tuổi Cần Biết", generic)
    assert topics.same_topic("tử vi tuổi mùi 2027", "Tử vi tuổi Mùi 2027: vận trình tài lộc và gia đạo cả năm", generic)
    assert not topics.same_topic("tử vi đinh mùi 2027", "xây nhà đinh mùi 2027", generic)
    assert not topics.same_topic("tử vi tuổi đinh mùi 2027", "xem hướng nhà tuổi đinh mùi 2027", generic)     # chỉ chung "tuổi đinh", "đinh mùi"
    # Cùng năm sinh 1967 nhưng khác năm mục tiêu: hai đề khác nhau.
    assert not topics.same_topic("Tử vi tuổi Đinh Mùi 1967 năm 2026", "Tử vi tuổi Đinh Mùi 1967 năm 2027", generic)
    assert topics.same_topic("Tử vi tuổi Đinh Mùi 1967 năm 2027", "Tử vi Đinh Mùi 1967 nữ mạng năm 2027", generic)


def test_entity_fence_blocks_bridge_merges():
    texts = ["hướng nhà tuổi thìn 2027", "hướng nhà năm 2027", "hướng nhà tuổi ngọ 2027", "hướng nhà tuổi thìn năm 2027 nữ mạng"]
    groups = topics.cluster(texts, frozenset())
    where = {i: n for n, members in enumerate(groups) for i in members}
    assert where[0] != where[2] and where[0] == where[3]                    # mục giữa không mang thực thể không bắc cầu thìn với ngọ
    years = ["sao hạn 2026 tuổi dần", "sao hạn tuổi dần", "sao hạn 2027 tuổi dần"]
    where = {i: n for n, members in enumerate(topics.cluster(years, frozenset())) for i in members}
    assert where[0] != where[2]


def test_niche_regex_hit_rate_on_real_titles():
    configs = config.load_all()
    rate = {kenh: sum(configs[kenh].niche_match(t) for t in TITLES[kenh]) / len(TITLES[kenh]) for kenh in ("fs", "bud", "vsd")}
    assert rate["fs"] >= 0.8 and rate["bud"] >= 0.8 and rate["vsd"] >= 0.75, rate
    vsd, cl = configs["vsd"], configs["cl"]
    assert vsd.niche_match("nhà trần đánh quân nguyên mông") and not vsd.niche_match("nhà trần thạch cao")       # gợi ý nhiễu thật 04/12
    assert not vsd.niche_match("nhà trần nhựa nano") and not cl.niche_match("minecraft ngoài đời thật")
    assert cl.niche_match("Trùm ma tuý ngoài đời thật") and configs["ck"].niche_match("Giá USD hôm nay")


# ---------------- chống trùng ----------------
def own_channel(conn, kenh="fs", cid="UCown00000000000000000001"):
    conn.execute("INSERT INTO channel (kenh, channel_id, updated_at) VALUES (?, ?, ?)", (kenh, cid, iso(NOW)))
    return cid


def own_video(conn, cid, video_id, title, privacy="public", views=None):
    conn.execute("INSERT INTO video (video_id, channel_id, title, duration_seconds, privacy_status) VALUES (?, ?, ?, 600, ?)",
                 (video_id, cid, title, privacy))
    if views is not None:
        conn.execute("INSERT INTO own_video_snapshot (video_id, captured_at, channel_id, views, privacy_status, source) "
                     "VALUES (?, ?, ?, ?, ?, 't')", (video_id, iso(NOW), cid, views, privacy))


def test_novelty_table(conn, tmp_path):
    cfg = config.load("fs")
    cid = own_channel(conn)
    own_video(conn, cid, "hit00000001", "Tử vi tuổi Kỷ Mùi 1979 năm 2027: năm tuổi nên làm gì", views=25000)       # >= 10.000: bài trúng
    own_video(conn, cid, "avg00000001", "Rằm tháng Mười Một 2026 cúng gì cho đúng", views=800)
    own_video(conn, cid, "sch00000001", "Mùng 1 tháng Chạp 2027: việc nên làm đầu tháng", privacy="private")
    env = {"INTEL_HOME": str(tmp_path / "home")}
    (tmp_path / "home").mkdir()
    (tmp_path / "home" / "manifest.jsonl").write_text(
        json.dumps({"kenh": "FS", "title": "Tử vi tuổi Tân Mùi 1991 năm 2027 nam mạng"}, ensure_ascii=False) + "\nkhông phải json\n", encoding="utf-8")
    corpus = novelty.build(conn, cfg, NOW, env)
    assert novelty.assess(corpus, "phong thủy bàn làm việc 2027").status == "moi"
    win = novelty.assess(corpus, "tử vi tuổi kỷ mùi 2027")
    assert (win.status, win.factor, win.public_links, win.hidden) == ("nhan_khuon", 0.6, ("https://youtu.be/hit00000001",), 0)
    done = novelty.assess(corpus, "Rằm tháng Mười Một âm lịch 2026")
    assert (done.status, done.factor, done.public_links) == ("da_co", 0.0, ("https://youtu.be/avg00000001",))
    private = novelty.assess(corpus, "Mùng 1 tháng Chạp âm lịch 2027")
    assert (private.status, private.public_links, private.hidden) == ("da_co", (), 1)                   # không lộ link video hẹn giờ
    plan = novelty.assess(corpus, "tử vi tuổi tân mùi 2027")
    assert (plan.status, plan.public_links, plan.hidden) == ("da_co", (), 1)                            # trùng plan chưa đăng
    conn.execute("INSERT INTO topic (topic_id, kenh, key, label, first_seen_at, last_seen_at) VALUES ('t1', 'fs', 'k1', 'hướng bếp tuổi Mão', ?, ?)",
                 (iso(NOW), iso(NOW)))
    conn.execute("INSERT INTO topic (topic_id, kenh, key, label, first_seen_at, last_seen_at) VALUES ('t2', 'fs', 'k2', 'đặt tên con năm 2027', ?, ?)",
                 (iso(NOW), iso(NOW)))
    conn.execute("INSERT INTO decision (ngay, kenh, topic_id, quyet, imported_at) VALUES ('2026-12-01', 'fs', 't1', 'loai', ?)", (iso(NOW),))
    conn.execute("INSERT INTO decision (ngay, kenh, topic_id, quyet, imported_at) VALUES ('2026-10-01', 'fs', 't2', 'loai', ?)", (iso(NOW),))
    conn.execute("INSERT INTO decision (ngay, kenh, topic_id, quyet, imported_at) VALUES ('2026-12-02', 'fs', 't2', 'lay', ?)", (iso(NOW),))
    corpus = novelty.build(conn, cfg, NOW, env)
    assert novelty.assess(corpus, "hướng bếp tuổi Mão", "t1").status == "da_loai"                       # Lead loại <= 30 ngày: ẩn
    assert novelty.assess(corpus, "đặt tên con năm 2027", "t2").status == "da_lay"                      # loại quá 30 ngày hết hiệu lực; đã lấy
    assert novelty.build(conn, config.load("bud"), NOW, env).entries == []                             # corpus theo từng kênh


def test_import_titles_feeds_the_corpus_and_stays_private(conn):
    with pytest.raises(ValueError, match="channel_id"):
        novelty.import_titles(conn, "vsd", [{"id": "a", "title": "x"}], NOW)
    videos = [{"id": "vid00000001", "title": "Vì sao nhà Trần ba lần thắng quân Nguyên"}, {"id": "", "title": "bỏ"}, "rác"]
    assert novelty.import_titles(conn, "vsd", videos, NOW, "UCown00000000000000000009") == 1
    assert novelty.import_titles(conn, "vsd", videos, NOW) == 1             # lần sau không cần channel-id, không nhân đôi
    assert conn.execute("SELECT COUNT(*), MAX(privacy_status) FROM video").fetchone()[:] == (1, None)
    verdict = novelty.assess(novelty.build(conn, config.load("vsd"), NOW, {}), "nhà trần ba lần thắng quân nguyên mông")
    assert (verdict.status, verdict.public_links, verdict.hidden) == ("da_co", (), 1)


# ---------------- điểm + báo cáo ----------------
def test_score_is_the_documented_formula(report):
    configs = config.load_all()
    checked = 0
    for kenh, channel in report["public"]["channels"].items():
        weights = configs[kenh].weights
        for cand in channel["candidates"] + channel["already_on_channel"]:
            assert set(cand["components"]) == set(config.SIGNALS) and all(0 <= v <= 1 for v in cand["components"].values())
            weighted = sum(weights[k] * cand["components"][k] for k in config.SIGNALS)
            factor = 0.5 if "đã đông, không ai thắng" in cand["flags"] else 1.0
            assert cand["score"] == pytest.approx(100 * cand["fit"] * cand["novelty"] * factor * weighted, abs=0.02), cand["label"]
            assert cand["fit"] in (0.5, 1.0) and cand["novelty"] in (0.0, 0.6, 1.0) and 1 <= len(cand["evidence"]) <= 3 or cand["novelty"] == 0
            checked += 1
    assert checked > 40
    assert sum(configs["fs"].weights.values()) == pytest.approx(1.0)


def test_fs_report_follows_house_rules(report, tmp_path):
    fs = report["public"]["channels"]["fs"]
    text = json.dumps(fs, ensure_ascii=False).lower() + report["latest"]["fs"].lower()
    for animal in ANIMALS:
        assert f"tuổi {animal}" not in text and f"năm con {animal}" not in text, animal
    # Fixture có video đối thủ "Tuổi Lợn năm 2027: …": mọi đề của FS (kể cả đề điểm thấp không lên báo cáo) phải mang tên chi.
    conn = store.open_db(tmp_path / "intel.sqlite", NOW)
    ctx = fixtures.context(FIX, conn, tmp_path / "raw")
    radar.run(ctx)
    assert conn.execute("SELECT COUNT(*) FROM ext_video WHERE title LIKE 'Tuổi Lợn năm 2027%'").fetchone()[0] == 1     # dữ liệu thô giữ nguyên
    labels = [row[0] for row in conn.execute("SELECT label FROM topic WHERE kenh = 'fs'")]
    conn.close()
    assert any(label.startswith("Tuổi Hợi năm 2027") for label in labels)
    assert not any(f"tuổi {animal}" in label.lower() for label in labels for animal in ANIMALS)
    top = fs["candidates"][0]
    assert top["label"] == "tử vi tuổi đinh mùi 2027" and top["confidence"] == "vừa" and top["format_hint"] == "Short bảng"
    assert [e["kind"] for e in top["evidence"]] == ["V", "S"] and top["evidence"][0]["r"] > 5
    clone = next(c for c in fs["candidates"] if "nhân khuôn" in c["flags"])
    assert clone["novelty"] == 0.6 and "kỷ mùi" in clone["label"] and clone["own_links"]        # trùng bài đã TRÚNG của kênh
    assert any("Rằm tháng Mười Một" in c["label"] and c["own_links"] for c in fs["already_on_channel"])


def test_public_tier_never_shows_unpublished_content(report):
    secret = "việc nên làm đầu tháng"                                        # tiêu đề video hẹn giờ trong fixture
    public_text = report["markdown"] + json.dumps(report["public"], ensure_ascii=False) + "".join(report["latest"].values())
    assert secret not in public_text
    fs_public = json.dumps(report["public"]["channels"]["fs"], ensure_ascii=False) + report["latest"]["fs"]
    assert "Mùng 1 tháng Chạp" not in fs_public                             # đề trùng nội dung chưa công khai của FS bị rút hẳn
    assert any("Mùng 1 tháng Chạp" in c["label"] for c in report["public"]["channels"]["bud"]["candidates"])   # BUD không có video đó
    assert report["public"]["channels"]["fs"]["hidden_duplicates"] == 1
    assert [h["label"] for h in report["private"]["hidden_duplicates"]["fs"]] == ["Mùng 1 tháng Chạp âm lịch 2027"]
    assert "1 đề trùng nội dung chưa công khai của kênh" in report["latest"]["fs"]
    from intel.report import tiers
    with pytest.raises(tiers.TierError):
        tiers.assert_public({"channels": {"fs": {"candidates": [{"scheduled_at": "x"}]}}})


def test_blocked_items_are_listed_with_reason_not_ranked(report):
    cl = report["public"]["channels"]["cl"]
    assert cl["blocked"]["count"] >= 4 and "vụ án đang tố tụng ở Việt Nam" in cl["blocked"]["by_group"]
    assert not any("Khởi tố" in c["label"] or "Bắt khẩn cấp" in c["label"] for c in cl["candidates"])
    assert "## Đã chặn (deny-list)" in report["markdown"] and "- CL: " in report["markdown"]
    ck = report["public"]["channels"]["ck"]
    assert "mã cổ phiếu" in ck["blocked"]["by_group"] and not any("cổ phiếu" in c["label"].lower() for c in ck["candidates"])


def test_breakouts_and_health_sections(report):
    breakouts = report["public"]["breakouts"]
    assert 6 <= len(breakouts) <= 10 and all(b["r"] > 1 and b["views"] >= 2000 for b in breakouts)
    assert [b["r"] for b in breakouts] == sorted((b["r"] for b in breakouts), reverse=True)
    assert {b["kenh"] for b in breakouts} == {"fs", "bud", "vsd", "cl", "mim", "ck"}
    sources = {s["source"]: s for s in report["public"]["sources"]}
    assert sources["yt_rss"]["status"] == "skipped" and sources["yt_rss"]["note"] == "tos_blocked"
    assert set(sources["yt_api"]) == {"source", "status", "note", "finished_at"}                # không có message/host
    quota_info = report["public"]["quota"]
    # Lượt fixture đầu tiên gồm cả dò đối thủ (8 search) lẫn dò ngách tuần (#856, <= 12 search + videos/channels): < 2.500.
    assert quota_info["estimate_per_day"] <= quota_info["estimate_target"] == 4000 and 0 < quota_info["used_today_pt"] < 2500
    assert 0 < report["public"]["free_tier"]["search_calls"] <= 60


def test_topic_signals_accumulate_across_days(tmp_path):
    conn = store.open_db(tmp_path / "intel.sqlite", NOW)
    ctx = fixtures.context(FIX, conn, tmp_path / "raw")
    radar.run(ctx)
    topic = conn.execute("SELECT topic_id FROM topic WHERE kenh = 'fs' AND label = 'tử vi tuổi đinh mùi 2027'").fetchone()[0]
    first = conn.execute("SELECT COUNT(*) FROM topic_signal WHERE topic_id = ?", (topic,)).fetchone()[0]
    assert first >= 2
    ctx.now = NOW + timedelta(days=1)
    topics.score_all(conn, ctx.configs, ctx.now, env=ctx.env)
    assert conn.execute("SELECT COUNT(*) FROM topic_signal WHERE topic_id = ?", (topic,)).fetchone()[0] > first      # không xoá tín hiệu cũ
    assert conn.execute("SELECT COUNT(DISTINCT score_date) FROM topic_score WHERE topic_id = ?", (topic,)).fetchone()[0] == 2
    assert conn.execute("SELECT COUNT(*) FROM topic WHERE kenh = 'fs' AND label = 'tử vi tuổi đinh mùi 2027'").fetchone()[0] == 1
    conn.close()


def test_one_channel_failing_does_not_break_the_others(tmp_path, monkeypatch):
    conn = store.open_db(tmp_path / "intel.sqlite", NOW)
    ctx = fixtures.context(FIX, conn, tmp_path / "raw")
    real = topics.collect_items
    monkeypatch.setattr(topics, "collect_items", lambda c, cfg, now: (_ for _ in ()).throw(RuntimeError("chi-tiet-loi-noi-bo")) if cfg.kenh == "bud" else real(c, cfg, now))
    result = radar.run(ctx)
    assert result["public"]["channels"]["bud"]["error"] is True and result["public"]["channels"]["bud"]["candidates"] == []
    assert result["public"]["channels"]["fs"]["candidates"] and "Chấm điểm kênh này lỗi" in result["latest"]["bud"]
    assert "chi-tiet-loi-noi-bo" not in result["markdown"] + json.dumps(result["public"])
    conn.close()


def test_report_is_capped_at_300_lines(report, monkeypatch, tmp_path):
    assert len(report["markdown"].splitlines()) <= daily.MAX_LINES == 300
    assert report["markdown"].startswith("# Intel 04/12/2026\n")
    monkeypatch.setattr(daily, "MAX_LINES", 40)                             # ép nhánh cắt chạy thật
    cut = radar.run_fixtures(FIX, tmp_path)["markdown"].splitlines()
    assert len(cut) == 40 and cut[-1].startswith("(đã cắt bớt") and cut[0] == "# Intel 04/12/2026"


# ---------------- vòng sửa sau review (hồi quy) ----------------
def test_novelty_keeps_topic_bigrams_and_uses_the_entity_fence(conn):
    cfg = config.load("fs")
    assert "tử vi tuổi mùi 2027" in cfg.seeds                               # seed mang chính cụm chủ đề
    cid = own_channel(conn)
    own_video(conn, cid, "mui00000001", "Tử vi tuổi Mùi 2027: vận trình tài lộc và gia đạo cả năm")
    own_video(conn, cid, "m1c00000001", "Mùng 1 tháng Chạp 2027 nên làm gì")
    own_video(conn, cid, "dm000000001", "Tử Vi Tuổi Đinh Mùi 1967 Nam Mạng 2027: Năm Tuổi Cần Biết")
    own_video(conn, cid, "lon00000001", "Tử vi tuổi Lợn 2027: tổng quan cả năm")
    own_video(conn, cid, "y2600000001", "Tử vi tuổi Canh Thân 1980 năm 2026")
    corpus = novelty.build(conn, cfg, NOW, {})
    assert not {"tuổi mùi", "tuổi tý", "đinh mùi"} & corpus.generic         # cụm chủ đề trong seed không còn bị coi là khuôn
    assert "tử vi" in corpus.generic                                        # khuôn thật (4/5 tiêu đề) thì vẫn là khuôn, tính theo tần suất
    status = lambda label: novelty.assess(corpus, label)                    # noqa: E731
    assert status("tử vi tuổi mùi 2027").public_links == ("https://youtu.be/mui00000001",)       # trước: 'moi' vì seed xoá hết cụm
    assert status("tử vi tuổi tý 2027").status == "moi" and status("tử vi tuổi sửu 2027").status == "moi"     # trước: Jaccard 0,67 chặn oan
    assert status("tử vi kỷ mùi 2027").status == "moi"                      # khác can chi với bài Đinh Mùi, khác với bài "tuổi Mùi" chung
    assert status("tử vi đinh mùi 2027").public_links == ("https://youtu.be/dm000000001",)       # trước: lọt (chỉ chung 1 cụm)
    assert status("Rằm tháng Chạp âm lịch 2027").status == "moi"            # bài Mùng 1 không chặn Rằm cùng tháng
    assert status("Mùng 1 tháng Chạp âm lịch 2027").public_links == ("https://youtu.be/m1c00000001",)
    assert status("tử vi tuổi hợi 2027").public_links == ("https://youtu.be/lon00000001",)       # tiêu đề cũ ghi "tuổi Lợn": chuẩn hoá rồi mới so
    assert status("tử vi tuổi canh thân 2027").status == "moi"              # bài cũ là cho năm 2026
    assert novelty.generic_bigrams(["phật dạy buông bỏ"] * 200) == {"phật dạy", "dạy buông", "buông bỏ"}
    assert novelty.generic_bigrams(["lịch sử nhà Trần", "lịch sử nhà Lê"]) == frozenset()         # dưới 3 lần: chưa đủ gọi là khuôn


def suggest_row(conn, phrase, seed, rank, when, kenh="fs"):
    conn.execute("INSERT INTO suggest_obs (kenh, seed, phrase, rank, observed_at) VALUES (?, ?, ?, ?, ?)", (kenh, seed, phrase, rank, iso(when)))


def test_suggest_rank_is_best_at_latest_observation_and_order_independent(tmp_path):
    cfg, results = config.load("fs"), []
    rows = [("hướng bếp tuổi mão", "xem tuổi", 10, NOW), ("hướng bếp tuổi mão", "tử vi", 3, NOW),
            ("hướng bếp tuổi mão", "phong thủy", 1, NOW - timedelta(days=1))]
    for order in (rows, rows[::-1]):
        conn = store.open_db(tmp_path / f"s{len(results)}.sqlite", NOW)
        for row in order:
            suggest_row(conn, *row)
        results.append(topics._suggest_items(conn, cfg, NOW)[0].data)
        conn.close()
    assert results[0] == results[1]
    assert (results[0]["rank"], results[0]["seed"], results[0]["n_seeds"], results[0]["days"]) == (3, "tử vi", 3, 2)     # trước: hạng 10 của seed xếp sau


def test_suggest_new_flag_survives_a_later_seed_and_ignores_the_future(conn):
    cfg = config.load("fs")
    suggest_row(conn, "nền cũ", "tử vi", 1, NOW - timedelta(days=5))                    # lần quét đầu của seed "tử vi"
    suggest_row(conn, "cụm vừa nổi", "tử vi", 2, NOW - timedelta(days=2))               # xuất hiện sau đó: mới
    suggest_row(conn, "cụm vừa nổi", "xem tuổi", 4, NOW - timedelta(days=1))            # seed thêm về sau cũng trả cụm này
    suggest_row(conn, "nền seed mới", "xem tuổi", 1, NOW - timedelta(days=1))
    suggest_row(conn, "cụm tương lai", "tử vi", 1, NOW + timedelta(days=1))
    items = {item.text: item.data for item in topics._suggest_items(conn, cfg, NOW)}
    assert items["cụm vừa nổi"]["new"] is True                              # trước: all(...) biến thành False vì seed "xem tuổi" quét sau
    assert items["nền cũ"]["new"] is False and items["nền seed mới"]["new"] is False and "cụm tương lai" not in items
    assert items == {item.text: item.data for item in topics._suggest_items(conn, cfg, NOW)}


def test_acceleration_uses_real_per_video_rates(conn):
    born = NOW - timedelta(days=6)
    # Video chạy đều 100 view/giờ, chụp mỗi 6 giờ lệch pha 2,5 giờ so với giờ chấm, và LỠ một lượt chụp (một đoạn 12 giờ).
    hours = [h for h in range(60, 146, 6) if h != 126]                      # lượt lỡ nằm lệch về cuối cửa sổ
    add_video(conn, "steady", born=born, shots=[(h - 0.5, int(100 * (h - 0.5))) for h in hours])
    score, slope = topics.signal_a(conn, ["steady"], NOW)
    assert slope == pytest.approx(0.0, abs=1e-6) and score == 0.0           # trước: ô sau lượt lỡ gộp 12 giờ view chia 6 -> tăng tốc giả
    # Video thứ hai mới được thấy giữa cửa sổ với 50.000 view tích luỹ rồi đứng yên: không được tạo đỉnh.
    add_video(conn, "late", born=born, shots=[(100, 50000), (106, 50000), (112, 50000), (118, 50000), (124, 50000), (130, 50000), (136, 50000), (142, 50000)])
    score2, slope2 = topics.signal_a(conn, ["steady", "late"], NOW)
    assert slope2 == pytest.approx(0.0, abs=1e-6) and score2 == 0.0         # trước: 50.000 view đổ vào một ô 6 giờ


def test_top_breakouts_applies_the_floor_per_age(conn):
    configs = {"fs": config.load("fs")}
    conn.execute("INSERT INTO competitor (kenh, channel_id, name, origin, first_seen_at) VALUES ('fs', 'UCcompetitor0000000000001', 'Đối thủ', 'fixed', ?)", (iso(NOW),))
    add_video(conn, "twoages", born=NOW - timedelta(hours=60), title="Tử vi tuổi Mùi 2027")
    add_video(conn, "tiny", born=NOW - timedelta(hours=60), title="Tử vi tuổi Tý 2027")
    entry = lambda at, r: {"at": at, "r": r, "best_r": max(r.values()), "best_age": max(r, key=r.get), "best_views": at[max(r, key=r.get)]}   # noqa: E731
    ratios = {"twoages": entry({24.0: 1500.0, 72.0: 4500.0}, {24.0: 5.0, 72.0: 4.5}),          # r cao nhất nằm ở tuổi dưới sàn 2.000
              "tiny": entry({24.0: 900.0}, {24.0: 9.0})}
    assert topics.top_breakouts(conn, configs, NOW, ratios=ratios) == [
        {"video_id": "twoages", "kenh": "fs", "channel": "Đối thủ", "title": "Tử vi tuổi Mùi 2027", "r": 4.5, "age_h": 72, "views": 4500}]


def test_wikipedia_links_survive_markdown():
    url = topics.wiki_url("vi.wikipedia", "Nhà Lý (Việt Nam)")
    assert url == "https://vi.wikipedia.org/wiki/Nh%C3%A0_L%C3%BD_%28Vi%E1%BB%87t_Nam%29" and "(" not in url and ")" not in url
    line = daily._evidence({"kind": "W", "article": "Nhà Lý (Việt Nam)", "url": url, "ratio": 2.0, "views": 100})
    assert line.count("](") == 1 and line.endswith("(100 lượt)")


def competitor_cluster(conn, kenh, count, title, ratio):
    conn.execute("INSERT OR IGNORE INTO competitor (kenh, channel_id, name, origin, first_seen_at) VALUES (?, 'UCcompetitor0000000000001', 'Đối thủ', 'fixed', ?)",
                 (kenh, iso(NOW)))
    ratios = {}
    for index in range(count):
        add_video(conn, f"sat{index:02d}", born=NOW - timedelta(days=2 + index), title=f"{title} kênh {'abcdefgh'[index]}")   # "phần N" là dấu truyện nối tiếp (#897)
        ratios[f"sat{index:02d}"] = {"at": {24.0: 3000.0}, "r": {24.0: ratio}, "best_r": ratio, "best_age": 24.0, "best_views": 3000.0, "views": 3000}
    return ratios


@pytest.mark.parametrize("count, saturated", [(8, True), (7, False)])
def test_saturation_halves_the_score(conn, count, saturated):
    cfg = config.load("fs")
    ratios = competitor_cluster(conn, "fs", count, "Tử vi tuổi Đinh Mùi 1967 năm 2027", 0.6)       # đông mà trung vị r < 1
    suggest_row(conn, "nền", "tử vi 2027", 1, NOW - timedelta(days=3))
    suggest_row(conn, "tử vi đinh mùi 2027", "tử vi 2027", 2, NOW - timedelta(days=1))
    result = topics.score_channel(conn, cfg, NOW, ratios=ratios, env={}, persist=False)
    cand = next(c for c in result.candidates if "đinh mùi" in c.label)
    assert cand.items == count + 1 and cand.components["V"] == 0 and cand.components["S"] > 0
    assert ("đã đông, không ai thắng" in cand.flags) is saturated
    full = 100 * cfg.weights["S"] * cand.components["S"]
    assert cand.score == pytest.approx(full * (0.5 if saturated else 1.0), abs=0.02)


def test_past_peak_flag_is_set_in_scoring(conn):
    cfg = config.load("fs")
    conn.execute("INSERT INTO competitor (kenh, channel_id, name, origin, first_seen_at) VALUES ('fs', 'UCcompetitor0000000000001', 'Đối thủ', 'fixed', ?)", (iso(NOW),))
    born = NOW - timedelta(hours=80)
    add_video(conn, "fading", born=born, title="Tử vi tuổi Dậu 2027 nữ mạng", shots=[(8 + 6 * k, int(10000 * (1 - 0.6 ** (k + 1)))) for k in range(12)])
    add_video(conn, "rising", born=born, title="Tử vi tuổi Tuất 2027 nam mạng", shots=[(8 + 6 * k, int(100 * 1.5 ** k)) for k in range(12)])
    result = topics.score_channel(conn, cfg, NOW, ratios={}, env={}, persist=False)
    flags = {c.label: c.flags for c in result.candidates}
    assert "qua đỉnh" in flags["Tử vi tuổi Dậu 2027 nữ mạng"] and "qua đỉnh" not in flags["Tử vi tuổi Tuất 2027 nam mạng"]
    rising = next(c for c in result.candidates if "Tuất" in c.label)
    assert rising.components["A"] > 0 and rising.confidence == "chưa có tín hiệu"         # A không tính là tín hiệu độc lập


def test_news_matching_only_in_summary_gets_half_fit(conn):
    cfg = config.load("mim")
    for item_id, title, summary in (("n1", "Cuộc đua mới của các hãng lớn", "Các hãng dồn tiền cho trí tuệ nhân tạo trong năm tới."),
                                    ("n2", "ChatGPT có thêm chế độ học tập", None), ("n3", "Kết quả bóng đá đêm qua", "Không liên quan")):
        conn.execute("INSERT INTO news_item (item_id, source_id, owner_group, url, title, summary, published_at, first_seen_at) "
                     "VALUES (?, 'thanhnien_cong_nghe', 'Thanh Niên', ?, ?, ?, ?, ?)",
                     (item_id, f"https://example.invalid/{item_id}", title, summary, iso(NOW - timedelta(hours=3)), iso(NOW)))
    result = topics.score_channel(conn, cfg, NOW, ratios={}, env={}, persist=False)
    by_label = {c.label: c for c in result.candidates}
    half, full = by_label["Cuộc đua mới của các hãng lớn"], by_label["ChatGPT có thêm chế độ học tập"]
    assert (half.fit, full.fit) == (0.5, 1.0) and result.dropped_fit == 1
    assert half.score == pytest.approx(full.score / 2, abs=0.01) and full.score == pytest.approx(100 * cfg.weights["N"] * 0.3, abs=0.01)
