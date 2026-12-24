"""Sổ đóng băng stock của Long (24/12/2026: L_bud_tyluuly mất mạng ở chương 10, chạy lại thì 15 câu ra clip khác, render lại từ chương 1)."""
import copy
import hashlib
import json

import pytest

import asset_safety
import hf_batch_render as HBR
import hf_stockvideo
import stock_image
from tools import pexels_long as P
from tools.long import source_capacity as SC
from tools.long import stock_freeze as F


FETCH = P.fetch                                                  # fetcher Pexels thật (đọc cache trên đĩa trước, mạng sau)


class Nguon:
    """Nhà stock giả: mỗi `dot` trả một bộ clip khác, như Pixabay trả kết quả khác giữa hai lần hỏi."""

    def __init__(self):
        self.dot, self.goi, self.chet = 1, [], None

    def fetch(self, kind, query, used, avoid_ids=(), channel=None, world=None, provider="pexels"):
        self.goi.append(query)
        if self.chet and self.chet(query):
            raise OSError("mất mạng")
        root = stock_image.CACHE_DIR / ("pexels_long" if provider == "pexels" else f"stock_video/{provider}")
        root.mkdir(parents=True, exist_ok=True)
        head = F._cache_key(provider, kind, query, "bud")
        for n in range(self.dot * 10, self.dot * 10 + 9):
            aid = f"{int(hashlib.sha1(query.encode()).hexdigest()[:6], 16)}{n}"
            f = root / f"{head}_{aid}.{F.EXT[kind]}"
            f.write_bytes(f"{provider}|{query}|{n}".encode() * 300)
            sha = hashlib.sha256(f.read_bytes()).hexdigest()
            if sha in used or aid in avoid_ids or f"{provider}:{aid}" in avoid_ids:
                continue
            raw = b"goc" + f.read_bytes()
            meta = {"provider": provider, "id": aid, "page": f"https://x/{aid}/", "author": "An", "query": query, "filename": f.name,
                    "evidence": {"source": provider, "asset_id": f"{provider}:{aid}", "page_url": f"https://x/{aid}/", "author": "An", "cut": {"start": 2.0, "dur": 6.0},
                                 "file": {"source_url": f"https://cdn/{aid}", "source_sha256": hashlib.sha256(raw).hexdigest(), "local_sha256": sha,
                                          "local": f"chunks_cache/beat_assets/x/{f.name}"}}}
            f.with_suffix(".source.json").write_text(json.dumps(meta))
            return f, meta
        raise ValueError("hết clip")


@pytest.fixture
def ng(tmp_path, monkeypatch):
    n = Nguon()
    monkeypatch.setattr(stock_image, "CACHE_DIR", tmp_path / "beat_assets")
    monkeypatch.setattr(hf_stockvideo, "CACHE", None)
    monkeypatch.setenv("SOURCE_CAPACITY", str(tmp_path / "sc.json"))
    monkeypatch.setenv("MEDIA_BLOCKLIST", str(tmp_path / "bl.json"))
    (tmp_path / "bl.json").write_text(json.dumps({"entries": []}))
    monkeypatch.setattr(asset_safety, "assert_asset_safe_for_assembly", lambda p: None)
    monkeypatch.setattr(asset_safety, "write_asset_safety_record", lambda *a, **k: None)
    monkeypatch.setattr(SC, "ready", lambda p: True)
    monkeypatch.setattr(SC, "guard", lambda key, fn: fn())
    monkeypatch.setattr(P, "fetch", n.fetch)
    monkeypatch.setattr(hf_stockvideo, "fetch", lambda prov, q, used, avoid=(), channel=None, world=None: n.fetch("video", q, used, avoid, provider=prov))
    monkeypatch.setattr(F, "_download", lambda url: (_ for _ in ()).throw(OSError("không mạng")))
    return n


def _row(n=6, **media):
    row = {"id": "L_t", "series": "bud", "style": "lacquer_long", "lane": "long", "script": [f"Câu số {i} kể một chuyện dài." for i in range(1, n + 1)],
           "media": {str(i): {"kind": "video" if i % 2 else "image", "provider": "pexels", "query": f"mist {i}"} for i in range(1, n + 1)}}
    row["media"].update(copy.deepcopy(media.get("media") or {}))
    return row


def _chay(row, out, chon=None, **kw):
    fz = F.Freezer(out, "L_t", chon)
    r = fz.start(row)
    return fz.finish(P.prepare(r, set(fz.avoid), on_pick=fz.pick, **kw)), fz


