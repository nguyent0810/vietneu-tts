"""intel/report/picks.py (PO duyệt 31/12/2026): chọn đề bản tin sáng bằng code. Mỗi bài khoá một lỗi thật của bản tin 25–31/12."""
from __future__ import annotations

import subprocess
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intel import cli, config, decisions, store  # noqa: E402
from intel.report import brief, picks  # noqa: E402
from intel.score import novelty  # noqa: E402

DAY = date(2026, 12, 31)
NOW = datetime(2026, 12, 31, 0, 30, tzinfo=timezone.utc)


def video(vid: str, title: str, views: int = 50_000, r: float = 10.0, age: int = 72) -> dict:
    return {"kind": "V", "url": f"https://youtu.be/{vid * 11}", "title": title, "views": views, "r": r, "age_h": age}


def cand(label: str, *evidence: dict, topic_id: str = "0123456789ab", items: int = 5, own=()) -> dict:
    return {"topic_id": topic_id, "label": label, "score": 40.0, "items": items, "own_links": list(own), "evidence": list(evidence)}


def report(kenh: str, *cands: dict, breakouts=(), rising=()) -> dict:
    return {"channels": {kenh: {"candidates": list(cands), "rising": [{"phrase": p} for p in rising]}}, "breakouts": list(breakouts)}


def pick(kenh: str, data: dict, history=(), decided=frozenset()) -> picks.Digest:
    return picks.digest(data, config.load(kenh), DAY, list(history), decided)


def titles(entries) -> list[str]:
    return [entry.title for entry in entries]


def test_strong_video_is_not_buried_under_a_wrong_label():
    data = report("fs", cand("tử vi tuổi giáp dần 2027",
                             video("a", "Năm 2027, 4 Con Giáp Này Không Cần Nhờ Người Xông Nhà", 56_008, 17.83),
                             {"kind": "S", "phrase": "tử vi giáp dần 2027", "rank": 3}))
    found = pick("fs", data)
    assert titles(found.fresh) == ["Năm 2027, 4 Con Giáp Này Không Cần Nhờ Người Xông Nhà"]
    assert found.fresh[0].phrase == ""                       # nhãn sai thì không mượn cụm người xem gõ của nhãn


def test_birth_year_topics_collapse_into_one_lane_with_the_channel_rule():
    data = report("fs", *[cand(f"tử vi tuổi {n} 2027", video(v, f"Tử Vi Tuổi {n} Năm 2027"), topic_id=v * 12)
                          for v, n in (("a", "Quý Sửu 1973"), ("b", "Bính Ngọ 1966"), ("c", "Tuất 1958"))])
    found = pick("fs", data)
    assert found.fresh == [] and [lane.ten for lane in found.lanes] == ["một năm sinh, một tuổi"]
    assert len(found.lanes[0].entries) == 3 and "không làm Short từng tuổi" in found.lanes[0].cach_dung


def test_the_year_name_is_not_a_birth_year():
    data = report("fs", cand("x", video("a", "Năm Đinh Mùi 2027: 5 Việc Nên Làm Đầu Năm")))
    assert titles(pick("fs", data).fresh) == ["Năm Đinh Mùi 2027: 5 Việc Nên Làm Đầu Năm"]


def test_seen_yesterday_is_one_line_unless_views_doubled():
    old = report("bud", cand("nhân quả", video("a", "Chuyện nhân quả có thật", 10_000), video("b", "Nghe rồi buông bỏ", 10_000)))
    data = report("bud", cand("nhân quả", video("a", "Chuyện nhân quả có thật", 12_000), video("b", "Nghe rồi buông bỏ", 20_000)))
    found = pick("bud", data, [old, old])
    assert titles(found.still) == ["Chuyện nhân quả có thật"] and found.still[0].seen_days == 2
    assert titles(found.fresh) == ["Nghe rồi buông bỏ"] and found.fresh[0].grew


def test_weak_videos_are_counted_not_printed():
    found = pick("vsd", report("vsd", cand("x", video("a", "Vì sao Gia Long chọn Huế", r=1.5))))
    assert found.fresh == [] and found.weak == 1


