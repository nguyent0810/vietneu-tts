"""intel/report/agent.py + intel/score/stats.py: gói thống kê gọn cho agent (#642, ticket 181). Không gọi mạng."""
from __future__ import annotations

import json
import math
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intel import cli, config, radar, store  # noqa: E402
from intel.report import agent, pr, tiers  # noqa: E402
from intel.score import stats  # noqa: E402
from intel.store import iso  # noqa: E402

NOW = datetime(2026, 12, 10, 1, 0, tzinfo=timezone.utc)
FIX = ROOT / "tests" / "fixtures" / "intel"
CID = "UCcompetitor0000000000001"
MUTED = "UCcompetitor0000000000009"
PREFIX = ("Tử vi", "Phong thủy", "Xem ngày", "Hợp tuổi", "Ngũ hành")
VOCAB = ("nhà ở", "cửa chính", "phòng ngủ", "cây cảnh", "màu sắc", "bàn thờ", "ví tiền", "con giáp", "tháng giêng", "đầu năm",
         "cuối tuần", "vợ chồng", "con cái", "sức khoẻ", "công việc", "bàn làm việc", "gương soi", "đá quý", "vòng tay", "bể cá")


@pytest.fixture(scope="module")
def fs():
    return config.load("fs")


def db(tmp_path, name="intel.sqlite"):
    conn = store.open_db(tmp_path / name, NOW)
    conn.execute("INSERT INTO competitor (kenh, channel_id, name, origin, first_seen_at) VALUES ('fs', ?, 'Đối thủ', 'fixed', ?)",
                 (CID, iso(NOW)))
    conn.execute("INSERT INTO competitor (kenh, channel_id, name, origin, status, first_seen_at) "
                 "VALUES ('fs', ?, 'Đã tắt', 'auto', 'muted', ?)", (MUTED, iso(NOW)))
    return conn


def add(conn, ratios, vid, title, r, born, channel=CID, fmt="long", secs=900):
    conn.execute("INSERT INTO ext_video (video_id, channel_id, title, published_at, duration_seconds, format, source, first_seen_at) "
                 "VALUES (?, ?, ?, ?, ?, ?, 'yt_api', ?)", (vid, channel, title, iso(born), secs, fmt, iso(born)))
    ratios[vid] = {"r": {72.0: r}, "at": {72.0: 1000.0}}


def _title(rng):
    return f"{rng.choice(PREFIX)} {rng.choice(VOCAB)} và {rng.choice(VOCAB)} cho người mệnh {rng.choice(('kim', 'mộc', 'thuỷ', 'hoả', 'thổ'))}"


def _born(rng, hour=None):
    day = NOW - timedelta(days=rng.randint(1, 26))
    hour = rng.randint(0, 23) if hour is None else hour
    return day.replace(hour=hour, minute=0) - timedelta(hours=7)            # giờ VN -> UTC


def noise_db(tmp_path, n=200, seed=7):
    rng, ratios = random.Random(seed), {}
    conn = db(tmp_path)
    for i in range(n):
        title = _title(rng)
        if rng.random() < 0.3:
            title += " 2027"
        if rng.random() < 0.25:
            title = "Vì sao " + title + "?"
        add(conn, ratios, f"vid{i:04d}", title, math.exp(rng.gauss(0, 0.6)), _born(rng))
    return conn, ratios


def planted_db(tmp_path, n=200, seed=11):
    """Ba tín hiệu cài sẵn: cụm "hướng bếp", tiêu đề câu hỏi và giờ đăng 18–21h đều thật sự nâng r."""
    rng, ratios = random.Random(seed), {}
    conn = db(tmp_path)
    for i in range(n):
        title, lift, hour = _title(rng), 0.0, None
        if i % 8 == 0:                                   # 25 video có cụm đề mạnh
            title = f"Phong thủy hướng bếp {rng.choice(VOCAB)}"
            lift += 1.6
        if i % 5 == 1:                                   # 40 video dạng câu hỏi
            title = "Vì sao " + title + "?"
            lift += 1.0
        if i % 4 == 2:                                   # 50 video đăng 19h VN
            hour, lift = 19, lift + 0.9
        add(conn, ratios, f"vid{i:04d}", title, math.exp(rng.gauss(0, 0.4) + lift), _born(rng, hour))
    # Đối thủ đã mute có cụm "đá thạch anh" r rất cao: không được lọt vào gói.
    for i in range(20):
        add(conn, ratios, f"mut{i:04d}", f"Phong thủy đá thạch anh tím {i}", 50.0, _born(rng), channel=MUTED)
    return conn, ratios


