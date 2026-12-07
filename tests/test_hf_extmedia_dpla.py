"""DPLA làm nguồn ảnh tĩnh thứ 10 (PO 04/12): rightsCategory + danh sách trắng URL quyền, lọc chiến tranh, ảnh lớn nhất,
bằng chứng, không lộ khoá. HTTP giả, không mạng."""
import io
import json

import pytest
from PIL import Image

import hf_evidence
import hf_extmedia
import stock_image
from tools.long import media_plan as M
from tools.long import rebalance_config as RC


def _doc(i, rights, title="Pagoda at Hue", subject=("Temples",), obj=None, provider="Smithsonian Institution", **kw):
    d = {"id": f"id{i}", "rights": rights, "rightsCategory": "Unlimited Re-Use",
         "object": obj or f"https://ids.si.edu/ids/deliveryService/id/ark:/x{i}/90",
         "isShownAt": f"https://collections.si.edu/{i}", "provider": {"name": provider},
         "dataProvider": {"name": "Freer Gallery of Art"},
         "sourceResource": {"title": [title], "subject": [{"name": s} for s in subject], "description": ["d"]}}
    d.update(kw)
    return d


def _jpg(size):
    b = io.BytesIO()
    Image.new("RGB", size, (90, 120, 60)).save(b, "JPEG")
    return b.getvalue()


class _Resp:
    def __init__(self, b):
        self._b = b

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


@pytest.fixture
def net(monkeypatch, tmp_path):
    monkeypatch.setattr(hf_extmedia, "CACHE", tmp_path / "ext")
    monkeypatch.setattr(hf_extmedia.time, "sleep", lambda *_a, **_k: None)
    env = tmp_path / ".env"
    env.write_text("DPLA_KEY=SECRET-dpla\n", encoding="utf-8")
    monkeypatch.setattr(stock_image, "ENV_FILE", env)
    seen, routes = [], {}

    def urlopen(req, timeout=90):
        url = req.full_url
        seen.append(url)
        for k, v in routes.items():
            if k in url:
                if isinstance(v, Exception):
                    raise v
                return _Resp(v if isinstance(v, bytes) else json.dumps(v).encode())
        raise OSError("404 " + url)
    monkeypatch.setattr(hf_extmedia.urllib.request, "urlopen", urlopen)
    return seen, routes


def test_quyen_danh_sach_trang_va_loc_chien_tranh(net, capsys):
    seen, routes = net
    routes["api.dp.la/v2/items"] = {"count": 9, "docs": [
        _doc(1, "http://creativecommons.org/publicdomain/mark/1.0/"),
        _doc(2, "http://rightsstatements.org/vocab/NoC-US/1.0/"),
        _doc(3, "https://creativecommons.org/licenses/by/4.0/"),
        _doc(4, "http://creativecommons.org/licenses/by-sa/3.0/"),
        _doc(5, "http://rightsstatements.org/vocab/NKC/1.0/"),
        _doc(6, "http://rightsstatements.org/vocab/InC/1.0/"),
        _doc(7, "http://creativecommons.org/licenses/by-nc/4.0/"),
        _doc(8, "Public domain, do what you like"),
        _doc(9, "http://creativecommons.org/publicdomain/zero/1.0/", title="Soldiers at training Bn, Viet Nam",
             provider="National Archives and Records Administration"),
        _doc(10, "http://creativecommons.org/publicdomain/zero/1.0/", subject=("Vietnam War, 1961-1975",)),
        _doc(11, "http://creativecommons.org/publicdomain/zero/1.0/", rightsCategory="Permission Required"),
    ]}
    got = hf_extmedia.search("pagoda", srcs=("dpla",))
    assert [g["ref"] for g in got] == ["dpla:id1", "dpla:id2", "dpla:id3", "dpla:id4"]
    assert [g["license"] for g in got] == ["Public Domain Mark 1.0", "No Copyright - United States", "CC BY 4.0", "CC BY-SA 3.0"]
    assert "rightsCategory=Unlimited+Re-Use" in seen[-1] and "api_key=SECRET-dpla" in seen[-1]
    idx = (hf_extmedia.CACHE / "index.json").read_text(encoding="utf-8")
    assert "SECRET" not in idx and "dpla:id1" in idx
    assert "SECRET" not in capsys.readouterr().out
    assert all(hf_extmedia.licence_ok(g["license"]) for g in got)


