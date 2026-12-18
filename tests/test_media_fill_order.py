"""Thứ tự lấp hình PO 18/12 (`archival_first`): tư liệu thật -> AI -> b-roll chung hợp cảm xúc câu -> tái dùng (crop chỉ cho
mô-típ, trần 10 % giây); nguồn NASA / Library of Congress / Internet Archive; báo cáo tỉ lệ ở `media_plan.py check`.
HTTP giả, không mạng."""
import io
import json

import pytest
from PIL import Image

import hf_evidence
import hf_extmedia
from tools import long_media_mix as LMM
from tools.long import media_plan as M
from tools.long import rebalance_config as RC
from tools.long import shotlist as S

CYCLE = ["ESTAB", "CHAR", "INSERT", "SYMBOL", "CHAR", "REACT", "INSERT", "CHAR", "SYMBOL", "PLACE",
         "CHAR", "INSERT", "CALLBACK", "CHAR", "SYMBOL", "DATA", "CHAR", "INSERT", "BREATH", "CHAR"]


def make_sl(chapters=4, per=20, hold=6.0):
    beats, line, b = [], 1, 1
    for ch in range(chapters):
        if ch:
            beats.append({"b": b, "lines": [line], "role": "CHAPTER", "source": "chapter", "hold_s": 1.0, "cast": [],
                          "fact_terms": [], "transition_in": "dip_black", "role_reason": ""})
            b += 1; line += 1
        for k in range(per):
            role = CYCLE[k % len(CYCLE)]
            beats.append({"b": b, "lines": [line], "role": role, "source": S.ROLE_SOURCE[role], "hold_s": hold,
                          "cast": ["chú Hòa"] if role in ("CHAR", "REACT") else [],
                          "fact_terms": ["tam tai"] if role == "DATA" else [], "motif": "tờ lịch" if role == "CALLBACK" else "",
                          "transition_in": "cut", "role_reason": ""})
            b += 1; line += 1
    sl = {"id": "L_bud_t", "version": 1, "script_sha1": "0" * 40, "factpack_sha1": "0" * 40,
          "bible": {"world": "", "world_en": "", "cast": {"chú Hòa": ""}, "props": [], "palette": {}, "negative": [],
                    "motifs": [], "llm_todo": []}, "beats": beats, "warnings": []}
    sl["quota"] = S.quota(beats)
    return sl


def have_half(sl):
    return {S.beat_image(b) for b in sl["beats"] if b["source"] in ("ai", "flow") and b["b"] % 2 == 0}


CROP_VIAS = {"crop", "face", "detail", "estab", "pano"}


# ---------------- shotlist.rebalance ----------------
def test_mac_dinh_la_archival_first_tu_lieu_truoc_ai():
    assert RC.PRIORITY == "archival_first"
    sl = make_sl()
    out = S.rebalance(sl, have=have_half(sl), capacity={"images": 999, "clips": 0}, profile="bud")
    rb = out["rebalance"]
    assert rb["priority"] == "archival_first" and rb["caps"]["reuse"] == RC.REUSE_FILL_CAP
    arch = [b for b in out["beats"] if b.get("archival")]
    assert arch and rb["archival_first"] == len(arch) == rb["community"]
    assert all(b["source"] == "public" and b.get("community") for b in arch)          # bước 1 chỉ tư liệu, không stock
    assert not [b for b in out["beats"] if b["source"] == "pexels" and b["source_plan"] != "pexels"]   # còn lượt AI: không b-roll
    assert not [b for b in out["beats"] if b["source"] == "reuse"]                   # còn lượt AI: không tái dùng
    assert not [b for b in arch if b["role"] in ("REACT", "CALLBACK", "DATA")]
    assert rb["ai_needed"] == rb["demand"] - rb["archival_first"]


def test_fs_char_khong_lay_tu_lieu_mo_bai_chi_phim():
    sl = make_sl()
    out = S.rebalance(sl, have=set(), capacity={"images": 999, "clips": 0}, profile="fs")
    arch = [b for b in out["beats"] if b.get("archival")]
    assert not [b for b in arch if b["role"] == "CHAR"]
    t, t0 = 0.0, {}
    for b in out["beats"]:
        t0[b["b"]] = t; t += b["hold_s"]
    assert all((b["source"], b["via"]) == ("public", "pdvideo") for b in arch if t0[b["b"]] < RC.OPENING_S)