# ---------------- thống kê ----------------
def test_fisher_matches_hand_computed_hypergeometric():
    # N=10, 4 có đặc trưng, rút 3: P(X>=2) = [C(4,2)C(6,1) + C(4,3)] / C(10,3) = (36 + 4)/120
    assert stats.fisher_greater(2, 4, 3, 10) == pytest.approx(40 / 120)
    assert stats.fisher_greater(0, 4, 3, 10) == 1.0 and stats.fisher_greater(4, 4, 3, 10) == 0.0


def test_bh_and_wilson_and_mann_whitney():
    assert stats.bh([0.01, 0.04, 0.03, 0.5]) == pytest.approx([0.04, 0.04 * 4 / 3, 0.04 * 4 / 3, 0.5])
    lo, hi = stats.wilson(5, 10, 0.90)
    assert lo == pytest.approx(0.2693, abs=1e-3) and hi == pytest.approx(0.7307, abs=1e-3)
    assert stats.mann_whitney(list(range(20)), list(range(20))) == 1.0
    assert stats.mann_whitney(list(range(20)), list(range(100, 120))) < 1e-6


def test_title_features_vietnamese():
    f = agent.title_features("Vì sao tuổi Mùi 1967 gặp Ngọc Hoàng Thượng Đế năm 2027?", "fs")
    assert {"question", "year", "digit", "anchor", "len_mid"} <= f and "title_case" not in f
    assert "title_case" in agent.title_features("Tử Vi Tuổi Dần Năm 2027 Đại Cát", "fs")
    g = agent.title_features("Ma túy ngoài đời thật | bạn có dám xem? CẢNH BÁO", "cl")
    assert {"real_life", "second_person", "separator", "caps_word", "emotion"} <= g
    assert "listicle" in agent.title_features("5 điều kiêng kỵ đầu năm", "fs")
    assert "anchor" not in agent.title_features("Phong thủy cửa chính hợp mệnh kim", "fs")


def test_ngrams_strip_punctuation_and_stopwords():
    grams = agent.ngrams("Tuổi Lợn năm 2027: hướng bếp, của bạn!", "fs")
    assert "hướng bếp" in grams and "tuổi hợi" in grams and "năm 2027" in grams      # FS đổi tên con vật ra tên chi
    assert not any(g.startswith("của") or g.endswith("bạn") for g in grams)


# ---------------- gói ----------------
def test_planted_signals_are_detected(tmp_path, fs):
    conn, ratios = planted_db(tmp_path)
    pub = agent.build(conn, fs, NOW, ratios=ratios)["public"]
    assert pub["n_videos"] == 200 and pub["n_winners"] == 40
    assert pub["topics"] and pub["topics"][0]["phrase"] in ("hướng bếp", "phong thủy hướng", "phong thủy hướng bếp")
    top = pub["topics"][0]
    assert top["lift"] > 1.5 and top["q"] < 0.1 and top["n"] >= 8 and top["ci"][0] <= top["lift"] <= top["ci"][1]
    for item in pub["topics"] + pub["title_patterns"]:                                     # trần toán học của lift
        assert item["ci"][0] <= item["ci"][1] <= min(200 / 40, 200 / item["n"]) + 0.01
    assert set(top["evidence"]) <= set(ratios) and len(top["evidence"]) <= 3
    assert sum("hướng bếp" in t["phrase"] for t in pub["topics"]) == 1                     # biến thể đã gộp thành một cụm
    assert "question" in {p["feature"] for p in pub["title_patterns"]}
    assert any(f["dimension"] == "hour_vn" and f["group"] == "18–21h" and f["up"] for f in pub["format_timing"])
    assert not any("thạch anh" in t["phrase"] for t in pub["topics"])                       # đối thủ đã mute không tính
    assert 1 <= len(pub["actions"]) <= 3 and all(a["because"] for a in pub["actions"])
    assert pub["own"] == {"missing": "chờ T3 analytics"}


