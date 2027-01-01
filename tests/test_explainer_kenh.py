"""Máy dựng explainer cho Short FS, BUD: thư mục và nhạc theo kênh, hai khuôn mới, bảng Kim Lâu, hàng plan. Và VSD giữ y như trước."""
import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from fs_calendar import canchi as K
from fs_calendar import tuvi_year as TY
from tools.short import explainer_row as XR
from tools.short import frozen_plan as FP

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "hyperframes_short" / "explainer"
if "explainer_build" not in sys.modules:
    _s = importlib.util.spec_from_file_location("explainer_build", EX / "build.py")
    sys.modules["explainer_build"] = importlib.util.module_from_spec(_s)
    _s.loader.exec_module(sys.modules["explainer_build"])
B = sys.modules["explainer_build"]


def spec(rid):
    return json.loads((EX / "specs" / f"{rid}.json").read_text(encoding="utf-8"))


KL, KE, DAN = "fs_ex_kimlau", "bud_ex_lasen", "bud_ex_daydan"
L = [{"text": "a b", "start": 0, "end": 1, "words": [{"w": "a", "t": 0, "d": .5}, {"w": "b", "t": .5, "d": .5}]}]


@pytest.fixture
def studio(monkeypatch):
    import studio as ST
    monkeypatch.setattr(ST, "audio_opts", lambda s, ls: {"pool": "vsd" if s["channel"] == "vsd" else None, "cues": [], "hush": []})
    return ST


# ---------------- VSD không đổi ----------------
@pytest.mark.parametrize("rid", ["vsd_ex_bachdang", "vsd_ex_coloa", "vsd_ex_motcot"])
def test_vsd_giu_nguyen(rid, studio):
    s = spec(rid)
    assert B.spec_errors(s) == []
    assert B.out_dir(s) == ROOT / "output" / "cl_staging" / "vsd" / "explainer" / rid
    assert B.limits(s) == ((90, 130), (30, 45)) and B.marks(s) == {} and not B.is_loop(s)
    assert B.length(s, 30.123) == round(30.123 + s["tail"], 2)
    assert B.audio_plan(s, L) == {"pool": "vsd", "cues": [], "hush": []}
    s["lines"][-1] = s["lines"][-1].replace("?", ".")
    assert "câu cuối phải là câu hỏi" in B.spec_errors(s)


def test_loai_cu_giu_nguyen(studio):
    s = {**spec("vsd_ex_coloa"), "loai": "lap_vong"}
    assert B.limits(s) == ((45, 62), (15, 21)) and B.marks(s) == {"loai": "lap_vong"} and B.audio_plan(s, L)["loop_bed"]
    assert B.limits({"loai": "chuong"}) == ((10, 1500), (5, 600))


def test_canh_ngoai_repo_cua_vsd_khong_nhan_khuon_moi():
    for loai in ("the_ke", "hoi_lat"):
        assert any("loai là" in e for e in B.near("ngoai").spec_shape({"id": "x", "loai": loai}, "x"))


# ---------------- kênh ----------------
@pytest.mark.parametrize("rid", [KL, KE, DAN])
def test_thu_muc_va_nhac_theo_kenh(rid, studio):
    import hf_music
    s = spec(rid)
    ch = rid.split("_")[0]
    assert B.out_dir(s) == ROOT / "output" / "cl_staging" / ch / "explainer" / rid
    assert B.audio_plan(s, L)["pool"] == ch and s["audio"]["bgm"] in hf_music.SHORT_POOL[ch]


@pytest.mark.parametrize("rid, giong", [(KL, "Thái Sơn"), (DAN, "Thiền Tâm Đức")])
def test_giong_ban_moi(rid, giong):
    import studio as ST
    cfg = ST.short_tts_config(spec(rid))
    assert (cfg["mode"], cfg["voice"], cfg["engine_id"]) == ("v3turbo", giong, "vieneu-3.9.1-fp32")
    assert ST.short_tts_config({"channel": spec(rid)["channel"]})["mode"] == "standard"      # Short thường của kênh vẫn bản cũ


# ---------------- thẻ kệ sống ----------------
def test_the_ke_khong_doc_loi(tmp_path, monkeypatch, studio):
    import wave
    import hf_batch_render as R
    monkeypatch.setattr(B, "JOBS", tmp_path)
    monkeypatch.setattr(R, "render_tts", lambda *a, **k: pytest.fail("thẻ kệ không được gọi máy đọc"))
    tm, s = B.tts(KE), spec(KE)
    assert tm["duration"] == s["giay"] and [x["start"] for x in tm["lines"]] == s["moc"] and tm["loai"] == "lap_vong"
    assert [x["text"] for x in tm["lines"]] == s["lines"] and B.audio_plan(s, L)["loop_bed"]
    with wave.open(str(tmp_path / KE / "vo.wav")) as f:
        assert f.getnframes() == round(s["giay"] * 48000) and not any(f.readframes(f.getnframes()))


