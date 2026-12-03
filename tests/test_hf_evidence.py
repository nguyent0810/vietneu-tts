"""hf_evidence (thiết kế 03/12 §2.2, §4): Credit là str, scrub khoá, chuẩn hoá giấy phép, snapshot theo nội dung."""
import json
from datetime import datetime, timezone

import pytest
from PIL import Image

import hf_evidence as E


def test_credit_la_str_va_mang_evidence():
    c = E.Credit("Tượng — The Met (CC0)", {"source": "met"})
    assert c == "Tượng — The Met (CC0)" and isinstance(c, str)
    assert json.dumps(c) == json.dumps("Tượng — The Met (CC0)")
    assert c.split(" — ")[0] == "Tượng" and c.evidence == {"source": "met"}
    assert E.Credit("x").evidence is None


def test_scrub_che_khoa_trong_url_va_loi():
    s = E.scrub("https://a/?q=1&api_key=SECRET-1&wskey=SECRET-2 key=SECRET-3 token=SECRET-4 Bearer SECRET-5")
    assert "SECRET" not in s and s.count("***") == 5 and "q=1" in s


def test_licence_chuan_hoa_va_chan_nc_nd():
    by_sa = E.licence("CC BY-SA 4.0")
    assert by_sa["family"] == "by-sa" and by_sa["attribution_required"] and "by-sa/4.0" in by_sa["url"]
    assert E.licence("CC0")["family"] == "cc0" and not E.licence("CC0")["attribution_required"]
    assert E.licence("Public Domain Mark 1.0")["family"] == "pdm"
    assert E.licence("Public domain")["family"] == "pd"
    assert E.licence("CC BY 4.0", basis="ColBase")["family"] == "by"
    assert E.licence("Pexels License")["family"] == "platform"
    for bad in ("CC BY-NC 4.0", "CC BY-ND 2.0", "All rights reserved"):
        with pytest.raises(ValueError):
            E.licence(bad)


def test_snapshot_theo_noi_dung_khong_ghi_trung(tmp_path, monkeypatch):
    monkeypatch.setattr(E, "SNAP_DIR", tmp_path / "snap")
    a = E.snapshot({"b": 1, "a": 2}, kind="api_record", url="https://x/?api_key=SECRET-1")
    b = E.snapshot({"a": 2, "b": 1}, kind="api_record", url="https://x/")
    assert a["sha256"] == b["sha256"] and len(list((tmp_path / "snap").iterdir())) == 1
    assert "SECRET" not in a["url"] and a["kind"] == "api_record"


def _ev(tmp_path, **kw):
    img = tmp_path / "a.jpg"
    Image.new("RGB", (40, 30)).save(img)
    base = dict(source="smithsonian", asset_id="si:1", page_url="https://asia.si.edu/x", licence=E.licence("CC0 1.0"),
                snapshot={"kind": "api_record", "sha256": "0" * 64, "path": "p", "url": ""},
                source_url="https://ids.si.edu/?id=1&api_key=SECRET-9", source_bytes=b"abc", local=img, credit="c",
                now=datetime(2026, 12, 3, 9, 0, tzinfo=timezone.utc))
    base.update(kw)
    return E.record(**base)


def test_record_du_truong_va_validate(tmp_path):
    ev = _ev(tmp_path)
    assert E.validate(ev) == [] and ev["file"]["w"] == 40 and ev["downloaded_utc"] == "2026-12-03T09:00:00Z"
    assert "SECRET" not in json.dumps(ev)
    assert "thiếu page_url" in E.validate(_ev(tmp_path, page_url=""))
    ev2 = _ev(tmp_path, source_bytes=None)
    assert ev2["file"]["source_sha256"] is None and ev2["file"]["local_sha256"] and E.validate(ev2) == []
    ev2["file"]["local_sha256"] = None
    assert any("source_sha256" in e for e in E.validate(ev2))


def test_description_lines_day_du_va_gon():
    sa = {"source": "commons", "title": "Chùa", "author": "Ai đó", "page_url": "https://c/1", "line": 3,
          "licence": E.licence("CC BY-SA 4.0"), "modifications": ["resize", "crop"]}
    cc0 = [{"source": "smithsonian", "title": f"Tượng {i}", "page_url": f"https://s/{i}", "line": i,
            "licence": E.licence("CC0 1.0"), "modifications": []} for i in range(3)]
    stock = [{"source": "pexels", "author": f"Tác giả {i}", "page_url": f"https://p/{i}", "line": 10 + i,
              "licence": E.licence("Pexels License"), "modifications": []} for i in range(14)]
    full = E.description_lines([sa, *cc0])
    assert any("phần đã chỉnh phát hành theo CC BY-SA 4.0" in x for x in full)
    assert "• Smithsonian — Tượng 0 (CC0 1.0): https://s/0" in full
    short = E.description_lines([sa, *cc0, *stock], compact=True)
    assert "• Smithsonian (CC0 1.0): 3 tư liệu" in short
    assert any(x.startswith("• Wikimedia Commons — Chùa") for x in short)   # bắt buộc ghi công: giữ từng dòng
    st = next(x for x in short if x.startswith("• Pexels"))
    assert "Tác giả 11" in st and "Tác giả 12" not in st and "và 2 tác giả khác" in st


def test_licence_attribution_sharealike_va_hau_to_cc():
    assert E.licence("Attribution-ShareAlike 4.0")["family"] == "by-sa"
    assert E.licence("Attribution")["family"] == "by"
    for name, fam in (("CC BY-SA 3.0 Unported", "by-sa"), ("CC BY 4.0 International", "by"),
                      ("CC-BY-SA-3.0-migrated", "by-sa"), ("CC BY 2.0 Generic", "by"), ("CC BY-SA 3.0 igo", "by-sa")):
        assert E.licence(name)["family"] == fam, name
    with pytest.raises(ValueError):
        E.licence("CC BY-NC-SA 3.0 Unported")
