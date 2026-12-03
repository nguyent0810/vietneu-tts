"""visual_ledger.community_refs (thiết kế 03/12 §2.10): né asset cộng đồng đã dùng trong 40 tập cùng kênh."""
import pytest

from tools.long import visual_ledger as VL


@pytest.fixture
def led(tmp_path, monkeypatch):
    monkeypatch.setattr(VL, "LEDGER", tmp_path / "visual_ledger.json")
    monkeypatch.setattr(VL, "OUT", tmp_path / "out")
    return tmp_path


def _row(media):
    return {"series": "bud", "script": ["Câu một."], "media": media, "visuals": {}}


SL = {"beats": [{"b": 1, "lines": [1], "role": "CHAR"}], "bible": {}, "opening_signature": "x"}


def test_entry_ghi_community_refs(led):
    media = {"1": {"kind": "museum", "ref": "si:ld1-a"}, "2": {"kind": "commons", "file": "File:A.jpg"},
             "3": {"kind": "ext", "ref": "europeana:/1/b"}, "4": {"kind": "pdvideo", "ref": "commons:File:V.webm"},
             "5": {"kind": "openverse", "ref": "ov:0000"}, "6": {"kind": "local", "path": "x.png"},
             "7": {"kind": "video", "provider": "pexels", "query": "q", "stock_source": {"provider": "pixabay", "id": 9}}}
    e = VL.entry(_row(media), SL, "bud", "2026-12-03", stock_ids=[{"id": 77, "query": "q"}, {"id": 5, "provider": "pixabay"}])
    assert e["community_refs"] == sorted({"si:ld1-a", "commons:File:A.jpg", "europeana:/1/b", "commons:File:V.webm",
                                          "ov:0000", "pixabay:9", "pexels:77", "pixabay:5"})
    assert e["pexels_ids"] == ["77"]   # PR 2: chỉ id Pexels (clip Pixabay/Coverr đi community_refs, không lẫn vào avoid Pexels)


def test_community_refs_cua_so_40_tap_cung_kenh(led):
    for i in range(45):
        VL.record(f"L_bud_{i}", _row({"1": {"kind": "museum", "ref": f"met:{i}"}}), SL, channel="bud",
                  day=f"2026-{1 + i // 28:02d}-{1 + i % 28:02d}")
    VL.record("L_fs_x", _row({"1": {"kind": "museum", "ref": "met:fs"}}), SL, channel="fs", day="2026-12-01")
    refs = VL.community_refs("bud")
    assert len(refs) == 40 and "met:44" in refs and "met:0" not in refs and "met:fs" not in refs
    assert "met:44" not in VL.community_refs("bud", exclude="L_bud_44")
    assert len(VL.community_refs("bud", n=3)) == 3


def test_pexels_ids_khong_doi(led):
    row = _row({"1": {"kind": "image", "provider": "pexels", "query": "lotus", "pexels_id": 12}})
    e = VL.entry(row, SL, "bud", "2026-12-03")
    assert e["pexels_ids"] == ["12"] and e["pexels_queries"] == ["lotus"]
    assert VL.avoid("bud")["pexels_ids"] == set()


def test_spec_id_commons_rong_tra_chuoi_rong(led):
    assert VL._spec_id({"kind": "commons"}) == "" and VL._spec_id({"kind": "commons", "file": ""}) == ""
    assert VL._spec_id({"kind": "commons", "file": "File:A.jpg"}) == "commons:File:A.jpg"
    assert VL.entry(_row({"1": {"kind": "commons"}}), SL, "bud", "2026-12-03")["community_refs"] == []


def test_stock_sidecar_provider_mac_dinh_pexels(led):
    (led / "out").mkdir()
    (led / "out/L_x.stock.json").write_text('[{"line": 1, "kind": "video", "query": "q", "id": "11"},'
                                            ' {"line": 2, "kind": "video", "query": "r", "id": "12", "provider": "pixabay"}]')
    e = VL.record("L_x", _row({}), SL, channel="bud", day="2026-12-03")
    assert e["pexels_ids"] == ["11"] and {"pexels:11", "pixabay:12"} <= set(e["community_refs"])