def _khoa(row):
    """Khoá của ba chương, mỗi chương hai câu."""
    segs = [{"start": i * 4.0, "end": i * 4.0 + 3.5} for i in range(len(row["script"]))]
    return [HBR.chapter_key(row, a, a + 2, a * 4.0, a * 4.0 + 8, "looks", segments=segs, seg_total=24.0) for a in (0, 2, 4)]


def _id(row, line):
    return row["media"][str(line)]["stock_source"]["id"]


def test_chay_lai_nguon_tra_khac_van_giu_clip_va_khoa_chuong(ng, tmp_path):
    a, fz = _chay(_row(), tmp_path)
    assert fz.lines() == [] and F.MARK not in json.dumps(a)                       # lần đầu: không có gì để so
    ng.dot, ng.goi = 2, []
    b, fz = _chay(_row(), tmp_path)
    assert b == a and _khoa(b) == _khoa(a) and ng.goi == []
    assert fz.report() == {"giu": 6, "tai_lai": [], "doi": []} and "giữ nguyên 6 shot" in fz.lines()[0] and len(fz.lines()) == 1
    assert _khoa(P.prepare(_row())) != _khoa(a)                                    # không có sổ: đúng lỗi cũ
    assert str(tmp_path) not in F.ledger_path(tmp_path, "L_t").read_text()          # sổ không mang đường dẫn máy


def test_doi_query_mot_cau_chi_doi_chuong_chua_cau_ay(ng, tmp_path):
    a, _ = _chay(_row(), tmp_path)
    ng.dot, ng.goi = 2, []
    r = _row()
    r["media"]["3"]["query"] = "river dawn"
    b, fz = _chay(r, tmp_path)
    ka, kb = _khoa(a), _khoa(b)
    assert ng.goi == ["river dawn"] and [x == y for x, y in zip(ka, kb)] == [True, False, True]
    assert fz.report()["doi"] == [3] and "đổi query: câu 3" in "\n".join(fz.lines()) and fz.lines()[-1].endswith("soát lại hình câu 3")
    assert _chay(r, tmp_path)[0] == b


def test_mat_mang_giua_chung_giu_cac_cau_da_chon(ng, tmp_path):
    ng.chet = lambda q: q == "mist 4"
    with pytest.raises(OSError):
        _chay(_row(), tmp_path)
    ng.chet, ng.dot, ng.goi = None, 2, []
    b, fz = _chay(_row(), tmp_path)
    assert ng.goi == ["mist 4", "mist 5", "mist 6"] and fz.report()["giu"] == 3
    assert [_id(b, i)[-2:] for i in range(1, 7)] == ["10", "10", "10", "20", "20", "20"]


def test_chay_do_khong_lam_mat_lua_chon_cu_cua_cau_sau(ng, tmp_path):
    a, _ = _chay(_row(), tmp_path)
    r = _row()
    r["media"]["2"]["query"] = "new"
    r["media"]["3"]["query"] = "dead"
    ng.dot, ng.chet = 2, lambda q: q == "dead"
    with pytest.raises(OSError):
        _chay(r, tmp_path)
    ng.chet, ng.goi = None, []
    b, _ = _chay(r, tmp_path)
    assert ng.goi == ["dead"] and [_id(b, i) for i in (1, 4, 5, 6)] == [_id(a, i) for i in (1, 4, 5, 6)]


def test_file_mat_tai_lai_dung_clip_hoac_chon_moi(ng, tmp_path, monkeypatch):
    a, _ = _chay(_row(), tmp_path)
    f = P.Path(a["media"]["1"]["stock_path"])
    goc, ng.dot = f.read_bytes(), 2
    monkeypatch.setattr(F, "_download", lambda url: b"goc" + goc if url.endswith(_id(a, 1)) else b"trang loi")
    dai = []
    monkeypatch.setattr(P, "_slow_video", lambda raw, d, max_h=None: dai.append((d, max_h)) or raw[3:])
    f.unlink()
    b, fz = _chay(_row(), tmp_path)
    assert b == a and dai == [(10.0, None)] and fz.report() == {"giu": 5, "tai_lai": [1], "doi": []}
    g = P.Path(a["media"]["3"]["stock_path"])                                                  # nguồn trả thứ khác: không nhận bừa
    g.unlink()
    c, fz = _chay(_row(), tmp_path)
    assert _id(c, 3) != _id(a, 3) and fz.report()["doi"] == [3] and "không tải lại được" in "\n".join(fz.lines())