def test_pure_noise_reports_nothing(tmp_path, fs):
    for seed in (1, 2, 3):
        sub = tmp_path / str(seed)
        sub.mkdir()
        conn, ratios = noise_db(sub, seed=seed)
        pub = agent.build(conn, fs, NOW, ratios=ratios)["public"]
        assert pub["n_videos"] == 200
        assert (pub["topics"], pub["title_patterns"], pub["format_timing"], pub["actions"]) == ([], [], [], []), seed
        conn.close()


def test_small_sample_is_missing_not_guessed(tmp_path, fs):
    conn, ratios = planted_db(tmp_path, n=29)
    pub = agent.build(conn, fs, NOW, ratios=ratios)["public"]
    assert pub["n_videos"] == 29 and not pub["topics"] and not pub["title_patterns"] and not pub["format_timing"]
    assert any(m.startswith("thong_ke: cần ≥ 30") for m in pub["missing"])
    empty = store.open_db(tmp_path / "empty.sqlite", NOW)
    assert any(m.startswith("doi_thu") for m in agent.build(empty, fs, NOW, ratios={})["public"]["missing"])


def test_size_cap_and_md_lines(tmp_path, fs):
    conn, ratios = planted_db(tmp_path)
    result = agent.build(conn, fs, NOW, ratios=ratios)
    for tier in ("public", "private"):
        assert len(agent.dump(result[tier]).encode("utf-8")) <= 3072
    assert len(agent.markdown(result["public"]).splitlines()) <= 40
    big = json.loads(agent.dump(result["public"]))
    big["missing"] = big["missing"] + ["x" * 400] * 2
    big["topics"] = [dict(big["topics"][0], phrase=f"cụm đề số {i} " + "y" * 60) for i in range(5)]
    assert len(agent.dump(agent.fit(big, 1500)).encode("utf-8")) <= 1500


def test_deterministic(tmp_path, fs):
    outs = []
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
        conn, ratios = planted_db(tmp_path / name)
        written = agent.run(conn, {"fs": fs}, NOW, tmp_path / name / "outbox", ratios=ratios)
        outs.append([written["fs"][key].read_bytes() for key in ("json", "md", "private")])
        conn.close()
    assert outs[0] == outs[1]


def test_public_tier_has_no_private_fields(tmp_path, fs, monkeypatch):
    conn, ratios = planted_db(tmp_path)
    flagged = {}

    def on_channel(title):                             # kênh mình đã làm đề "hướng bếp"
        flagged[title] = True
        return "hướng bếp" in title.lower()
    result = agent.build(conn, fs, NOW, ratios=ratios, on_channel=on_channel)
    pub, priv = result["public"], result["private"]
    tiers.assert_public(pub)
    assert not any("hướng bếp" in t["phrase"] for t in pub["topics"])
    assert any("hướng bếp" in p for p in priv["excluded_on_channel"]) and "excluded_on_channel" not in pub
    assert set(pub) == {"schema_version", "kenh", "as_of", "window_days", "metric", "n_videos", "n_winners", "topics", "title_patterns",
                        "format_timing", "own", "actions", "missing"}
    assert "\"title\":" not in agent.dump(pub)                                                 # chỉ mã video, không tiêu đề
    monkeypatch.setattr(agent, "OWN_STUB", {"ctr_percent": 3.1})
    with pytest.raises(tiers.TierError):
        agent.build(conn, fs, NOW, ratios=ratios)


def test_one_channel_failing_still_writes_others(tmp_path, fs, monkeypatch):
    conn, ratios = planted_db(tmp_path)
    real = agent.build

    def boom(conn_, cfg, now, **kw):
        if cfg.kenh == "bud":
            raise RuntimeError("bí mật máy chủ")
        return real(conn_, cfg, now, **kw)
    monkeypatch.setattr(agent, "build", boom)
    written = agent.run(conn, {"fs": fs, "bud": config.load("bud")}, NOW, tmp_path / "out", ratios=ratios)
    bud = json.loads(written["bud"]["json"].read_text(encoding="utf-8"))
    assert bud["missing"] == ["loi: dựng gói hỏng (RuntimeError)"] and "bí mật" not in written["bud"]["json"].read_text()
    assert "bí mật" in written["bud"]["private"].read_text(encoding="utf-8")
    assert json.loads(written["fs"]["json"].read_text(encoding="utf-8"))["topics"]


