"""Open Beelden làm nguồn phim tư liệu (PO 04/12): OAI-PMH giả (không mạng), giấy phép từng bản ghi, bỏ EUscreen / NC /
chiến tranh, thu làm tiếp được, tìm theo từ khoá Hà Lan/Anh, ref `ob:<số>` qua hf_pdvideo, đạo diễn làn pdvideo."""
import json

import pytest

import hf_openbeelden as OB
import hf_pdvideo
from tools.long import media_plan as M
from tools.long import rebalance_config as RC

HEAD = ('<?xml version="1.0" encoding="UTF-8"?><OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/"><ListRecords>')


def rec(n, title, lic, sets=("beeldengeluid",), subjects=(), extent="PT46S", spatial=()):
    sets_x = "".join(f"<setSpec>{s}</setSpec>" for s in sets)
    subj = "".join(f'<oi:subject xml:lang="nl">{s}</oi:subject>' for s in subjects)
    spat = "".join(f'<oi:spatial xml:lang="nl">{s}</oi:spatial>' for s in spatial)
    return (f"<record><header><identifier>oai:openimages.eu:{n}</identifier><datestamp>2024-01-01T00:00:00Z</datestamp>"
            f"{sets_x}</header><metadata><oai_oi:oi xmlns:oai_oi=\"http://www.openbeelden.nl/feeds/oai/\" "
            f"xmlns:oi=\"http://www.openbeelden.nl/oai/\"><oi:title xml:lang=\"nl\">{title}</oi:title>"
            f"<oi:creator>Polygoon</oi:creator>{subj}<oi:description xml:lang=\"nl\">Beelden.</oi:description>"
            f"<oi:date>1925-01-01</oi:date><oi:extent>{extent}</oi:extent>"
            f"<oi:medium format=\"sd\">https://www.openbeelden.nl/files/1/{n}.sd.mp4</oi:medium>"
            f"<oi:medium format=\"hd\">https://www.openbeelden.nl/files/1/{n}.hd.webm</oi:medium>"
            f"<oi:medium format=\"hd\">https://www.openbeelden.nl/files/1/{n}.hd.mp4</oi:medium>"
            f"<oi:medium format=\"thumbnail\">/images/{n}/x.png</oi:medium>{spat}"
            f"<oi:attributionName>Beeld en Geluid</oi:attributionName><oi:attributionURL>/media/{n}</oi:attributionURL>"
            f"<oi:license>{lic}</oi:license></oai_oi:oi></metadata></record>")


PDM = "https://creativecommons.org/publicdomain/mark/1.0/"
PAGE1 = (HEAD + rec(1, "Rijstoogst op Java", PDM, subjects=("rijst", "landbouw"), spatial=("Java",))
         + rec(2, "Tempel op Bali", "https://creativecommons.org/licenses/by-nc-sa/3.0/nl/", subjects=("tempels",))
         + '<resumptionToken cursor="0" completeListSize="5">tok1</resumptionToken></ListRecords></OAI-PMH>')
PAGE2 = (HEAD + rec(3, "Pagode in Batavia", PDM, sets=("euscreen",), subjects=("pagodes",))
         + rec(4, "KNIL soldaten op Java", PDM, subjects=("militairen",))
         + rec(5, "Boeddha tempel Borobudur", "https://creativecommons.org/licenses/by-sa/3.0/nl/", extent="PT1M30S",
               subjects=("tempels",), spatial=("Java",))
         + '<resumptionToken cursor="100" completeListSize="5"></resumptionToken></ListRecords></OAI-PMH>')


@pytest.fixture
def feed(tmp_path, monkeypatch):
    monkeypatch.setattr(OB, "CACHE", tmp_path / "ob")
    seen = []

    def get(url):
        seen.append(url)
        return (PAGE2 if "resumptionToken=tok1" in url else PAGE1).encode("utf-8")
    monkeypatch.setattr(OB, "GET", get)
    # hd mp4 không mở được (moov cuối / 404); webm 576p; ogv hd không có trong mẫu -> mp4 hd hỏng, lấy webm
    monkeypatch.setattr(OB, "PROBE", lambda url: {} if url.endswith(".hd.mp4") and "/5." in url
                        else {"w": 1024, "h": 576, "dur": 90} if url.endswith(".webm")
                        else {"w": 512, "h": 288, "dur": 90} if ".sd." in url else {"w": 1920, "h": 1080, "dur": 46})
    return seen


def test_thu_lam_tiep_va_loc(feed):
    st = OB.harvest(max_pages=1, sleep_s=0)
    assert st["token"] == "tok1" and not st.get("finished") and len(feed) == 1
    assert [r["ref"] for r in OB.search("Java")] == ["ob:1"]           # đọc được phần đang thu dở
    st = OB.harvest(sleep_s=0)                                          # làm tiếp từ token
    assert st["finished"] and "resumptionToken=tok1" in feed[-1] and len(feed) == 2
    rows = {r["id"]: r for r in OB.load_index()}
    assert {k: r["reason"] for k, r in rows.items()} == {1: "", 2: "licence", 3: "set", 4: "war", 5: ""}
    assert rows[5]["license"] == "CC BY-SA 3.0" and rows[5]["dur"] == 90.0
    assert OB.fresh() and OB.harvest(sleep_s=0).get("skipped") and len(feed) == 2   # mới thu: không gọi lại
    s = OB.stats()
    assert s["ok"] == 2 and s["asia_ok"] == 2 and dict(s["reason"])["licence"] == 1


