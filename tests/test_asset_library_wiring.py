"""PO 04/12 — nối kho tài sản vào Long: (1) nguồn `library` trong rebalance (sau reuse của tập, trước cộng đồng, chỉ khi
thiếu lượt AI); (2) fill gắn ảnh kho vào ai_media/<key>/lib_<asset_id>; (3) `ingest` nạp ảnh/clip AI của tập; (4) ghi lần
dùng khi đăng. Manifest giả trong tmp, không mạng, không đụng manifest thật."""
import json
import random
from datetime import date
from pathlib import Path

import pytest
from PIL import Image

import long_script_lint  # noqa: F401  (nạp bản repo trước khi đổi ROOT)
from library.tools import assets as A
from tools.long import asset_library as AL
from tools.long import media_plan as M
from tools.long import rebalance_config as RC
from tools.long import shotlist as S


@pytest.fixture(autouse=True)
def _thu_tu_community_first(monkeypatch):
    """File này kiểm thứ tự PO 02–04/12 (community_first); mặc định mới archival_first (PO 18/12) có test riêng."""
    monkeypatch.setattr(RC, "PRIORITY", "community_first")


PID, KEY = "L_bud_t", "bud_t"
REL = f"output/cl_staging/long/research/ai_media/{KEY}"
ROLES = ["ESTAB", "CHAR", "INSERT", "SYMBOL", "PLACE", "CHAR", "BREATH", "INSERT", "SYMBOL", "CHAR"]
TODAY = date(2026, 12, 4)


def noise(p: Path, seed, size=(64, 36)):
    rnd = random.Random(str(seed))
    im = Image.new("RGB", size)
    im.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(size[0] * size[1])])
    p.parent.mkdir(parents=True, exist_ok=True)
    im.save(p)
    return p


# ---------------- 1. rebalance (hàm thuần, nguồn kho giả) ----------------
def make_sl(n=80, hold=6.0, roles=ROLES):
    beats = [{"b": i, "lines": [i], "role": roles[(i - 1) % len(roles)], "source": "ai", "hold_s": hold, "cast": [],
              "fact_terms": [], "motif": "", "transition_in": "cut", "role_reason": ""} for i in range(1, n + 1)]
    sl = {"id": PID, "version": 1, "script_sha1": "0" * 40, "factpack_sha1": "0" * 40,
          "bible": {"world": "", "world_en": "", "cast": {}, "props": [], "palette": {}, "negative": [], "motifs": [],
                    "llm_todo": []}, "beats": beats, "warnings": []}
    sl["quota"] = S.quota(beats)
    return sl


def have_except(sl, missing):
    return {S.beat_image(b) for b in sl["beats"] if b["b"] not in set(missing)}


def by_b(sl):
    return {b["b"]: b for b in sl["beats"]}


def fake_library(assets=None, calls=None):
    """Kho giả: mỗi beat nhận ảnh `lib<b>` (hoặc theo bảng `assets` {b: id}); ảnh đã lấy thì không trả lại."""
    def pick(beat, text, prompt, taken):
        if calls is not None:
            calls.append(beat["b"])
        aid = (assets or {}).get(beat["b"], f"lib{beat['b']:03d}") if assets is None or beat["b"] in assets else None
        return {"asset": aid, "why": "giả"} if aid and aid not in taken else None
    return pick


MISSING = [22, 23, 24, 25, 26, 27, 28, 29, 30]   # CHAR 22/26/30, INSERT 23/28, SYMBOL 24/29, PLACE 25, BREATH 27


def run(sl, missing, images=0, **kw):
    kw.setdefault("profile", "bud")
    return S.rebalance(sl, have=have_except(sl, missing), capacity={"images": images, "clips": 0}, **kw)


def test_kho_sau_reuse_truoc_cong_dong_chi_vai_cho_phep():
    sl = make_sl()
    base = run(sl, MISSING)
    out = run(sl, MISSING, library=fake_library())
    rb, bb, b0 = out["rebalance"], by_b(out), by_b(base)
    for n in (24, 25, 27, 29):                                   # SYMBOL/PLACE/BREATH trừu tượng: trước đây cộng đồng, nay kho
        assert b0[n].get("community") and bb[n]["source"] == "library" and bb[n]["via"] == "image", bb[n]
        assert bb[n]["asset"] == f"lib{n:03d}" and "kho trước cộng đồng" in bb[n]["demoted"] and not bb[n].get("community")
    for n in (23, 28):                                           # INSERT: reuse của chính tập vẫn TRƯỚC kho
        assert bb[n]["source"] == "reuse" and "reuse trước" in bb[n]["demoted"]
    for n in (22, 26, 30):                                       # CHAR không lấy kho (mặt người khác tập)
        assert bb[n]["source"] != "library"
    assert rb["library"] == 4 and rb["library_first"] == 4 and rb["caps"]["library"] == RC.LIBRARY_CAP["bud"]
    assert rb["community"] == base["rebalance"]["community"] - 4
    assert rb["after"]["library"] <= rb["caps"]["library"] + 1e-6
    assert S.validate(out) == []
    assert out == run(sl, MISSING, library=fake_library())       # tất định
    assert any("kho ảnh (library): 4 beat" in x for x in S.rebalance_report(out))


def test_khong_co_nguon_kho_thi_y_nhu_truoc():
    sl = make_sl()
    out = run(sl, MISSING)
    assert "library" not in out["rebalance"] and "library" not in out["rebalance"]["caps"]
    assert all(b["source"] != "library" and "asset" not in b for b in out["beats"])
    miss = run(sl, MISSING, library=lambda *a: None)             # có kho nhưng không ảnh nào khớp: nguồn y như không có kho
    assert [(b["source"], b.get("via")) for b in miss["beats"]] == [(b["source"], b.get("via")) for b in out["beats"]]
    assert miss["rebalance"]["library"] == 0


def test_du_luot_ai_thi_khong_dung_kho_va_luot_du_tra_ve_ai():
    sl = make_sl()
    calls: list = []
    full = run(sl, MISSING, images=len(MISSING), library=fake_library(calls=calls))
    assert not calls and full["rebalance"]["library"] == 0       # còn đủ lượt: vẽ mới, không tra kho
    part = run(sl, MISSING, images=8, library=fake_library())    # thiếu 1 lượt: lượt AI còn trống trả beat kho/reuse về AI
    rb = part["rebalance"]
    assert len(rb["kept"]) == 8 or rb["ai_needed"] <= 8
    assert sum(1 for b in part["beats"] if b["b"] in MISSING and b["source"] in ("ai", "flow")) == 8


def test_tran_rieng_va_moi_anh_mot_lan_va_cam_mo_bai():
    sl = make_sl()
    one = run(sl, MISSING, library=fake_library(assets={24: "X", 25: "X", 27: "X", 29: "X"}))
    assert sum(1 for b in one["beats"] if b.get("asset") == "X") == 1                      # một ảnh kho một lần / tập
    tight = run(sl, MISSING, library=fake_library(), caps={"library": .02})                # 480 s × 2 % = 9,6 s -> 1 beat 6 s
    assert tight["rebalance"]["library"] == 1 and tight["rebalance"]["caps"]["library"] == .02
    off = run(sl, MISSING, library=fake_library(), caps={"library": 0})
    assert off["rebalance"]["library"] == 0
    early = run(make_sl(), [4, 5], library=fake_library())                                 # beat 4, 5 bắt đầu ở 18 s, 24 s < 40 s
    assert all(by_b(early)[n]["source"] != "library" for n in (4, 5))


def test_kho_trong_bang_thay_the_khi_cong_dong_da_hut():
    sl = make_sl()
    for b in sl["beats"]:
        if b["b"] in (24, 29):
            b["community_miss"] = True                           # cộng đồng từng không có asset -> beat xếp hàng xin AI
    out = run(sl, MISSING, library=fake_library())
    bb = by_b(out)
    for n in (24, 29):                                           # SYMBOL bị hạ: kho đứng trước pexels/public trong bảng
        assert bb[n]["source"] == "library" and "AI cạn" in bb[n]["demoted"], bb[n]
    assert out["rebalance"]["library_first"] == 2 and out["rebalance"]["library"] == 4


def test_chuoi_nguon_kho_khong_qua_ba():
    sl = make_sl(roles=["ESTAB"] + ["SYMBOL"] * 9)
    missing = list(range(22, 31))
    out = run(sl, missing, library=fake_library(), caps={"library": 1.0})
    seq = [b["source"] for b in out["beats"]]
    run_len = best = 0
    for s in seq:
        run_len = run_len + 1 if s == "library" else 0
        best = max(best, run_len)
    assert 0 < best <= RC.SOURCE_RUN_MAX