def test_radar_writes_agent_pack(tmp_path):
    report = radar.run_fixtures(FIX, tmp_path / "out")
    assert "agent_error" not in report and set(report["agent"]) == set(config.channel_ids())
    for kenh, paths in report["agent"].items():
        pub = json.loads(paths["json"].read_text(encoding="utf-8"))
        assert pub["kenh"] == kenh and len(paths["json"].read_bytes()) <= 3072
        assert any(m.startswith("thong_ke") for m in pub["missing"])                       # fixture nhỏ -> missing
        assert paths["private"].parent == tmp_path / "out" / "private" / "agent"


def test_cli_agent_pack(tmp_path, capsys, monkeypatch):
    conn, ratios = planted_db(tmp_path)
    conn.close()
    monkeypatch.setattr(agent.topics, "breakout_ratios", lambda conn_, now: ratios)
    assert cli.main(["agent-pack", "--home", str(tmp_path / "home"), "--db", str(tmp_path / "intel.sqlite"),
                     "--now", "2026-12-10T01:00:00Z"]) == 0
    pub = json.loads((tmp_path / "home" / "outbox" / "public" / "agent" / "fs.json").read_text(encoding="utf-8"))
    assert pub["topics"] and (tmp_path / "home" / "outbox" / "private" / "agent" / "fs.json").is_file()
    assert cli.main(["agent-pack", "--db", str(tmp_path / "none.sqlite")]) == 2


def test_pr_scan_copies_agent_files_under_docs_intel_agent(tmp_path):
    home = tmp_path / "home"
    agent_dir = home / "outbox" / "public" / "agent"
    agent_dir.mkdir(parents=True)
    (agent_dir / "fs.json").write_text("{}\n")
    (agent_dir / "fs.md").write_text("# fs\n")
    (agent_dir / "Xau-ten.md").write_text("tên sai dạng\n")
    (agent_dir / "fs.txt").write_text("đuôi lạ\n")
    private = home / "outbox" / "private" / "agent"
    private.mkdir(parents=True)
    (private / "bud.json").write_text('{"riengtu": 1}\n')
    (agent_dir / "bud.json").symlink_to(private / "bud.json")
    box = pr.scan_outbox(home)
    assert sorted(dst for _, dst in box.latest) == ["docs/intel/agent/fs.json", "docs/intel/agent/fs.md"]
    assert all(pr.safe_path(dst) for _, dst in box.latest)


# ---------------- r_proxy: view/ngày so trung vị kênh khi r còn thưa ----------------
CID2 = "UCcompetitor0000000000002"


def snap(conn, vid, born, views, at=None):
    conn.execute("INSERT INTO ext_video_snapshot (video_id, captured_at, views, source) VALUES (?, ?, ?, 'yt_api')",
                 (vid, iso(at or NOW - timedelta(hours=1)), views))


def proxy_db(tmp_path, n=200, seed=5, with_r=False):
    """Cùng tín hiệu cài sẵn như planted_db nhưng đo bằng view/ngày. Hai kênh, kênh 2 to gấp 20 lần (r_proxy phải khử)."""
    rng, ratios = random.Random(seed), {}
    conn = db(tmp_path)
    conn.execute("INSERT INTO competitor (kenh, channel_id, name, origin, first_seen_at) VALUES ('fs', ?, 'Đối thủ 2', 'auto', ?)",
                 (CID2, iso(NOW)))
    for i in range(n):
        title, lift = _title(rng), 0.0
        if i % 8 == 0:
            title, lift = f"Phong thủy hướng bếp {rng.choice(VOCAB)}", 1.6
        channel, scale = (CID, 100.0) if i % 2 else (CID2, 2000.0)
        born = NOW - timedelta(days=rng.randint(3, 26), hours=rng.randint(0, 23))
        add(conn, ratios, f"vid{i:04d}", title, 1.0, born, channel=channel)
        days = (NOW - timedelta(hours=1) - born).total_seconds() / 86400
        snap(conn, f"vid{i:04d}", born, int(scale * days * math.exp(rng.gauss(0, 0.4) + lift)))
    for i in range(10):                                  # video non (< 48 giờ): không vào r_proxy
        born = NOW - timedelta(hours=20)
        add(conn, ratios, f"young{i}", f"Phong thủy hướng bếp non {i}", 1.0, born)
        snap(conn, f"young{i}", born, 10_000_000)
    if not with_r:
        ratios = {}
    return conn, ratios