def test_names_generic_phrases_and_channel_skips_are_not_topics():
    data = report("vsd", cand("lịch sử việt nam ez sử", {"kind": "S", "phrase": "lịch sử việt nam ez sử"}),
                  cand("Lịch sử Việt Nam", {"kind": "S", "phrase": "yêu lịch sử việt nam"}),
                  cand("x", {"kind": "S", "phrase": "lịch sử việt nam lớp 12"}), cand("y", {"kind": "S", "phrase": "vì sao người việt ăn trầu"}))
    assert pick("vsd", data).phrases == ["vì sao người việt ăn trầu"]
    lecture = report("bud", cand("x", video("a", "GIẢNG KINH VÔ LƯỢNG THỌ LẦN THỨ 2 - CÔ LƯU TỐ VÂN")))
    found = pick("bud", lecture)
    assert found.fresh == [] and found.skipped == 1


@pytest.mark.parametrize("text,past", [
    ("Tử vi hàng ngày 1/12/2026 tuổi may mắn", True), ("Tử Vi Tuần Mới Từ 14/12/2026 Đến 20/12/2026", True),
    ("tử vi 27 tháng 12", True), ("phong thủy cát tường ngày 30 tháng 12", True),
    ("Tuần mới từ ngày 28 tháng 12 đến ngày 3 tháng 1", False), ("ngày 31 tháng 12", False), ("ngày 5 tháng 1", False),
    ("mùng 10 tháng 3 giỗ tổ", False), ("ngày 10 tháng 3 âm lịch", False), ("ngày 45 tháng 13", False), ("tử vi 2027", False)])
def test_past_dates(text, past):
    assert picks.past_date(text, DAY) is past


def test_breakouts_join_the_same_video_and_other_channels_stay_out():
    extra = [{"kenh": "vsd", "video_id": "a" * 11, "title": "Mất Đồ Bàn, người Chăm đi đâu?", "views": 3_576, "r": 12.1, "age_h": 24, "channel": "Sử Đồ"},
             {"kenh": "ck", "video_id": "b" * 11, "title": "Thị trường", "views": 90_000, "r": 20.0, "age_h": 24, "channel": "Tài chính"}]
    found = pick("vsd", report("vsd", cand("đồ bàn", video("a", "Mất Đồ Bàn, người Chăm đi đâu?", 3_576, 12.1)), breakouts=extra))
    assert titles(found.fresh) == ["Mất Đồ Bàn, người Chăm đi đâu?"] and found.fresh[0].channel == "Sử Đồ"


def test_only_a_matching_label_lends_its_phrase_and_own_links():
    own = ["https://youtu.be/OWNOWNOWN01"]
    data = report("bud", cand("Vía Phật A Di Đà 17 tháng Mười Một", video("a", "Chiếc Hòm Chôn Rồi Lại Quay Về"),
                              {"kind": "S", "phrase": "vía a di đà"}, own=own),
                  cand("buông bỏ nóng giận", video("b", "Phật dạy cách buông bỏ nóng giận"), {"kind": "S", "phrase": "buông bỏ nóng giận"}, own=own))
    wrong, right = sorted(pick("bud", data).fresh, key=lambda e: e.video_id)
    assert (wrong.phrase, wrong.own_links) == ("", ()) and (right.phrase, right.own_links) == ("buông bỏ nóng giận", tuple(own))


@pytest.mark.parametrize("title,in_lane", [
    ("Tử Vi Tuổi Quý Sửu 1973 Năm 2027", True), ("Tuổi Tuất 1958 cần biết", True), ("Tử vi tuổi Đinh Mùi 1967", True),
    ("Tuổi Hợi Mão mùi tháng 12 âm lịch năm 2026", False), ("3 tuổi Dần, Ngọ, Tuất hết Tam Tai", False),
    ("Tuổi Thân và Tý năm 2027", False), ("Xuân Đinh Mùi 2027 đón lộc", False), ("Giao thừa Đinh Mùi 2027 cúng gì", False)])
def test_birth_year_lane_leaves_multi_age_and_tet_topics_alone(title, in_lane):
    found = pick("fs", report("fs", cand("x", video("a", title))))
    assert bool(found.lanes) is in_lane and bool(found.fresh) is not in_lane