def test_giu_beat_kho_da_gan_va_khong_cap_lai_anh_do():
    sl = make_sl()
    first = run(sl, MISSING, library=fake_library())
    kept = {b["b"]: {} for b in first["beats"] if b["source"] == "library"}
    again = S.rebalance(first, have=have_except(sl, MISSING), capacity={"images": 0, "clips": 0}, profile="bud",
                        keep=kept, library=fake_library(assets={n: "lib024" for n in MISSING}))
    assert [b.get("asset") for b in again["beats"] if b["source"] == "library"].count("lib024") == 1
    assert by_b(again)[24]["asset"] == "lib024" and 24 in again["rebalance"]["fixed"]


# ---------------- 2. bộ tìm ảnh kho (manifest giả) ----------------
def rec(root: Path, aid: str, pham_vi: str, prompt: str = "", *, tags=(), ai=True, w=1920, h=1080, rel=None, used=(),
        lic="AI Generated (Internal License)", seed=None, make=True):
    rel = rel or f"output/cl_staging/grokbot/lo_kho/out/{aid}.png"
    if make:
        noise(root / rel, seed or aid)
    sha = (aid + "0" * 64)[:64]
    return {"asset_id": aid, "sha256": sha, "kind": "img", "path": rel, "paths": [rel], "w": w, "h": h, "pham_vi": pham_vi,
            "prompt": prompt, "tags": {"core": list(tags), "domain": []}, "ai_generated": ai,
            "license": {"type": lic, "commercial_allowed": True}, "source": {"type": "grokbot", "ref": aid},
            "video_da_dung": list(used), "path_kind": "local"}


@pytest.fixture
def kho(tmp_path, monkeypatch):
    (tmp_path / "library/channels").mkdir(parents=True)
    for ch in ("bud", "fs"):
        (tmp_path / "library/channels" / f"{ch}.yaml").write_text(json.dumps({"kenh": ch}), encoding="utf-8")
    monkeypatch.delenv("ASSET_MANIFEST", raising=False)
    bl = tmp_path / "blocklist.json"
    bl.write_text(json.dumps({"entries": []}), encoding="utf-8")
    monkeypatch.setenv("MEDIA_BLOCKLIST", str(bl))
    (tmp_path / REL).mkdir(parents=True)

    def put(records):
        A.write_manifest(tmp_path / "library/assets/manifest.jsonl", records)
        return tmp_path
    return put


def lib_of(root, profile="bud", pid=PID):
    return AL.Library(pid, profile, root=root, today=TODAY)


BELL = "a bronze temple bell hanging under a wooden beam, evening light"
BOWL = "A full-bleed professional photograph, shot with an 85mm lens. two small porcelain bowls on a wooden shelf, soft light."


def test_khop_cau_kenh_truoc_roi_chung_va_khong_lay_kenh_khac(kho):
    root = kho([rec(Path("/nonexistent"), "a1", "chung", BOWL, make=False),
                rec(Path("/nonexistent"), "b1", "bud", BOWL, make=False),
                rec(Path("/nonexistent"), "f1", "fs", BOWL, make=False),
                rec(Path("/nonexistent"), "g1", "bud,fs", "a stone lotus relief on a pagoda balustrade, plain", make=False)])
    for aid in ("a1", "b1", "f1", "g1"):
        noise(root / f"output/cl_staging/grokbot/lo_kho/out/{aid}.png", aid)
    lib = lib_of(root)
    assert {c["rec"]["asset_id"] for c in lib.pool} == {"a1", "b1", "g1"}        # ảnh FS không sang BUD
    text = "Hai chiếc chén sứ úp cạnh nhau trên chạn."
    ranked = [r["asset"] for r in lib.rank(text)]
    assert ranked == ["b1", "a1"]                                                # kênh trước, rồi chung
    got = lib.pick({"b": 3, "role": "SYMBOL"}, text)
    assert got["asset"] == "b1" and "chén" in got["why"]
    assert lib.pick({"b": 3, "role": "SYMBOL"}, text, taken=frozenset({"b1"}))["asset"] == "a1"
    assert lib.pick({"b": 9, "role": "SYMBOL"}, "Một ngày dài rồi cũng khép lại.") is None   # câu không có vật cụ thể
    assert lib.pick({"b": 9, "role": "SYMBOL"}, "Bông hoa sen nở giữa hồ.")["asset"] == "g1"
    assert {c["rec"]["asset_id"] for c in lib_of(root, "fs").pool} == {"a1", "f1", "g1"}   # và ngược lại


def test_loai_anh_da_dung_gan_day_ton_giao_khac_license_co_nho_chinh_tap(kho):
    root = kho([
        rec(Path("/x"), "ok", "bud", BOWL, make=False),
        rec(Path("/x"), "moi", "bud", BOWL, used=[{"video_id": "L_bud_x", "kenh": "bud", "ngay": "2026-11-20"}], make=False),
        rec(Path("/x"), "cu", "bud", BOWL, used=[{"video_id": "L_bud_y", "kenh": "bud", "ngay": "2026-08-01"}], make=False),
        rec(Path("/x"), "kenhkhac", "chung", BOWL, used=[{"video_id": "L_fs_y", "kenh": "fs", "ngay": "2026-12-01"}], make=False),
        rec(Path("/x"), "nhatho", "chung", "a porcelain bowl on the altar of a church, candles", make=False),
        rec(Path("/x"), "pexels", "chung", BOWL, ai=False, lic="Pexels License", make=False),
        rec(Path("/x"), "ccbysa", "chung", BOWL, ai=False, lic="CC BY-SA 4.0", make=False),
        rec(Path("/x"), "khongro", "chung", BOWL, ai=False, lic="unknown", make=False),
        rec(Path("/x"), "ccby", "chung", BOWL, ai=False, lic="CC BY 4.0", make=False),
        rec(Path("/x"), "rong", "chung", BOWL, ai=False, lic="", make=False),
        rec(Path("/x"), "cc0hoa", "chung", BOWL, ai=False, lic="cc0", make=False),
        rec(Path("/x"), "doc", "bud", BOWL, w=1080, h=1920, make=False),
        rec(Path("/x"), "nho", "bud", BOWL, w=1024, h=576, make=False),
        rec(Path("/x"), "cuatap", "bud", BOWL, rel=f"{REL}/ai_b007.png", make=False),
        rec(Path("/x"), "tagtap", "bud", BOWL, tags=["long", f"tap_{KEY}"], make=False),
        rec(Path("/x"), "matfile", "bud", BOWL, make=False),
        rec(Path("/x"), "co", "bud", "a clay bowl in an ancient Indian palace, 2500 years ago", make=False),
        rec(Path("/x"), "thumb", "bud", BOWL, rel="output/cl_staging/grokbot/bud24_thumbA/out/thumb.png", make=False),
    ])
    for r in A.load_manifest(root / "library/assets/manifest.jsonl"):
        if r["asset_id"] != "matfile":
            noise(root / r["path"], r["asset_id"])
    lib = lib_of(root)
    # PO 07/12: ảnh không bắt ghi công (Pexels, PD, CC0) vào kho; CC BY-SA / không rõ giấy phép thì không
    assert {c["rec"]["asset_id"] for c in lib.pool} == {"ok", "cu", "kenhkhac", "pexels", "cc0hoa"}   # so không phân biệt hoa thường
    assert lib.rejected["giấy phép"] == 4 and lib.rejected["cỡ"] == 2 and lib.rejected["ảnh của chính tập"] == 2
    assert lib.rejected["từ cấm"] == 1 and lib.rejected["file không còn trên máy"] == 1
    assert {c["rec"]["asset_id"] for c in lib_of(root, "bud_ancient").pool} >= {"co"}       # thế giới cổ nhận ảnh cổ
    # thư viện chặn theo id
    Path(__import__("os").environ["MEDIA_BLOCKLIST"]).write_text(json.dumps({"entries": [
        {"scope": "bud", "kind": "id", "value": "library:ok", "why": "ảnh lệch nghĩa"}]}), encoding="utf-8")
    assert "ok" not in {c["rec"]["asset_id"] for c in lib_of(root).pool}


def test_chan_gan_trung_phash_voi_anh_cua_tap(kho):
    root = kho([rec(Path("/x"), "trung", "bud", BOWL, make=False), rec(Path("/x"), "khac", "chung", BOWL, make=False)])
    noise(root / "output/cl_staging/grokbot/lo_kho/out/trung.png", "cung-anh")
    noise(root / "output/cl_staging/grokbot/lo_kho/out/khac.png", "anh-khac")
    noise(root / REL / "ai_b001.png", "cung-anh")                                # tập đã có đúng ảnh này
    got = lib_of(root).pick({"b": 3, "role": "INSERT"}, "Hai chiếc chén sứ trên chạn.")
    assert got["asset"] == "khac"
    assert (root / AL.PHASH_CACHE_REL).is_file()                                 # cache pHash nằm trong chunks_cache của repo


