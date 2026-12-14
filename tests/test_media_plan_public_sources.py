"""media_plan: ảnh tĩnh cộng đồng nhiều nguồn khi `fill --online` (thiết kế 03/12 §2.6). Không mạng: adapter giả
(`STILL_ADAPTERS`), tải thử giả (`PREFETCH`), sổ cái giả (`VISUAL_LEDGER_REFS`), sổ hạn mức + thư viện chặn ở tmp."""
import io
import json
import os
import random
import time
import urllib.error
from email.message import Message
from pathlib import Path

import pytest
from PIL import Image

import long_script_lint  # noqa: F401  (nạp bản repo trước khi đổi ROOT)
import stock_image
from tools.long import media_plan as M
from tools.long import rebalance_config as RC
from tools.long import shotlist as S

KEY, PID = "fs_ps", "L_fs_ps"
REL = f"output/cl_staging/long/research/ai_media/{KEY}/"
WORDS = " ".join(["chữ"] * 20)


def img(p: Path, size, seed) -> Path:
    rnd = random.Random(str(seed))
    small = Image.new("L", (16, 9))
    small.putdata([rnd.randrange(256) for _ in range(16 * 9)])
    small.resize(size).convert("RGB").save(p)
    return p


@pytest.fixture
def env(tmp_path, monkeypatch):
    data = tmp_path / "output/cl_staging/long"
    (data / "research/ai_media" / KEY).mkdir(parents=True)
    (data / "shotlist").mkdir(parents=True)
    monkeypatch.setattr(M, "ROOT", tmp_path)
    monkeypatch.setattr(M, "DATA", data)
    monkeypatch.setattr(M, "GROK", tmp_path / "output/cl_staging/grokbot")
    monkeypatch.setattr(M, "PUBLIC_RESOLVER", None)
    monkeypatch.setattr(M, "ONLINE", True)
    monkeypatch.setattr(M, "DEPTH_READY", lambda p: False)
    monkeypatch.setattr(M, "FRAMES", lambda p: None)
    monkeypatch.setattr(M, "VISUAL_LEDGER_REFS", lambda *a: set())
    monkeypatch.setenv("SOURCE_CAPACITY", str(tmp_path / "source_capacity.json"))
    bl = tmp_path / "blocklist.json"
    bl.write_text(json.dumps({"entries": []}), encoding="utf-8")
    monkeypatch.setenv("MEDIA_BLOCKLIST", str(bl))
    e = tmp_path / ".env"
    e.write_text("SMITHSONIAN_API_KEY=SECRET-si\nEUROPEANA_KEY=SECRET-eu\n", encoding="utf-8")
    monkeypatch.setattr(stock_image, "ENV_FILE", e)
    calls: list[tuple[str, str]] = []
    pool: dict[str, list[dict]] = {}
    files: dict[str, Path] = {}
    (tmp_path / "imgs").mkdir()

    def adapter(src):
        def run(q, limit=6):
            calls.append((src, q))
            res = pool.get(src, [])
            if isinstance(res, Exception):
                raise res
            return res
        return run
    monkeypatch.setattr(M, "STILL_ADAPTERS", {s: adapter(s) for s in M.STILL_ADAPTERS})
    monkeypatch.setattr(M, "PREFETCH", lambda spec: files.get(M._spec_id(spec)))
    M._DOWN.clear()

    class E:
        pass
    E.root, E.calls, E.pool, E.files, E.bl = tmp_path, calls, pool, files, bl

    def cand(src, ref, size=(2400, 1600), seed=None, caption="", spec=None, w=None, h=None):
        spec = spec or ({"kind": "museum", "ref": ref} if ":" in ref and not ref.startswith(("commons:", "ov:", "europeana:", "wellcome:"))
                        else {"kind": "ext", "ref": ref})
        if size:
            files[M._spec_id(spec)] = img(tmp_path / "imgs" / f"{abs(hash(ref))}.jpg", size, seed if seed is not None else ref)
        c = {"ref": ref, "spec": spec, "title": caption or ref, "caption": caption or ref, "license": "CC0", "w": w, "h": h}
        pool.setdefault(src, []).append(c)
        return c
    E.cand = cand
    return E