def test_tim_tu_khoa_hai_thu_tieng(feed):
    OB.harvest(sleep_s=0)
    assert [r["ref"] for r in OB.search("boeddha")] == ["ob:5"]
    assert [r["ref"] for r in OB.search("Buddha")] == ["ob:5"]          # tiếng Anh -> dạng Hà Lan
    assert [r["ref"] for r in OB.search("rice")] == ["ob:1"]
    assert OB.search("pagode") == []                                    # bản ghi EUscreen không bao giờ ra
    assert OB.search("Bali") == []                                      # NC


def test_info_va_pdvideo(feed):
    OB.harvest(sleep_s=0)
    i = hf_pdvideo.info("ob:5")
    assert i["media_url"] == "https://www.openbeelden.nl/files/1/5.hd.webm" and i["src"] == "ob" and i["h"] == 576
    assert hf_pdvideo.info("ob:1")["media_url"].endswith("1.hd.mp4") and hf_pdvideo.info("ob:1")["h"] == 1080
    assert i["license_url"].startswith("https://creativecommons.org/licenses/by-sa/") and "oai:openimages.eu:5" in i["basis"]
    assert hf_pdvideo.ok_license(i["license"]) and i["page"] == "https://www.openbeelden.nl/media/5"
    assert "Open Beelden" in hf_pdvideo.credit_line({**i, "src": "ob"})
    for bad in ("ob:2", "ob:3", "ob:4"):
        with pytest.raises(ValueError):
            hf_pdvideo.info(bad)
    with pytest.raises(ValueError):
        hf_pdvideo.parse_ref("ob:abc")
    assert [r["ref"] for r in hf_pdvideo.search("Java", "ob", 5)] == ["ob:1", "ob:5"]


@pytest.fixture
def director(feed, tmp_path, monkeypatch):
    OB.harvest(sleep_s=0)
    monkeypatch.setenv("SOURCE_CAPACITY", str(tmp_path / "cap.json"))
    bl = tmp_path / "bl.json"
    bl.write_text(json.dumps({"entries": []}), encoding="utf-8")
    monkeypatch.setenv("MEDIA_BLOCKLIST", str(bl))
    monkeypatch.setattr(hf_pdvideo, "_commons_search", lambda q, n: [])
    probes = []
    monkeypatch.setattr(M, "OB_PROBE", lambda ref: probes.append(ref) or {"w": 1920, "h": 1080, "dur": 90})
    monkeypatch.setitem(RC.OPENBEELDEN_QUERIES, "fs", ("rijst",))
    monkeypatch.setitem(RC.OPENBEELDEN_QUERIES, "bud", ("boeddha",))
    return probes


def test_dao_dien_lam_pdvideo(director):
    probes = director
    b = {"b": 3, "lines": [3], "role": "ESTAB", "hold_s": 6.0}
    got = M._public_online(b, "fs", "pdvideo", set())
    assert got == {"kind": "pdvideo", "ref": "ob:1", "start": 0, "dur": 7.0, "fit": "cover"} and probes == ["ob:1"]
    assert M._public_online(b, "bud", "pdvideo", set())["ref"] == "ob:5"
    assert M._public_online(b, "bud_ancient", "pdvideo", set()) is None          # không Open Beelden
    assert M._public_online({**b, "hold_s": 12.0}, "fs", "pdvideo", set()) is None   # > 10 s
    assert M._public_online(b, "fs", "pdvideo", {"ob:1"}) is None
    assert RC.SOURCE_REGISTRY["openbeelden"]["kind"] == "community_clip"


def test_dao_dien_anh_nho_bo_qua(director, monkeypatch):
    monkeypatch.setattr(M, "OB_PROBE", lambda ref: {"w": 640, "h": 480})
    b = {"b": 3, "lines": [3], "role": "ESTAB", "hold_s": 6.0}
    assert M._public_online(b, "fs", "pdvideo", set()) is None


def test_loc_chien_tranh_song_ngu_va_bo_euscreen_bien_the():
    long_desc = "Beelden van het dorp. " * 40 + "Na de Tweede Wereldoorlog."
    x = rec(9, "Dorp op Java", PDM, subjects=("dorpen",)).replace(
        '<oi:description xml:lang="nl">Beelden.</oi:description>',
        f'<oi:description xml:lang="nl">Beelden.</oi:description><oi:description xml:lang="en">{long_desc}</oi:description>')
    tail = "</ListRecords></OAI-PMH>"
    r = OB.parse_page((HEAD + x + tail).encode())[0][0]
    assert r["reason"] == "war"
    r2 = OB.parse_page((HEAD + rec(10, "Markt", PDM, sets=("euscreenxl",)) + tail).encode())[0][0]
    assert r2["reason"] == "set"