def test_phrase_only_filters_do_not_touch_video_titles():
    data = report("bud", cand("x", video("a", "Đức Phật dạy gì khi em bé mất sớm"), {"kind": "S", "phrase": "phật dạy em bé ngủ"}))
    found = pick("bud", data)
    assert titles(found.fresh) == ["Đức Phật dạy gì khi em bé mất sớm"] and found.phrases == []
    vsd = report("vsd", cand("x", {"kind": "S", "phrase": "vì sao người việt tin vàng và bất động sản"}))
    assert pick("vsd", vsd).phrases == ["vì sao người việt tin vàng và bất động sản"]


def test_video_too_weak_to_print_yesterday_is_still_new_today():
    old = report("bud", cand("x", video("a", "Nghe được có phúc", r=2.9)))
    assert titles(pick("bud", report("bud", cand("x", video("a", "Nghe được có phúc", r=3.1))), [old]).fresh) == ["Nghe được có phúc"]


def test_steady_growth_is_announced_each_time_it_doubles():
    day = lambda views: report("bud", cand("x", video("a", "Nghe rồi buông bỏ", views)))
    assert pick("bud", day(22_000), [day(15_000), day(10_000)]).fresh[0].grew                  # so với lần nêu 10k, không phải 15k hôm qua
    assert pick("bud", day(33_000), [day(22_000), day(15_000), day(10_000)]).fresh == []       # đã báo ở 22k
    assert pick("bud", day(45_000), [day(33_000), day(22_000), day(15_000), day(10_000)]).fresh[0].grew


@pytest.mark.parametrize("junk", [None, [], {"channels": []}, {"channels": {"fs": {"candidates": "x", "rising": 3}}, "breakouts": {}},
                                  {"channels": {"fs": {"candidates": [1, {"evidence": [{"kind": "V", "url": 5, "title": "x"}]},
                                                                      {"evidence": [{"kind": "V", "url": "https://evil.example/x", "title": "x", "views": 9, "r": 9, "age_h": 9}]},
                                                                      {"evidence": [video("a", "x", views=float("nan"))]}]}}}])
def test_untrusted_report_never_raises(junk):
    assert pick("fs", junk, [junk]).fresh == []


def test_history_reads_first_root_and_survives_missing_or_broken_days(tmp_path):
    for root, day, text in (("a", "2026-12-30", '{"n": 1}'), ("b", "2026-12-30", '{"n": 2}'), ("b", "2026-12-29", "{hỏng"), ("b", "2026-12-28", '{"n": 3}'),
                            ("b", "2026-12-20", '{"n": 4}')):
        path = tmp_path / root / day[:4] / day[5:7] / f"{day}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    assert picks.load_history(DAY, [tmp_path / "a", tmp_path / "b"]) == [{"n": 1}, {"n": 3}]


# ---------------- sổ quyết định ----------------
@pytest.fixture
def book(tmp_path, monkeypatch) -> Path:
    target = tmp_path / "repo" / "docs" / "intel" / "decisions.jsonl"
    target.parent.mkdir(parents=True)
    monkeypatch.setattr(decisions, "repo_path", lambda: target)
    return target


def test_decided_topic_stays_hidden_after_it_leaves_the_candidates(book):
    """Đề đã lấy thì bộ chấm điểm đưa ra khỏi `candidates`, nhưng video của nó còn trong `breakouts`: không được hiện lại."""
    item = {"kenh": "vsd", "video_id": "a" * 11, "title": "Việt Nam từng rộng hơn hiện tại?", "views": 15_000, "r": 71.0, "age_h": 72, "channel": "Sử"}
    before = report("vsd", cand("x", video("a", item["title"]), topic_id="f03a2e216893"), breakouts=[item])
    today = report("vsd", breakouts=[item])
    assert pick("vsd", today, [before]).still                                                  # chưa quyết: vẫn còn
    for code in ("f03a2e216893", "a" * 11):
        found = pick("vsd", today, [before], frozenset({code}))
        assert (found.fresh, found.still, found.decided) == ([], [], 1)