def bt(role="INSERT", b=5, hold=None):
    return {"b": b, "lines": [b], "role": role, "hold_s": hold if hold is not None else 6.0}


def _http(code, body=b""):
    return urllib.error.HTTPError("https://x/?api_key=SECRET-1", code, "err", Message(), io.BytesIO(body))


def test_thu_tu_nguon_theo_profile_va_vai(env):
    assert M._public_still(bt("PLACE"), "phố cổ", "fs", set(), {}) is None
    assert env.calls[0][0] == "commons"
    env.calls.clear()
    assert M._public_still(bt("CHAR"), "Đức Phật ngồi thiền", "bud", set(), {}) is None
    assert env.calls[0][0] == "smithsonian"
    assert [s for s, _ in env.calls if s == "openverse"] == []   # openverse không cho CHAR


def test_xoay_ba_nguon_dau_theo_so_lan_da_dung():
    assert M._still_order("bud", "CHAR", {}) == ["smithsonian", "japansearch", "met", "cma", "commons"]
    assert M._still_order("bud", "CHAR", {"smithsonian": 2, "japansearch": 1}) == ["met", "japansearch", "smithsonian", "cma", "commons"]
    assert M._still_order("fs", "REACT", {}) == list(RC.PUBLIC_STILL_ORDER["fs"]["*"])


def test_nguon_down_nhuong_nguon_ke_va_khong_goi_lai(env):
    env.pool["commons"] = _http(429)
    env.cand("europeana", "europeana:/1/a")
    env.cand("europeana", "europeana:/1/b")
    got = M._public_still(bt("PLACE"), "phố", "fs", set(), {})
    assert got["ref"] == "europeana:/1/a" and got["_tall"] is False
    assert "commons" in M._DOWN
    n = len([c for c in env.calls if c[0] == "commons"])
    got2 = M._public_still(bt("PLACE", b=9), "phố", "fs", {"europeana:/1/a"}, {})
    assert got2["ref"] == "europeana:/1/b"
    assert len([c for c in env.calls if c[0] == "commons"]) == n == 1
    assert "SECRET" not in (env.root / "source_capacity.json").read_text(encoding="utf-8")


def test_prefetch_hong_hoac_anh_nho_thi_ung_vien_ke(env):
    env.cand("japansearch", "jps:cobas-1", size=None)            # tải thử hỏng
    env.cand("japansearch", "jps:cobas-2", size=(843, 600))      # quá nhỏ (AIC)
    env.cand("japansearch", "jps:cobas-3", size=(2000, 1500))
    got = M._public_still(bt("INSERT"), "thắp nén hương trên bát hương", "fs", set(), {})
    assert got == {"kind": "museum", "ref": "jps:cobas-3", "_tall": False}


def test_anh_doc_khong_ghi_layout_va_bi_loai_o_beat_can_chuyen_dong(env):
    env.cand("japansearch", "jps:cobas-9", size=(1000, 2000))
    assert M._public_still(bt("INSERT"), "bát hương", "fs", set(), {"moving": True}) is None
    got = M._public_still(bt("INSERT"), "bát hương", "fs", set(), {"moving": False})
    assert got["_tall"] is True
    # qua Realiser: ảnh dọc -> không layout/cine; ảnh ngang -> layout full + cine
    _plan(env, [_beat(40, "INSERT", "public", source_plan="ai", via="image", demoted="x")])
    R = M.Realiser(PID, *_row_sl(env))
    R.starts = {n: 500.0 for n in range(1, 61)}    # ngoài 120 s đầu: không bắt chuyển động
    spec = R._public(_beat(40, "INSERT"), 40, "image")
    assert spec == {"kind": "museum", "ref": "jps:cobas-9"}


