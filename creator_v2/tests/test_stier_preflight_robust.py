"""Preflight bắt các lỗi sập (crash-class) trước TTS: mốc, groupAt/sfx, file thiếu, kiểu dữ liệu. Không phải luật nội dung."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "stier"), str(ROOT / "motion"), str(ROOT / "scripts")]
import build
import sfx
import shorts_lab as sl


class FakeSpecPath:
    def __init__(self, spec):
        self.spec = spec

    def __truediv__(self, _):
        return self

    def read_text(self, encoding):
        return json.dumps(self.spec, ensure_ascii=False)

LINES = ["Một hai ba bốn năm sáu bảy tám chín mười " * 1, "Tiền vào ví của bạn rồi biến mất rất nhanh " * 1] * 5


def spec_with(*scenes, **extra):
    base = {"lines": LINES, "theme": "case", "title": "t", "kicker": "K", "hooks": ["Bạn mất tiền", "Tiền gặp rủi ro"],
            "scenes": list(scenes)}
    base.update(extra)
    return base


def preflight(monkeypatch, spec):
    monkeypatch.setattr(build, "SPECS", FakeSpecPath(spec))
    monkeypatch.setattr(build, "dark_image_errors", lambda *_: [])
    return build.preflight("robust", allow_hook=True)[0]


def est():
    return build.estimated_word_lines(LINES)[0]


def test_anchor_walker_chi_so_va_chu():
    sc = [{"type": "slam", "text": "x", "at": 0}, {"type": "kinetic", "at": 1, "items": [
        {"text": "a", "at": [99, "x"]}, {"text": "b", "at": -1}, {"text": "c", "at": [0, "khongco"]}, {"text": "d", "at": "word"},
        {"text": "e", "at": [0, "hai"]}]}]
    errs = build.anchor_errors({"scenes": sc}, est())
    assert len(errs) == 4
    assert any("0..9" in e for e in errs) and any("-1" in e for e in errs)
    assert any("không có chữ" in e for e in errs) and any("chuỗi" in e for e in errs)


def test_anchor_walker_chay_khi_schema_loi(monkeypatch):
    bad = {"type": "kinetic", "items": [{"at": [99, "x"]}]}   # thiếu text (schema) + mốc sai
    errors = preflight(monkeypatch, spec_with({"type": "slam", "text": "x"}, {**bad, "at": 1}))
    assert any("thiếu trường text" in e for e in errors)
    assert any("0..9" in e for e in errors)


def test_plan_sap_thanh_dong_loi_khong_traceback(monkeypatch):
    def boom(*_):
        raise IndexError("list index out of range")
    monkeypatch.setattr(build, "plan", boom)
    errors = preflight(monkeypatch, spec_with({"type": "slam", "text": "x"}))
    assert any("IndexError" in e for e in errors)


def test_date_groupat_thieu_va_khong_co_so():
    short = build.crash_class_errors(spec_with({"type": "date", "date": "1/2/2020", "groupAt": [1.0]}))
    assert any("groupAt cần 3 mốc" in e for e in short)
    none = build.crash_class_errors(spec_with({"type": "date", "date": "Tháng Chạp"}))
    assert any("không có chữ số" in e for e in none)
    assert not build.crash_class_errors(spec_with({"type": "date", "date": "1/2/2020", "groupAt": [1, 2, 3.0]}))


def test_sfx_dry_bat_groupat_ngan_ma_khong_tao_am():
    scene = {"type": "date", "t0": 0.0, "t1": 3.0, "date": "1/2/2020", "dayAt": 0.1, "groupAt": [0.5]}
    with pytest.raises(IndexError):
        sfx.build({"dur": 5.0, "seed": 1, "scenes": [scene]}, None, dry=True)
    errs = build.sfx_plan_errors({"theme": "case"}, [scene], 5.0)
    assert errs and "IndexError" in errs[0]
    ok = {**scene, "groupAt": [0.5, 0.8, 1.1]}
    assert build.sfx_plan_errors({"theme": "case"}, [ok], 5.0) == []


def test_kieu_du_lieu_sap():
    errs = build.crash_class_errors(spec_with(
        {"type": "calendar", "n": 0}, {"type": "counter", "to": "12"},
        {"type": "quote", "mode": "karaoke", "line": 99}, beats=[{"after": 50, "s": 1}]))
    joined = " | ".join(errs)
    assert "n phải là số >= 1" in joined and "to phải là số" in joined and "line 99" in joined and "beats[0].after" in joined


def test_thieu_truong_cap_spec(monkeypatch):
    spec = spec_with({"type": "slam", "text": "x"})
    del spec["kicker"]
    assert build.required_key_errors(spec) == ["thiếu trường kicker ở cấp spec"]
    monkeypatch.setattr(build, "SPECS", FakeSpecPath(spec))
    assert "thiếu trường kicker ở cấp spec" in build.preflight("x")[0]


def test_file_thieu_look_va_ambience(monkeypatch, tmp_path):
    monkeypatch.setattr(sfx, "AMB_DIR", tmp_path)
    spec = spec_with({"type": "slam", "text": "x"}, mix=True, look="khong-co", ambience={"bed": "rain", "hits": [{"at": 1, "kind": "gong"}]},
                     end_sfx="bell", beats=[{"after": 0, "s": 1, "sfx": "bell"}])
    joined = " | ".join(build.static_asset_errors(spec))
    assert "look lạ 'khong-co'" in joined and "ambience.bed" in joined and "ambience.hits[0].kind" in joined
    assert "end_sfx" in joined and "beats[0].sfx" in joined
    (tmp_path / "rain.wav").write_bytes(b"x")
    assert "ambience.bed" not in " | ".join(build.static_asset_errors(spec))


def test_nhac_nen_rong(monkeypatch):
    monkeypatch.setattr(build.themes, "available_music", lambda spec, th: (None, []))
    errs = build.static_asset_errors({"theme": "mim"})
    assert any("nhạc nền" in e for e in errs)


def test_cached_word_lines(monkeypatch, tmp_path):
    d = tmp_path / "assets" / "cases" / "s1"
    d.mkdir(parents=True)
    lines = [{"text": "a b", "start": 0, "end": 1, "words": [{"w": "a", "t": 0, "d": 0.5}, {"w": "b", "t": 0.5, "d": 0.5}]}]
    (d / "data.js").write_text("window.CASE = " + json.dumps({"lines": lines, "dur": 12.5}) + ";\n", encoding="utf-8")
    monkeypatch.setattr(build, "HF", tmp_path)
    assert build.cached_word_lines("s1", ["a b"]) == (lines, 12.5)
    assert build.cached_word_lines("s1", ["khác"]) is None      # lời đã đổi -> không dùng mốc cũ
    assert build.cached_word_lines("khong-co", ["a b"]) is None


# ---- shorts_lab add-batch / --from-store ----
def make_store(tmp_path, rows):
    from factory import store
    db = tmp_path / "s.sqlite"
    with store.connect(db) as conn:
        for ch, slug, stage, vid, pub in rows:
            conn.execute("INSERT INTO item (id, channel, kind, slug, publish_at, stage, video_id, updated_at) VALUES (?,?,?,?,?,?,?,?)",
                         (f"{ch}/{slug}", ch, "short", slug, pub, stage, vid, "2026-12-01T00:00:00Z"))
    return store, db


def test_add_batch_tu_store_va_sidecar(tmp_path):
    specs = tmp_path / "specs"
    specs.mkdir()
    (specs / "ck-a.json").write_text(json.dumps({"theme": "ck", "title": "Tiêu đề A"}), encoding="utf-8")
    (specs / "cl-b.json").write_text(json.dumps({"theme": "case", "title": "B", "lab": {
        "format": "F-spec", "variable": "V-spec", "hypothesis": "H-spec", "style_sheet": "ss"}}), encoding="utf-8")
    (specs / "ck-c.json").write_text(json.dumps({"theme": "ck", "title": "C"}), encoding="utf-8")
    (specs / "ck-d.json").write_text(json.dumps({"theme": "ck", "title": "D"}), encoding="utf-8")
    store, db = make_store(tmp_path, [
        ("CK", "ck-a", "published", "VID_A", "2026-12-16T05:00:00Z"),
        ("CL", "cl-hs-cl-b", "published", "VID_B", "2026-12-16T06:00:00Z"),
        ("CK", "ck-c", "assembled", None, "2026-12-16T07:00:00Z"),
        ("CK", "ck-d", "published", "VID_D", "2026-12-16T08:00:00Z")])
    side = tmp_path / "lab_batch_x.json"
    side.write_text(json.dumps([{"spec": "ck-a", "channel": "CK", "publish_at": "SAI", "format": "F-side", "variable": "V", "hypothesis": "H"},
                                {"spec": "cl-b"}, {"spec": "ck-c", "format": "f", "variable": "v", "hypothesis": "h"},
                                {"spec": "ck-d", "format": "f", "variable": "v", "hypothesis": "h"}]), encoding="utf-8")
    rows = []
    sl.add_row(rows, video_id="VID_D", channel="CK", publish="2026-12-16T08:00:00Z", fmt="f", variable="v", hypothesis="h")
    with store.connect(db) as conn:
        todo, skipped = sl.collect_batch(sl.batch_entries([str(side)], specs), rows, conn, specs)
    by = {t["spec"]: t for t in todo}
    assert by["ck-a"]["video_id"] == "VID_A" and by["ck-a"]["publish"] == "2026-12-16T05:00:00Z"   # publish_at lấy từ store, không từ sidecar
    assert by["ck-a"]["fmt"] == "F-side" and by["ck-a"]["title"] == "Tiêu đề A"
    assert by["cl-b"]["video_id"] == "VID_B" and by["cl-b"]["channel"] == "CL" and by["cl-b"]["fmt"] == "F-spec" and by["cl-b"]["style_sheet"] == "ss"
    reasons = dict(skipped)
    assert "chưa upload" in reasons["ck-c"] and "đã có trong sổ" in reasons["ck-d"]
    for t in todo:
        sl.add_row(rows, **t)
    assert len(rows) == 3


def test_batch_entries_glob(tmp_path):
    (tmp_path / "ck-lab-1.json").write_text("{}", encoding="utf-8")
    (tmp_path / "ck-lab-2.json").write_text("{}", encoding="utf-8")
    assert [e["spec"] for e in sl.batch_entries(["ck-lab-*"], tmp_path)] == ["ck-lab-1", "ck-lab-2"]
    with pytest.raises(SystemExit):
        sl.batch_entries(["khong-co-*"], tmp_path)