def test_decide_command_and_last_line_wins(book, capsys):
    run = lambda *args: cli.main(["decide", *args])
    assert run("lay", "bud", "0123456789ab", "--date", "2026-10-01") == 0
    assert run("loai", "bud", "b" * 11, "--date", "2026-12-30", "--ly-do", "quá chung") == 0
    assert run("loai", "bud", "c" * 11, "--date", "2026-10-01") == 0                           # loại quá 30 ngày: hết hiệu lực
    assert run("lay", "bud", "không phải mã") == 2 and run("lay", "la", "b" * 11) == 2
    assert decisions.read(book).hidden("bud", DAY) == {"0123456789ab", "b" * 11}
    assert decisions.read(book).hidden("fs", DAY) == frozenset()
    assert run("de_sau", "bud", "0123456789ab", "--date", "2026-12-31") == 0                    # rút lại
    assert decisions.read(book).hidden("bud", DAY) == {"b" * 11} and decisions.read(book).newest == "2026-12-31"


def test_sync_feeds_the_scorer_and_never_leaves_a_transaction_open(book, tmp_path, monkeypatch):
    book.write_text("\n".join([
        '{"ngay": "2026-12-30", "kenh": "bud", "topic_id": "0123456789ab", "quyet": "lay", "ly_do": "\\ud800"}',
        '{"ngay": "2026-12-30", "kenh": "bud", "topic_id": "ffffffffffff", "quyet": "loai"}',
        "{hỏng", '{"ngay": "2026-12-30", "kenh": "bud", "topic_id": "x", "quyet": "lay"}', ""]), encoding="utf-8")
    read = decisions.read(book)
    conn = store.open_db(tmp_path / "intel.sqlite", NOW)
    assert read.bad == 2 and decisions.sync(conn, read, NOW) == 2 and decisions.sync(conn, read, NOW) == 2       # chạy lại không nhân đôi
    corpus = novelty.build(conn, config.load("bud"), NOW, {"INTEL_HOME": str(tmp_path)})
    assert novelty.assess(corpus, "nhãn không khớp chữ nào", "0123456789ab").status == "da_lay"
    assert novelty.assess(corpus, "nhãn không khớp chữ nào", "ffffffffffff").status == "da_loai"
    assert decisions.sync(conn, decisions.read(tmp_path / "khong_co.jsonl"), NOW) == 0
    assert conn.execute("SELECT COUNT(*) FROM decision").fetchone()[0] == 2                     # chưa có sổ: giữ nguyên bảng
    with pytest.raises(Exception):
        decisions.sync(conn, decisions.Book({("bud", "a" * 11): ("2026-12-30", "sai", "")}), NOW)
    assert not conn.in_transaction and conn.execute("SELECT COUNT(*) FROM decision").fetchone()[0] == 2
    conn.close()


def test_refresh_reads_the_book_from_origin_main_without_touching_the_clone(tmp_path, monkeypatch):
    git = lambda cwd, *args: subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                                            check=True, capture_output=True, text=True).stdout
    origin, home = tmp_path / "origin", tmp_path / "home"
    (origin / "docs" / "intel").mkdir(parents=True)
    home.mkdir()
    git(tmp_path, "init", "-q", "-b", "main", str(origin))
    line = '{"ngay": "2026-12-30", "kenh": "fs", "topic_id": "%s", "quyet": "lay"}\n'
    (origin / decisions.REL_PATH).write_text(line % ("a" * 11), encoding="utf-8")
    git(origin, "add", "."), git(origin, "commit", "-q", "-m", "1")
    git(tmp_path, "clone", "-q", str(origin), str(home / "repo"))
    (origin / decisions.REL_PATH).write_text(line % ("b" * 11), encoding="utf-8")
    git(origin, "commit", "-q", "-am", "2")
    env = {"INTEL_HOME": str(home)}
    assert decisions.refresh(env, log=lambda text: None) is False                               # clone ngoài $INTEL_HOME: máy Lead, CI
    monkeypatch.setattr(config, "REPO", home / "repo")
    before = git(home / "repo", "rev-parse", "HEAD")
    assert decisions.refresh(env) and decisions.read(decisions.path(env)).hidden("fs", DAY) == {"b" * 11}
    assert git(home / "repo", "rev-parse", "HEAD") == before and git(home / "repo", "status", "--porcelain") == ""
    (home / "repo" / ".git" / "config").write_text("", encoding="utf-8")                        # mất remote: giữ bản đang có
    logs = []
    assert decisions.refresh(env, log=logs.append) is False and logs
    assert decisions.read(decisions.path(env)).hidden("fs", DAY) == {"b" * 11}