def test_sha_sai_thi_chon_moi_tru_khi_cung_id_nen_lai(ng, tmp_path):
    a, _ = _chay(_row(), tmp_path)
    ng.dot = 2
    P.Path(a["media"]["1"]["stock_path"]).write_bytes(b"bi sua" * 900)
    f = P.Path(a["media"]["3"]["stock_path"])
    f.write_bytes(b"nen lai" * 900)
    src = json.loads(f.with_suffix(".source.json").read_text())
    src["evidence"]["file"]["local_sha256"] = hashlib.sha256(f.read_bytes()).hexdigest()
    f.with_suffix(".source.json").write_text(json.dumps(src))
    b, fz = _chay(_row(), tmp_path)
    assert _id(b, 1) != _id(a, 1) and _id(b, 3) == _id(a, 3) and fz.report() == {"giu": 4, "tai_lai": [3], "doi": [1]}
    assert P.frozen_asset(b["media"]["3"]) == f.resolve() and "sha khác" in "\n".join(fz.lines())


def _fetch_that(monkeypatch):
    monkeypatch.setattr(P, "fetch", FETCH)
    monkeypatch.setattr(P, "has_visible_text", lambda *a: False), monkeypatch.setattr(P, "is_hdr", lambda *a: False)
    monkeypatch.setattr(stock_image, "load_keys", lambda *a: (None, None))                      # không mạng: chỉ còn cache


def test_file_hong_khong_bi_fetcher_that_lay_lai_tu_cache(ng, tmp_path, monkeypatch):
    """fetch thật trả clip trong cache theo thứ tự id và không so sha: phải né id của file hỏng."""
    a, _ = _chay(_row(1), tmp_path)
    f, k = P.Path(a["media"]["1"]["stock_path"]), _id(a, 1)
    khac = f.with_name(f.name.replace(k, "9" + k))                                               # clip thứ hai cùng query, xếp sau
    khac.write_bytes(b"clip khac" * 900)
    khac.with_suffix(".source.json").write_text(json.dumps({"provider": "pexels", "id": "9" + k, "query": "mist 1", "filename": khac.name}))
    _fetch_that(monkeypatch)
    f.write_bytes(b"hong" * 900)
    assert P.fetch("video", "mist 1", set())[0] == f                                             # đúng là fetch thật sẽ đưa lại file hỏng
    b, fz = _chay(_row(1), tmp_path)
    assert fz.avoid == {k} and _id(b, 1) == "9" + k and fz.report()["doi"] == [1]
    assert _chay(_row(1), tmp_path)[0] == b


@pytest.mark.parametrize("ca", ["sha", "chon_lai", "doi_cau"])
def test_dut_giua_chung_van_ne_clip_cu_cua_cau_chua_toi_luot(ng, tmp_path, monkeypatch, ca):
    """Câu 2 chọn xong thì ghi sổ; câu 5 (file hỏng / đang chọn lại) chưa tới lượt đã mất mạng: mục cũ của nó không được biến mất."""
    a, _ = _chay(_row(), tmp_path)
    f, k = P.Path(a["media"]["5"]["stock_path"]), _id(a, 5)
    r, cau, chon = _row(), 5, "2,5" if ca == "chon_lai" else None
    r["media"]["2"]["query"] = "new"
    if ca == "doi_cau":
        r, cau = {**_row(7), "media": {"1": {"kind": "image", "provider": "pexels", "query": "new"}, **{str(int(n) + 1): v for n, v in _row()["media"].items()}}}, 6
    if ca != "chon_lai":
        f.write_bytes(b"hong" * 900)
    ng.dot, ng.chet = 2, lambda q: q == "mist 5"
    with pytest.raises(OSError):
        _chay(r, tmp_path, chon)
    assert F.load_ledger(F.ledger_path(tmp_path, "L_t"))[f"{cau}#0"]["ket_qua"]["stock_source"]["id"] == k
    khac = f.with_name(f.name.replace(k, "9" + k))
    khac.write_bytes(b"clip khac" * 900)
    khac.with_suffix(".source.json").write_text(json.dumps({"provider": "pexels", "id": "9" + k, "query": "mist 5", "filename": khac.name}))
    _fetch_that(monkeypatch)
    b, fz = _chay(r, tmp_path, "5" if ca == "chon_lai" else None)
    assert k in fz.avoid and _id(b, cau) == "9" + k