def test_het_luot_ai_kho_roi_broll_roi_moi_tai_dung_khong_crop_ngoai_mo_tip():
    sl = make_sl()
    asked = []

    def library(beat, text, prompt, taken):
        asked.append(beat["b"])
        return {"asset": f"a{beat['b']}", "why": "khớp"} if beat["b"] % 2 else None
    out = S.rebalance(sl, have=have_half(sl), capacity={"images": 0, "clips": 0}, profile="bud", library=library)
    beats = out["beats"]
    lib = [b for b in beats if b["source"] == "library"]
    assert lib and all(b["role"] in RC.LIBRARY_ROLES for b in lib)
    reuse = [b for b in beats if b["source"] == "reuse"]
    for b in reuse:   # crop lại ảnh của tập CHỈ để gọi lại mô-típ; còn lại chỉ giữ ảnh beat trước
        assert b["via"] in RC.FILL_REUSE_VIAS or (b["via"] in RC.FILL_MOTIF_VIAS and (b["role"] == "CALLBACK" or b.get("motif")))
        assert b["via"] not in CROP_VIAS
    assert [b for b in beats if b["source"] == "pexels" and b["source_plan"] != "pexels"]   # b-roll chung lấp phần lớn
    eff = out["quota"]["effective"]
    assert eff.get("reuse", 0) <= RC.REUSE_FILL_CAP + 1e-6
    # thứ tự: beat vai kho hết AI hỏi kho TRƯỚC b-roll; kho trả ảnh -> không xuống b-roll
    late = [b for b in beats if b["role"] in RC.LIBRARY_ROLES and b["b"] in asked]
    assert all(b["source"] == "library" for b in late if b["b"] % 2)


def test_fill_chain_thu_tu_broll_truoc_tai_dung():
    chain = RC.fill_chain("SYMBOL")
    assert chain.index(("pexels", "image")) < chain.index(("reuse", "hold_move"))
    assert not [v for s, v in chain if s == "reuse" and v in CROP_VIAS]
    assert ("reuse", "motif") in RC.fill_chain("CALLBACK") and ("reuse", "motif") in RC.fill_chain("INSERT", motif=True)
    assert ("reuse", "motif") not in RC.fill_chain("INSERT")
    assert S.final_chain("archival_first") == RC.FILL_FINAL_CHAIN and S.final_chain("community_first") == RC.FINAL_CHAIN


def test_community_first_van_chon_duoc():
    sl = make_sl()
    out = S.rebalance(sl, have=have_half(sl), capacity={"images": 999, "clips": 0}, profile="bud", priority="community_first")
    rb = out["rebalance"]
    assert rb["priority"] == "community_first" and rb["caps"]["reuse"] == RC.REBALANCE_CAPS["bud"]["reuse"]
    assert not [b for b in out["beats"] if b.get("archival")]
    with pytest.raises(ValueError):
        S.rebalance(sl, have=set(), capacity={"images": 0, "clips": 0}, profile="bud", priority="lạ")


def test_reuse_allowed_va_cap_override_thang():
    assert M.reuse_allowed("REACT", "hold", False) and M.reuse_allowed("CHAR", "hold_move", False)
    assert not M.reuse_allowed("CHAR", "crop", False) and not M.reuse_allowed("INSERT", "motif", False)
    assert M.reuse_allowed("CALLBACK", "motif", False) and M.reuse_allowed("INSERT", "motif", True)
    assert S._caps_for("fs", {"reuse": .2}, priority="archival_first")["reuse"] == .2


def test_report_in_tu_lieu_truoc():
    sl = make_sl()
    out = S.rebalance(sl, have=have_half(sl), capacity={"images": 999, "clips": 0}, profile="bud")
    assert "tư liệu trước" in "\n".join(S.rebalance_report(out))


# ---------------- b-roll chung theo cảm xúc câu ----------------
def test_broll_query_theo_cam_xuc():
    assert LMM.broll_query("Mưa rơi suốt đêm ấy", {"b": 0}, {}, "fs").startswith("rain")
    assert "no people" in LMM.broll_query("Bầu trời đầy sao", {"b": 0}, {}, "bud")
    assert LMM.broll_query("Ông ấy ký hợp đồng", {"b": 0}, {}, "fs") is None
    ancient = {"world_en": "ancient India, Buddha's time"}
    q = LMM.broll_query("Ngôi làng bên cánh đồng lúa", {"b": 0}, ancient, "bud")
    assert q is None or LMM._ancient_ok(q.replace(" no people", ""))   # thế giới cổ: không làng/phố hiện đại