def test_odd_video_ids_are_ignored():
    data = report("vsd", breakouts=[{"kenh": "vsd", "video_id": ["x"], "title": "Đề lạ", "views": 10, "r": 9.0}])
    assert pick("vsd", data).fresh == []


def test_titles_cannot_plant_links_or_markup():
    text = brief._title("xem hthttps://tps://evil.example/x WWW.evil.com [bấm](http://a.b) <img> `x`")
    assert "://" not in text and "www." not in text.lower() and "[bấm]" not in text.replace("\\[", "").replace("\\]", "") and "\\<img\\>" in text


@pytest.mark.parametrize("block", [{"skip": "x"}, {"skip": ["("]}, {"skip_phrases": ["("]}, {"lanes": [{"ten": "a", "regex": "b"}]},
                                   {"lanes": [{"ten": "a", "regex": "(", "cach_dung": "c"}]}, {"la": []}, []])
def test_brief_rules_are_validated(block):
    with pytest.raises(config.ConfigError):
        config._brief("fs", block)


# ---------------- PR #1110: báo cáo 6 lỗi 31/12/2026 ----------------
YESTERDAY = "2026-12-30"


def dated(data: dict) -> dict:
    return dict(data, date=YESTERDAY)


def test_only_what_a_brief_printed_counts_as_told():
    data = report("bud", cand("đề", video("a", "Câu chuyện nhân quả ở ngôi làng nhỏ", 9_000), video("b", "Vì sao người hiền hay khổ", 8_000)),
                  rising=["nghe pháp trước khi ngủ", "kinh sám hối buổi tối"])
    shown = {YESTERDAY: f"… https://youtu.be/{'a' * 11}) … “nghe pháp trước khi ngủ”"}
    found = picks.digest(data, config.load("bud"), DAY, [dated(data)], frozenset(), shown)
    assert titles(found.fresh) == ["Vì sao người hiền hay khổ"]                      # chỉ có ở báo cáo tối qua, chưa tới tay Lead
    assert titles(found.still) == ["Câu chuyện nhân quả ở ngôi làng nhỏ"]
    assert found.phrases == ["kinh sám hối buổi tối"]
    lost = picks.digest(data, config.load("bud"), DAY, [dated(data)], frozenset(), {})      # mất bản tin hôm qua: như cũ
    assert lost.fresh == [] and lost.phrases == []


def test_videos_cut_for_space_come_back_in_the_next_brief():
    ids = "abcdefg"
    data = report("fs", *[cand(f"đề {v}", video(v, f"Tử Vi Tuổi Quý Sửu 1973 Năm 2027 Phần {n}", 9_000 - n), topic_id=v * 12) for n, v in enumerate(ids)])
    rules = config.load("fs")
    first = picks.digest(data, rules, DAY, [])
    text = "\n".join(brief.digest_section("FS", first, [], None, rules))
    assert len(first.lanes[0].entries) == 5 and "5 video mới, còn 2 nữa" in text
    second = picks.digest(data, rules, DAY, [dated(data)], frozenset(), {YESTERDAY: text})
    assert {e.video_id[0] for e in second.lanes[0].entries if e.new} == {"f", "g"}


def test_load_shown_reads_the_first_root_that_has_the_brief(tmp_path):
    for name, text in (("a", "một"), ("b", "hai")):
        (tmp_path / name).mkdir()
        (tmp_path / name / f"{YESTERDAY}.md").write_text(text, encoding="utf-8")
    (tmp_path / "b" / "2026-12-24.md").write_text("cũ nhất", encoding="utf-8")
    (tmp_path / "b" / "2026-12-23.md").write_text("quá hạn", encoding="utf-8")
    assert picks.load_shown(DAY, [tmp_path / "a", tmp_path / "b"]) == {YESTERDAY: "một", "2026-12-24": "cũ nhất"}


