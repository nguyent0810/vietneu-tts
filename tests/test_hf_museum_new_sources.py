"""hf_museum: Smithsonian (si), Japan Search (jps), Rijksmuseum (rijks), strict, evidence (thiết kế 03/12 §2.3).
HTTP giả, khoá giả SECRET-…, không mạng."""
import io
import json
import urllib.error
import urllib.parse

import pytest
from PIL import Image

import hf_museum
import stock_image


class _Resp:
    def __init__(self, body):
        self._b = body

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def _jpeg(w=40, h=30):
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (9, 9, 9)).save(buf, format="JPEG")
    return buf.getvalue()


@pytest.fixture
def net(monkeypatch, tmp_path):
    env = tmp_path / ".env"
    env.write_text("SMITHSONIAN_API_KEY=SECRET-si\n", encoding="utf-8")
    monkeypatch.setattr(stock_image, "ENV_FILE", env)
    monkeypatch.setattr(hf_museum, "CACHE", tmp_path / "museum")
    monkeypatch.setattr(hf_museum.time, "sleep", lambda *_a, **_k: None)
    state = {"handler": None, "seen": [], "headers": []}

    def urlopen(req, timeout=60):
        state["seen"].append(req.full_url)
        state["headers"].append(dict(req.header_items()))
        body = state["handler"](req.full_url)
        if isinstance(body, Exception):
            raise body
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        return _Resp(body)

    monkeypatch.setattr(hf_museum.urllib.request, "urlopen", urlopen)
    return state


def _si(rid, unit="NMAA", access="CC0", w=3000, h=2800, title="Seated Buddha", mtype="Images"):
    media = {"type": mtype, "idsId": f"FS-{rid}", "thumbnail": "t",
             "resources": [{"label": "High-resolution JPEG", "url": "u", "width": w, "height": h}]}
    if access is not None:
        media["usage"] = {"access": access}
    return {"id": rid, "unitCode": unit, "title": title,
            "content": {"descriptiveNonRepeating": {"record_link": f"https://asia.si.edu/{rid}", "data_source": "National Museum of Asian Art",
                                                    "online_media": {"media": [media]}},
                        "freetext": {"date": [{"content": "8th century"}]}}}


def test_si_chi_nhan_cc0_don_vi_nghe_thuat_du_co(net):
    rows = [_si("ld1-a"), _si("ld1-b", unit="NMNHBOTANY"), _si("ld1-c", access=None), _si("ld1-d", w=800, h=600),
            _si("ld1-e", title="Human skull")]
    net["handler"] = lambda url: {"response": {"rows": rows}}
    out = hf_museum.search("Buddha", 6, sources=("si",), strict=True)
    assert [c["ref"] for c in out] == ["si:ld1-a"]
    q = urllib.parse.unquote_plus(net["seen"][0])
    assert "unit_code:(NMAA OR" in q and 'online_media_type:"Images"' in q
    assert out[0]["img"] == "https://ids.si.edu/ids/deliveryService?id=FS-ld1-a&max=2600"
    assert out[0]["credit"] == "Seated Buddha — Smithsonian National Museum of Asian Art, CC0"
    assert out[0]["page"] == "https://asia.si.edu/ld1-a" and out[0]["w"] == 3000


def test_si_info_kiem_lai_giay_phep_luc_tai(net):
    net["handler"] = lambda url: {"response": _si("ld1-x", access="Usage conditions apply")}
    with pytest.raises(ValueError):
        hf_museum.fetch("si:ld1-x")


def test_si_khong_lo_khoa_khi_loi(net, capsys):
    def h(url):
        raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)
    net["handler"] = h
    assert hf_museum.search("Buddha", 6, sources=("si",)) == []
    err = capsys.readouterr().err
    assert "si lỗi" in err and "SECRET" not in err
    with pytest.raises(urllib.error.HTTPError):
        hf_museum.search("Buddha", 6, sources=("si",), strict=True)
    assert len([u for u in net["seen"] if "api.si.edu" in u]) == 2   # 429 ném ngay, không thử lại
    # tải thành công: sidecar + evidence không chứa khoá
    jpeg = _jpeg(1800, 1700)
    net["handler"] = lambda url: jpeg if "ids.si.edu" in url else {"response": _si("ld1-ok")}
    path, credit = hf_museum.fetch("si:ld1-ok")
    side = path.with_suffix(".json").read_text(encoding="utf-8")
    assert "SECRET" not in side and credit.evidence and "SECRET" not in json.dumps(credit.evidence)
    assert credit.evidence["licence"]["family"] == "cc0" and credit.evidence["source"] == "smithsonian"