def test_trung_dhash_giua_hai_nguon_bi_bo(env):
    env.cand("smithsonian", "si:a", seed="cung-anh")
    env.cand("met", "met:b", seed="cung-anh")        # cùng ảnh, nguồn khác
    env.cand("met", "met:c", seed="anh-khac")
    ctx = {}
    assert M._public_still(bt("CHAR"), "Đức Phật", "bud", set(), ctx)["ref"] == "si:a"
    got = M._public_still(bt("CHAR", b=20), "Đức Phật", "bud", {"si:a"}, ctx)
    assert got["ref"] == "met:c"


def test_truy_van_ja_theo_chu_de_roi_mac_dinh_vai():
    q = M._still_queries
    assert q("japansearch", bt("INSERT"), "Đốt nén hương trên bát hương", "fs") == ["香炉"]
    assert q("japansearch", bt("INSERT"), "Chuyện nhà cửa", "fs") == []        # FS: chỉ theo chủ đề
    assert q("japansearch", bt("ESTAB"), "bát hương", "fs") == []              # FS: chỉ INSERT/SYMBOL
    assert "釈迦" not in q("japansearch", bt("CHAR"), "Đức Thích Ca", "bud_ancient")
    assert set(q("japansearch", bt("CHAR"), "Đức Thích Ca ở Kiền Đà La", "bud_ancient")) <= {"ガンダーラ", "仏塔"}
    assert q("japansearch", bt("CHAR"), "Đức Thích Ca", "bud")[0] == "釈迦"
    assert q("japansearch", bt("INSERT"), "Đức Thích Ca", "bud") == []           # BUD: tranh/tượng ở CHAR/SYMBOL
    assert q("smithsonian", bt("SYMBOL"), "hoa sen nở", "bud")[:2] == ["lotus", "Buddhist lotus"]   # chủ đề khớp lời trước, rồi mặc định vai
    assert q("commons", bt("PLACE"), "phố", "fs") == list(RC.PUBLIC_QUERIES["fs"]["PLACE"])


def test_blocklist_va_so_cai_loai_ung_vien(env):
    env.bl.write_text(json.dumps({"entries": [
        {"scope": "all", "kind": "id", "value": "si:cam"},
        {"scope": "bud", "kind": "caption", "value": "skull cup"}]}), encoding="utf-8")
    os.utime(env.bl, (time.time() + 5, time.time() + 5))
    env.cand("smithsonian", "si:cam")
    env.cand("smithsonian", "si:xau", caption="Tibetan skull cup")
    env.cand("smithsonian", "si:cu")
    env.cand("smithsonian", "si:moi")
    got = M.resolve_public(bt("CHAR"), "Đức Phật", "bud", "image", {"si:cu"}, {})
    assert got["ref"] == "si:moi"
    _plan(env, [_beat(30, "CHAR", "public", source_plan="ai", via="image", demoted="x")], series="bud")
    M.VISUAL_LEDGER_REFS = lambda ch, pid, day: {"si:moi"}
    try:
        R = M.Realiser(PID, *_row_sl(env))
    finally:
        M.VISUAL_LEDGER_REFS = lambda *a: set()
    assert "si:moi" in R.public_used


def test_cache_tim_dung_lai_va_dung_cache_cu_khi_mang_loi(env):
    env.cand("commons", "commons:File:A.jpg", spec={"kind": "commons", "file": "File:A.jpg"})
    a = M._search_cached("commons", "temple")
    b = M._search_cached("commons", "temple")
    assert a == b and len(env.calls) == 1
    p = next((env.root / "chunks_cache/public_search/commons").iterdir())
    d = json.loads(p.read_text(encoding="utf-8")); d["t"] = 0
    p.write_text(json.dumps(d), encoding="utf-8")
    env.pool["commons"] = urllib.error.URLError("mất mạng")
    assert M._search_cached("commons", "temple") == a and len(env.calls) == 2
    env.pool["commons"] = []
    M._search_cached("commons", "khong co")
    assert len(list((env.root / "chunks_cache/public_search/commons").iterdir())) == 2   # rỗng cũng cache