@pytest.mark.parametrize("sua", [{"moc": [0, 1]}, {"moc": [0, 3, 2, 5]}, {"moc": [0, 1, 2, 11]}, {"giay": None}, {"moc": None}, {"moc": [-1, 1, 2, 3]}])
def test_the_ke_moc_sai_thi_bao(sua):
    assert any("the_ke cần giay" in e for e in B.spec_errors({**spec(KE), **sua}))


# ---------------- hỏi, thấy, lật ----------------
def test_hoi_lat():
    s = spec(DAN)
    assert B.limits(s) == ((50, 75), (17, 25)) and not B.is_loop(s)
    s["lines"][-1] = s["lines"][-1].replace("?", ".")
    assert B.spec_errors(s) == []                                                            # không bắt câu cuối là câu hỏi
    s["lines"] = s["lines"][:3]
    assert any("cần 50–75" in e for e in B.spec_errors(s))


# ---------------- bảng Kim Lâu ----------------
def test_bang_kim_lau_khop_fs_calendar():
    s = spec(KL)
    v = s["bang"]["kim_lau"]
    b = B.marks(s)["bang"]["kim_lau"]
    assert b["can_chi"] == "Đinh Mùi" and [o["du"] for o in b["o"]] == [1, 2, 3, 4, 5, 6, 7, 8, 0]
    assert sorted(y for o in b["o"] for y in o["nam"]) == list(range(v["tu"], v["den"] + 1))
    for o in b["o"]:
        assert len(o["nam"]) == 4
        for y in o["nam"]:
            q = TY.year_row(y, v["nam"])
            assert q["tuoi"] % 9 == o["du"] and (q["kim_lau"] or "") == (f"Kim Lâu {o['ten']}" if o["ten"] else "")


def test_loi_doc_kim_lau_khop_bang():
    """Câu đọc: dư một, ba, sáu, tám là phạm; sinh 1990 tuổi mụ 38, bốn vòng, dư hai, không phạm."""
    q = TY.year_row(1990, 2027)
    assert sorted(TY.KIM_LAU) == [1, 3, 6, 8] and q["tuoi"] == 38 and divmod(38, 9) == (4, 2) and q["kim_lau"] is None


def test_bang_la_thi_bao():
    assert "bang lạ: sao_han" in B.spec_errors({**spec(KL), "bang": {"sao_han": {}}})


def test_bang_tam_tai_khop_fs_calendar():
    """Đủ 12 tuổi, bốn cung ba năm liền ghép kín 12 năm; từng tuổi, từng năm khớp year_row."""
    nhom = B.marks(spec("fs_ex_tamtai"))["bang"]["tam_tai"]["nhom"]
    assert sorted(c for n in nhom for c in n["tuoi"]) == sorted(K.CHI) and sorted(x["i"] for n in nhom for x in n["nam"]) == list(range(12))
    for n in nhom:
        i = [x["i"] for x in n["nam"]]
        assert [(i[0] + k) % 12 for k in range(3)] == i and all(K.CHI[x["i"]] == x["chi"] == TY.chi_of(x["nam"]) for x in n["nam"])
        for y in (y for y in range(1970, 1982) if TY.chi_of(y) in n["tuoi"]):
            assert {at for at in range(2025, 2037) if TY.year_row(y, at)["tam_tai"]} == {x["nam"] for x in n["nam"]}
    loi = {tuple(n["tuoi"]): [x["chi"] for x in n["nam"]] for n in nhom}                     # hai nhóm được đọc thành lời
    assert loi["Thân", "Tý", "Thìn"] == ["Dần", "Mão", "Thìn"] and loi["Hợi", "Mão", "Mùi"] == ["Tỵ", "Ngọ", "Mùi"]


def test_bang_can_so_khop_fs_calendar():
    b = B.marks(spec("fs_ex_canso"))["bang"]["can_so"]
    for d, v in enumerate(b["so"]):
        assert all(y % 10 == d for y in v["nam"]) and {K.can_chi(y)[0] for y in range(1900 + d, 2030, 10)} == {v["can"]}
    assert [b["so"][d]["can"] for d in (0, 1, 4)] == ["Canh", "Tân", "Giáp"]
    assert [(v["nam"], v["can_chi"]) for v in b["vi_du"]] == [(1980, "Canh Thân"), (1990, "Canh Ngọ"), (2000, "Canh Thìn")]


