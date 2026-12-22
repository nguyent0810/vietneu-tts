"""#981: giữ chân theo cảnh và câu cho Long MIM/CK/CL. Dữ liệu GIẢ trong tmp_path, không mạng, không mở kho thật."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "lead"))
import retention_scenes as rs  # noqa: E402
import video_ledger as vl  # noqa: E402

# Topic giả: 2 chương x 60s. Điểm đo mỗi 6s (0,05 thời lượng). Chỗ tụt mạnh nằm ở giây 24-30 (cảnh B của ch00).
FAKE_TOPIC = "ck-thu-nghiem"


def _curve_points():
    pts = []
    for k in range(1, 21):
        r = k / 20
        v = 100 - 12 * r - (30 if r >= 0.25 else 0)
        pts.append({"elapsedVideoTimeRatio": r, "audienceWatchRatio": v / 100})
    return pts


def _seg(starts, ends, tag):
    return [{"index": i, "text": f"{tag} câu {i}", "start": s, "end": e} for i, (s, e) in enumerate(zip(starts, ends))]


def _make_topic(root: Path, topic=FAKE_TOPIC, with_timing1=True):
    d = root / "data" / "long" / topic
    o = root / "output" / "long" / topic
    d.mkdir(parents=True)
    st0 = [0, 10, 20, 30, 40, 50]
    (o / "ch00").mkdir(parents=True)
    (o / "ch00" / "timing.json").write_text(json.dumps(
        {"duration": 60.0, "segments": _seg(st0, [s + 9 for s in st0], "A")}), encoding="utf-8")
    (d / "ch00.json").write_text(json.dumps({"scenes": [
        {"type": "broll", "vid": "x1", "at": 0}, {"type": "counter", "at": 2, "to": 5},
        {"type": "photo", "img": "a", "at": 4, "cam": "push_in"}]}), encoding="utf-8")
    st1 = [0, 10, 20, 30, 32, 40]
    (o / "ch01").mkdir(parents=True)
    if with_timing1:
        (o / "ch01" / "timing.json").write_text(json.dumps(
            {"duration": 60.0, "segments": _seg(st1, [10, 20, 30, 32, 40, 60], "B")}), encoding="utf-8")
    (d / "ch01.json").write_text(json.dumps({"scenes": [
        {"type": "bars", "at": 0}, {"type": "slam", "at": [3, "Và"]}, {"type": "kinetic", "at": 4},
        {"type": "photo", "img": "b", "at": 5}]}), encoding="utf-8")


def _curve_file(tmp_path, name="curve.json", views=500, vid="vidFAKE01", extra=None):
    p = tmp_path / name
    obj = {"video_id": vid, "channel": "CK", "duration_s": 120, "views": views, "curve": _curve_points()}
    obj.update(extra or {})
    p.write_text(json.dumps(obj), encoding="utf-8")
    return p


def _run(argv, capsys):
    rc = rs.main(argv)
    cap = capsys.readouterr()
    return rc, cap.out, cap.err


def test_one_pinpoints_drop_scene(tmp_path, capsys):
    _make_topic(tmp_path)
    cf = _curve_file(tmp_path)
    rc, out, _ = _run(["one", FAKE_TOPIC, "--curve", str(cf), "--root", str(tmp_path), "--json", "--db", str(tmp_path / "l.sqlite")], capsys)
    assert rc == 0
    res = json.loads(out)
    drops = [r for r in res["rows"] if r["drop"]]
    assert len(drops) == 1
    r = drops[0]
    assert r["ch"] == "ch00" and r["kind"] == "counter"
    # chỗ tụt nằm giữa hai điểm đo ở giây 24 và 30; mốc cảnh khớp trong phạm vi một điểm đo (6s)
    assert r["t0"] - 6 <= 24 and r["t1"] + 6 >= 30
    assert r["rel"] < -20
    assert res["missing_chapters"] == []


def test_one_cumulative_chapter_offset(tmp_path, capsys):
    _make_topic(tmp_path)
    cf = _curve_file(tmp_path)
    _, out, _ = _run(["one", FAKE_TOPIC, "--curve", str(cf), "--root", str(tmp_path), "--json"], capsys)
    rows = json.loads(out)["rows"]
    assert [r["ch"] for r in rows if r["t0"] >= 60][0].startswith("ch01")
    assert rows[-1]["t1"] == 120.0


def test_short_scene_grouped(tmp_path, capsys):
    _make_topic(tmp_path)
    cf = _curve_file(tmp_path)
    _, out, _ = _run(["one", FAKE_TOPIC, "--curve", str(cf), "--root", str(tmp_path), "--json"], capsys)
    res = json.loads(out)
    groups = [r for r in res["rows"] if r["group"]]
    assert len(groups) == 1 and groups[0]["n_scenes"] == 2
    assert groups[0]["kind"] == "slam+kinetic"
    assert res["step_s"] == 6.0


def test_marks_30_and_60(tmp_path, capsys):
    _make_topic(tmp_path)
    cf = _curve_file(tmp_path)
    _, out, _ = _run(["one", FAKE_TOPIC, "--curve", str(cf), "--root", str(tmp_path), "--json"], capsys)
    m = json.loads(out)["marks"]
    assert m["30"]["pct"] is not None and m["30"]["kind"] == "counter" and m["30"]["text"]
    assert m["60"]["pct"] is not None and m["60"]["kind"] == "bars"


def test_missing_timing_reported_rest_processed(tmp_path, capsys):
    _make_topic(tmp_path, with_timing1=False)
    cf = _curve_file(tmp_path)
    rc, out, _ = _run(["one", FAKE_TOPIC, "--curve", str(cf), "--root", str(tmp_path), "--json"], capsys)
    assert rc == 0
    res = json.loads(out)
    assert res["missing_chapters"] == ["ch01"]
    assert any("ch01" in n and "timing.json" in n for n in res["notes"])
    assert res["rows"] and all(r["ch"] == "ch00" for r in res["rows"])


def test_table_and_csv_output(tmp_path, capsys):
    _make_topic(tmp_path)
    cf = _curve_file(tmp_path)
    _, out, _ = _run(["one", FAKE_TOPIC, "--curve", str(cf), "--root", str(tmp_path)], capsys)
    assert "ĐIỂM RƠI" in out and "Mốc 0:30" in out and "Mốc 1:00" in out
    _, out, _ = _run(["one", FAKE_TOPIC, "--curve", str(cf), "--root", str(tmp_path), "--csv"], capsys)
    assert out.splitlines()[0].startswith("n,ch,kind")


def test_bad_curve_file_and_missing_topic(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{}", encoding="utf-8")
    rc, _, err = _run(["one", "khong-co", "--curve", str(bad), "--root", str(tmp_path)], capsys)
    assert rc == 2 and "đường cong" in err
    cf = _curve_file(tmp_path)
    rc, _, err = _run(["one", "khong-co", "--curve", str(cf), "--root", str(tmp_path)], capsys)
    assert rc == 2 and "chương" in err


def test_low_views_not_saved_and_excluded_in_agg(tmp_path, capsys):
    db = str(tmp_path / "l.sqlite")
    _make_topic(tmp_path)
    ok = _curve_file(tmp_path, "a.json", views=500, vid="vidOK0001")
    low = _curve_file(tmp_path, "b.json", views=20, vid="vidLOW001")
    _, _, err = _run(["one", FAKE_TOPIC, "--curve", str(ok), "--root", str(tmp_path), "--ghi", "--db", db], capsys)
    assert "đã ghi" in err
    _, out, err = _run(["one", FAKE_TOPIC, "--curve", str(low), "--root", str(tmp_path), "--ghi", "--db", db], capsys)
    assert "dưới ngưỡng" in out and "không ghi sổ" in err
    # ép ghi một video ít lượt xem trực tiếp vào kho để thử bộ lọc của agg
    conn = vl.open_ledger(db)
    vl.put_ext(conn, rs.EXT, "vidLOW001", topic="t", channel="CK", views=20, rows_json="[]")
    conn.close()
    rc, out, _ = _run(["agg", "--db", db], capsys)
    assert rc == 0
    assert "Video đưa vào: 1" in out and "dưới ngưỡng lượt xem: 1" in out
    rc, out, _ = _run(["agg", "--db", db, "--min-views", "10"], capsys)
    assert "dưới ngưỡng lượt xem: 0" in out


def test_agg_prints_n_and_small_sample(tmp_path, capsys):
    db = str(tmp_path / "l.sqlite")
    _make_topic(tmp_path)
    cf = _curve_file(tmp_path, vid="vidOK0002")
    _run(["one", FAKE_TOPIC, "--curve", str(cf), "--root", str(tmp_path), "--ghi", "--db", db], capsys)
    _, out, _ = _run(["agg", "--db", db], capsys)
    assert "counter" in out and "n=1" in out and "chưa đủ mẫu" in out
    _, out, _ = _run(["agg", "--db", db, "--min-n", "1", "--channel", "CK"], capsys)
    assert "chưa đủ mẫu" not in out
    _, out, _ = _run(["agg", "--db", db, "--json"], capsys)
    assert json.loads(out)["by_kind"]["counter"]["n"] == 1


def test_sheet_lists_drop(tmp_path, capsys):
    db = str(tmp_path / "l.sqlite")
    _make_topic(tmp_path)
    cf = _curve_file(tmp_path, vid="vidOK0003")
    _run(["one", FAKE_TOPIC, "--curve", str(cf), "--root", str(tmp_path), "--ghi", "--db", db], capsys)
    outf = tmp_path / "sub" / "sheet.md"
    _, out, _ = _run(["sheet", "--db", db, "--top", "10", "--out", str(outf)], capsys)
    md = outf.read_text(encoding="utf-8")
    assert FAKE_TOPIC in md and "counter" in md and "| 1 |" in md


def test_no_ledger_is_not_an_error(tmp_path, capsys):
    rc, out, err = _run(["agg", "--db", str(tmp_path / "none.sqlite")], capsys)
    assert rc == 0 and "chưa có sổ video" in err
    rc, _, err = _run(["sheet", "--db", str(tmp_path / "none.sqlite")], capsys)
    assert rc == 0 and "chưa có sổ video" in err


def test_ledger_write_failure_only_warns(tmp_path, capsys):
    _make_topic(tmp_path)
    cf = _curve_file(tmp_path, vid="vidOK0004")
    bad_db = tmp_path / "isadir"
    bad_db.mkdir()
    rc, out, err = _run(["one", FAKE_TOPIC, "--curve", str(cf), "--root", str(tmp_path), "--ghi", "--db", str(bad_db)], capsys)
    assert rc == 0 and "ghi sổ video lỗi" in err and "Mốc 0:30" in out


def test_views_from_ledger_when_curve_lacks_them(tmp_path, capsys):
    _make_topic(tmp_path)
    db = str(tmp_path / "l.sqlite")
    conn = vl.open_ledger(db)
    conn.close()
    cf = tmp_path / "c.json"
    cf.write_text(json.dumps({"video_id": "vidNONE01", "duration_s": 120, "curve": _curve_points()}), encoding="utf-8")
    rc, out, _ = _run(["one", FAKE_TOPIC, "--curve", str(cf), "--root", str(tmp_path), "--db", db], capsys)
    assert rc == 0 and "không rõ" in out