def test_nguon_chet_tam_thoi_van_nho_id_hong_va_khong_ghi_canh_ha(ng, tmp_path, monkeypatch):
    kw = {"stock_order": ("pexels",)}
    a, _ = _chay(_row(), tmp_path, **kw)
    P.Path(a["media"]["1"]["stock_path"]).write_bytes(b"hong" * 900)
    ng.dot, that = 2, ng.fetch
    monkeypatch.setattr(SC, "is_ok", lambda key: False)

    def chi_con_anh(kind, *x, **k):
        if kind == "video":
            raise ValueError("hết clip")
        return that(kind, *x, **k)
    monkeypatch.setattr(P, "fetch", chi_con_anh)
    b, _ = _chay(_row(), tmp_path, **kw)
    assert b["media"]["1"]["stock_fallback"] == "image"                                         # lượt này phải hạ xuống ảnh
    assert F.load_ledger(F.ledger_path(tmp_path, "L_t"))["1#0"]["ket_qua"]["stock_source"]["id"] == _id(a, 1)
    monkeypatch.setattr(P, "fetch", that), monkeypatch.setattr(SC, "is_ok", lambda key: True)
    c, fz = _chay(_row(), tmp_path, **kw)
    assert _id(a, 1) in fz.avoid and c["media"]["1"]["kind"] == "video" and _id(c, 1) != _id(a, 1)


@pytest.mark.parametrize("trang_thai,con_file", [("unsafe", True), ("unsafe", False), ("review_required", False), ("hỏng", False)])
def test_clip_bi_nguoi_danh_dau_khong_an_toan(ng, tmp_path, monkeypatch, trang_thai, con_file):
    a, _ = _chay(_row(), tmp_path)
    f = P.Path(a["media"]["1"]["stock_path"])
    goc, ho_so = f.read_bytes(), asset_safety.safety_record_path(f)
    monkeypatch.undo()                                                                           # cổng an toàn thật
    monkeypatch.setattr(asset_safety, "_append_audit_log", lambda e: None)
    monkeypatch.setattr(stock_image, "CACHE_DIR", tmp_path / "beat_assets")
    monkeypatch.setenv("MEDIA_BLOCKLIST", str(tmp_path / "bl.json"))
    monkeypatch.setattr(P, "fetch", ng.fetch)
    monkeypatch.setattr(P, "_slow_video", lambda raw, d, max_h=None: raw[3:])
    monkeypatch.setattr(F, "_download", lambda url: b"goc" + goc)
    ho_so.write_text("{hỏng" if trang_thai == "hỏng" else json.dumps({"status": trang_thai, "reason": "người chặn"}))
    if not con_file:
        f.unlink()
    truoc, ng.dot = ho_so.read_text(), 2
    b, fz = _chay(_row(), tmp_path)
    assert _id(b, 1) != _id(a, 1) and "cổng an toàn chặn: câu 1" in "\n".join(fz.lines()) and ho_so.read_text() == truoc and f.exists() is con_file
    with pytest.raises(asset_safety.AssetSafetyBlockedError):
        F.refetch(F._entry(_row()["media"]["1"], a["media"]["1"]), f)


def test_tai_lai_bi_ngat_khong_de_file_cut(ng, tmp_path, monkeypatch):
    a, _ = _chay(_row(), tmp_path)
    f = P.Path(a["media"]["2"]["stock_path"])
    goc = f.read_bytes()
    f.unlink()
    monkeypatch.setattr(F, "_download", lambda url: b"goc" + goc)
    e = F._entry(_row()["media"]["2"], a["media"]["2"])
    monkeypatch.setattr(F.os, "replace", lambda *x: (_ for _ in ()).throw(KeyboardInterrupt))
    with pytest.raises(KeyboardInterrupt):
        F.refetch(e, f)
    assert not f.exists()


def test_trung_clip_giua_cac_cau_van_bi_chan(ng, tmp_path):
    a, _ = _chay(_row(), tmp_path)
    r = _row()
    r["media"]["5"].update({k: a["media"]["1"][k] for k in ("stock_path", "stock_sha256", "stock_source")})      # Lead ghim tay clip của câu 1 cho câu 5
    b, fz = _chay(r, tmp_path)
    sha = [v["stock_sha256"] for v in b["media"].values()]
    assert len(set(sha)) == 6 and _id(b, 5) == _id(a, 1) and "trùng clip với câu khác: câu 1" in "\n".join(fz.lines())
    r["media"]["1"].update({k: a["media"]["1"][k] for k in ("stock_path", "stock_sha256", "stock_source")})
    with pytest.raises(ValueError, match="trùng"):
        _chay(r, tmp_path)