def test_proxy_used_when_r_is_sparse(tmp_path, fs):
    conn, ratios = proxy_db(tmp_path)
    result = agent.build(conn, fs, NOW, ratios=ratios)
    pub = result["public"]
    assert pub["metric"] == "r_proxy" and pub["n_videos"] == 200
    assert pub["topics"] and "hướng bếp" in pub["topics"][0]["phrase"]
    assert not any(v.startswith("young") for t in pub["topics"] for v in t["evidence"])
    md = agent.markdown(pub)
    assert "chỉ số tạm: view/ngày so trung vị kênh" in md and len(md.splitlines()) <= 40
    assert len(agent.dump(pub).encode("utf-8")) <= 3072
    tiers.assert_public(pub)


def test_real_r_used_when_plentiful(tmp_path, fs):
    conn, ratios = planted_db(tmp_path)
    for vid in list(ratios):                             # có cả snapshot, nhưng >= 30 video có r thì vẫn dùng r thật
        snap(conn, vid, None, 5)
    pub = agent.build(conn, fs, NOW, ratios=ratios)["public"]
    assert pub["metric"] == "r" and "chỉ số tạm" not in agent.markdown(pub)
    assert pub["topics"] and "hướng bếp" in pub["topics"][0]["phrase"]


def test_proxy_excludes_channels_with_fewer_than_3_aged_videos(tmp_path):
    conn = db(tmp_path)
    ratios = {}
    for i, (channel, age_h, views) in enumerate([(CID, 72, 300), (CID, 96, 800), (CID, 240, 1000),
                                                  (CID2, 72, 500), (CID2, 120, 900), (CID2, 30, 99999)]):
        born = NOW - timedelta(hours=age_h + 1)
        add(conn, ratios, f"p{i}", "Tử vi tuổi Mùi", 1.0, born, channel=channel)
        snap(conn, f"p{i}", born, views)
    rows = conn.execute("SELECT video_id, channel_id, published_at FROM ext_video ORDER BY video_id").fetchall()
    proxy = agent.proxy_ratios(conn, rows, NOW)
    assert set(proxy) == {"p0", "p1", "p2"}                                   # kênh 2 chỉ có 2 video >= 48 giờ
    per_day = {"p0": 300 / 3, "p1": 800 / 4, "p2": 1000 / 10}
    assert proxy == pytest.approx({k: v / 100.0 for k, v in per_day.items()})  # trung vị kênh 1 = 100 view/ngày


def test_proxy_pack_is_deterministic(tmp_path, fs):
    outs = []
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
        conn, ratios = proxy_db(tmp_path / name)
        written = agent.run(conn, {"fs": fs}, NOW, tmp_path / name / "outbox", ratios=ratios)
        outs.append([written["fs"][key].read_bytes() for key in ("json", "md", "private")])
        conn.close()
    assert outs[0] == outs[1] and b'"metric":"r_proxy"' in outs[0][0]


# ---------------- vòng review agy: CI, proxy theo định dạng, format_timing, fit, ngách, đặc trưng, hook, corpus ----------------
def test_mann_whitney_does_not_underflow_and_rank_shift():
    p = stats.mann_whitney(list(range(200)), list(range(1000, 1200)))
    assert 0.0 < p < 1e-40
    assert stats.rank_shift([5, 6, 7], [1, 2, 3]) == 1 and stats.rank_shift([1, 2], [5, 6]) == -1
    assert stats.rank_shift([1, 2], [2, 1]) == 0


def _vids(n, n_win, n_f, k):
    out = []
    for i in range(n):
        win = i < n_win
        has = (i < k) if win else (n_win <= i < n_win + n_f - k)
        out.append({"video_id": f"v{i:03d}", "r": 10.0 - i / 100, "win": win, "f": {"x"} if has else set()})
    return out