def test_thieu_khoa_strict_nem_loi_khong_lo_khoa(net, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(stock_image, "ENV_FILE", tmp_path / "khong.env")
    monkeypatch.delenv("DPLA_KEY", raising=False)
    assert hf_extmedia.search("x", srcs=("dpla",)) == []
    with pytest.raises(RuntimeError):
        hf_extmedia.search("x", srcs=("dpla",), strict=True)
    out = capsys.readouterr()
    assert "dpla lỗi" in out.out and "SECRET" not in out.out + out.err


def test_loi_http_co_khoa_khong_lo_khoa(net, capsys):
    import urllib.error
    from email.message import Message
    seen, routes = net
    routes["api.dp.la/v2/items"] = urllib.error.HTTPError("https://api.dp.la/v2/items?api_key=SECRET-dpla", 500, "boom",
                                                          Message(), None)
    assert hf_extmedia.search("x", srcs=("dpla",)) == []
    with pytest.raises(ValueError) as ei:          # tra bản ghi lúc tải (chỉ mục trống) -> ValueError, không lộ khoá
        hf_extmedia.fetch("dpla:nope")
    out = capsys.readouterr()
    assert "SECRET" not in out.out + out.err + str(ei.value)


def test_nhieu_muc_quyen_phai_deu_hop_le():
    ok = _doc(1, ["http://creativecommons.org/publicdomain/zero/1.0/", "http://rightsstatements.org/vocab/NoC-US/1.0/"])
    bad = _doc(2, ["http://creativecommons.org/publicdomain/zero/1.0/", "http://rightsstatements.org/vocab/InC/1.0/"])
    assert hf_extmedia._dpla(ok)["license"] == "CC0" and hf_extmedia._dpla(bad) is None


def test_nypl_regex_va_luon_thu_object_cuoi(net):
    seen, routes = net
    c = hf_extmedia.dpla_candidates({"thumb": "https://images.nypl.org/index.php?format=jpg&t=t&id=x1"})
    assert c[0] == "https://images.nypl.org/index.php?format=jpg&t=w&id=x1"
    r = {"ref": "dpla:z", "iiif": "", "shown_by": "https://a/shown.html",
         "thumb": "http://cdm1.contentdm.oclc.org/utils/getthumbnail/collection/c/id/1"}
    cands = hf_extmedia.dpla_candidates(r)
    assert len(cands) == 3
    routes["getthumbnail"] = _jpg((300, 200))       # chỉ object gốc tải được; URL đầu hỏng, trần 1 lượt vẫn thử object
    hf_extmedia.DPLA_MAX_TRIES, old = 1, hf_extmedia.DPLA_MAX_TRIES
    try:
        url, raw, im = hf_extmedia._dpla_largest(r)
    finally:
        hf_extmedia.DPLA_MAX_TRIES = old
    assert url == r["thumb"] and im.size == (300, 200)


def test_ung_vien_url_anh_lon():
    r = {"ref": "dpla:a", "thumb": "http://cdm1.contentdm.oclc.org/utils/getthumbnail/collection/imc/id/19422",
         "shown_by": "https://x/full.jpg"}
    c = hf_extmedia.dpla_candidates(r)
    assert c == ["https://x/full.jpg", "http://cdm1.contentdm.oclc.org/digital/iiif/imc/19422/full/!2400,2400/0/default.jpg",
                 r["thumb"]]
    si = hf_extmedia.dpla_candidates({"thumb": "https://ids.si.edu/ids/deliveryService/id/ark:/65665/m3a/90"})
    assert si[0] == "https://ids.si.edu/ids/deliveryService/id/ark:/65665/m3a?max=2400"
    assert hf_extmedia.dpla_candidates({"thumb": "https://ids.si.edu/ids/deliveryService?id=FS-1"})[0] == \
        "https://ids.si.edu/ids/deliveryService?id=FS-1&max=2400"
    duke = hf_extmedia.dpla_candidates({"thumb": "https://r.duke.edu/iiif/ark:/1/x/full/!350,350/0/default.jpg"})
    assert duke[0] == "https://r.duke.edu/iiif/ark:/1/x/full/!2400,2400/0/default.jpg"


def test_fetch_lay_anh_lon_nhat_va_bang_chung(net):
    seen, routes = net
    routes["api.dp.la/v2/items"] = {"docs": [_doc(1, "https://creativecommons.org/licenses/by/4.0/",
                                                  iiifManifest="https://iiif.example/manifest.json")]}
    hf_extmedia.search("pagoda", srcs=("dpla",))
    routes["iiif.example/manifest.json"] = {"sequences": [{"canvases": [{"images": [{"resource": {
        "@id": "https://iiif.example/img/full/full/0/default.jpg", "service": {"@id": "https://iiif.example/img"}}}]}]}]}
    routes["iiif.example/img/full/!2400"] = _jpg((1200, 900))
    routes["max=2400"] = _jpg((1800, 1200))
    routes["/90"] = _jpg((90, 60))
    path, credit = hf_extmedia.fetch("dpla:id1")
    with Image.open(path) as im:
        assert im.size == (1800, 1200)       # bản lớn nhất trong các URL ứng viên
    ev = credit.evidence
    assert ev["source"] == "dpla" and ev["page_url"] == "https://collections.si.edu/1"
    assert ev["licence"]["family"] == "by" and ev["licence"]["url"] == "https://creativecommons.org/licenses/by/4.0/"
    assert ev["institution"] == "Freer Gallery of Art" and "Unlimited Re-Use" in ev["licence"]["basis"]
    assert hf_evidence.validate(ev) == []
    assert "DPLA (Freer Gallery of Art)" in str(credit)
    side = path.with_suffix(".json").read_text(encoding="utf-8")
    assert "SECRET" not in side and "SECRET" not in path.name
    lines = hf_evidence.description_lines([ev])
    assert lines[0].startswith("• Digital Public Library of America — Pagoda at Hue")


def test_noc_us_la_ho_pd():
    L = hf_evidence.licence("No Copyright - United States")
    assert L["family"] == "pd" and not L["attribution_required"] and "NoC-US" in L["url"]
    assert hf_extmedia.dpla_rights("https://rightsstatements.org/vocab/NoC-NC/1.0/") is None
    assert hf_extmedia.dpla_rights("http://creativecommons.org/licenses/by-nd/4.0/") is None


def test_dpla_dang_ky_trong_dao_dien():
    assert RC.SOURCE_REGISTRY["dpla"] == {"kind": "community_image", "per_channel": False, "cap": None, "env": "DPLA_KEY"}
    assert "dpla" in M.STILL_ADAPTERS and RC.PUBLIC_QUERY_STYLE["dpla"] == "core"
    for prof, row in RC.PUBLIC_STILL_ORDER.items():
        for role, order in row.items():
            if "dpla" in order:   # sau bảo tàng gốc CC0 (kho gộp), không ở ba nguồn đầu
                assert order.index("dpla") >= 3, (prof, role)
    assert "dpla" not in RC.PUBLIC_STILL_ORDER["bud"]["CHAR"]
    assert hf_extmedia.archive_rejected("US Navy helicopter") and not hf_extmedia.archive_rejected("Warren pagoda")


def test_chi_lay_ban_ghi_loai_anh(net):
    """F2 07/12: "mandala"/"lotus" khớp thẻ nhập tịch, vận đơn (type text) -> tải hỏng hàng loạt. Lọc ở API và ở parser."""
    seen, routes = net
    pd = "http://creativecommons.org/publicdomain/zero/1.0/"
    routes["api.dp.la/v2/items"] = {"count": 3, "docs": [
        _doc(1, pd, sourceResource={"title": ["Mandala"], "type": ["image"]}),
        _doc(2, pd, sourceResource={"title": ["Mandala, Santo"], "type": ["text"]}),
        _doc(3, pd, sourceResource={"title": ["Lotus pond"]}),            # thiếu type: giữ (không đoán)
    ]}
    got = hf_extmedia.search("mandala", srcs=("dpla",))
    assert [g["ref"] for g in got] == ["dpla:id1", "dpla:id3"]
    assert "sourceResource.type=image" in seen[-1]