def test_clip_vua_bi_chan_thi_khong_dung_lai(ng, tmp_path):
    a, _ = _chay(_row(), tmp_path)
    (tmp_path / "bl.json").write_text(json.dumps({"entries": [{"kind": "id", "value": f"pexels:{_id(a, 2)}", "scope": "all", "why": "lệch"}]}))
    ng.dot = 2
    b, fz = _chay(_row(), tmp_path)
    assert _id(b, 2) != _id(a, 2) and fz.report()["doi"] == [2]


def test_chen_cau_thi_clip_di_theo_cau(ng, tmp_path):
    a, _ = _chay(_row(), tmp_path)
    r, ng.dot, ng.goi = _row(7), 2, []
    r["media"] = {"1": {"kind": "video", "provider": "pexels", "query": "câu chèn"}, **{str(int(k) + 1): v for k, v in _row()["media"].items()}}
    b, fz = _chay(r, tmp_path)
    assert ng.goi == ["câu chèn"] and [_id(b, i + 1) for i in range(1, 7)] == [_id(a, i) for i in range(1, 7)]
    assert fz.report()["doi"] == [1] and "6 shot đi theo câu" in fz.lines()[0]
    assert _chay(r, tmp_path)[0] == b


def test_chon_lai(ng, tmp_path):
    a, _ = _chay(_row(), tmp_path)
    b, fz = _chay(_row(), tmp_path, "2,5")                                                     # nguồn không đổi vẫn phải ra clip khác
    assert [i for i in range(1, 7) if _id(b, i) != _id(a, i)] == [2, 5] == fz.report()["doi"]
    c, _ = _chay(_row(), tmp_path)
    assert c == b                                                                                # lựa chọn mới được giữ
    d, fz = _chay(_row(), tmp_path, "het")
    assert all(_id(d, i) != _id(b, i) for i in range(1, 7)) and fz.report()["giu"] == 0
    with pytest.raises(ValueError, match="chon-lai-stock"):
        F.Freezer(tmp_path, "L_t", "câu ba")


def test_shot_trong_cuts_co_khoa_rieng(ng, tmp_path):
    r = _row(media={"1": {"kind": "local", "path": "a.jpg", "cuts": [{"at": "một", "kind": "video", "provider": "pexels", "query": "q"},
                                                                    {"at": "chuyện", "kind": "video", "provider": "pexels", "query": "q"}]}})
    a, _ = _chay(r, tmp_path)
    ng.dot, ng.goi = 2, []
    b, _ = _chay(r, tmp_path)
    assert a == b and ng.goi == [] and a["media"]["1"]["cuts"][0]["stock_sha256"] != a["media"]["1"]["cuts"][1]["stock_sha256"]


def test_ha_hinh_vi_het_clip_duoc_nho_vi_mat_mang_thi_hoi_lai(ng, tmp_path, monkeypatch):
    that = ng.fetch

    def het(kind, query, *a, **k):
        if query in ("mist 1", "mist 3") and (kind == "video" or query == "mist 3"):
            raise ValueError("hết clip")
        return that(kind, query, *a, **k)
    monkeypatch.setattr(P, "fetch", het)
    monkeypatch.setattr(hf_stockvideo, "fetch", lambda prov, q, *a, **k: het("video", q, *a, provider=prov, **k))
    kw = {"stock_order": ("pixabay",)}
    a, _ = _chay(_row(), tmp_path, **kw)
    assert a["media"]["1"]["stock_fallback"] == "image" and a["media"]["1"]["kind"] == "image" and "3" not in a["media"]
    monkeypatch.setattr(P, "fetch", that)
    monkeypatch.setattr(hf_stockvideo, "fetch", lambda prov, q, used, avoid=(), **k: that("video", q, used, avoid, provider=prov))
    ng.dot, ng.goi = 2, []
    b, _ = _chay(_row(), tmp_path, **kw)
    assert b == a and ng.goi == []                                                                # kho cạn thật: giữ như bản đã soát
    c, _ = _chay(_row(), tmp_path, "3", **kw)
    assert c["media"]["3"]["stock_path"]

    khac = tmp_path / "khac"
    monkeypatch.setattr(P, "fetch", het), monkeypatch.setattr(hf_stockvideo, "fetch", lambda prov, q, *a, **k: het("video", q, *a, provider=prov, **k))
    monkeypatch.setattr(SC, "is_ok", lambda key: key != "pixabay:shared")                          # Pixabay nghỉ từ lượt TRƯỚC, Pexels còn sống nhưng hết clip
    monkeypatch.setattr(SC, "ready", lambda p: p != "pixabay")
    e, _ = _chay(_row(), khac, **kw)
    so = F.load_ledger(F.ledger_path(khac, "L_t"))
    assert "3" not in e["media"] and {"1#0", "3#0"}.isdisjoint(so) and "2#0" in so                  # cảnh phải hạ thì lần sau hỏi lại
    khac = tmp_path / "chet"

    def chet(*a, **k):
        raise SC.SourceDown("pixabay:shared", "down")
    monkeypatch.setattr(P, "fetch", chet), monkeypatch.setattr(hf_stockvideo, "fetch", chet)
    d, _ = _chay({**_row(), "media": {"1": _row()["media"]["1"]}}, khac, **kw)
    assert d["media"] == {} and not F.ledger_path(khac, "L_t").exists()                            # mất mạng: không đóng băng cảnh trống