def test_weekly_niche_scan_is_printed_once_after_the_scan():
    entry = {"channel_id": "UC" + "x" * 22, "channel": "Kênh lạ", "video_id": "v" * 11, "title": "Tiêu đề", "views": 5_000, "r": 9.0, "query": "phật"}
    data = {"niche_scan": {"scan_date": YESTERDAY, "channels": {"bud": [entry]}}}               # dò tối 30/12, sau bản tin sáng 30/12
    lines = brief.niche_section(data, DAY, {YESTERDAY: "bản tin không có mục này"})
    assert any("Kênh lạ" in line for line in lines)
    assert brief.niche_section(data, date(2027, 1, 1), {DAY.isoformat(): "\n".join(lines)}) == []
    assert brief.niche_section(data, date(2027, 1, 6), {}) == []                               # quá 7 ngày thì đã nguội


@pytest.mark.parametrize("text", ["Văn khấn cúng ông Công ông Táo ngày 23 tháng 12", "Cúng Giao Thừa đêm 30 tháng 12 đúng giờ",
                                  "Cúng rằm ngày 15 tháng 7 cần gì", "Tất niên ngày 28 tháng 12"])
def test_lunar_feasts_are_not_past_dates(text):
    assert picks.past_date(text, DAY) is False


def test_plain_and_exact_dates_still_expire():
    assert picks.past_date("Tử vi ngày 23 tháng 12", DAY) and picks.past_date("Giao thừa 31/12/2025", DAY)


@pytest.mark.parametrize("words", [["loai", "bud", "-abcdefghij", "--ly-do", "trùng"], ["--ly-do", "trùng", "loai", "bud", "-abcdefghij"],
                                   ["loai", "bud", "--", "-abcdefghij"], ["loai", "bud", "-abcdefghij", "--ly-do", "-zzzzzzzzzz"]])
def test_decide_accepts_a_code_that_starts_with_a_dash(tmp_path, monkeypatch, words):
    monkeypatch.setattr(decisions, "repo_path", lambda: tmp_path / "decisions.jsonl")
    assert cli.main(["decide", "--date", "2026-12-31", *words]) == 0
    assert decisions.read(tmp_path / "decisions.jsonl").hidden("bud", DAY) == {"-abcdefghij"}


def test_append_survives_a_book_without_a_final_newline(tmp_path, monkeypatch):
    book = tmp_path / "decisions.jsonl"
    monkeypatch.setattr(decisions, "repo_path", lambda: book)
    decisions.append("fs", "a" * 11, "lay", "", DAY)
    book.write_text(book.read_text(encoding="utf-8").rstrip("\n"), encoding="utf-8")
    decisions.append("fs", "b" * 11, "lay", "", DAY)
    assert decisions.read(book).hidden("fs", DAY) == {"a" * 11, "b" * 11} and decisions.read(book).bad == 0


def test_decide_keeps_a_reason_that_looks_like_a_code(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(decisions, "repo_path", lambda: tmp_path / "decisions.jsonl")
    assert cli.main(["decide", "lay", "fs", "--ly-do", "-abcdefghij", "a" * 11]) == 0
    assert '"ly_do": "-abcdefghij"' in (tmp_path / "decisions.jsonl").read_text(encoding="utf-8")
    for bad in (["decide", "lay", "fs", "a" * 11, "--ly-do"], ["decide", "lay", "fs", "a" * 11, "--la"]):
        with pytest.raises(SystemExit):
            cli.main(bad)


@pytest.mark.parametrize("link", ["https://youtu.be/", "https://www.youtube.com/watch?v=", "https://youtube.com/shorts/"])
def test_any_youtube_link_in_a_brief_counts_as_told(link):
    data = report("bud", cand("đề", video("a", "Câu chuyện nhân quả ở ngôi làng nhỏ", 9_000)))
    found = picks.digest(data, config.load("bud"), DAY, [dated(data)], frozenset(), {YESTERDAY: f"[x]({link}{'a' * 11})"})
    assert found.fresh == [] and len(found.still) == 1