@pytest.mark.parametrize("n_f,k", [(8, 8), (40, 40), (10, 6), (60, 25)])
def test_lift_ci_is_a_proper_interval_under_the_ceiling(n_f, k):
    row = agent.enrichment(_vids(200, 40, n_f, k), "f", 40)[0]
    lo, hi = row["ci"]
    assert 0 < lo <= hi <= min(200 / 40, 200 / n_f) + 1e-9
    assert lo <= (k / n_f) / (40 / 200) <= hi                                              # lift thô nằm trong khoảng


def test_proxy_median_is_per_channel_and_format(tmp_path):
    conn, ratios = db(tmp_path), {}
    for i in range(6):                                      # cùng kênh: 3 short (1.000 view/ngày) + 3 long (10 view/ngày)
        fmt, per_day = ("short", 1000 * (1 + i % 3)) if i < 3 else ("long", 10 * (1 + i % 3))
        born = NOW - timedelta(days=5, hours=1)
        add(conn, ratios, f"q{i}", "Tử vi tuổi Mùi", 1.0, born, fmt=fmt)
        snap(conn, f"q{i}", born, per_day * 5)
    rows = conn.execute("SELECT video_id, channel_id, published_at, format FROM ext_video ORDER BY video_id").fetchall()
    proxy = agent.proxy_ratios(conn, rows, NOW)
    assert proxy == pytest.approx({"q0": 0.5, "q1": 1.0, "q2": 1.5, "q3": 0.5, "q4": 1.0, "q5": 1.5})


def _timed(i, r, fmt="long", secs=900, day=None, hour=9):
    born = (day or NOW - timedelta(days=3 + i % 20)).replace(hour=hour, minute=0) - timedelta(hours=7)
    return {"video_id": f"t{i:03d}", "r": r, "format": fmt, "duration": secs, "published_at": iso(born)}


def test_format_timing_short_beating_long_is_reported_and_actioned():
    rng = random.Random(3)
    videos = [_timed(i, math.exp(rng.gauss(1.0, 0.3)), "short", 40) for i in range(30)]
    videos += [_timed(100 + i, math.exp(rng.gauss(0.0, 0.3)), "long", 900) for i in range(30)]
    found = agent.format_timing(videos)
    fmt = [f for f in found if f["dimension"] == "format"]
    assert len(fmt) == 1 and fmt[0]["group"] == "short" and fmt[0]["up"] and fmt[0]["n"] == 30
    assert "cao hơn" in fmt[0]["finding"] and "long" in fmt[0]["finding"]
    dur = [f for f in found if f["dimension"] == "duration"]                               # 2 nhóm độ dài: một phép kiểm
    assert len(dur) == 1 and dur[0]["group"] == "<1'" and dur[0]["up"]
    acts = agent.actions({"topics": [], "title_patterns": [], "format_timing": found})
    assert any("short" in a["do"] for a in acts)
    # Long thắng thì đối xứng
    flipped = [dict(v, r=1 / v["r"]) for v in videos]
    fmt2 = [f for f in agent.format_timing(flipped) if f["dimension"] == "format"]
    assert len(fmt2) == 1 and fmt2[0]["group"] == "long" and fmt2[0]["up"]