def test_anh_nap_tu_tap_truoc_khop_bang_loi_viet_trong_prompt(kho):
    old = 'Symbolic still life for the idea "Ngọn đèn dầu trên bàn thờ vẫn còn cháy"; objects and light only.'
    root = kho([rec(Path("/x"), "tapcu", "bud", old, tags=["long", "tap_bud_cu", "vai_symbol"], make=False),
                rec(Path("/x"), "khong", "bud", 'Close-up of bowl, hands only; moment: Anh ấy thở dài rồi quay đi.',
                    tags=["long", "tap_bud_cu", "vai_insert"], make=False)])
    for aid in ("tapcu", "khong"):
        noise(root / f"output/cl_staging/grokbot/lo_kho/out/{aid}.png", aid)
    lib = lib_of(root)
    got = lib.pick({"b": 5, "role": "SYMBOL"}, "Trên bàn thờ, ngọn đèn dầu toả một quầng sáng nhỏ.")
    assert got["asset"] == "tapcu" and "đèn dầu" in got["why"]
    assert lib.pick({"b": 7, "role": "SYMBOL"}, "Anh ấy thở dài một lúc lâu.") is None   # "thở dài" + "ấy thở": một cụm, không đủ
    # "bowl" trong khuôn shot của ảnh tập cũ (đạo cụ bible) KHÔNG phải nội dung câu -> không khớp "chén"
    assert lib.pick({"b": 6, "role": "INSERT"}, "Chiếc chén sứ đặt trên bàn.") is None


def test_open_library_tat_co_hoac_khong_manifest(kho, tmp_path, monkeypatch):
    assert AL.open_library(PID, "bud", root=tmp_path) is None                    # chưa có manifest
    root = kho([rec(tmp_path, "ok", "bud", BOWL)])
    assert AL.open_library(PID, "bud", root=root, today=TODAY).n == 1
    monkeypatch.setattr(RC, "LIBRARY_SOURCE", False)
    assert AL.open_library(PID, "bud", root=root) is None


# ---------------- 3 + 4. media_plan: rebalance CLI, fill, ingest, ghi lần dùng ----------------
WORDS = "hôm ấy trời lặng gió lắm"


@pytest.fixture
def repo(kho, tmp_path, monkeypatch):
    data = tmp_path / "output/cl_staging/long"
    grok = tmp_path / "output/cl_staging/grokbot"
    (data / "shotlist").mkdir(parents=True)
    (grok / KEY).mkdir(parents=True)
    monkeypatch.setattr(M, "ROOT", tmp_path)
    monkeypatch.setattr(M, "DATA", data)
    monkeypatch.setattr(M, "GROK", grok)
    monkeypatch.setattr(M, "PUBLIC_RESOLVER", lambda *a, **k: None)
    monkeypatch.setattr(M, "DEPTH_READY", lambda p: False)
    monkeypatch.setattr(M, "FRAMES", lambda p: None)
    monkeypatch.setattr(M, "SUBJECT_BOX", lambda p: None)
    monkeypatch.setattr(M, "VISUAL_LEDGER_REFS", lambda *a: set())
    monkeypatch.setattr(M, "LIBRARY", lambda pid, profile: AL.open_library(pid, profile, root=tmp_path, today=TODAY))
    monkeypatch.setenv("SOURCE_CAPACITY", str(tmp_path / "source_capacity.json"))
    return tmp_path


def lines(n=30, special=None):
    return [(special or {}).get(i, f"Câu {i} {WORDS}.") for i in range(1, n + 1)]


def write_plan(root, beats, script, media=None, series="bud"):
    sl = {"id": PID, "version": 1, "script_sha1": S.sha1_lines(script), "factpack_sha1": "0" * 40,
          "bible": {"world": "", "world_en": "", "cast": {}, "props": [], "palette": {}, "negative": [], "motifs": [], "llm_todo": []},
          "beats": beats, "warnings": []}
    sl["quota"] = S.quota(beats)
    (root / "output/cl_staging/long/shotlist" / f"{PID}.json").write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")
    row = {"id": PID, "series": series, "script": script, "media": media or {}, "visuals": {}, "day": "2026-12-20"}
    p = root / f"output/cl_staging/long/plan_{PID}.json"
    p.write_text(json.dumps([row], ensure_ascii=False), encoding="utf-8")
    return p


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))[0]


def beat(b, role, script, **kw):
    return {"b": b, "lines": [b], "role": role, "source": "ai", "hold_s": S.est_duration(script[b - 1]), "cast": [],
            "fact_terms": [], "transition_in": "cut", "role_reason": "", **kw}


def setup_episode(repo, records, special, missing, series="bud"):
    """30 beat 1 câu; `missing` chưa có ảnh AI; các beat còn lại có ảnh + media. `records=None`: không tạo manifest."""
    script = lines(special=special)
    roles = {n: "SYMBOL" for n in special}
    beats = [beat(i, roles.get(i, "ESTAB" if i == 1 else "CHAR"), script) for i in range(1, 31)]
    media = {}
    for i in range(1, 31):
        if i not in missing:
            noise(repo / REL / f"ai_b{i:03d}.png", f"tap-{i}")
            media[str(i)] = {"kind": "local", "path": f"{REL}/ai_b{i:03d}.png", "role": beats[i - 1]["role"], "beat": i}
    if records is not None:
        A.write_manifest(repo / "library/assets/manifest.jsonl", records)
    return write_plan(repo, beats, script, media, series=series)


def test_rebalance_roi_fill_gan_anh_kho_vao_thu_muc_tap(repo, capsys):
    # câu 20/26 không có từ của CONCRETE_TERMS (câu "chén", "bếp"... thì reuse ảnh của chính tập đứng trước kho)
    special = {20: "Tiếng chuông vọng lại giữa buổi chiều.", 26: "Bông hoa sen nở giữa hồ nước lặng."}
    p = setup_episode(repo, [rec(repo, "chen01", "bud", BELL), rec(repo, "sen01", "chung", "a pink lotus flower on a still pond, dawn")],
                      special, missing={20, 26})
    assert M.main(["rebalance", PID, "--ai-images", "0", "--clips", "0", "--samples", "5"]) == 0
    out = capsys.readouterr().out
    assert "kho ảnh (library): 2 beat" in out and "chen01" in out and "sen01" in out and "chuông→bell" in out
    assert "rebalance" not in M.load_shotlist(PID)                               # không --write: chỉ in
    assert M.main(["rebalance", PID, "--ai-images", "0", "--clips", "0", "--no-library"]) == 0
    assert "kho ảnh" not in capsys.readouterr().out                              # cờ tắt theo lượt
    assert M.main(["rebalance", PID, "--ai-images", "0", "--clips", "0", "--write"]) == 0
    sl = M.load_shotlist(PID)
    bb = by_b(sl)
    assert (bb[20]["source"], bb[20]["asset"]) == ("library", "chen01") and bb[26]["asset"] == "sen01"
    assert M.main(["fill", PID]) in (0, 1)                                       # không --write: không chép file, không ghi plan
    assert not list((repo / REL).glob("lib_*")) and "20" not in read(p)["media"]
    M.main(["fill", PID, "--write"])
    row = read(p)
    m20, m26 = row["media"]["20"], row["media"]["26"]
    assert m20 == {"kind": "local", "path": f"{REL}/lib_chen01.png", "asset_id": "chen01", "role": "SYMBOL", "beat": 20,
                   "transition_in": "cut", "rebalance": "library/image"}
    assert m26["asset_id"] == "sen01" and (repo / m26["path"]).is_file() and (repo / m20["path"]).is_file()
    assert "/ai_media/" in "/" + m20["path"]                                     # luật bridge: media local trong ai_media/
    sl = M.load_shotlist(PID)
    assert M._realised(row, by_b(sl)[20]) and M.keep_realised(row, sl).keys() >= {20, 26}
    assert M.main(["rebalance", PID, "--ai-images", "0", "--clips", "0", "--write"]) == 0   # chạy lại: giữ nguyên
    assert by_b(M.load_shotlist(PID))[20]["asset"] == "chen01"
    M.main(["fill", PID, "--write"])
    assert read(p)["media"]["20"] == m20
    assert M.main(["check", PID]) == 0


def test_fill_anh_kho_gan_giong_anh_lien_ke_thi_di_tiep_bang_thay_the(repo):
    special = {20: "Tiếng chuông vọng lại giữa buổi chiều."}
    p = setup_episode(repo, [rec(repo, "chen01", "bud", BELL)], special, missing={20})
    assert M.main(["rebalance", PID, "--ai-images", "0", "--clips", "0", "--write"]) == 0
    assert by_b(M.load_shotlist(PID))[20]["source"] == "library"
    # sau khi cân lại, câu 21 nhận một ảnh giống hệt ảnh kho (cổng dHash ±3 câu)
    src = repo / "output/cl_staging/grokbot/lo_kho/out/chen01.png"
    (repo / REL / "ai_b021.png").write_bytes(src.read_bytes())
    M.main(["fill", PID, "--write"])
    row, b20 = read(p), by_b(M.load_shotlist(PID))[20]
    assert row["media"].get("20", {}).get("asset_id") is None and b20["source"] != "library" and "asset" not in b20
    assert not (repo / REL / "lib_chen01.png").exists()