def test_offline_khong_goi_adapter(env, monkeypatch):
    monkeypatch.setattr(M, "ONLINE", False)
    env.cand("smithsonian", "si:a")
    assert M.resolve_public(bt("CHAR"), "Đức Phật", "bud", "image", set()) is None
    assert env.calls == []


def test_catalog_trong_repo_ton_trong_max_dur_va_risk(env, monkeypatch):
    lib = env.root / "library/public_catalog"
    lib.mkdir(parents=True)
    items = [
        {"kind": "pdvideo", "ref": "commons:File:R.webm", "dur": 9, "max_dur": 10, "profiles": ["fs"], "roles": ["ESTAB"], "risk": "Content ID"},
        {"kind": "pdvideo", "ref": "commons:File:A.webm", "start": 4, "dur": 9, "max_dur": 10, "fit": "blur", "profiles": ["fs"],
         "roles": ["ESTAB"], "title": "Le village de Namo", "year": 1900, "risk": "", "note": "640x480"},
    ]
    (lib / "cat.json").write_text(json.dumps(items), encoding="utf-8")
    monkeypatch.setattr(RC, "PUBLIC_CATALOGS", ("library/public_catalog/cat.json",))
    assert M._catalog("fs", "ESTAB", "pdvideo", set(), hold=12) is None
    got = M._catalog("fs", "ESTAB", "pdvideo", set(), hold=5)
    assert got == {"kind": "pdvideo", "ref": "commons:File:A.webm", "start": 4, "dur": 6, "fit": "blur"}
    assert M._catalog("bud", "ESTAB", "pdvideo", set(), hold=5) is None
    monkeypatch.setattr(RC, "PDVIDEO_CURATED_ALLOW_RISK", True)
    assert M._catalog("fs", "ESTAB", "pdvideo", set(), hold=5)["ref"] == "commons:File:R.webm"



def test_catalog_lumiere_that_trong_repo(env):
    """PR 2: library/public_catalog/pd_films_indochine.json (cấu hình mặc định) chỉ cho FS, ≤ 10 s, bỏ bản dính cờ risk."""
    import shutil
    real = Path(__file__).resolve().parent.parent / "library/public_catalog/pd_films_indochine.json"
    dst = env.root / "library/public_catalog/pd_films_indochine.json"
    dst.parent.mkdir(parents=True)
    shutil.copy(real, dst)
    risky = {it["ref"] for it in json.loads(real.read_text(encoding="utf-8")) if it["risk"]}
    used, seen = set(), []
    while (got := M._catalog("fs", "PLACE", "pdvideo", used, hold=8)):
        assert got["dur"] <= 9 and got["ref"] not in risky and set(got) <= {"kind", "ref", "start", "dur", "fit"}
        seen.append(got["ref"])
        used.add(got["ref"])
    assert len(seen) >= 4
    assert M._catalog("bud", "PLACE", "pdvideo", set(), hold=8) is None
    assert M._catalog("fs", "PLACE", "pdvideo", set(), hold=12) is None

def test_catalog_cu_trong_data_giu_nguyen_khoa(env):
    (env.root / "output/cl_staging/long/public_catalog.json").write_text(json.dumps(
        [{"kind": "museum", "ref": "met:1", "title": "Tượng", "year": 300, "profiles": ["bud"], "note": "x"}]), encoding="utf-8")
    assert M._catalog("bud", "CHAR", "image", set()) == {"kind": "museum", "ref": "met:1", "title": "Tượng", "year": 300}


# ---- dựng plan nhỏ cho Realiser ----
def _beat(b, role="CHAR", src="ai", **kw):
    return {"b": b, "lines": [b], "role": role, "source": src, "hold_s": S.est_duration(f"Câu {b} {WORDS}."),
            "cast": [], "fact_terms": [], "transition_in": "cut", "role_reason": "", **kw}