def test_bang_hop_xung_khop_fs_calendar():
    """Cùng hàng là lục hợp; chi đối qua tâm bảng là lục xung: đúng thứ hình vẽ và lời đọc nói."""
    from fs_calendar import batrach as BT
    h = B.marks(spec("fs_ex_hopxung"))["bang"]["hop_xung"]["hang"]
    assert sorted(o["chi"] for r in h for o in r) == sorted(K.CHI)
    for i, r in enumerate(h):
        assert BT.chi_rel(r[0]["chi"], r[1]["chi"]) == "lục hợp"
        for c in (0, 1):
            assert r[c]["xung"] == h[5 - i][1 - c]["chi"] and BT.chi_rel(r[c]["chi"], r[c]["xung"]) == "lục xung"
    assert all(tuple(sorted(p)) in {tuple(sorted(x)) for x in K.LUC_HOP} for p in (("Ngọ", "Mùi"), ("Tý", "Sửu")))
    assert all(tuple(sorted(p)) in {tuple(sorted(x)) for x in K.LUC_XUNG} for p in (("Ngọ", "Tý"), ("Mão", "Dậu")))


LO1 = [p.stem for p in sorted((EX / "specs").glob("*.json")) if not p.stem.startswith("vsd_")]


@pytest.mark.parametrize("rid", LO1)
def test_dong_goi_du_de_len_plan(rid):
    s = spec(rid)
    r = XR.row(s, "2027-01-15", "14:00")
    assert len(r["title"]) <= 100 and "http" not in json.dumps(r) and s["audio"]["bgm"]
    if s["channel"] == "bud":
        assert r["source"].startswith("Nguồn:") and not {c["sfx"] for c in s["audio"]["cues"]} & {"drum", "drum_roll", "whoosh"}


# ---------------- hàng plan ----------------
def _render(tmp_path, s, lines=None):
    d = tmp_path / s["channel"] / "explainer" / s["id"]
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{s['id']}.mp4").write_bytes(b"mp4")
    (d / f"{s['id']}.render.json").write_text(json.dumps({"bgm": "chunks_cache/x/" + s["audio"]["bgm"], "script": lines or s["lines"]}), encoding="utf-8")


@pytest.mark.parametrize("rid", [KL, KE, DAN])
def test_hang_plan_qua_khau_doi_chieu(tmp_path, monkeypatch, rid):
    monkeypatch.chdir(ROOT)
    s = spec(rid)
    ch = s["channel"]
    up = importlib.import_module(f"tools.publish.upload_{ch}")
    _render(tmp_path, s)
    side = tmp_path / ch / "packaging" / f"{rid}.json"                                        # Lead đã sửa tiêu đề ở packaging: vẫn phải khớp
    side.parent.mkdir()
    side.write_text(json.dumps({"title": "Tiêu đề Lead sửa"}), encoding="utf-8")
    plan = XR.add(s, "2027-01-15", "14:00", staging=tmp_path)
    assert plan == tmp_path / ch / f"plan_{ch}_explainer.json" and (tmp_path / ch / "out" / f"{rid}.mp4").is_file()
    monkeypatch.setattr(up, "HERE", tmp_path / ch)
    monkeypatch.setattr(up, "OUT", tmp_path / ch / "out")
    r = FP.load_rows(plan)[0]
    assert up.content_gate(r) is None and FP.render_sha(up.OUT, rid)
    assert s["packaging"]["insight"] in up.description(r) and "Kevin MacLeod" in up.description(r)
    assert {"id", "day", "slot", "lane", "style", "title", "tags"} <= set(r)
    assert up.content_gate({**r, "script": ["lời khác"]})                                     # sửa lời sau khi dựng thì vẫn bị bắt


def test_ghi_lai_thay_dung_hang_va_giu_hang_khac(tmp_path):
    a, b = spec(KE), spec(DAN)
    for s in (a, b):
        _render(tmp_path, s)
        XR.add(s, "2027-01-15", "14:00", staging=tmp_path)
    plan = XR.add(a, "2027-01-16", "15:00", staging=tmp_path)
    assert {r["id"]: r["day"] for r in FP.load_rows(plan)} == {DAN: "2027-01-15", KE: "2027-01-16"}


def test_loi_doi_sau_render_hoac_chua_render_thi_dung(tmp_path):
    s = spec(KE)
    with pytest.raises(SystemExit, match="chưa render"):
        XR.add(s, "2027-01-15", "14:00", staging=tmp_path)
    _render(tmp_path, s, ["lời cũ"])
    with pytest.raises(SystemExit, match="render lại"):
        XR.add(s, "2027-01-15", "14:00", staging=tmp_path)
    assert not list((tmp_path / "bud").glob("plan_*.json"))
    with pytest.raises(SystemExit, match="không đăng qua đường này"):
        XR.add(copy.deepcopy(spec("vsd_ex_coloa")), "2027-01-15", "14:00", staging=tmp_path)


@pytest.mark.parametrize("tre, dat", [(0, True), (2.5, True), (5, True), (-1, False), (5.1, False), ("2", False), (True, False), (None, False)])
def test_tre_cua_tieng_dong_chi_nhan_0_toi_5_giay(tre, dat):
    e = B.near("ngoai").spec_shape({"id": "x", "audio": {"cues": [{"at": [0, 1], "sfx": "bell", "tre": tre}]}}, "x")
    assert any("cues [{at" in x for x in e) is not dat