def test_fill_anh_kho_khong_con_hop_le_thi_bo(repo):
    special = {20: "Tiếng chuông vọng lại giữa buổi chiều."}
    p = setup_episode(repo, [rec(repo, "chen01", "bud", BELL)], special, missing={20})
    assert M.main(["rebalance", PID, "--ai-images", "0", "--clips", "0", "--write"]) == 0
    A.mark_used("chen01", "L_bud_khac", "bud", TODAY.isoformat(), manifest_path=repo / "library/assets/manifest.jsonl")
    M.main(["fill", PID, "--write"])                                             # tập khác vừa đăng ảnh này trên kênh
    assert read(p)["media"].get("20", {}).get("asset_id") is None
    assert by_b(M.load_shotlist(PID))[20]["source"] != "library"


def test_ingest_nap_anh_ai_cua_tap_chong_trung_va_ghi_lan_dung(repo, capsys):
    special = {5: "Hai chiếc chén sứ úp cạnh nhau trên chạn."}
    p = setup_episode(repo, [rec(repo, "chen01", "bud", BOWL)], special, missing=set())
    row = read(p)
    root = repo
    # ảnh kho đã chép, pano, clip AI có nguồn, clip không nguồn, ảnh trùng hệt ảnh khác của tập
    noise(root / REL / "lib_chen01.png", "chen01")
    row["media"]["6"] = {"kind": "local", "path": f"{REL}/lib_chen01.png", "asset_id": "chen01"}
    noise(root / REL / "pano_b007.jpg", "pano")
    row["media"]["7"] = {"kind": "local", "path": f"{REL}/pano_b007.jpg", "pano_of": ["ai_b001", "ai_b002"]}
    (root / REL / "ai_b009.png").write_bytes((root / REL / "ai_b008.png").read_bytes())
    for name, engine in (("clip_01", "flow"), ("clip_02", None)):
        (root / REL / f"{name}.mp4").write_bytes(b"mp4" + name.encode())
        if engine:
            (root / REL / f"{name}.src.json").write_text(json.dumps({"engine": engine}), encoding="utf-8")
    clips = {"10": {"kind": "local", "path": f"{REL}/clip_01.mp4"}, "11": {"kind": "local", "path": f"{REL}/clip_02.mp4"}}
    picked = AL.episode_ai_files(PID, {**row, "media": {**row["media"], **clips}}, root)
    names = {Path(k).name for k in picked}
    assert "clip_01.mp4" in names and "clip_02.mp4" not in names                 # clip phải có nguồn AI (.src.json)
    assert not any(n.startswith(("lib_", "pano_")) for n in names) and len(names) == 27   # 26 ảnh plan dùng (câu 10, 11 là clip) + clip_01
    on_disk = {Path(k).name for k in AL.episode_ai_files(PID, {**row, "media": {**row["media"], **clips}}, root, disk=True)}
    assert on_disk - names == {"ai_b006.png", "ai_b007.png", "ai_b010.png", "ai_b011.png"}                      # --disk: thêm ảnh plan không trỏ tới
    p.write_text(json.dumps([row], ensure_ascii=False), encoding="utf-8")
    (root / "output/cl_staging/grokbot" / KEY / "prompt.md").write_text(
        "\n\n".join(f"## ai_b{i:03d}.png — câu {i}\n- Prompt (EN): Setting for this whole video: a home at night. "
                    f"Symbolic still life for the idea \"{row['script'][i - 1]}\"; objects only. Palette: nâu; No text.\n"
                    for i in range(1, 31)), encoding="utf-8")
    manifest = root / "library/assets/manifest.jsonl"
    before = manifest.read_text(encoding="utf-8")
    assert M.main(["ingest", PID]) == 0                                          # chạy thử: không ghi
    assert "chạy thử" in capsys.readouterr().out and manifest.read_text(encoding="utf-8") == before
    assert M.main(["ingest", PID, "--write"]) == 0
    recs = {r["path"]: r for r in A.load_manifest(manifest)}
    new = {k: v for k, v in recs.items() if k.startswith(REL + "/")}
    assert len(new) == 27                                                        # 28 ảnh plan dùng − 1 ảnh trùng hệt (ai_b009 = ai_b008)
    assert not any(Path(k).name.startswith(("lib_", "pano_")) for k in new)
    assert f"{REL}/ai_b006.png" not in new and f"{REL}/ai_b007.png" not in new   # trên đĩa nhưng plan không dùng: không nạp
    assert "phash" not in recs["output/cl_staging/grokbot/lo_kho/out/chen01.png"]   # nạp thường không tính lại pHash kho cũ
    assert M.main(["ingest", PID, "--disk", "--backfill-phash", "--write"]) == 0  # lệnh tay: quét đĩa + ghi phash kho cũ
    out = capsys.readouterr().out
    assert "ghi phash cho 1 bản ghi kho cũ" in out and "nạp kho (bud) 2" in out
    recs = {r["path"]: r for r in A.load_manifest(manifest)}
    new = {k: v for k, v in recs.items() if k.startswith(REL + "/")}
    assert len(new) == 29 and f"{REL}/ai_b006.png" in new and recs["output/cl_staging/grokbot/lo_kho/out/chen01.png"]["phash"]
    r5 = recs[f"{REL}/ai_b005.png"]
    assert r5["pham_vi"] == "bud" and r5["ai_generated"] is True and r5["phash"]
    assert {"long", f"tap_{KEY}", "vai_symbol", "chen"} <= set(r5["tags"]["core"])
    assert "Hai chiếc chén sứ" in r5["prompt"] and "Setting for this whole video" not in r5["prompt"]
    assert M.main(["ingest", PID, "--write"]) in (0, 1)                          # chạy lại: không nạp trùng
    assert len(A.load_manifest(manifest)) == len(recs)
    # ảnh vừa nạp KHÔNG quay lại làm ứng viên cho chính tập, nhưng tập khác cùng kênh thì thấy
    assert all(not c["rec"]["path"].startswith(REL + "/") for c in AL.Library(PID, "bud", root=root, today=TODAY).pool)
    # ghi lần dùng sau khi đăng: ảnh kho gắn qua asset_id + ảnh AI của tập (tra theo sha)
    res = AL.mark_plan_used(read(p), PID, day="2026-12-04", public_day="2026-12-20", root=root)
    used = {r["asset_id"]: r["video_da_dung"] for r in A.load_manifest(manifest)}
    assert "chen01" in res["marked"] and len(res["marked"]) == 28 and res["not_in_library"] == []   # chỉ file plan dùng
    assert used["chen01"] == [{"video_id": PID, "kenh": "bud", "ngay": "2026-12-04", "ngay_public": "2026-12-20"}]
    assert used[r5["asset_id"]][0]["video_id"] == PID
    assert AL.mark_plan_used(read(p), PID, day="2026-12-05", public_day="2026-12-20", root=root)["marked"] == res["marked"]
    assert {r["asset_id"]: r["video_da_dung"] for r in A.load_manifest(manifest)} == used   # ghi lại không nhân đôi
    # tập khác cùng kênh trong hạn LIBRARY_EXCLUDE_USED_DAYS: không thấy các ảnh vừa đăng
    other = AL.Library("L_bud_khac", "bud", root=root, today=date(2026, 12, 10))
    assert other.pool == []
    later = AL.Library("L_bud_khac", "bud", root=root, today=date(2027, 3, 15))
    assert {c["rec"]["asset_id"] for c in later.pool} == {"chen01"} and later.rejected == {"cỡ": 29}   # ảnh thử 64 px: loại vì cỡ


def test_render_khong_nap_dang_moi_nap_chi_file_plan_dung(repo, monkeypatch, capsys):
    import hf_batch_render as HBR
    assert not hasattr(HBR, "ingest_long_assets")                                # render (trước QA) không nạp kho nữa
    special = {5: "Hai chiếc chén sứ úp cạnh nhau trên chạn."}
    p = setup_episode(repo, [rec(repo, "chen01", "bud", BOWL)], special, missing=set())
    manifest = repo / "library/assets/manifest.jsonl"
    row = read(p)
    del row["media"]["3"]                                                        # ai_b003 còn trên đĩa nhưng bản đăng không dùng
    p.write_text(json.dumps([row], ensure_ascii=False), encoding="utf-8")
    calls = []
    real = A.media_phashes
    monkeypatch.setattr(A, "media_phashes", lambda path, *a, **k: calls.append(Path(path).name) or real(path, *a, **k))

    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "publish"))
    import upload_long as UL
    monkeypatch.setattr(UL, "ROOT", repo)
    UL.mark_library_used(read(p))
    out = capsys.readouterr().out
    assert "nạp kho (bud) 29" in out and "ghi lần dùng 29 tài sản" in out
    recs = A.load_manifest(manifest)
    assert len(recs) == 30 and not any(r["path"].endswith("ai_b003.png") for r in recs)
    assert "chen01.png" not in calls and len(calls) == 29                        # chỉ tính pHash file mới, không tính lại kho cũ
    used = [r for r in recs if r["video_da_dung"]]
    assert len(used) == 29 and all(u["video_da_dung"][0] == {"video_id": PID, "kenh": "bud", "ngay": date.today().isoformat(),
                                                             "ngay_public": "2026-12-20"} for u in used)
    monkeypatch.setattr(RC, "LIBRARY_AUTO_INGEST", False)                        # tắt tự nạp: vẫn ghi lần dùng, không nạp thêm
    row["media"]["3"] = {"kind": "local", "path": f"{REL}/ai_b003.png"}
    UL.mark_library_used(row)
    assert "nạp kho" not in capsys.readouterr().out and len(A.load_manifest(manifest)) == 30
    monkeypatch.setattr(RC, "LIBRARY_AUTO_INGEST", True)
    def boom(*a, **k):
        raise RuntimeError("hỏng")
    monkeypatch.setattr(AL, "ingest", boom)
    UL.mark_library_used({"id": "L_khong_co", "series": "bud", "media": {}})     # nạp hỏng: chỉ in, vẫn ghi lần dùng
    out = capsys.readouterr().out
    assert "nạp kho lỗi" in out and "ghi lần dùng 0 tài sản" in out
    monkeypatch.setattr(RC, "LIBRARY_AUTO_INGEST", False)
    monkeypatch.setattr(RC, "LIBRARY_MARK_USED", False)
    UL.mark_library_used({"id": "L_x"})                                           # tắt cả hai cờ: im lặng
    assert capsys.readouterr().out == ""