def _plan(env, special, series="fs"):
    scr = [f"Câu {i} {WORDS} bát hương Đức Phật." for i in range(1, 61)]
    beats = [_beat(i) for i in range(1, 61)]
    for b in special:
        beats[b["b"] - 1] = b
    prof = "bud" if series == "bud" else "fs"
    sl = {"id": PID, "version": 2, "script_sha1": S.sha1_lines(scr), "factpack_sha1": "0" * 40,
          "bible": {"world": "", "world_en": "", "cast": {}, "props": [], "palette": {}, "negative": [], "motifs": [], "llm_todo": []},
          "beats": beats, "warnings": [], "rebalance": {"profile": prof, "caps": S.REBALANCE_CAPS[prof], "kept": [], "clip_fallback": {}}}
    sl["quota"] = S.quota(beats)
    (env.root / "output/cl_staging/long/shotlist" / f"{PID}.json").write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")
    row = {"id": PID, "series": series, "script": scr, "media": {}, "visuals": {}}
    (env.root / f"output/cl_staging/long/plan_{PID}.json").write_text(json.dumps([row], ensure_ascii=False), encoding="utf-8")


def _row_sl(env):
    _, row = M.load(PID)
    return row, M.load_shotlist(PID)


# ---------------- vòng sửa review 03/12 ----------------
def test_catalog_muc_da_dung_hoac_bi_chan_nhuong_muc_ke_va_khong_chan_online(env):
    (env.root / "output/cl_staging/long/public_catalog.json").write_text(json.dumps([
        {"kind": "commons", "file": "File:Used.jpg", "roles": ["INSERT"]},
        {"kind": "commons", "file": "File:Flag_of_x.jpg", "roles": ["INSERT"], "note": "quốc kỳ"},
        {"kind": "museum", "ref": "met:9", "roles": ["INSERT"]}]), encoding="utf-8")
    env.bl.write_text(json.dumps({"entries": [{"scope": "all", "kind": "caption", "value": "flag"}]}), encoding="utf-8")
    os.utime(env.bl, (time.time() + 5, time.time() + 5))
    used = {"commons:File:Used.jpg"}                   # dạng chuẩn của sổ cái / thư viện chặn
    assert M._catalog("fs", "INSERT", "image", used) == {"kind": "museum", "ref": "met:9"}
    used.add("met:9")
    assert M._catalog("fs", "INSERT", "image", used) is None
    env.cand("japansearch", "jps:cobas-5")             # catalog cạn -> nhánh online vẫn chạy
    got = M.resolve_public(bt("INSERT"), "bát hương", "fs", "image", used, {})
    assert got["ref"] == "jps:cobas-5"


def test_anh_doc_bi_loai_o_beat_dong_van_nhan_o_beat_tinh_sau_do(env):
    env.cand("japansearch", "jps:cobas-t", size=(1000, 2000))      # cỡ chưa biết lúc tìm
    ctx = {}
    assert M._public_still(bt("INSERT"), "bát hương", "fs", set(), {**ctx, "moving": True, "rejected": (rej := set())}) is None
    assert rej == set()                                            # không vào danh sách loại chung
    got = M._public_still(bt("INSERT", b=20), "bát hương", "fs", set(), {"moving": False, "rejected": rej})
    assert got["ref"] == "jps:cobas-t" and got["_tall"] is True