# ---------------- dựng sổ từ hồ sơ cũ ----------------
HONG = ("{hỏng", "[]", '{"cau": 5}', '{"cau": {"1#0": 3}}', '{"cau": {"một": {"bo": true}, "1#0": {"kind": "video", "query": "mist 1", "file": "pexels_long/x.mp4"}}}',
        '{"cau": {"1#0": {"kind": "video", "query": "mist 1", "file": 7, "ket_qua": "x"}}}')


def _ho_so(out, row, *loai):
    """Hồ sơ mà một lần render để lại."""
    out.mkdir(exist_ok=True)
    if "chuong" in loai:
        d = out / "L_t_chapters"
        d.mkdir()
        for c, a in enumerate((0, 2, 4)):
            (d / f"ch{c:02d}.txt").write_text("\n".join(row["script"][a:a + 2]) + "\n", encoding="utf-8")
            (d / f"ch{c:02d}.media.json").write_text(json.dumps({str(int(k) - a): v for k, v in row["media"].items() if a < int(k) <= a + 2}))
    if "stock" in loai:
        (out / "L_t.stock.json").write_text(json.dumps(P.stock_sidecar(row)))
    if "render" in loai:
        ev = [{**v["stock_source"]["evidence"], "line": F.line_of(k)} for k, v in F.shots(row)]
        (out / "L_t.render.json").write_text(json.dumps({"media_evidence": ev}))


@pytest.mark.parametrize("loai", [("chuong",), ("stock",), ("stock", "render"), ("render",)])
def test_dung_so_tu_ho_so_lan_render_truoc(ng, tmp_path, loai):
    a = P.prepare(_row())
    _ho_so(tmp_path / "out", a, *loai)
    ng.dot, ng.goi = 2, []
    b, fz = _chay(_row(), tmp_path / "out")
    assert ng.goi == [] and _khoa(b) == _khoa(a) and "dựng lại 6 shot từ hồ sơ" in fz.lines()[0]
    assert F.ledger_path(tmp_path / "out", "L_t").is_file()


def test_ban_da_soat_thang_luot_chay_lai_do_dang(ng, tmp_path):
    """render.json là bản đã đăng; chương và stock.json là của lượt chạy lại bị ngắt, 24/12 đã ra clip khác."""
    soat, out = P.prepare(_row()), tmp_path / "out"
    _ho_so(out, soat, "render")
    ng.dot = 2
    do = P.prepare(_row())
    do["media"]["2"] = {**copy.deepcopy(soat["media"]["2"]), "vibe": {"v": "warn", "s": .1}}
    _ho_so(out, do, "chuong", "stock")
    ng.goi = []
    b, fz = _chay(_row(), out)
    assert [_id(b, i) for i in range(1, 7)] == [_id(soat, i) for i in range(1, 7)] and fz.report()["doi"] == [] and ng.goi == []
    assert b["media"]["2"] == do["media"]["2"]                                    # cùng clip: lấy mục đủ trường của chương