# ---------------- vòng sửa 2 (review REQUEST_CHANGES) ----------------
import os  # noqa: E402
import shutil  # noqa: E402
import sys  # noqa: E402

BELL_LINE = "Tiếng chuông vọng lại giữa buổi chiều."


def upload_mod():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "publish"))
    import upload_long as UL
    return UL


def test_khong_manifest_rebalance_fill_y_nhu_tat_kho(repo, monkeypatch):
    """Hồi quy: không có manifest (M.LIBRARY mặc định, mở kho theo ROOT) -> rebalance + fill qua media_plan.main cho ra
    shotlist + plan GIỐNG HỆT khi tắt nguồn kho, không có dấu `library` nào, không chép file lib_*."""
    monkeypatch.setattr(M, "LIBRARY", None)
    special = {20: BELL_LINE, 26: "Bông hoa sen nở giữa hồ nước lặng."}
    p = setup_episode(repo, None, special, missing={20, 24, 26})
    slp = repo / "output/cl_staging/long/shotlist" / f"{PID}.json"
    plan0, sl0 = p.read_bytes(), slp.read_bytes()
    assert not (repo / "library/assets/manifest.jsonl").exists()

    def run_both():
        assert M.main(["rebalance", PID, "--ai-images", "0", "--clips", "0", "--write"]) == 0
        M.main(["fill", PID, "--write"])
        return read(p), json.loads(slp.read_text(encoding="utf-8"))

    monkeypatch.setattr(RC, "LIBRARY_SOURCE", False)
    off_plan, off_sl = run_both()
    p.write_bytes(plan0); slp.write_bytes(sl0)
    monkeypatch.setattr(RC, "LIBRARY_SOURCE", True)
    on_plan, on_sl = run_both()
    assert on_sl == off_sl and on_plan == off_plan
    assert "library" not in json.dumps(on_sl.get("rebalance", {}).get("caps", {}))
    assert "library" not in on_sl.get("rebalance", {}) and all(b["source"] != "library" for b in on_sl["beats"])
    assert not any("asset_id" in str(v) for v in on_plan["media"].values()) and not list((repo / REL).glob("lib_*"))
    assert not (repo / "library/assets/manifest.jsonl").exists()


def test_anh_the_gioi_co_khong_lot_vao_tap_hien_dai(kho):
    """Tag `the_gioi_co` (ingest gắn cho tập bud_ancient) bị _record_text đổi "_" thành dấu cách: vẫn phải bị loại."""
    prompt = 'Symbolic still life for the idea "Ngọn đèn dầu trên bàn thờ vẫn còn cháy"; objects and light only.'
    recs = [rec(Path("/x"), "co1", "chung", prompt, tags=["long", "tap_bud_cu", "vai_symbol", "the_gioi_co"], make=False),
            rec(Path("/x"), "nay1", "chung", prompt, tags=["long", "tap_bud_cu2", "vai_symbol"], make=False)]
    root = kho(recs)
    for aid in ("co1", "nay1"):
        noise(root / f"output/cl_staging/grokbot/lo_kho/out/{aid}.png", aid)
    assert AL.reject_reason(recs[0], "bud") == "ảnh thế giới cổ, tập bối cảnh hiện đại"
    assert AL.reject_reason(recs[0], "fs") == "ảnh thế giới cổ, tập bối cảnh hiện đại"
    assert AL.reject_reason(recs[0], "bud_ancient") is None
    assert {c["rec"]["asset_id"] for c in lib_of(root, "bud").pool} == {"nay1"}
    assert {c["rec"]["asset_id"] for c in lib_of(root, "fs").pool} == {"nay1"}
    assert {c["rec"]["asset_id"] for c in lib_of(root, "bud_ancient").pool} == {"co1", "nay1"}
    # cả khi chỉ có chữ (không tag), dạng gạch dưới / dấu cách đều khớp regex
    import re
    assert re.search(RC.LIBRARY_ANCIENT_RE, "long the gioi co tap") and re.search(RC.LIBRARY_ANCIENT_RE, "x the_gioi_co y")