def test_token_het_han_va_force(feed, monkeypatch):
    OB.harvest(max_pages=1, sleep_s=0)
    bad = (b'<?xml version="1.0"?><OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/">'
           b'<error code="badResumptionToken">expired</error></OAI-PMH>')
    calls = []

    def get(url):
        calls.append(url)
        if "resumptionToken=tok1" in url and len(calls) == 1:
            return bad
        return (PAGE2 if "resumptionToken=tok1" in url else PAGE1).encode("utf-8")
    monkeypatch.setattr(OB, "GET", get)
    st = OB.harvest(sleep_s=0)
    assert st["finished"] and "metadataPrefix" in calls[1]          # thu lại từ đầu sau token hỏng
    assert len(OB.load_index()) == 5
    calls.clear()
    st = OB.harvest(max_pages=1, sleep_s=0, force=True)               # force: bỏ token/chỉ mục mới, thu từ đầu
    assert "metadataPrefix" in calls[0]


def test_ban_ghi_cu_kiem_lai_getrecord_va_probe_hong(feed, monkeypatch):
    OB.harvest(sleep_s=0)
    full = OB._paths()[0]
    rows = [json.loads(x) for x in full.read_text(encoding="utf-8").splitlines()]
    for r in rows:
        r["harvested"] = "2020-01-01"
    full.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    nc = ('<?xml version="1.0"?><OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/"><GetRecord>'
          + rec(1, "Rijstoogst op Java", "https://creativecommons.org/licenses/by-nc/4.0/") + "</GetRecord></OAI-PMH>")
    monkeypatch.setattr(OB, "GET", lambda url: nc.encode() if "GetRecord" in url else PAGE1.encode())
    with pytest.raises(ValueError, match="licence"):                 # nguồn đổi giấy phép sang NC -> chặn
        hf_pdvideo.info("ob:1")
    monkeypatch.setattr(OB, "GET", lambda url: ('<?xml version="1.0"?><OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/">'
                                                "<GetRecord>" + rec(5, "B", PDM) + "</GetRecord></OAI-PMH>").encode())
    monkeypatch.setattr(OB, "PROBE", lambda url: {})                 # ffprobe quá giờ/không mở được mọi file
    with pytest.raises(ValueError, match="không file video"):
        hf_pdvideo.info("ob:5")


def test_dao_dien_nho_ung_vien_hong_giua_cac_beat(director, monkeypatch):
    seen = []
    monkeypatch.setattr(M, "OB_PROBE", lambda ref: seen.append(ref) or {"w": 1024, "h": 576, "dur": 90})
    b = {"b": 3, "lines": [3], "role": "ESTAB", "hold_s": 6.0}
    ctx = {}
    assert M._public_online(b, "fs", "pdvideo", set(), ctx=ctx) is None
    assert M._public_online({**b, "b": 9}, "fs", "pdvideo", set(), ctx=ctx) is None
    assert seen == ["ob:1"] and "ob:1" in ctx["rejected"]           # beat sau không probe lại


def test_dao_dien_loi_mang_probe_qua_guard(director, monkeypatch, tmp_path):
    import urllib.error
    monkeypatch.setattr(M, "OB_PROBE", lambda ref: (_ for _ in ()).throw(urllib.error.URLError("down")))
    b = {"b": 3, "lines": [3], "role": "ESTAB", "hold_s": 6.0}
    assert M._public_online(b, "fs", "pdvideo", set(), ctx={}) is None
    cap = json.loads((tmp_path / "cap.json").read_text(encoding="utf-8"))
    assert "openbeelden:shared" in json.dumps(cap)


def test_dur_dung_bang_doan_can(director):
    b = {"b": 3, "lines": [3], "role": "ESTAB", "hold_s": 9.5}
    got = M._public_online(b, "fs", "pdvideo", set())
    assert got["dur"] == 10.0


def test_chi_muc_trong_bao_to_va_thu_gioi_han(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(OB, "CACHE", tmp_path / "ob2")
    pages = []
    monkeypatch.setattr(OB, "GET", lambda url: pages.append(url) or PAGE1.encode())   # feed không bao giờ hết
    monkeypatch.setattr(OB.time, "sleep", lambda s: None)
    monkeypatch.setattr(RC, "OPENBEELDEN_PAGES_PER_RUN", 2)
    assert M._ob_index_ready() is True and len(pages) == 2           # thu đúng 2 trang rồi dừng, chỉ mục dở vẫn dùng
    assert M._ob_index_ready() is True and len(pages) == 2           # một lần mỗi tiến trình
    monkeypatch.setattr(M, "_OB_STEP", set())
    monkeypatch.setattr(OB, "CACHE", tmp_path / "ob3")
    monkeypatch.setattr(OB, "GET", lambda url: (_ for _ in ()).throw(OSError("mạng")))
    assert M._ob_index_ready() is False
    assert "CHƯA có chỉ mục" in capsys.readouterr().out