@pytest.mark.parametrize("cut", [False, True])
def test_chen_cau_ma_con_ho_so_do_dang_thi_ban_da_soat_van_thang(ng, tmp_path, cut):
    goc = _hai_cut() if cut else _row()
    soat, out = P.prepare(copy.deepcopy(goc)), tmp_path / "out"
    _ho_so(out, soat, "render")
    ng.dot = 2
    do = P.prepare(copy.deepcopy(goc))
    do["media"]["2"] = {**copy.deepcopy(soat["media"]["2"]), "vibe": {"v": "warn", "s": .1}}
    _ho_so(out, do, "chuong", "stock")
    r = _row(7)
    r["media"] = {str(int(k) + 1): copy.deepcopy(v) for k, v in goc["media"].items()}
    ng.goi = []
    sha = lambda x: [s["stock_sha256"] for _, s in F.shots(x)]  # noqa: E731
    assert {e["ket_qua"]["stock_sha256"] for e in F.recover(copy.deepcopy(r), out, "L_t").values()} == set(sha(soat))  # không lọt clip của lượt dở
    b, fz = _chay(r, out)
    assert sha(b) == sha(soat) and ng.goi == [] and fz.report()["doi"] == [] and b["media"]["3"]["vibe"] == {"v": "warn", "s": .1}


def _hai_cut(kind="video"):
    s = {"kind": kind, "provider": "pexels", "query": "q"}
    return _row(media={"1": {"kind": "local", "path": "a.jpg", "cuts": [{"at": "một", **s}, {"at": "chuyện", **s}]}})


@pytest.mark.parametrize("loai", [("stock",), ("render",), ("chuong",)])
def test_ho_so_cu_cua_shot_trong_cuts(ng, tmp_path, loai):
    """Shot chính là ảnh, hai cut cùng query: từng bị lệch chỉ số và nhân đôi clip đầu."""
    a, out = P.prepare(_hai_cut()), tmp_path / "out"
    _ho_so(out, a, *loai)
    ng.dot, ng.goi = 2, []
    b, fz = _chay(_hai_cut(), out)
    assert b == a and ng.goi == [] and fz.moved == [] and fz.report()["giu"] == 7
    assert {"1#1", "1#2"} <= set(F.load_ledger(F.ledger_path(out, "L_t")))


@pytest.mark.parametrize("loai", [("stock",), ("render",), ("chuong",)])
def test_ho_so_cu_cua_shot_ha_xuong_anh(ng, tmp_path, monkeypatch, loai):
    that = ng.fetch

    def het_video(kind, query, *a, **k):
        if kind == "video" and query == "mist 3":
            raise ValueError("hết clip")
        return that(kind, query, *a, **k)
    monkeypatch.setattr(P, "fetch", het_video)
    monkeypatch.setattr(hf_stockvideo, "fetch", lambda prov, q, *a, **k: het_video("video", q, *a, provider=prov, **k))
    a, out = P.prepare(_row(), stock_order=("pixabay",)), tmp_path / "out"
    assert a["media"]["3"]["kind"] == "image"
    _ho_so(out, a, *loai)
    ng.dot, ng.goi = 2, []
    b, fz = _chay(_row(), out, stock_order=("pixabay",))
    assert b == a and ng.goi == [] and fz.report()["doi"] == []


def test_ho_so_cu_khi_da_chen_cau(ng, tmp_path):
    a = P.prepare(_row())
    for i, loai in enumerate(("stock", "render")):
        out = tmp_path / f"o{i}"
        _ho_so(out, a, loai)
        r = _row(7)
        r["media"] = {str(int(k) + 1): v for k, v in _row()["media"].items()}
        b, fz = _chay(r, out)
        assert [_id(b, i + 1) for i in range(1, 7)] == [_id(a, i) for i in range(1, 7)] and len(fz.moved) == 6, loai


def test_ho_so_thieu_hoac_hong_thi_chon_moi_cau_ay(ng, tmp_path):
    a, out = P.prepare(_row()), tmp_path / "out"
    _ho_so(out, a, "stock")
    side = json.loads((out / "L_t.stock.json").read_text())
    (out / "L_t.stock.json").write_text(json.dumps([*side[:4], "rác", {"line": 9}, {**side[4], "line": "câu năm"}, {**side[5], "line": None}]))
    ng.dot = 2
    b, fz = _chay(_row(), out)
    assert fz.report() == {"giu": 4, "tai_lai": [], "doi": [5, 6]}
    for hong in HONG:
        F.ledger_path(out, "L_t").write_text(hong)
        assert _chay(_row(), out)[0]["media"].keys() == b["media"].keys()


def test_nha_khac_pexels_khoi_phuc_dung_thu_muc(ng, tmp_path):
    kw = {"stock_order": ("pixabay", "pexels")}
    a = P.prepare(_row(), **kw)
    assert {v["stock_source"]["provider"] for v in a["media"].values()} == {"pixabay", "pexels"}
    _ho_so(tmp_path / "out", a, "stock")
    ng.dot = 2
    assert _khoa(_chay(_row(), tmp_path / "out", **kw)[0]) == _khoa(a)