def _jps(i, title="釈迦如来坐像", rights="ccby", db="cobas", access="internet", url=True, provider="tnm", desc=""):
    c = {"title": title, "titleEn": "", "description": desc, "contentsRightsType": rights, "database": db,
         "contentsAccess": access, "linkUrl": f"https://colbase.nich.go.jp/{i}", "provider": provider}
    if url:
        c["contentsUrl"] = [f"https://colbase.nich.go.jp/media/slideshow_s/{i}.jpg"]
    return {"id": f"{db}-{i}", "common": c}


def test_jps_chi_cobas_quyen_mo_va_tu_khoa_trong_tieu_de(net):
    items = [_jps(1), _jps(2, rights="incr"), _jps(3, db="dignl"), _jps(4, title="阿弥陀如来"), _jps(5, title="釈迦春画"),
             _jps(6, access="local"), _jps(7, url=False), _jps(8, title="仏像", desc="釈迦の像")]
    net["handler"] = lambda url: {"list": items}
    out = hf_museum.search("釈迦", 6, sources=("jps",), strict=True)
    assert [c["ref"] for c in out] == ["jps:cobas-1", "jps:cobas-8"]
    q = net["seen"][0]
    assert "f-rights=com" in q and "f-db=cobas" in q


def test_jps_anh_goc_bo_slideshow_s_va_credit_colbase(net):
    jpeg = _jpeg(1709, 3000)
    net["handler"] = lambda url: jpeg if url.endswith(".jpg") else _jps(1)
    path, credit = hf_museum.fetch("jps:cobas-1")
    side = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    assert "slideshow_s/" not in side["img"]
    assert "ColBase (https://colbase.nich.go.jp/)" in credit and "Tokyo National Museum" in credit
    assert credit.evidence["licence"]["attribution_required"] is True and credit.evidence["source"] == "japansearch"
    assert credit.evidence["page_url"] == "https://colbase.nich.go.jp/1"


def test_jps_anh_goc_hong_thi_lui_ve_slideshow(net, tmp_path):
    jpeg = _jpeg()

    def h(url):
        if "slideshow_s" in url:
            return jpeg
        if url.endswith(".jpg"):
            return urllib.error.HTTPError(url, 404, "nf", {}, None)
        return _jps(2)
    net["handler"] = h
    path, _ = hf_museum.fetch("jps:cobas-2")
    assert "slideshow_s" in json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))["img"]


def test_jps_ndl_can_so_trang(net):
    rec = {"id": "dignl-1", "common": {"title": "暦", "contentsRightsType": "pdm", "iiifUrl": "https://ndl/manifest",
                                       "linkUrl": "https://dl.ndl.go.jp/1"}}
    canvases = [{"images": [{"resource": {"service": {"@id": f"https://ndl/iiif/{n}"}}}]} for n in range(1, 8)]
    jpeg = _jpeg()

    def h(url):
        if url.endswith("default.jpg"):
            return jpeg
        if "manifest" in url:
            return {"sequences": [{"canvases": canvases}]}
        return rec
    net["handler"] = h
    with pytest.raises(ValueError, match="số trang"):
        hf_museum.fetch("jps:dignl-1")
    path, credit = hf_museum.fetch("jps:dignl-1#5")
    assert json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))["img"] == "https://ndl/iiif/5/full/1920,/0/default.jpg"


