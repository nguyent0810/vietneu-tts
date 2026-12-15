"""#663 meta_lint và #672 format_drift / weekly_rhythm. Dữ liệu GIẢ."""
import importlib.util
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "motion" / "long"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
import meta_lint as ml  # noqa: E402


def _script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


DESC = """Vụ Mars Polar Lander mất liên lạc năm 1999 vì một dòng mã.
Kỹ sư Richard Cook kể lại.

⏱ CHƯƠNG
00:00 Mở đầu
01:00 Dòng mã lỗi
03:30 Điều tra
#nasa #mars
"""
SRT = "1\n00:00:00,000 --> 00:05:00,000\nXin chào\n"
TITLE = "Mars Polar Lander: 40 mét cuối cùng"


def test_hop_le():
    e, w = ml.lint(TITLE, DESC, SRT)
    assert e == [] and w == []


@pytest.mark.parametrize("old,new,frag", [
    ("00:00 Mở đầu", "00:05 Mở đầu", "00:00"),
    ("03:30 Điều tra", "01:05 Điều tra", "10 giây"),
    ("#nasa #mars", "#a #b #c #d", "hashtag"),
    ("Điều tra", "Chương 3", "không có nghĩa"),
    ("Kỹ sư", "CẦN KIỂM kỹ sư", "CẦN KIỂM"),
    ("Kỹ sư", "<tên> data/long/x kỹ sư", "<"),
])
def test_loi_mo_ta(old, new, frag):
    e, _ = ml.lint(TITLE, DESC.replace(old, new), SRT)
    assert any(frag in x for x in e), e


def test_it_moc_va_phu_de():
    e, _ = ml.lint(TITLE, "Mars\n00:00 Mở đầu\n01:00 Hai", None)
    assert any("3" in x for x in e) and any("captions" in x for x in e)
    e, _ = ml.lint(TITLE, DESC, "")
    assert any("không có dòng phụ đề" in x for x in e)


def test_canh_bao_ten_rieng_khong_phai_loi():
    e, w = ml.lint("tại sao bạn nghèo dù đi làm chăm chỉ", "tiền bạc là chuyện lớn.\nai cũng cần.\n00:00 Mở đầu\n00:20 Phần hai\n00:50 Phần ba", SRT)
    assert e == [] and len(w) == 2


def test_gate_dung_va_skip(tmp_path, capsys):
    t = tmp_path / "data" / "long" / "t1"
    o = tmp_path / "output" / "long" / "t1"
    t.mkdir(parents=True)
    o.mkdir(parents=True)
    (t / "spec.json").write_text(json.dumps({"title": TITLE, "youtube": {}}), encoding="utf-8")
    (o / "description.txt").write_text(DESC.replace("#mars", "#a #b #c"), encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        ml.gate("t1", tmp_path)
    assert "hashtag" in str(e.value) and "captions" in str(e.value)
    ml.gate("t1", tmp_path, "chủ kênh duyệt")
    assert "chủ kênh duyệt" in capsys.readouterr().out
    (o / "captions.vi.srt").write_text(SRT, encoding="utf-8")
    (o / "description.txt").write_text(DESC, encoding="utf-8")
    ml.gate("t1", tmp_path)


def test_pop_skip():
    assert ml.pop_skip(["a", "--skip-meta-lint", "x", "b"]) == (["a", "b"], "x")
    with pytest.raises(SystemExit):
        ml.pop_skip(["--skip-meta-lint"])


# ---- #672 lệch khuôn ----
def _data(tmp_path, plans):
    d = tmp_path / "data" / "long"
    for name, khuon in plans.items():
        (d / name).mkdir(parents=True)
        (d / name / "spec.json").write_text(json.dumps({"channel": "MIM"}), encoding="utf-8")
        (d / name / "plan.md").write_text(f"khuôn: {khuon}\n", encoding="utf-8")
    (d / "_trial_formats.json").write_text(json.dumps({"MIM": "H23"}), encoding="utf-8")
    return d


def _conn(slugs):
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE upload_log (channel, slug, state, publish_at)")
    for i, s in enumerate(slugs):
        c.execute("INSERT INTO upload_log VALUES ('MIM', ?, 'done', ?)", (f"long-{s}", f"2026-12-0{i + 1}"))
    return c


def test_lech_khuon_canh_bao_sau_hai_long(tmp_path):
    tl = _script("topic_live_check")
    d = _data(tmp_path, {"a": "khác", "b": "khác", "c": "khác"})
    assert len(tl.format_drift("c", _conn(["a", "b"]), d)) == 1


def test_lech_khuon_khong_canh_bao(tmp_path):
    tl = _script("topic_live_check")
    d = _data(tmp_path, {"a": "khác", "b": "H23 ok", "c": "khác", "d": "H23"})
    assert tl.format_drift("c", _conn(["a", "b"]), d) == []      # một Long trong khuôn chen giữa
    assert tl.format_drift("d", _conn(["a", "c"]), d) == []      # Long này trong khuôn
    assert tl.format_drift("c", _conn(["a"]), d) == []           # chưa đủ 2 Long trước
    (d / "_trial_formats.json").unlink()
    assert tl.format_drift("c", _conn(["a", "b"]), d) == []      # không khai khuôn


def test_weekly_agenda():
    wr = _script("weekly_rhythm")
    mon = wr.agenda(date(2026, 12, 21))
    assert any("score_predictions" in x for x in mon) and not any("radar" in x for x in mon)
    assert any("radar" in x for x in wr.agenda(date(2027, 1, 5))) and any("retro" in x for x in wr.agenda(date(2027, 1, 5)))


def test_describe_chi_ghi_toi_da_3_hashtag():
    import describe
    line = describe.hashtag_line({"hashtags": ["A", "B", "C", "D", "E"]})
    assert line == "#A #B #C"
    assert describe.hashtag_line({}) == ""