def test_format_timing_weekday_each_vs_rest():
    rng = random.Random(4)
    monday = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)            # thứ Hai
    videos = []
    for i in range(140):
        day = monday + timedelta(days=i % 7) - timedelta(weeks=(i // 7) % 3)
        lift = 1.2 if i % 7 == 0 else 0.0
        videos.append(_timed(i, math.exp(rng.gauss(lift, 0.3)), day=day, hour=10))
    week = [f for f in agent.format_timing(videos) if f["dimension"] == "weekday"]
    assert week and week[0]["group"] == "T2" and week[0]["up"] and "còn lại" in week[0]["finding"]


def test_format_timing_equal_medians_are_not_called_lower():
    videos = [_timed(i, v, "short", 40) for i, v in enumerate([1.0] * 21 + [10.0] * 19)]
    videos += [_timed(100 + i, v, "long", 900) for i, v in enumerate([1.0] * 21 + [0.1] * 19)]
    fmt = [f for f in agent.format_timing(videos) if f["dimension"] == "format"]
    assert len(fmt) == 1 and fmt[0]["group"] == "short" and fmt[0]["up"]
    assert "bằng nhau (1.00)" in fmt[0]["finding"] and "thấp hơn" not in fmt[0]["finding"]


def test_private_keeps_all_findings_and_both_tiers_fit(tmp_path, fs, monkeypatch):
    conn, ratios = planted_db(tmp_path)
    full = agent.build(conn, fs, NOW, ratios=ratios)["private"]
    size = len(agent.dump(full).encode("utf-8"))
    many = [f"đề kênh mình số {i} " + "z" * 80 for i in range(5)]
    monkeypatch.setattr(agent, "topic_clusters", lambda *a, **k: (list(full["topics"]), list(many)))
    for limit, cut in ((size + 2000, False), (size - 150, True)):
        monkeypatch.setattr(agent, "MAX_BYTES", limit)
        monkeypatch.setattr(agent.fit, "__defaults__", (limit,))
        result = agent.build(conn, fs, NOW, ratios=ratios)
        pub, priv = result["public"], result["private"]
        for tier in (pub, priv):
            assert len(agent.dump(tier).encode("utf-8")) <= limit
        assert len(priv["excluded_on_channel"]) == (0 if cut else 5)                 # cắt phần loại trừ trước phát hiện
        for key in ("topics", "title_patterns", "format_timing"):
            assert priv[key] == pub[key]                                              # bản riêng không mất phát hiện nào hơn
        if not cut:
            assert priv["title_patterns"] == full["title_patterns"] and priv["topics"] == full["topics"]
    tiny = agent.fit(json.loads(agent.dump(dict(full, missing=["m" * 500] * 4))), 400)
    assert len(agent.dump(tiny).encode("utf-8")) <= 400


def test_niche_match_uses_normalized_title(tmp_path, fs):
    conn, ratios = db(tmp_path), {}
    add(conn, ratios, "lon1", "Người tuổi Lợn gặp quý nhân", 2.0, NOW - timedelta(days=3))
    videos, counts = agent.population(conn, fs, NOW, ratios)
    assert counts["niche"] == 1 and [v["video_id"] for v in videos] == ["lon1"]


def test_listicle_and_anchor_false_positives():
    assert "listicle" not in agent.title_features("2027 tuổi Mùi gặp vận may", "fs")
    assert "listicle" not in agent.title_features("1967 Đinh Mùi nam mạng", "fs")
    assert "listicle" in agent.title_features("12 con giáp năm 2027", "fs")
    f = agent.title_features("tin nóng CẢNH BÁO NGAY cho người tuổi mùi", "fs")
    assert "anchor" not in f and "caps_word" in f


def test_radar_survives_agent_pack_failure(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("hỏng gói")
    monkeypatch.setattr(radar.agent, "run", boom)
    report = radar.run_fixtures(FIX, tmp_path / "out")
    assert report["agent_error"] == "RuntimeError: hỏng gói" and "agent" not in report
    assert report["paths"]["md"].is_file() and report["paths"]["json"].is_file()


def test_corpus_checker_real_path_excludes_topics_on_our_channel(tmp_path, fs):
    from intel.score import novelty
    conn, ratios = planted_db(tmp_path)
    novelty.import_titles(conn, "fs", [{"id": "own0001", "title": "Phong thủy hướng bếp cho nhà nhỏ", "privacy_status": "public"}],
                          NOW, "UCown00000000000000000001")
    env = {"INTEL_HOME": str(tmp_path / "home")}
    on_channel, note = agent.corpus_checker(conn, fs, NOW, env)
    assert note is None and on_channel("Phong thủy hướng bếp bàn thờ") and not on_channel("Vì sao màu sắc hợp mệnh kim?")
    written = agent.run(conn, {"fs": fs}, NOW, tmp_path / "out", env=env, ratios=ratios)
    pub = json.loads(written["fs"]["json"].read_text(encoding="utf-8"))
    priv = json.loads(written["fs"]["private"].read_text(encoding="utf-8"))
    assert not any("hướng bếp" in t["phrase"] for t in pub["topics"])
    assert any("hướng bếp" in p for p in priv["excluded_on_channel"])
    assert not any(m.startswith("corpus") for m in pub["missing"])
    empty = store.open_db(tmp_path / "e.sqlite", NOW)
    assert agent.corpus_checker(empty, fs, NOW, env)[1].startswith("corpus: kênh mình chưa có")
