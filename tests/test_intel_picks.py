"""intel/report/picks.py (PO duyệt 31/12/2026): chọn đề bản tin sáng bằng code. Mỗi bài khoá một lỗi thật của bản tin 25–31/12."""
from __future__ import annotations

import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intel import cli, config, store  # noqa: E402
from intel.report import picks  # noqa: E402
from intel.score import novelty, topics  # noqa: E402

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
    # nhãn sai thì không mượn cụm tìm kiếm và mã đề của nhãn: Lead quyết theo mã video
    assert found.fresh[0].phrase == "" and found.fresh[0].code == "a" * 11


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
    assert found.fresh == [] and found.more_fresh == 1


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


def test_huge_cluster_does_not_lend_its_label():
    data = report("bud", cand("Phật giáo", video("a", "18 chuyện nhân quả có thật"), {"kind": "S", "phrase": "buông bỏ sự phụ thuộc"},
                              items=topics.CLUSTER_TRUST + 1, own=["https://youtu.be/OWNOWNOWN01"]))
    entry = pick("bud", data).fresh[0]
    assert (entry.phrase, entry.topic_id, entry.own_links) == ("", "", ())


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
def test_decide_command_hides_the_topic_and_feeds_the_scorer(tmp_path, monkeypatch, capsys):
    book = tmp_path / "docs" / "intel" / "decisions.jsonl"
    book.parent.mkdir(parents=True)
    monkeypatch.setattr(config, "decisions_path", lambda: book)
    monkeypatch.setattr(config, "REPO", tmp_path)
    monkeypatch.setattr(config, "channel_ids", lambda: ["fs", "bud", "vsd"])
    assert cli.main(["decide", "lay", "bud", "0123456789ab", "--date", "2026-10-01"]) == 0
    assert cli.main(["decide", "loai", "bud", "b" * 11, "--date", "2026-12-30", "--ly-do", "quá chung"]) == 0
    assert cli.main(["decide", "loai", "bud", "c" * 11, "--date", "2026-10-01"]) == 0          # loại quá 30 ngày: hết hiệu lực
    assert cli.main(["decide", "de_sau", "bud", "d" * 11, "--date", "2026-12-30"]) == 0
    assert cli.main(["decide", "lay", "bud", "không phải mã"]) == 2 and cli.main(["decide", "lay", "la", "b" * 11]) == 2
    decided = picks.load_decisions(book, "bud", DAY)
    assert decided == {"0123456789ab", "b" * 11} and picks.load_decisions(book, "fs", DAY) == frozenset()
    data = report("bud", cand("a", video("a", "Đề đã lấy")), cand("b", video("b", "Đề đã loại"), topic_id="ffffffffffff"),
                  cand("c", video("c", "Đề còn mở"), topic_id="eeeeeeeeeeee"))
    found = pick("bud", data, decided=decided)
    assert titles(found.fresh) == ["Đề còn mở"] and found.decided == 2

    monkeypatch.undo()
    with book.open("a", encoding="utf-8") as out:
        out.write('{hỏng\n{"ngay": "2026-12-30", "kenh": "bud", "topic_id": "x", "quyet": "lay"}\n')
    conn = store.open_db(tmp_path / "intel.sqlite", NOW)
    assert novelty.sync_decisions(conn, book, NOW) == (4, 2) and novelty.sync_decisions(conn, book, NOW) == (4, 2)      # chạy lại không nhân đôi
    corpus = novelty.build(conn, config.load("bud"), NOW, {"INTEL_HOME": str(tmp_path)})
    assert novelty.assess(corpus, "nhãn không khớp chữ nào", "0123456789ab").status == "da_lay"
    assert novelty.assess(corpus, "nhãn không khớp chữ nào", "b" * 11).status == "da_loai"
    assert novelty.sync_decisions(conn, tmp_path / "khong_co.jsonl", NOW) == (0, 0)
    assert conn.execute("SELECT COUNT(*) FROM decision").fetchone()[0] == 4                     # chưa có sổ: giữ nguyên bảng
    conn.close()


@pytest.mark.parametrize("block", [{"skip": "x"}, {"skip": ["("]}, {"lanes": [{"ten": "a", "regex": "b"}]},
                                   {"lanes": [{"ten": "a", "regex": "(", "cach_dung": "c"}]}, {"la": []}, []])
def test_brief_rules_are_validated(block):
    with pytest.raises(config.ConfigError):
        config._brief("fs", block)