# ---------------- NASA / LoC / Internet Archive ----------------
def _jpg(size):
    b = io.BytesIO()
    Image.new("RGB", size, (40, 60, 120)).save(b, "JPEG")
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
    seen, routes = [], {}

    def urlopen(req, timeout=90):
        url = req.full_url
        seen.append(url)
        for k, v in routes.items():
            if k in url:
                return _Resp(v if isinstance(v, bytes) else json.dumps(v).encode())
        raise OSError("404 " + url)
    monkeypatch.setattr(hf_extmedia.urllib.request, "urlopen", urlopen)
    return seen, routes


def _nasa_item(nid, title="Milky Way over the desert", kw=("night sky", "stars"), desc="Stars.", **kw2):
    return {"data": [{"nasa_id": nid, "title": title, "keywords": list(kw), "description": desc, "media_type": "image",
                      "center": "JPL", **kw2}], "links": [{"href": f"https://images-assets.nasa.gov/image/{nid}/{nid}~thumb.jpg"}]}


def test_nasa_loc_nguoi_ban_quyen_ben_thu_ba(net):
    seen, routes = net
    routes["images-api.nasa.gov/search"] = {"collection": {"items": [
        _nasa_item("ok1"),
        _nasa_item("cr1", desc="Image © Getty Images"),
        _nasa_item("ppl", kw=("astronaut", "moon")),
        _nasa_item("logo", title="NASA logo on hangar"),
    ]}}
    got = hf_extmedia.search("night sky", srcs=("nasa",), strict=True)
    assert [r["ref"] for r in got] == ["nasa:ok1"] and got[0]["license"] == "Public domain"
    assert "media_type=image" in seen[0]


def test_loc_chi_pd_hoac_nkr_truoc_1929(net):
    _, routes = net
    base = {"image_url": ["https://tile.loc.gov/x/full/pct:6.25/0/default.jpg#h=100&w=150",
                          "https://tile.loc.gov/x/full/pct:50/0/default.jpg#h=800&w=1200"]}
    routes["loc.gov/photos"] = {"results": [
        {**base, "id": "http://www.loc.gov/item/1/", "title": "Pagoda, Hue", "date": "1905",
         "rights_advisory": ["No known restrictions on publication."]},
        {**base, "id": "http://www.loc.gov/item/2/", "title": "Pagoda, Hue", "date": "1965",
         "rights_advisory": ["No known restrictions on publication."]},
        {**base, "id": "http://www.loc.gov/item/3/", "title": "Temple garden", "date": "1970",
         "rights_advisory": ["This work is in the public domain."]},
        {**base, "id": "http://www.loc.gov/item/4/", "title": "Portrait of a man", "date": "1900",
         "rights_advisory": ["No known restrictions on publication."]},
        {**base, "id": "http://www.loc.gov/item/5/", "title": "River", "date": "1900",
         "rights_advisory": ["Rights status not evaluated."]},
    ]}
    got = hf_extmedia.search("pagoda", srcs=("loc",), strict=True)
    assert [r["ref"] for r in got] == ["loc:1", "loc:3"]
    assert got[0]["full"] == "https://tile.loc.gov/x/full/!2400,2400/0/default.jpg"


def test_internet_archive_danh_sach_trang_giay_phep_va_tai_file_lon_nhat(net):
    _, routes = net
    routes["archive.org/advancedsearch.php"] = {"response": {"docs": [
        {"identifier": "lotus1", "title": "Lotus pond", "licenseurl": "http://creativecommons.org/publicdomain/zero/1.0/",
         "mediatype": "image", "subject": ["lotus"]},
        {"identifier": "nc1", "title": "Lotus", "licenseurl": "http://creativecommons.org/licenses/by-nc/4.0/", "mediatype": "image"},
        {"identifier": "war1", "title": "Navy ship", "licenseurl": "http://creativecommons.org/publicdomain/zero/1.0/",
         "mediatype": "image"},
        {"identifier": "nol", "title": "Lotus", "mediatype": "image"},
    ]}}
    got = hf_extmedia.search("lotus", srcs=("archive",), strict=True)
    assert [r["ref"] for r in got] == ["archive:lotus1"] and got[0]["license"] == "CC0"
    routes["archive.org/metadata/lotus1"] = {"files": [
        {"name": "small.jpg", "format": "JPEG", "size": "1000"}, {"name": "big.jpg", "format": "JPEG", "size": "90000"},
        {"name": "big_thumb.jpg", "format": "JPEG Thumb", "size": "500"}]}
    routes["download/lotus1/big.jpg"] = _jpg((2000, 1300))
    routes["download/lotus1/small.jpg"] = _jpg((400, 300))
    path, credit = hf_extmedia.fetch("archive:lotus1")
    with Image.open(path) as im:
        assert im.size == (2000, 1300)
    ev = credit.evidence
    assert ev["source"] == "archive" and ev["licence"]["family"] == "cc0" and hf_evidence.validate(ev) == []
    assert "Internet Archive" in str(credit)
    assert hf_evidence.description_lines([ev])[0].startswith("• Internet Archive — Lotus pond")   # vào mô tả (upload_long)