def test_anh_doc_biet_co_bo_truoc_khi_tai_thu_va_dung_khi_het_luot(env, monkeypatch):
    fetched = []
    monkeypatch.setattr(M, "PREFETCH", lambda spec: fetched.append(M._spec_id(spec)) or env.files.get(M._spec_id(spec)))
    env.cand("japansearch", "jps:cobas-tall", size=(1000, 2000), w=1000, h=2000)
    assert M._public_still(bt("INSERT"), "bát hương", "fs", set(), {"moving": True}) is None
    assert fetched == []                                           # biết dọc từ kết quả tìm: không tốn lượt tải thử
    env.pool.clear(); env.calls.clear()
    import shutil
    shutil.move(str(env.root / "chunks_cache/public_search"), str(env.root / "old_search_cache"))   # bỏ cache tìm của lượt trên
    for i in range(RC.PUBLIC_MAX_FETCH_PER_BEAT):
        env.cand("japansearch", f"jps:cobas-s{i}", size=(800, 600))   # nhỏ: hỏng cả
    env.cand("met", "met:ok")
    assert M._public_still(bt("INSERT"), "bát hương", "fs", set(), {}) is None
    assert [s for s, _ in env.calls] == ["japansearch"]          # hết lượt: không tìm thêm nguồn/truy vấn


def test_adapter_that_va_prefetch_that_voi_module_gia(env, monkeypatch, tmp_path):
    import hf_commons
    import hf_extmedia
    import hf_museum
    import hf_openverse
    monkeypatch.setattr(M, "STILL_ADAPTERS", {"commons": M._commons_adapter, "openverse": M._openverse_adapter,
                                              "wellcome": M._ext_adapter("wellcome"), "europeana": M._ext_adapter("europeana"),
                                              "met": M._museum_adapter("met"), "smithsonian": M._museum_adapter("si")})
    monkeypatch.setattr(M, "PREFETCH", None)
    monkeypatch.setattr(hf_commons, "search", lambda q, limit=30, allow_by=False: [
        {"file": "File:Pd.jpg", "w": 2000, "h": 1500, "license": "Public domain"},
        {"file": "File:By.jpg", "w": 2000, "h": 1500, "license": "CC BY-SA 4.0"}])
    monkeypatch.setattr(hf_openverse, "search", lambda q, limit=20: [
        {"ref": "ov:1", "title": "Pagoda", "creator": "A", "license": "CC BY 2.0", "w": 3000, "h": 2000}])
    seen_ext = []
    monkeypatch.setattr(hf_extmedia, "search", lambda q, srcs, limit=15, strict=False: seen_ext.append((srcs, strict)) or [
        {"ref": f"{srcs[0]}:x", "title": "T", "artist": "B", "license": "CC0"}])
    seen_mu = []
    monkeypatch.setattr(hf_museum, "search", lambda q, limit=8, sources=(), strict=False: seen_mu.append((sources, strict)) or [
        {"ref": f"{sources[0]}:1", "title": "Buddha", "caption": "Buddha bronze", "license": "CC0", "w": None, "h": None}])
    c = M._commons_adapter("temple")
    assert c[0]["spec"] == {"kind": "commons", "file": "File:Pd.jpg"} and c[0]["ref"] == "commons:File:Pd.jpg"
    assert c[1]["spec"] == {"kind": "commons", "file": "File:By.jpg", "by": True}
    assert M._openverse_adapter("x")[0]["spec"] == {"kind": "openverse", "ref": "ov:1"}
    assert M._ext_adapter("europeana")("x")[0]["spec"] == {"kind": "ext", "ref": "europeana:x"} and seen_ext[-1] == (("europeana",), True)
    assert M._museum_adapter("si")("x")[0]["spec"] == {"kind": "museum", "ref": "si:1"} and seen_mu[-1] == (("si",), True)
    # _prefetch thật gọi đúng fetch mà bridge gọi; lỗi -> None
    big = img(tmp_path / "big.jpg", (2000, 1500), "x")
    calls = []
    monkeypatch.setattr(hf_commons, "fetch", lambda f, allow_by=False, page=None: calls.append(("commons", f, allow_by, page)) or (big, "c"))
    monkeypatch.setattr(hf_museum, "fetch", lambda ref: calls.append(("museum", ref)) or (big, "c"))
    monkeypatch.setattr(hf_openverse, "fetch", lambda ref: (_ for _ in ()).throw(ValueError("NC")))
    monkeypatch.setattr(hf_extmedia, "fetch", lambda ref: calls.append(("ext", ref)) or (big, "c"))
    assert M._prefetch({"kind": "commons", "file": "File:By.jpg", "by": True}) == big
    assert M._prefetch({"kind": "museum", "ref": "si:1"}) == big and M._prefetch({"kind": "ext", "ref": "wellcome:x"}) == big
    assert M._prefetch({"kind": "openverse", "ref": "ov:1"}) is None and M._prefetch({"kind": "local"}) is None
    assert calls == [("commons", "File:By.jpg", True, None), ("museum", "si:1"), ("ext", "wellcome:x")]
    # đi trọn đường: fs PLACE -> commons (adapter thật + prefetch thật) -> spec có "by"
    got = M._public_still(bt("PLACE"), "phố cổ", "fs", {"commons:File:Pd.jpg"}, {})
    assert got == {"kind": "commons", "file": "File:By.jpg", "by": True, "_tall": False}