def test_lenh_dem_khong_ghi_gi(ng, tmp_path, monkeypatch, capsys):
    from tools.long import media_plan as M
    a = P.prepare(_row())
    _ho_so(tmp_path / "out", a, "stock")
    monkeypatch.setattr(M, "DATA", tmp_path)
    monkeypatch.setattr(M, "load", lambda pid: (None, _row()))
    P.Path(a["media"]["4"]["stock_path"]).unlink()
    assert F.main(["L_t"]) == 0 and "cho lại 5/6 shot" in (o := capsys.readouterr().out) and "thử tải lại: câu 4" in o
    assert not F.ledger_path(tmp_path / "out", "L_t").exists()
    for hong in HONG:                                                                             # sổ hỏng: lệnh đếm vẫn chạy, dùng hồ sơ cũ
        F.ledger_path(tmp_path / "out", "L_t").write_text(hong)
        assert F.main(["L_t"]) == 0 and "hồ sơ cũ cho lại 5/6 shot" in capsys.readouterr().out, hong
    F.main(["L_t", "--write"])
    ng.dot = 2
    assert _chay(_row(), tmp_path / "out")[1].report() == {"giu": 5, "tai_lai": [], "doi": [4]}


def test_render_one_dung_so_dong_bang(ng, tmp_path, monkeypatch, capsys):
    """Đường thật của runner: hai lần render_one, media đưa vào render_chapters phải y hệt."""
    vao = []
    (tmp_path / "o").mkdir()
    monkeypatch.setattr(HBR, "render_tts", lambda txt, wav, *a: bool(wav.write_bytes(b"w")) or True)
    monkeypatch.setattr(HBR, "pick_bgm", lambda *a: ("", 0.0))
    monkeypatch.setattr(HBR, "stock_dark_warnings", lambda row: [])
    monkeypatch.setattr(HBR, "render_chapters", lambda row, *a: vao.append(copy.deepcopy(row["media"])) or (True, "xong"))
    from library.tools import production_gates
    from tools.ops import plan_fields
    monkeypatch.setattr(production_gates, "long_script_report", lambda row: ([], []))
    monkeypatch.setattr(plan_fields, "block_reason", lambda *a: None)
    for name in ("integrity_issues", "short_story_issues", "reveal_issues", "style_scene_issues", "bare_lines"):
        monkeypatch.setattr(HBR, name, lambda *a, **k: [])
    row = {**_row(), "chapters": True}
    for dot in (1, 2):
        ng.dot = dot
        ok, note = HBR.render_one(copy.deepcopy(row), tmp_path / "o", "looks")
        assert ok, note
    assert vao[0] == vao[1] and "giữ nguyên 6 shot" in capsys.readouterr().out
    HBR.render_one(copy.deepcopy(row), tmp_path / "o", "looks", reselect_stock="1")
    assert [k for k in vao[0] if vao[2][k] != vao[0][k]] == ["1"]


def test_short_khong_dung_toi_so_dong_bang(ng, tmp_path, monkeypatch):
    monkeypatch.setattr(F, "Freezer", lambda *a, **k: pytest.fail("Short không qua sổ đóng băng"))
    monkeypatch.setattr(P, "prepare", lambda *a, **k: pytest.fail("Short không qua pexels_long"))
    monkeypatch.setattr(HBR, "render_tts", lambda txt, wav, *a: bool(wav.write_bytes(b"w")) or True)
    monkeypatch.setattr(HBR, "pick_bgm", lambda *a: ("", 0.0))
    lenh = []
    monkeypatch.setattr(HBR.subprocess, "run", lambda cmd, **k: lenh.append(list(map(str, cmd))) or (_ for _ in ()).throw(OSError("dừng ở bridge")))
    from library.tools import production_gates
    monkeypatch.setattr(production_gates, "hook_lint_issues", lambda row: [])
    for name in ("integrity_issues", "short_story_issues"):
        monkeypatch.setattr(HBR, name, lambda *a, **k: [])
    row = {**_row(2), "lane": "niem", "style": "ink", "day": "2026-12-24", "insight": "x", "novelty_ok": "t"}
    truoc = copy.deepcopy(row)
    with pytest.raises(OSError, match="bridge"):
        HBR.render_one(row, tmp_path, "draft", reselect_stock="het")
    assert row == truoc and lenh and "stock_path" not in " ".join(lenh[-1]) and not list(tmp_path.glob("*.stock*"))