def test_nasa_fetch_ghi_credit_pd(net):
    _, routes = net
    routes["images-api.nasa.gov/search"] = {"collection": {"items": [_nasa_item("sky9")]}}
    routes["sky9~orig.jpg"] = _jpg((3000, 2000))
    path, credit = hf_extmedia.fetch("nasa:sky9")
    ev = credit.evidence
    assert ev["licence"]["family"] == "pd" and "NASA" in ev["licence"]["basis"] and hf_evidence.validate(ev) == []
    assert "NASA Image and Video Library" in str(credit)


# ---------------- thứ tự nguồn ảnh tĩnh ----------------
def test_nasa_chi_khi_loi_noi_ve_troi_sao_loc_archive_khong_cho_vai_co_nguoi():
    assert "nasa" in M.STILL_ADAPTERS and RC.SOURCE_REGISTRY["nasa"]["kind"] == "community_image"
    assert M._still_order("bud", "SYMBOL", {}, "Bầu trời đêm ấy đầy những vì sao")[0] == "nasa"
    assert "nasa" not in M._still_order("bud", "SYMBOL", {}, "Hoa sen nở trong ao")
    assert "nasa" not in M._still_order("bud", "CHAR", {}, "Ngài ngước nhìn bầu trời")
    assert {"loc", "archive"} <= set(M._still_order("fs", "PLACE", {}))
    assert not {"loc", "archive"} & set(M._still_order("bud", "CHAR", {}))
    assert not {"loc", "archive", "nasa"} & {s for row in RC.PUBLIC_STILL_ORDER["bud_ancient"].values() for s in row}
    assert M._still_queries("nasa", {"role": "SYMBOL"}, "Hoa sen nở", "bud") == []   # NASA không có truy vấn mặc định


# ---------------- báo cáo tỉ lệ ở check ----------------
WORDS = " ".join(["chữ"] * 20)


def _row(n_reuse):
    media = {}
    kinds = [{"kind": "commons", "file": "File:A.jpg"}, {"kind": "local", "path": "x/ai_b001.png"},
             {"kind": "video", "provider": "pexels", "query": "rain"}, {"kind": "ext", "ref": "nasa:1"}]
    for i in range(1, 21):
        media[str(i)] = dict(kinds[i % len(kinds)]) if i > n_reuse else {
            "kind": "local", "path": "x/ai_b001.png", "crop": [.5, .5, .6], "rebalance": "reuse/motif"}
        if media[str(i)].get("kind") == "local" and i > n_reuse:
            media[str(i)]["path"] = f"x/ai_b{i:03d}.png"
    return {"script": [WORDS] * 20, "media": media, "visuals": {}}


def test_fill_mix_va_canh_bao_tai_dung(monkeypatch):
    lines, bad = M.fill_mix_report(_row(1))
    mix = M.fill_mix(_row(1))
    assert abs(sum(mix[k] for k in M.FILL_MIX_KEYS) - 1) < 1e-3
    assert mix["tai_dung"] == pytest.approx(.05, abs=.01) and mix["tu_lieu"] > 0 and mix["broll"] > 0 and mix["ai"] > 0
    assert not bad and not [x for x in lines if "TAI_DUNG" in x]
    lines, bad = M.fill_mix_report(_row(4))
    assert not bad and any("TAI_DUNG_VUOT_TRAN" in x for x in lines)
    monkeypatch.setattr(RC, "REUSE_FILL_GATE", "block")
    _, bad = M.fill_mix_report(_row(4))
    assert bad and "TAI_DUNG_VUOT_TRAN" in bad[0]