def _rijks(lic):
    def h(url):
        if "search/collection" in url:
            return {"orderedItems": [{"id": "https://id.rijksmuseum.nl/200"}, {"id": "https://id.rijksmuseum.nl/201"}]}
        if url.endswith("/200") or url.endswith("/201"):
            oid = url.rsplit("/", 1)[-1]
            return {"identified_by": [{"type": "Identifier", "content": "RP-1"}, {"type": "Name", "content": f"Borobudur {oid}"}],
                    "produced_by": {"timespan": {"identified_by": [{"content": "1870"}]}},
                    "shows": [{"id": f"https://id.rijksmuseum.nl/vis{oid}"}]}
        if "/vis" in url:
            oid = url.rsplit("vis", 1)[-1]
            return {"subject_to": [{"classified_as": [{"id": lic(oid)}]}],
                    "digitally_shown_by": [{"id": f"https://id.rijksmuseum.nl/dig{oid}"}]}
        if "/dig" in url:
            return {"access_point": [{"id": "https://iiif.micr.io/abc/full/max/0/default.jpg"}]}
        raise AssertionError(url)
    return h


def test_rijks_ba_buoc_va_chi_public_domain(net):
    net["handler"] = _rijks(lambda oid: "https://creativecommons.org/publicdomain/mark/1.0/" if oid == "201"
                            else "http://rightsstatements.org/vocab/InC/1.0/")
    out = hf_museum.search("Borobudur", 6, sources=("rijks",), strict=True)
    assert [c["ref"] for c in out] == ["rijks:201"]
    assert out[0]["img"].startswith("https://iiif.micr.io/") and out[0]["title"] == "Borobudur 201"
    assert out[0]["credit"] == "Borobudur 201 — Rijksmuseum, Public domain"
    assert all(h.get("Accept") == "application/ld+json" for h in net["headers"])


def test_search_strict_nem_loi_nguon(net, capsys):
    def h(url):
        raise urllib.error.HTTPError(url, 503, "down", {}, None)
    net["handler"] = h
    with pytest.raises(urllib.error.HTTPError):
        hf_museum.search("x", 2, sources=("jps",), strict=True)
    assert hf_museum.search("x", 2, sources=("jps",)) == []
    assert "jps lỗi" in capsys.readouterr().err


def test_search_mac_dinh_van_ba_nguon_cu(net):
    net["handler"] = lambda url: {"data": [], "objectIDs": []}
    hf_museum.search("buddha")
    assert net["seen"] and not [u for u in net["seen"] if "si.edu" in u or "jpsearch" in u or "rijksmuseum" in u]


def test_fetch_ghi_evidence_va_cache_cu_van_doc_duoc(net, tmp_path):
    jpeg = _jpeg()
    obj = {"isPublicDomain": True, "primaryImage": "https://img/1.jpg", "title": "Buddha", "objectDate": "",
           "creditLine": "Gift", "objectURL": "https://www.metmuseum.org/art/collection/search/1"}
    net["handler"] = lambda url: jpeg if url.endswith(".jpg") else obj
    path, credit = hf_museum.fetch("met:1")
    assert credit == "Buddha — The Met, Gift (CC0)"
    import hf_evidence
    assert hf_evidence.validate(credit.evidence) == []
    assert credit.evidence["page_url"].startswith("https://www.metmuseum.org/")
    side = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    assert side["evidence"]["asset_id"] == "met:1" and "_record" not in side
    old = hf_museum.CACHE / "met_2.json"
    (hf_museum.CACHE / "met_2.jpg").write_bytes(jpeg)
    old.write_text(json.dumps({"credit": "Cũ — The Met (CC0)"}), encoding="utf-8")
    p2, c2 = hf_museum.fetch("met:2")
    assert c2 == "Cũ — The Met (CC0)" and c2.evidence is None


# ---------------- vòng sửa review 03/12 ----------------
def _cache(ref, meta, jpeg=None):
    import re as _re
    hf_museum.CACHE.mkdir(parents=True, exist_ok=True)
    safe = _re.sub(r"[^\w]+", "_", ref)
    (hf_museum.CACHE / f"{safe}.jpg").write_bytes(jpeg or _jpeg())
    (hf_museum.CACHE / f"{safe}.json").write_text(json.dumps(meta), encoding="utf-8")