def test_an_toan_duong_dan_record_file_va_mark_used(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    outside = noise(tmp_path / "outside.png", "ngoai")
    inside = noise(root / "output/cl_staging/grokbot/lo/a.png", "trong")
    (root / "thoat").symlink_to(tmp_path)                                        # symlink trỏ ra ngoài repo
    for bad in (str(outside), "../outside.png", "output/../../outside.png", "thoat/outside.png", ""):
        assert AL.safe_path(root, bad) is None, bad
    assert AL.safe_path(root, "output/cl_staging/grokbot/lo/a.png") == inside
    assert AL.record_file(root, {"path": str(outside), "paths": ["../outside.png", "thoat/outside.png"]}) is None
    assert AL.record_file(root, {"path": "../outside.png", "paths": ["output/cl_staging/grokbot/lo/a.png"]}) == inside
    # episode_ai_files: đường dẫn có `..` dù bắt đầu bằng thư mục tập
    esc = f"{REL}/" + "../" * 7 + "outside.png"
    assert (root / esc).resolve() == outside.resolve()
    assert AL.episode_ai_files(PID, {"media": {"1": {"kind": "local", "path": esc}}}, root) == {}
    # mark_plan_used: file ngoài repo có sha trùng bản ghi kho -> KHÔNG được ghi lần dùng
    mf = tmp_path / "manifest.jsonl"
    A.write_manifest(mf, [{**rec(root, "x", "bud", make=False), "sha256": A.sha256_file(outside)}])
    row = {"id": PID, "series": "bud", "media": {"1": {"kind": "local", "path": str(outside)}, "2": {"kind": "local", "path": esc}}}
    res = AL.mark_plan_used(row, PID, day="2026-12-04", root=root, manifest=mf)
    assert res["marked"] == [] and A.load_manifest(mf)[0]["video_da_dung"] == []
    # backfill_phash không mở file ngoài repo
    A.write_manifest(mf, [{**rec(root, "y", "bud", rel=str(outside), make=False)}, {**rec(root, "z", "bud", rel="../outside.png", make=False)}])
    assert AL.backfill_phash(mf, root, cache_root=tmp_path) == 0


def test_an_toan_place_asset_id_symlink_va_chep_du_phong(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    src = noise(root / "output/cl_staging/grokbot/lo/a.png", "a")
    for bad in ("../x", "a/b", "", "..", "x y", "a\\b"):
        with pytest.raises(ValueError):
            AL.placed_rel(PID, bad, src)
        with pytest.raises(ValueError):
            AL.place(root, PID, bad, src)
    d = root / REL
    d.mkdir(parents=True)
    victim = tmp_path / "victim.png"
    (d / "lib_gay.png").symlink_to(victim)                                      # symlink gãy ở đích
    with pytest.raises(ValueError):
        AL.place(root, PID, "gay", src)
    assert not victim.exists()
    rel = AL.place(root, PID, "ok", src)                                         # đường thường: hardlink
    assert os.stat(root / rel).st_ino == os.stat(src).st_ino
    assert AL.place(root, PID, "ok", src) == rel                                 # có sẵn file thường: giữ
    calls = []

    def deny(a, b):
        calls.append(b)
        raise PermissionError(1, "EPERM")
    monkeypatch.setattr(AL.os, "link", deny)
    rel2 = AL.place(root, PID, "chep", src)                                      # link bị từ chối: chép
    f2 = root / rel2
    assert calls and f2.read_bytes() == src.read_bytes() and not f2.is_symlink() and os.stat(f2).st_ino != os.stat(src).st_ino

    def race(a, b):                                                              # ai đó tạo symlink ở đích đúng lúc link
        Path(b).symlink_to(victim)
        raise FileExistsError(17, "exists")
    monkeypatch.setattr(AL.os, "link", race)
    with pytest.raises(ValueError):
        AL.place(root, PID, "dua", src)
    assert not victim.exists()


@pytest.mark.parametrize("series,kenh", [("fs", "fs"), ("bud_ancient", "bud")])
def test_upload_chi_ghi_kho_theo_root_cua_upload_long(repo, tmp_path_factory, monkeypatch, capsys, series, kenh):
    """upload_long.ROOT trỏ sang repo thử, media_plan.ROOT/DATA/GROK trỏ sang một repo MỒI có plan + manifest: chỉ kho
    của upload_long.ROOT đổi; dùng đúng `row` trong bộ nhớ (không đọc lại plan); kênh theo channel_of(series)."""
    special = {5: "Hai chiếc chén sứ úp cạnh nhau trên chạn."}
    p = setup_episode(repo, [rec(repo, "chen01", "chung", BOWL)], special, missing=set(), series=series)
    decoy = tmp_path_factory.mktemp("decoy")
    shutil.copytree(repo / "output", decoy / "output")
    (decoy / "library/assets").mkdir(parents=True)
    shutil.copy(repo / "library/assets/manifest.jsonl", decoy / "library/assets/manifest.jsonl")
    decoy_before = (decoy / "library/assets/manifest.jsonl").read_bytes()
    monkeypatch.setattr(M, "ROOT", decoy)
    monkeypatch.setattr(M, "DATA", decoy / "output/cl_staging/long")
    monkeypatch.setattr(M, "GROK", decoy / "output/cl_staging/grokbot")
    UL = upload_mod()
    monkeypatch.setattr(UL, "ROOT", repo)
    row = read(p)
    del row["media"]["3"]                                                        # chỉ trong bộ nhớ: bản vừa đăng không dùng ai_b003
    UL.mark_library_used(row)
    out = capsys.readouterr().out
    assert f"nạp kho ({kenh}) 29" in out and "ghi lần dùng 29 tài sản" in out, out
    assert (decoy / "library/assets/manifest.jsonl").read_bytes() == decoy_before
    recs = [r for r in A.load_manifest(repo / "library/assets/manifest.jsonl") if r["path"].startswith(REL + "/")]
    assert len(recs) == 29 and not any(r["path"].endswith("ai_b003.png") for r in recs)
    assert all(r["pham_vi"] == kenh and r["video_da_dung"][0]["kenh"] == kenh for r in recs)
    assert all(("the_gioi_co" in r["tags"]["core"]) == (series == "bud_ancient") for r in recs)
    if series == "bud_ancient":   # ảnh thế giới cổ vừa nạp không vào tập BUD hiện đại, vào được tập cổ
        monkeypatch.setattr(RC, "LIBRARY_MIN_W", 1)
        later = date(2027, 6, 1)
        modern = AL.Library("L_bud_khac", "bud", root=repo, today=later)
        assert not any(c["rec"]["path"].startswith(REL + "/") for c in modern.pool)
        assert modern.rejected.get("ảnh thế giới cổ, tập bối cảnh hiện đại") == 29
        old = AL.Library("L_bud_khac", "bud_ancient", root=repo, today=later)
        assert sum(1 for c in old.pool if c["rec"]["path"].startswith(REL + "/")) == 29


def test_mark_plan_used_kenh_theo_channel_of(tmp_path):
    f = noise(tmp_path / REL / "ai_b001.png", "x")
    mf = tmp_path / "manifest.jsonl"
    A.write_manifest(mf, [{**rec(tmp_path, "x1", "bud", rel=f"{REL}/ai_b001.png", make=False), "sha256": A.sha256_file(f)}])
    row = {"id": PID, "series": "bud_ancient", "media": {"1": {"kind": "local", "path": f"{REL}/ai_b001.png"}}}
    AL.mark_plan_used(row, PID, day="2026-12-04", root=tmp_path, manifest=mf)
    assert A.load_manifest(mf)[0]["video_da_dung"][0]["kenh"] == "bud"


def test_khoa_rong_khong_khop_anh_khong_chu(kho, monkeypatch):
    monkeypatch.setattr(RC, "LIBRARY_GLOSS", {**RC.LIBRARY_GLOSS, "chuông": ("—",)})   # từ điển sinh khoá EN rỗng
    assert "" not in AL.beat_keywords(BELL_LINE, "bud")
    root = kho([rec(Path("/x"), "rong", "bud", "", rel="output/cl_staging/grokbot/lo_kho/out/___.png", make=False)])
    noise(root / "output/cl_staging/grokbot/lo_kho/out/___.png", "rong")
    lib = lib_of(root)
    assert lib.n == 1 and lib.rank(BELL_LINE) == [] and lib.pick({"b": 3, "role": "SYMBOL"}, BELL_LINE) is None


def test_phash_so_ca_anh_kho_da_gan_khong_con_trong_pool(kho):
    root = kho([rec(Path("/x"), "cu", "bud", BOWL, used=[{"video_id": "L_bud_x", "kenh": "bud", "ngay": "2026-12-01"}], make=False),
                rec(Path("/x"), "giong", "bud", BOWL, make=False), rec(Path("/x"), "khac", "chung", BOWL, make=False)])
    for aid, seed in (("cu", "cung"), ("giong", "cung"), ("khac", "khac")):
        noise(root / f"output/cl_staging/grokbot/lo_kho/out/{aid}.png", seed)
    noise(root / REL / "lib_cu.png", "cung")                                     # ảnh kho `cu` đã gắn vào tập từ lần trước
    lib = lib_of(root)
    assert lib.get("cu") is None                                                 # vừa lên kênh ở tập khác: ra khỏi pool
    text = "Hai chiếc chén sứ trên chạn."
    assert lib.pick({"b": 3, "role": "INSERT"}, text)["asset"] == "giong"
    assert lib.pick({"b": 3, "role": "INSERT"}, text, taken=frozenset({"cu"}))["asset"] == "khac"


def test_fill_hai_beat_kho_xa_nhau_anh_gan_trung_chi_gan_mot(repo):
    special = {16: BELL_LINE, 26: "Tiếng chuông chùa ngân giữa sương sớm."}
    p = setup_episode(repo, [rec(repo, "chuong1", "bud", BELL, seed="cung"), rec(repo, "chuong2", "bud", BELL, seed="cung")],
                      special, missing={16, 26})
    assert M.main(["rebalance", PID, "--ai-images", "0", "--clips", "0", "--write"]) == 0
    slp = repo / "output/cl_staging/long/shotlist" / f"{PID}.json"
    sl = json.loads(slp.read_text(encoding="utf-8"))
    bb = by_b(sl)
    assert [bb[n]["source"] for n in (16, 26)].count("library") == 1             # rebalance đã chặn cặp gần trùng
    for n, aid in ((16, "chuong1"), (26, "chuong2")):                            # ép cả hai beat (cách 10 câu, ngoài 0–40 s) về kho
        bb[n].update({"source": "library", "via": "image", "asset": aid, "asset_why": "ép"})
        bb[n].pop("community", None)
    slp.write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")
    M.main(["fill", PID, "--write"])
    media = read(p)["media"]
    got = [media.get(str(n), {}).get("asset_id") for n in (16, 26)]
    assert got.count(None) == 1 and len(list((repo / REL).glob("lib_*"))) == 1, got


def test_visual_gates_tinh_nguon_kho(monkeypatch):
    from tools.long import visual_gates as VG
    script = [f"Câu {i} {WORDS}." for i in range(1, 11)]
    roles = ["ESTAB", "CHAR", "INSERT", "SYMBOL", "PLACE", "BREATH", "REACT", "DATA", "CALLBACK", "CHAR"]
    beats = [{"b": i, "lines": [i], "role": roles[i - 1], "source": "library" if 3 <= i <= 6 else "ai", "hold_s": 5.0}
             for i in range(1, 11)]
    sl = {"beats": beats, "script_sha1": S.sha1_lines(script),
          "quota": {"effective": {"ai": .3, "reuse": .1, "library": .4, "pexels": .2, "hf": 0}}}
    monkeypatch.setattr(M, "_mix_shares", lambda row: {"AI tĩnh": .8, "Pexels": .2, "cảnh HF": 0, "clip": 0, "chữ khoá": 0})
    monkeypatch.setattr(M, "similar_pairs", lambda row: [])
    got = VG.gates({"script": script, "media": {}}, sl)
    assert any(c == "nguon_run" and "library" in m for _, c, m in got), got
    assert not any(c == "nguon_lech" and "AI tĩnh" in m for _, c, m in got), got   # ai + reuse + library = 80 %


CUP_OLD = "a clay cup on a stone ledge of an ancient Indian hermitage, oil lamp"
CUP_NEW = "a clay cup on a bedside table in a quiet modern apartment bedroom, phone face down"


def test_tap_lai_doan_truyen_co_lay_anh_co_ngoai_doan_giu_luat_hien_dai(kho):
    """PO 07/12: Đêm nghe kể truyện kinh giữa cảnh phòng ngủ của bạn -> `ancient_lines` mở ảnh cổ đúng đoạn ấy."""
    root = kho([rec(Path("/x"), "co", "bud", CUP_OLD, make=False), rec(Path("/x"), "moi", "bud", CUP_NEW, make=False)])
    for aid in ("co", "moi"):
        noise(root / f"output/cl_staging/grokbot/lo_kho/out/{aid}.png", aid)
    text = "Chiếc chén đất nằm yên trên phiến đá."
    thuong = lib_of(root)
    assert {c["rec"]["asset_id"] for c in thuong.pool} == {"moi"}                       # tập hiện đại: như cũ
    lai = AL.Library(PID, "bud", root=root, today=TODAY, ancient_lines=[[10, 20]])
    assert {c["rec"]["asset_id"] for c in lai.pool} == {"co", "moi"}
    assert lai.pick({"b": 1, "lines": [15], "role": "SYMBOL"}, text)["asset"] == "co"   # trong đoạn: ảnh cổ, không đồ hiện đại
    assert lai.pick({"b": 2, "lines": [3], "role": "SYMBOL"}, text)["asset"] == "moi"   # ngoài đoạn: không ảnh cổ
    assert lai.world_of({"lines": [20, 21]}) == "ancient" and lai.world_of({"lines": [21]}) == "main"
    assert AL.Library(PID, "fs", root=root, today=TODAY, ancient_lines=[[1, 99]]).ancient == []   # chỉ tập BUD hiện đại


def test_ancient_lines_sai_dang_bao_loi():
    assert AL.parse_ancient_lines(None) == [] and AL.parse_ancient_lines([5, 9]) == [(5, 9)]
    assert AL.parse_ancient_lines([[30, 40], [5, 9]]) == [(5, 9), (30, 40)]
    for bad in ([[9, 5]], [[0, 3]], [["a", 3]], [[1, 2, 3]], [[True, 3]]):
        with pytest.raises(ValueError):
            AL.parse_ancient_lines(bad)


def test_ancient_lines_khong_phai_danh_sach_bao_loi():
    for bad in ("48-84", 5, {"a": 1}, "", 0, False, {}):
        with pytest.raises(ValueError):
            AL.parse_ancient_lines(bad)


def test_library_for_chuyen_ancient_lines(monkeypatch):
    got = []
    monkeypatch.setattr(M, "LIBRARY", lambda pid, profile, **kw: got.append((pid, profile, kw)) or "kho")
    monkeypatch.setattr(RC, "LIBRARY_SOURCE", True)
    monkeypatch.setattr(M, "NO_LIBRARY", False)
    assert M.library_for(PID, "bud", [[3, 9]]) == "kho" and M.library_for(PID, "bud") == "kho"
    assert got == [(PID, "bud", {"ancient_lines": [[3, 9]]}), (PID, "bud", {})]


def test_reuse_tap_lai_khong_vuot_ranh_truyen_co():
    """F2 07/12: ảnh phòng ngủ hiện đại bị crop vào đoạn truyện kinh -> reuse/pano chỉ lấy ảnh cùng thế giới."""
    sl = make_sl()
    ancient = [(21, 32)]
    miss = [23, 28, 35, 38]                                       # INSERT trong đoạn cổ (23, 28) và ngoài đoạn (35, 38)
    out = run(sl, miss, ancient=ancient)
    bb = by_b(out)
    world = {b["b"]: ("ancient" if 21 <= b["lines"][0] <= 32 else "main") for b in out["beats"]}
    src_of = {S.beat_image(b): b["b"] for b in out["beats"]}
    reused = [n for n in miss if bb[n]["source"] == "reuse" and bb[n].get("reuse_of")]
    assert reused, [bb[n] for n in miss]
    for n in reused:
        assert world[src_of[bb[n]["reuse_of"]]] == world[n], (n, bb[n])
    assert S.validate(out) == []
    base = run(sl, miss)                                          # không ancient: như trước (tất định)
    assert base == run(sl, miss, ancient=None)


def test_ancient_ranges_chi_bud_hien_dai_va_khoa_sai_khong_chan(capsys):
    assert M.ancient_ranges({"ancient_lines": [[5, 9]]}, "bud") == [(5, 9)]
    assert M.ancient_ranges({"ancient_lines": [[5, 9]]}, "bud_ancient") == []
    assert M.ancient_ranges({"ancient_lines": [[5, 9]]}, "fs") == []
    assert M.ancient_ranges({"ancient_lines": "5-9"}, "bud") == [] and "ancient_lines sai dạng" in capsys.readouterr().out


def test_hold_move_va_hold_khong_vuot_ranh():
    """Review media_fix_1208: beat sát biên đoạn cổ không được giữ ảnh của beat liền trước ở thế giới kia."""
    sl = make_sl(hold=4.0)
    beats = sl["beats"]
    ctx = S._Ctx(beats, {S.beat_image(b) for b in beats}, "bud", S.REBALANCE_CAPS["bud"], None)
    i = next(k for k, x in enumerate(beats) if x["b"] == 22)
    for via in ("hold", "hold_move"):
        ctx.ancient = [(22, 26)]                                   # 21 hiện đại | 22 truyện cổ
        got, why = S._option(ctx, i, beats[i], "reuse", via)
        assert got is None and "khác thế giới" in why, (via, why)
        ctx.ancient = [(10, 30)]                                   # cùng đoạn: lý do khác thế giới không xuất hiện
        _, why2 = S._option(ctx, i, beats[i], "reuse", via)
        assert "khác thế giới" not in str(why2)
        ctx.ancient = []
        _, why3 = S._option(ctx, i, beats[i], "reuse", via)
        assert "khác thế giới" not in str(why3)


def test_pano_chi_ghep_anh_cung_the_gioi():
    sl = make_sl()
    beats = sl["beats"]
    ctx = S._Ctx(beats, {S.beat_image(b) for b in beats}, "bud", {}, None)
    b = next(x for x in beats if x["b"] == 25)
    ctx.ancient = [(24, 27)]
    pair = S._pick_pano(ctx, b)
    inside = {S.beat_image(x) for x in beats if 24 <= x["b"] <= 27}
    assert pair is None or set(pair) <= inside, pair
    ctx.ancient = []
    assert S._pick_pano(ctx, b) and not set(S._pick_pano(ctx, b)) <= inside   # không ranh: lấy ảnh gần nhất như cũ


def test_realiser_same_world():
    r = M.Realiser.__new__(M.Realiser)
    r.ancient = [(10, 20)]
    assert r._same_world(12, 15) and r._same_world(3, 30) and r._same_world(None, 15)
    assert not r._same_world(9, 10) and not r._same_world(20, 21)
    r.ancient = []
    assert r._same_world(9, 10)


# ---------------- kho xa: ảnh chỉ còn trên remote (đã prune khỏi máy) ----------------
def remote_rec(tmp_path, aid, pham_vi, prompt, *, seed=None, phash=True, remote_path=True):
    """Bản ghi kho có ảnh THẬT (sha256/phash đúng) nhưng file không còn trên máy: bytes nằm ở 'kho xa' giả."""
    f = noise(tmp_path / "_remote_src" / f"{aid}.png", seed or aid)
    data = f.read_bytes()
    r = rec(tmp_path, aid, pham_vi, prompt, make=False)
    r["sha256"] = A.sha256_file(f)
    if phash:
        r["phash"] = A.media_phashes(f, "img")[0]
    if remote_path:
        r["remote_path"] = r["sha256"] + ".png"
    return r, data


def fake_remote(monkeypatch, tmp_path, store, calls=None, fail=False):
    import subprocess
    monkeypatch.setenv("ASSET_REMOTE", "kho:")
    monkeypatch.setenv("ASSET_CACHE", str(tmp_path / "asset_cache"))

    def run(args, **kw):
        if calls is not None:
            calls.append(list(args))
        if fail:
            raise subprocess.CalledProcessError(1, args, stderr=b"remote unreachable")
        assert args[:2] == ["rclone", "copyto"]
        key = args[2].split("/")[-1]
        Path(args[3]).write_bytes(store[key])
        return subprocess.CompletedProcess(args, 0, stdout=b"")
    monkeypatch.setattr(A.subprocess, "run", run)


def test_kho_xa_anh_chi_con_remote_van_chon_duoc_nho_phash(kho, tmp_path):
    bell, _ = remote_rec(tmp_path, "chen01", "bud", BELL)
    nophash, _ = remote_rec(tmp_path, "sen01", "bud", "a pink lotus flower on a still pond, dawn", phash=False)
    gone = rec(tmp_path, "mat01", "bud", "a pink lotus flower on a still pond, dawn", make=False)   # không remote_path
    root = kho([bell, nophash, gone])
    lib = lib_of(root)
    assert [c["rec"]["asset_id"] for c in lib.pool] == ["chen01"] and lib.pool[0]["file"] is None
    assert lib.rejected == {"file không còn trên máy": 1, "chỉ còn trên kho xa, chưa có phash": 1}
    got = lib.pick({"b": 3, "role": "SYMBOL"}, "Tiếng chuông vọng lại giữa buổi chiều.")
    assert got["asset"] == "chen01" and got["path"] == bell["path"]
    assert lib.record_hash(lib.pool[0]) == int(bell["phash"], 16)
    # pHash trong cache theo sha256 (không có trong manifest) cũng đủ
    cache = AL._Phash(root)
    cache._load()[f"sha:{nophash['sha256']}"] = A.media_phashes(tmp_path / "_remote_src/sen01.png", "img")[0]
    cache.dirty = True
    cache.save()
    assert {c["rec"]["asset_id"] for c in lib_of(root).pool} == {"chen01", "sen01"}


def test_backfill_ghi_phash_va_khoa_sha_trong_cache(kho, tmp_path):
    r = rec(tmp_path, "chen01", "bud", BELL)
    r["sha256"] = A.sha256_file(tmp_path / r["path"])
    root = kho([r])
    assert AL.backfill_phash(root / "library/assets/manifest.jsonl", root) == 1
    ph = A.load_manifest(root / "library/assets/manifest.jsonl")[0]["phash"]
    assert AL._Phash(root).by_sha(r["sha256"]) == [ph]


def test_fill_tai_anh_kho_xa_so_sha_roi_gan(repo, monkeypatch):
    special = {20: "Tiếng chuông vọng lại giữa buổi chiều."}
    bell, data = remote_rec(repo, "chen01", "bud", BELL)
    store, calls = {bell["remote_path"]: data}, []
    fake_remote(monkeypatch, repo, store, calls)
    p = setup_episode(repo, [bell], special, missing={20})
    assert M.main(["rebalance", PID, "--ai-images", "0", "--clips", "0", "--write"]) == 0
    assert by_b(M.load_shotlist(PID))[20]["asset"] == "chen01" and not calls   # chọn không cần tải
    M.main(["fill", PID, "--write"])
    m20 = read(p)["media"]["20"]
    assert m20["asset_id"] == "chen01" and m20["path"] == f"{REL}/lib_chen01.png"
    assert A.sha256_file(repo / m20["path"]) == bell["sha256"]
    assert [c[:2] for c in calls] == [["rclone", "copyto"]] and calls[0][2] == "kho:creator-assets/" + bell["remote_path"]
    assert (repo / "asset_cache" / bell["remote_path"]).is_file()


def test_fill_kho_xa_loi_hoac_sha_lech_thi_bo_anh_va_canh_bao(repo, monkeypatch, capsys):
    special = {20: "Tiếng chuông vọng lại giữa buổi chiều."}
    bell, data = remote_rec(repo, "chen01", "bud", BELL)
    p = setup_episode(repo, [bell], special, missing={20})
    assert M.main(["rebalance", PID, "--ai-images", "0", "--clips", "0", "--write"]) == 0
    fake_remote(monkeypatch, repo, {}, fail=True)
    M.main(["fill", PID, "--write"])                                             # không vỡ cả lượt fill
    assert read(p)["media"].get("20", {}).get("asset_id") is None
    assert by_b(M.load_shotlist(PID))[20]["source"] != "library"
    assert "không tải được từ kho xa" in capsys.readouterr().err
    assert not (repo / REL / "lib_chen01.png").exists()
    # kho xa trả bytes sai -> sha lệch -> cũng bỏ
    lib = AL.Library(PID, "bud", root=repo, today=TODAY)
    fake_remote(monkeypatch, repo, {bell["remote_path"]: b"hong"})
    assert lib.fetch(lib.get("chen01")) is None and "SHA" in lib.warnings[0]
    assert not list((repo / "asset_cache").glob("*.png"))


def test_kho_xa_loi_khong_lo_ten_remote(kho, tmp_path, monkeypatch, capsys):
    import subprocess
    bell, data = remote_rec(tmp_path, "chen01", "bud", BELL)
    root = kho([bell])
    conf = tmp_path / "remote.env"
    conf.write_text("ASSET_REMOTE=bimatkho:\nASSET_REMOTE_ROOT=thumuc/bimat\n", encoding="utf-8")
    monkeypatch.setenv("ASSET_REMOTE_ENV_FILE", str(conf))

    def run(args, **kw):   # rclone lỗi: lệnh (có URL remote) nằm trong CalledProcessError
        raise subprocess.CalledProcessError(3, args, stderr=b"bimatkho: thumuc/bimat not found")
    monkeypatch.setattr(A.subprocess, "run", run)
    lib = lib_of(root)
    assert lib.fetch(lib.get("chen01")) is None
    err = capsys.readouterr().err
    assert "rclone exit 3" in lib.warnings[0] and "rclone exit 3" in err
    for leak in ("bimatkho", "thumuc/bimat", "thumuc"):
        assert leak not in err and leak not in lib.warnings[0]
    # lỗi khác mang chuỗi remote -> bị che; CLI pull cũng không in tên remote
    assert A.redact_remote("fail at bimatkho:thumuc/bimat/x.png") == "fail at <remote>/x.png"
    assert A.main(["pull", "--ids", "chen01", "--manifest", str(root / "library/assets/manifest.jsonl"),
                   "--root", str(root)]) == 1
    err = capsys.readouterr().err
    assert "rclone exit 3" in err and "bimatkho" not in err and "thumuc" not in err


def test_fill_khong_gan_ban_cache_sai_sha(repo, monkeypatch):
    special = {20: "Tiếng chuông vọng lại giữa buổi chiều."}
    bell, data = remote_rec(repo, "chen01", "bud", BELL)
    calls = []
    fake_remote(monkeypatch, repo, {bell["remote_path"]: data}, calls)
    bad = repo / "asset_cache" / bell["remote_path"]
    noise(bad, "anh-khac-hoan-toan")                                              # cache hỏng: đúng tên, sai nội dung
    p = setup_episode(repo, [bell], special, missing={20})
    assert M.main(["rebalance", PID, "--ai-images", "0", "--clips", "0", "--write"]) == 0
    assert by_b(M.load_shotlist(PID))[20]["asset"] == "chen01" and not calls
    M.main(["fill", PID, "--write"])
    m20 = read(p)["media"]["20"]
    assert m20["asset_id"] == "chen01" and len(calls) == 1                       # sha cache lệch -> tải lại
    assert A.sha256_file(repo / m20["path"]) == bell["sha256"] == A.sha256_file(bad)
    # cache khớp sha: dùng luôn, không gọi rclone
    lib = AL.Library("L_bud_khac", "bud", root=repo, today=TODAY)
    assert lib.fetch(lib.get("chen01")) == bad and len(calls) == 1
    # cache hỏng mà kho xa cũng lỗi -> không gắn
    noise(bad, "lai-hong")
    fake_remote(monkeypatch, repo, {}, fail=True)
    lib = AL.Library("L_bud_khac", "bud", root=repo, today=TODAY)
    assert lib.fetch(lib.get("chen01")) is None


def test_rebalance_tat_dinh_file_tren_may_va_chi_con_kho_xa(repo, monkeypatch, capsys):
    special = {20: "Tiếng chuông vọng lại giữa buổi chiều.", 26: "Bông hoa sen nở giữa hồ nước lặng."}
    bell = rec(repo, "chen01", "bud", BELL)
    sen = rec(repo, "sen01", "chung", "a pink lotus flower on a still pond, dawn")
    other = rec(repo, "nhat01", "bud", "a stone lotus relief on a pagoda balustrade, plain")
    records = []
    for r in (bell, sen, other):
        f = repo / r["path"]
        r["sha256"], r["phash"] = A.sha256_file(f), A.media_phashes(f, "img")[0]
        r["remote_path"] = r["sha256"] + ".png"
        records.append(r)
    setup_episode(repo, records, special, missing={20, 26})
    store = {r["remote_path"]: (repo / r["path"]).read_bytes() for r in records}
    fake_remote(monkeypatch, repo, store)

    def run():
        assert M.main(["rebalance", PID, "--ai-images", "0", "--clips", "0", "--samples", "5"]) == 0
        out = capsys.readouterr().out
        lib = AL.Library(PID, "bud", root=repo, today=TODAY)
        picks = [lib.pick({"b": b, "role": "SYMBOL"}, special[b]) for b in (20, 26)]
        return out, lib.n, lib.rejected, picks

    local = run()
    for r in records:   # prune: file chỉ còn trên kho xa
        (repo / r["path"]).rename(repo / f"_gone_{r['asset_id']}.png")
    remote_only = run()
    A.cache_file(records[0], repo).parent.mkdir(parents=True, exist_ok=True)
    for r in records:   # và khi asset_cache đã có bản tải về
        (repo / f"_gone_{r['asset_id']}.png").rename(A.cache_file(r, repo))
    cached = run()
    assert local == remote_only == cached
    assert "chen01" in local[0] and local[1] == 3
