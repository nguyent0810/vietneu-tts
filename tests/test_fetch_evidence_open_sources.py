"""Commons / Openverse / extmedia: fetch ghi `evidence`, trả Credit, đọc được cache cũ không evidence, và cache hit kiểm lại
giấy phép bằng cùng danh sách cho phép như lúc tải mới (review 03/12). HTTP giả, không mạng."""
import io
import json

import pytest
from PIL import Image

import hf_commons
import hf_evidence
import hf_extmedia
import hf_openverse

UUID = "0123abcd-0000-0000-0000-00000000abcd"


def _jpeg(w=60, h=40):
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (1, 2, 3)).save(buf, format="JPEG")
    return buf.getvalue()


def _no_net(*a, **k):
    raise AssertionError("không được gọi mạng")


def test_commons_fetch_ghi_evidence_va_cache_cu(monkeypatch, tmp_path):
    monkeypatch.setattr(hf_commons, "CACHE", tmp_path)
    ii = {"width": 4000, "height": 3000, "url": "https://up/x.jpg", "thumburl": "https://up/1920px-x.jpg",
          "descriptionurl": "https://commons.wikimedia.org/wiki/File:X.jpg",
          "extmetadata": {"LicenseShortName": {"value": "CC BY-SA 3.0"}, "Artist": {"value": "<a>Ai đó</a>"},
                          "LicenseUrl": {"value": "https://creativecommons.org/licenses/by-sa/3.0"}}}
    monkeypatch.setattr(hf_commons, "_api", lambda **p: {"query": {"pages": [{"imageinfo": [ii]}]}})
    monkeypatch.setattr(hf_commons, "_get", lambda url: _jpeg())
    path, credit = hf_commons.fetch("File:X.jpg", allow_by=True)
    ev = credit.evidence
    assert hf_evidence.validate(ev) == [] and ev["licence"]["family"] == "by-sa" and ev["modifications"] == ["resize"]
    assert ev["asset_id"] == "commons:File:X.jpg" and ev["page_url"].endswith("File:X.jpg") and ev["author"] == "Ai đó"
    assert json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))["evidence"]["source"] == "commons"
    path.with_suffix(".json").write_text(json.dumps({"file": "File:X.jpg", "license": "CC BY-SA 3.0", "credit": "cũ"}), encoding="utf-8")
    monkeypatch.setattr(hf_commons, "_api", _no_net)
    _, c2 = hf_commons.fetch("File:X.jpg", allow_by=True)
    assert c2 == "cũ" and c2.evidence is None


def _ov_record(lic="by"):
    return {"license": lic, "license_version": "2.0", "license_url": "https://creativecommons.org/licenses/by/2.0/",
            "url": "https://flickr/x.jpg", "thumbnail": "https://ov/t.jpg", "title": "Chùa", "creator": "Ai",
            "source": "flickr", "foreign_landing_url": "https://flickr.com/photos/1"}


def test_openverse_fetch_ghi_evidence_va_cache_cu(monkeypatch, tmp_path):
    monkeypatch.setattr(hf_openverse, "CACHE", tmp_path)
    monkeypatch.setattr(hf_openverse, "_get", lambda url: json.dumps(_ov_record()).encode() if url.endswith("/") else _jpeg())
    path, credit = hf_openverse.fetch(f"ov:{UUID}")
    assert hf_evidence.validate(credit.evidence) == [] and credit.evidence["page_url"] == "https://flickr.com/photos/1"
    assert credit.evidence["licence"]["family"] == "by"
    meta = path.with_suffix(".json")
    meta.write_text(json.dumps({"ref": f"ov:{UUID}", "license": "by", "credit": "cũ"}), encoding="utf-8")
    monkeypatch.setattr(hf_openverse, "_get", _no_net)
    _, c2 = hf_openverse.fetch(f"ov:{UUID}")
    assert c2 == "cũ" and c2.evidence is None


def test_openverse_cache_giay_phep_sai_hoac_thieu(monkeypatch, tmp_path):
    monkeypatch.setattr(hf_openverse, "CACHE", tmp_path)
    (tmp_path / f"{UUID}.jpg").write_bytes(_jpeg())
    meta = tmp_path / f"{UUID}.json"
    meta.write_text(json.dumps({"license": "by-nc", "credit": "x"}), encoding="utf-8")
    monkeypatch.setattr(hf_openverse, "_get", _no_net)
    with pytest.raises(ValueError):
        hf_openverse.fetch(f"ov:{UUID}")
    meta.write_text(json.dumps({"credit": "x"}), encoding="utf-8")        # thiếu giấy phép -> hỏi lại bản ghi
    monkeypatch.setattr(hf_openverse, "_get", lambda url: json.dumps(_ov_record("by-nd")).encode())
    with pytest.raises(ValueError):
        hf_openverse.fetch(f"ov:{UUID}")
    monkeypatch.setattr(hf_openverse, "_get", lambda url: json.dumps(_ov_record("cc0")).encode())
    assert hf_openverse.fetch(f"ov:{UUID}")[1] == "x"
    assert json.loads(meta.read_text(encoding="utf-8"))["license"] == "cc0"


def _ext_index(tmp_path, lic="CC BY 4.0"):
    (tmp_path / "index.json").write_text(json.dumps({"wellcome:a1": {
        "ref": "wellcome:a1", "title": "Lễ hội", "license": lic, "artist": "Wellcome Collection",
        "full": "https://iiif/a1/full/1920,/0/default.jpg", "page": "https://wellcomecollection.org/works/a1"}}), encoding="utf-8")


def test_extmedia_fetch_ghi_evidence_va_cache_cu(monkeypatch, tmp_path):
    monkeypatch.setattr(hf_extmedia, "CACHE", tmp_path)
    _ext_index(tmp_path)
    monkeypatch.setattr(hf_extmedia, "_get", lambda url: _jpeg())
    path, credit = hf_extmedia.fetch("wellcome:a1")
    assert hf_evidence.validate(credit.evidence) == [] and credit.evidence["source"] == "wellcome"
    meta = path.with_suffix(".json")
    meta.write_text(json.dumps({"license": "CC BY 4.0", "credit": "cũ"}), encoding="utf-8")
    monkeypatch.setattr(hf_extmedia, "_get", _no_net)
    _, c2 = hf_extmedia.fetch("wellcome:a1")
    assert c2 == "cũ" and c2.evidence is None


def test_extmedia_cache_giay_phep_sai_hoac_thieu(monkeypatch, tmp_path):
    monkeypatch.setattr(hf_extmedia, "CACHE", tmp_path)
    (tmp_path / "wellcome_a1.jpg").write_bytes(_jpeg())
    meta = tmp_path / "wellcome_a1.json"
    meta.write_text(json.dumps({"license": "CC BY-NC 4.0", "credit": "x"}), encoding="utf-8")
    monkeypatch.setattr(hf_extmedia, "_get", _no_net)
    with pytest.raises(ValueError):
        hf_extmedia.fetch("wellcome:a1")
    meta.write_text(json.dumps({"credit": "x"}), encoding="utf-8")
    _ext_index(tmp_path, lic="CC BY 4.0")    # chỉ mục cũ KHÔNG được tin: phải hỏi lại nguồn
    seen = []
    monkeypatch.setattr(hf_extmedia, "_json", lambda url, **p: seen.append(url) or {"locations": [{"license": {"id": "inc"}}]})
    with pytest.raises(ValueError):
        hf_extmedia.fetch("wellcome:a1")
    assert seen and "wellcomecollection" in seen[0]