def test_cache_giay_phep_khong_hop_le_bi_chan(net):
    net["handler"] = lambda url: pytest.fail(f"không được gọi mạng: {url}")
    _cache("si:nc", {"credit": "x", "license": "CC BY-NC 4.0"})
    with pytest.raises(ValueError, match="không còn hợp lệ"):
        hf_museum.fetch("si:nc")
    _cache("met:by", {"credit": "x", "license": "CC BY 4.0"})          # Met chỉ CC0
    with pytest.raises(ValueError):
        hf_museum.fetch("met:by")
    _cache("jps:cobas-7", {"credit": "ColBase", "license": "CC BY 4.0"})   # ColBase: CC BY hợp lệ
    assert hf_museum.fetch("jps:cobas-7")[1] == "ColBase"
    _cache("rijks:9", {"credit": "R", "license": "Public Domain Mark 1.0"})
    assert hf_museum.fetch("rijks:9")[1] == "R"


def test_cache_cu_thieu_giay_phep_kiem_lai_ho_so_quyen(net):
    obj = {"isPublicDomain": True, "primaryImage": "https://img/3.jpg", "title": "Buddha", "creditLine": "Gift"}
    net["handler"] = lambda url: obj if "/objects/" in url else pytest.fail(url)
    _cache("met:3", {"credit": "Cũ — The Met (CC0)"})
    path, credit = hf_museum.fetch("met:3")
    assert credit == "Cũ — The Met (CC0)" and credit.evidence is None
    side = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    assert side["license"] == "CC0" and side["credit"] == "Cũ — The Met (CC0)"
    net["seen"].clear()
    hf_museum.fetch("met:3")
    assert net["seen"] == []                                   # lần sau đọc giấy phép trong cache, không gọi mạng
    net["handler"] = lambda url: {**obj, "isPublicDomain": False}
    _cache("met:4", {"credit": "Cũ"})
    with pytest.raises(ValueError):
        hf_museum.fetch("met:4")


def test_jps_ndl_trang_0_va_vuot_bien(net):
    rec = {"id": "dignl-1", "common": {"title": "暦", "contentsRightsType": "pdm", "iiifUrl": "https://ndl/manifest"}}
    canvases = [{"images": [{"resource": {"service": {"@id": f"https://ndl/iiif/{n}"}}}]} for n in range(1, 4)]
    net["handler"] = lambda url: {"sequences": [{"canvases": canvases}]} if "manifest" in url else rec
    with pytest.raises(ValueError, match="≥ 1"):
        hf_museum.fetch("jps:dignl-1#0")
    with pytest.raises(ValueError, match="vượt quá 3"):
        hf_museum.fetch("jps:dignl-1#4")


def test_rijks_gop_title_khi_description_thieu(net):
    base = _rijks(lambda oid: "https://creativecommons.org/publicdomain/mark/1.0/")

    def h(url):
        if "search/collection" in url and "description=" in url:
            return {"orderedItems": [{"id": "https://id.rijksmuseum.nl/200"}]}
        if "search/collection" in url and "title=" in url:
            return {"orderedItems": [{"id": "https://id.rijksmuseum.nl/200"}, {"id": "https://id.rijksmuseum.nl/201"}]}
        return base(url)
    net["handler"] = h
    out = hf_museum.search("Annam", 2, sources=("rijks",), strict=True)
    assert [c["ref"] for c in out] == ["rijks:200", "rijks:201"]   # gộp, giữ thứ tự, bỏ trùng


def test_si_boc_ngoac_cum_nhieu_tu(net):
    net["handler"] = lambda url: {"response": {"rows": []}}
    hf_museum.search("incense burner", 6, sources=("si",), strict=True)
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(net["seen"][0]).query)["q"][0]
    assert q.startswith('(incense burner) AND online_media_type:"Images"')


def test_safe_url_ma_hoa_khoang_trang_giu_percent_va_query():
    """F2 07/12: Met trả `.../original/30 DP130034R1_61C.jpg` -> urllib "URL can't contain control characters"."""
    import hf_museum
    assert hf_museum.safe_url("https://images.metmuseum.org/CRDImages/as/original/30 DP130034R1_61C.jpg") == \
        "https://images.metmuseum.org/CRDImages/as/original/30%20DP130034R1_61C.jpg"
    u = "https://a.org/x%20y/z.jpg?id=1&q=a+b#f"
    assert hf_museum.safe_url(u) == u
    assert hf_museum.safe_url(" https://a.org/t\tab.jpg\n") == "https://a.org/t%09ab.jpg"