def test_anh_local_lap_lai_tinh_la_tai_dung():
    seen = set()
    assert M.media_category({"kind": "local", "path": "a/ai_b001.png"}, seen) == "ai"
    assert M.media_category({"kind": "local", "path": "a/ai_b001.png"}, seen) == "tai_dung"
    assert M.media_category({"kind": "pdvideo", "ref": "x"}, seen) == "tu_lieu"
    assert M.media_category({"kind": "image", "provider": "pixabay", "query": "q"}, seen) == "broll"


def test_realiser_archival_first_khong_gan_lai_reuse_crop_cu():
    R = M.Realiser.__new__(M.Realiser)
    R.S, R.priority = S, "archival_first"
    old = {"b": 9, "role": "INSERT", "source": "reuse", "via": "detail", "lines": [9]}
    opts = R.options(old)
    assert ("reuse", "detail") not in opts and opts[0] == ("pexels", "image")
    assert R.options({**old, "role": "CALLBACK", "via": "motif"})[0] == ("reuse", "motif")
    R.priority = "community_first"   # shotlist cũ: y như trước
    assert R.options(old)[0] == ("reuse", "detail")


# ---------------- review 18/12 ----------------
@pytest.mark.parametrize("title,kw,desc", [
    ("Moon to Mars Infrastructure", ("moon",), "Planning lunar surface infrastructure."),
    ("Mapping the Moon, Point by Point", ("moon", "lunar"), "Lunar laser altimeter."),
    ("Evening With The Stars - 2019", ("stars",), "An evening event with guests at the center."),
    ("Milky Way behind the SpaceX Dragon", ("milky way",), "The spacecraft is seen at the pad."),
    ("Full Moon over the launch pad", ("moon",), "Rocket rolls out."),
    ("Lunar eclipse", ("moon",), "Artist's concept of the eclipse."),
    ("Astronaut photographs the aurora", ("aurora",), ""),
    ("Kennedy Space Center at night", ("night sky",), ""),
])
def test_nasa_chan_do_hien_dai(title, kw, desc):
    assert hf_extmedia._nasa(_nasa_item("x", title=title, kw=kw, desc=desc)) is None


def test_nasa_nhan_anh_thien_van_thuan():
    assert hf_extmedia._nasa(_nasa_item("m1", title="Full Moon rising", kw=("moon",), desc="The full moon over clouds."))
    assert hf_extmedia._nasa(_nasa_item("m2", title="Untitled", kw=("earth",), desc="")) is None   # không có từ thiên văn


def test_nasa_khong_cho_bud_ancient():
    assert "nasa" not in M._still_order("bud_ancient", "SYMBOL", {}, "Bầu trời đầy những vì sao")


@pytest.mark.parametrize("doc", [
    {"identifier": "a", "title": "IMG 20170211 072816", "subject": ["lotus"]},
    {"identifier": "b", "title": "Photo 123", "subject": ["lotus"]},
    {"identifier": "c", "title": "DSC01234", "subject": ["lotus"]},
    {"identifier": "d", "title": "Lotus flower"},                                    # không subject, không collection tuyển
])
def test_archive_chan_anh_ca_nhan(doc):
    doc = {**doc, "licenseurl": "http://creativecommons.org/publicdomain/zero/1.0/", "mediatype": "image"}
    assert hf_extmedia._archive(doc) is None


def test_archive_collection_tuyen_khong_can_subject():
    doc = {"identifier": "cma-1", "title": "Lotus pond scroll", "collection": ["clevelandart"], "mediatype": "image",
           "licenseurl": "http://creativecommons.org/publicdomain/zero/1.0/"}
    assert hf_extmedia._archive(doc)["ref"] == "archive:cma-1"