def test_catalog_prelinger_chau_a_hop_le():
    """04/12: phim Prelinger châu Á tuyển tay — đã đăng ký, đúng khuôn catalog, ≤ 10 s, không bud_ancient."""
    rel = "library/public_catalog/pd_films_prelinger_asia.json"
    assert rel in RC.PUBLIC_CATALOGS
    items = json.loads((Path(__file__).resolve().parent.parent / rel).read_text(encoding="utf-8"))
    assert len(items) >= 8
    keys = set(json.loads((Path(__file__).resolve().parent.parent / "library/public_catalog/pd_films_indochine.json")
                          .read_text(encoding="utf-8"))[0])
    for it in items:
        assert set(it) == keys and it["kind"] == "pdvideo" and it["ref"].startswith("ia:")
        assert 0 < it["dur"] <= it["max_dur"] <= 10
        assert it["profiles"] and set(it["profiles"]) <= {"fs", "bud"} and it["start"] >= 0
        assert it["roles"] and set(it["roles"]) <= {"ESTAB", "PLACE", "INSERT"}
    spans = {}
    for it in items:   # không chồng đoạn trong cùng phim, ≤ 3 đoạn mỗi phim
        spans.setdefault(it["ref"], []).append((it["start"], it["start"] + it["dur"]))
    for ref, ss in spans.items():
        ss.sort()
        assert len(ss) <= 3 and all(a[1] <= b[0] for a, b in zip(ss, ss[1:])), ref


@pytest.mark.parametrize("rel", [c for c in RC.PUBLIC_CATALOGS])
def test_moi_catalog_tuyen_tay_dung_khuon(rel):
    """04/12: mọi catalog tuyển tay đã đăng ký — đúng khuôn, ≤ 10 s, không chồng đoạn, ≤ 3 đoạn/phim, không bud_ancient."""
    root = Path(__file__).resolve().parent.parent
    items = json.loads((root / rel).read_text(encoding="utf-8"))
    keys = set(json.loads((root / "library/public_catalog/pd_films_indochine.json").read_text(encoding="utf-8"))[0])
    assert items
    spans = {}
    for it in items:
        assert set(it) == keys and it["kind"] == "pdvideo" and it["ref"].startswith(("ia:", "commons:File:", "ob:"))
        assert 0 < it["dur"] <= it["max_dur"] <= 10 and it["start"] >= 0
        assert it["profiles"] and set(it["profiles"]) <= {"fs", "bud"}
        assert it["roles"] and set(it["roles"]) <= {"ESTAB", "PLACE", "INSERT"}
        spans.setdefault(it["ref"], []).append((it["start"], it["start"] + it["dur"]))
    for ref, ss in spans.items():
        ss.sort()
        assert len(ss) <= 3 and all(a[1] <= b[0] for a, b in zip(ss, ss[1:])), ref