def test_403_khong_thu_lai(monkeypatch):
    import urllib.error
    calls = []

    def urlopen(req, timeout=90):
        calls.append(1)
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, io.BytesIO(b""))
    monkeypatch.setattr(hf_extmedia.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(hf_extmedia.time, "sleep", lambda *_a: pytest.fail("không được chờ thử lại khi 403"))
    with pytest.raises(urllib.error.HTTPError):
        hf_extmedia._get("https://www.loc.gov/photos/?q=x")
    assert len(calls) == 1


def test_blocklist_nhan_tien_to_loc_archive(monkeypatch, tmp_path):
    from tools.long import media_blocklist as MB
    monkeypatch.setenv("MEDIA_BLOCKLIST", str(tmp_path / "bl.json"))
    assert MB.add("all", "loc:2004672345", "test")["kind"] == "id"
    assert MB.add("all", "archive:lotus1", "test")["kind"] == "id"


def test_broll_bud_khong_lay_pho():
    assert LMM.broll_query("Phố xá đông đúc", {"b": 0}, {}, "bud") is None
    assert LMM.broll_query("Phố xá đông đúc", {"b": 0}, {}, "fs")


def test_rebalance_khong_co_co_priority_giu_thu_tu_cu(monkeypatch):
    from tools.long import source_capacity as SC
    sl = make_sl(chapters=1, per=10)
    sl["rebalance"] = {"priority": "community_first"}
    row = {"series": "bud", "script": [WORDS] * 10, "media": {}}
    seen = []

    def fake_rebalance(sl_, **kw):
        seen.append(kw["priority"])
        return sl_
    monkeypatch.setattr(M, "load", lambda pid: ([], row))
    monkeypatch.setattr(M, "load_shotlist", lambda pid: sl)
    monkeypatch.setattr(SC, "capacity", lambda ch: {"images": 0, "clips": 0})
    for name in ("library_for", "_box_lookup"):
        monkeypatch.setattr(M, name, lambda *a, **k: None)
    monkeypatch.setattr(M, "have_names", lambda pid: set())
    monkeypatch.setattr(M, "keep_realised", lambda r, s: {})
    monkeypatch.setattr(M, "beat_prompts", lambda pid: {})
    monkeypatch.setattr(S, "rebalance", fake_rebalance)
    M.cmd_rebalance("L_bud_t", False)
    M.cmd_rebalance("L_bud_t", False, priority="archival_first")
    sl.pop("rebalance")
    M.cmd_rebalance("L_bud_t", False)
    assert seen == ["community_first", "archival_first", RC.PRIORITY]


def test_fill_tu_lieu_truot_thu_kho_truoc_broll_khong_thu_lai_public():
    R = M.Realiser.__new__(M.Realiser)
    R.S, R.priority = S, "archival_first"
    b = {"b": 9, "role": "SYMBOL", "source": "public", "via": "image", "lines": [9], "archival": True}
    opts = R.options(b, skip_current=True)
    assert opts[0] == ("library", "image") and ("public", "image") not in opts
    assert opts.index(("library", "image")) < opts.index(("pexels", "image"))
    assert R.options({**b, "role": "REACT"}, skip_current=True)[0] == ("pexels", "video")   # vai không có kho


def test_degrade_archival_khong_crop_ngoai_mo_tip(monkeypatch):
    from tools import pexels_long as PL
    from tools.long import source_capacity as SC
    monkeypatch.setattr(SC, "ready", lambda *a, **k: False)   # không nhà stock nào: thẳng tới nhánh tái dùng

    def row():
        return {"script": [WORDS] * 10, "media": {"1": {"kind": "local", "path": "x/ai_b001.png"},
                                                  "5": {"kind": "video", "provider": "pexels", "query": "rain"}}}
    r = row()
    PL._degrade(r["media"]["5"], r, "rain", set(), (), "fs", None, set(), ValueError("hết"), fill_order="archival_first")
    assert r["media"]["5"].get("_drop") and r["media"]["5"].get("stock_fallback") != "reuse"
    r = row()
    r["media"]["5"]["motif"] = "tờ lịch"
    PL._degrade(r["media"]["5"], r, "rain", set(), (), "fs", None, set(), ValueError("hết"), fill_order="archival_first")
    assert r["media"]["5"].get("stock_fallback") == "reuse"   # mô-típ, 10% trong trần
    r = row()
    PL._degrade(r["media"]["5"], r, "rain", set(), (), "fs", None, set(), ValueError("hết"))   # thứ tự cũ: như trước
    assert r["media"]["5"].get("stock_fallback") == "reuse"


def test_fill_mix_cau_giu_anh_beat_khac_la_tai_dung():
    row = {"script": [WORDS] * 4, "media": {"1": {"kind": "local", "path": "x/ai_b001.png"}}, "visuals": {}}
    sl = {"beats": [{"b": 1, "lines": [1, 2], "source": "ai"}, {"b": 2, "lines": [3, 4], "source": "reuse", "via": "hold"}]}
    owner = M.hold_owner(row)
    mix = M.fill_mix(row, sl)
    held_other = sum(1 for n in (3, 4) if n in owner)
    assert mix["tai_dung"] == pytest.approx(held_other / 4, abs=.01)
    assert mix["ai"] == pytest.approx((1 + (2 in owner)) / 4, abs=.01)
