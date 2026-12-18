"""Trục cõi (`realm_axis`), hồ sơ nhịp `pace_profile: listen`, nền âm `realm_beds` (Long BUD 31 cõi, 27/01/2027).

Luật chung: plan KHÔNG có khoá thì mọi thứ y như cũ (opts, băm chương, giữ ảnh, bản trộn)."""
import json
from pathlib import Path

import numpy as np
import pytest

import hf_batch_render as HBR
import hf_foley
import hf_pace_profile as HPP
import hf_realm
import hyperframes_bridge as HB

ROOT = Path(__file__).resolve().parents[1]
AXIS = {"levels": 31, "open": {"level": 5},
        "chapters": {"3": {"level": 6, "sub": "tầng trời thấp nhất"},
                     "6": {"level": [1, 4], "via": "ember"},
                     "9": {"level": [8, 11], "dir": "up"}}}


# ---------- parse ----------
def test_khong_co_khoa_la_tat():
    assert hf_realm.parse(None) is None
    assert hf_realm.parse({}) is None


def test_mac_dinh_5_dai_phu_du_31_tang():
    cfg = hf_realm.parse(AXIS)
    assert [b["id"] for b in cfg["bands"]] == ["kho", "duc", "sac", "tinhcu", "vo"]
    assert cfg["bands"][0]["from"] == 1 and cfg["bands"][-1]["to"] == 31
    assert cfg["chapters"]["6"] == {"lo": 1, "hi": 4, "via": "ember"}
    assert cfg["open"] == {"lo": 5, "hi": 5}
    assert cfg["card"] == "axis"


@pytest.mark.parametrize("bad", [
    {"chapters": {"3": {"level": 0}}},
    {"chapters": {"3": {"level": 32}}},
    {"chapters": {"3": {"level": "6"}}},
    {"chapters": {"x": {"level": 6}}},
    {"chapters": {"3": {"level": 6, "dir": "sideways"}}},
    {"chapters": {"3": {"level": 6, "via": "fire"}}},
    {"chapters": {"3": {"level": 6, "band": "khong_co"}}},
    {"bands": [{"id": "a", "from": 1, "to": 20, "name": "A"}, {"id": "b", "from": 15, "to": 31, "name": "B"}]},
    {"bands": [{"id": "a", "from": 1, "to": 20, "name": "A"}]},
    {"bands": [{"id": "a", "from": 1, "to": 31, "name": "A", "color": "red"}]},
    {"chapter_variant": "flip"},
])
def test_cau_hinh_sai_bi_chan(bad):
    with pytest.raises(hf_realm.RealmError):
        hf_realm.parse(bad)


def test_bands_tu_khai_thay_mac_dinh():
    cfg = hf_realm.parse({"levels": 6, "bands": [{"id": "lo", "from": 1, "to": 3, "name": "Dưới", "color": "#aa3300"},
                                                {"id": "hi", "from": 4, "to": 6, "name": "Trên", "color": "#ffeecc", "via": "light"}]})
    assert hf_realm.band_of(cfg, 5)["id"] == "hi"
    assert hf_realm.default_via(cfg, cfg["bands"][1], "up") == "light"


# ---------- chương ----------
def test_chapter_slice_doi_khoa_va_tang_dau_chuong():
    media = {"2": {"kind": "local", "path": "output/a/ai_b001.png"}, "4": {"kind": "local", "path": "output/a/clip.mp4"}}
    # chương [5, 8): câu 6 là thẻ chương (khoá 6 -> 1), tầng đang đứng = chương câu 3 (tầng 6)
    sub = hf_realm.chapter_slice(AXIS, 5, 8, media)
    assert set(sub["chapters"]) == {"1"}
    assert sub["level0"] == {"level": 6}
    assert sub["chapters"]["1"]["from"] == "output/a/ai_b001.png"   # ảnh local cuối trước thẻ (bỏ clip)
    # cảnh mở: chưa qua thẻ nào -> level0 = open
    assert hf_realm.chapter_slice(AXIS, 0, 2, media)["level0"] == {"level": [5, 5]}
    assert hf_realm.chapter_slice(None, 0, 2) is None
    hf_realm.parse(sub)   # bản cắt vẫn là cấu hình hợp lệ


def test_chapter_slice_from_lay_to_cua_chuong_truoc():
    axis = {**AXIS, "chapters": {**AXIS["chapters"], "3": {"level": 6, "to": "output/a/troi.png"}}}
    sub = hf_realm.chapter_slice(axis, 5, 8, {})
    assert sub["chapters"]["1"]["from"] == "output/a/troi.png"


def _lines():
    mk = lambda sid, t, text, **kw: {"sentence_id": sid, "start": t, "end": t + 3.5, "text": text, **kw}
    return [
        mk(1, 0.0, "Làng quê.", media={"src": "assets/nguoi.jpg"}),
        mk(2, 4.0, "Câu hỏi."),
        mk(3, 8.0, "Tứ Thiên Vương", heading=True, chapter_no=1),
        mk(4, 14.5, "Bốn vua.", media={"src": "assets/troi.jpg"}),
        mk(5, 18.5, "Năm mươi năm."),
        mk(6, 22.5, "Địa ngục", heading=True, chapter_no=2),
        mk(7, 29.0, "Đáy bản đồ.", media={"src": "assets/kho.jpg"}),
        mk(8, 33.0, "Không có khoá realm", heading=True, chapter_no=3),
    ]


def test_apply_lines_gan_realm_va_huong_tu_dong(tmp_path):
    lines = _lines()
    out = hf_realm.apply_lines(lines, hf_realm.parse({**AXIS, "chapters": {k: v for k, v in AXIS["chapters"].items() if k != "9"}}),
                               assets_dir=tmp_path, uid="u", duration=40.0, root=tmp_path)
    up, down = lines[2]["realm"], lines[5]["realm"]
    assert (up["dir"], up["lo"], up["band"], up["via"]) == ("up", 6, "duc", "cloud")
    assert (up["from"], up["to"], up["until"]) == ("assets/nguoi.jpg", "assets/troi.jpg", 14.5)
    assert (up["plo"], up["pband"]) == (5, "duc")
    assert (down["dir"], down["lo"], down["hi"], down["band"], down["via"]) == ("down", 1, 4, "kho", "ember")
    assert (down["from"], down["to"]) == ("assets/troi.jpg", "assets/kho.jpg")
    assert "realm" not in lines[7] and "realm" not in lines[0]
    ra = json.loads(out["ra"])
    assert ra["levels"] == 31 and ra["level0"] == {"lo": 5, "hi": 5} and len(ra["bands"]) == 5


def test_apply_lines_chep_anh_from_to(tmp_path):
    src = tmp_path / "anh.png"
    src.write_bytes(b"\x89PNG")
    lines = _lines()
    cfg = hf_realm.parse({"chapters": {"3": {"level": 6, "from": str(src), "to": "khong_co.png"}}})
    out = hf_realm.apply_lines(lines, cfg, assets_dir=tmp_path / "assets", uid="u", duration=40.0, root=tmp_path)
    assert lines[2]["realm"]["from"] == "assets/u_realm3_from.png"
    assert (tmp_path / "assets" / "u_realm3_from.png").is_file()
    assert lines[2]["realm"]["to"] == "assets/troi.jpg"   # file `to` không có -> ảnh đầu sau thẻ
    assert out["warnings"] == []


def test_inject_script_sau_longform():
    src = '<head></head><script src="./longform.js"></script><script src="./longform_styles.js"></script>'
    out = hf_realm.inject(src)
    assert out.index("longform.js") < out.index("realm/realm_axis.js") < out.index("longform_styles.js")
    assert "Noto+Serif" in out
    with pytest.raises(hf_realm.RealmError):
        hf_realm.inject("<html></html>")


def test_js_nam_ngoai_bam_engine():
    """realm_axis.js ở thư mục con: sửa nó không làm Long cũ đang cache chương phải render lại."""
    assert hf_realm.REALM_JS.is_file()
    comp = ROOT / "hyperframes_short" / "compositions"
    assert hf_realm.REALM_JS not in set(comp.glob("*.js"))
    for f in [*comp.glob("*_long.html")]:
        assert '<script src="./longform.js"></script>' in f.read_text(encoding="utf-8"), f.name


# ---------- hf_batch_render: mặc định không đổi ----------
ROW_OLD = {"id": "L_x", "series": "bud", "style": "ember_long", "script": ["a", "**b**", "c"],
           "motion_policy": "v2", "media": {}}


def test_opts_plan_cu_khong_co_khoa_moi():
    assert "realm_axis" not in HBR.base_render_opts(ROW_OLD) and "pace_profile" not in HBR.base_render_opts(ROW_OLD)
    assert HBR.realm_chapter_opts(ROW_OLD, 0, 3) == {}


def test_bam_chuong_plan_cu_khong_doi(monkeypatch):
    monkeypatch.setattr(HBR, "_engine_sig", lambda: "e")
    k0 = HBR.chapter_key(ROW_OLD, 1, 3, 2.0, 9.0, "looks")
    # ghim: băm tính bằng hf_batch_render của base a7dae2bc (trước PR) với cùng row + _engine_sig giả
    assert k0 == "7810c2b8d21c83a894c98983cce11417bfd8880f"
    row = {**ROW_OLD, "realm_axis": {"chapters": {"2": {"level": 6}}}}
    k1 = HBR.chapter_key(row, 1, 3, 2.0, 9.0, "looks")
    assert k0 != k1
    assert HBR.chapter_key(dict(ROW_OLD), 1, 3, 2.0, 9.0, "looks") == k0


def test_opts_chuong_co_realm_va_listen():
    row = {**ROW_OLD, "pace_profile": "listen", "realm_axis": {"chapters": {"2": {"level": 6}}}}
    o = HBR.realm_chapter_opts(row, 1, 3)
    assert o["pace_profile"] == "listen" and o["realm_axis"]["chapters"] == {"1": {"level": 6}}


# ---------- pace_profile listen ----------
def test_pace_profile_mac_dinh_none():
    assert HPP.profile({}) is None and HPP.listen_from_local({}) is None
    assert HPP.listen_from_local({"pace_profile": "listen", "seg_off": 280}) == 20.0
    assert HPP.listen_from_local({"pace_profile": "listen", "seg_off": 900}) == 0.0
    with pytest.raises(ValueError):
        HPP.profile({"pace_profile": "fast"})


def _hold_lines(n, step):
    # bắt đầu ở 100 s: ngoài vùng mở đầu 40 s (vùng đó giữ hình vô hạn)
    return [{"sentence_id": k + 1, "start": 100 + k * step, "end": 100 + k * step + step - .2} for k in range(n)]


def test_media_holds_listen_khong_keo_anh_pan_qua_20s():
    """Ảnh có pan (kể cả hold_move): listen không được kéo quá PAN_HOLD_MAX_S (trước đây raise 'pan hold 44.8s')."""
    lines = _hold_lines(12, 5.0)
    specs = {"1": {"kind": "local", "path": "a.png", "pan": {"stops": [{"line": 1, "x": 0}, {"line": 2, "x": 1}]}}}
    h = HB.media_holds(lines, {1}, media_specs=specs, listen_from=0.0)
    assert lines[h[0]]["end"] - lines[0]["start"] <= HB.PAN_HOLD_MAX_S
    assert h == HB.media_holds(lines, {1}, media_specs=specs)   # cùng kết quả như không listen


def test_media_holds_listen_giu_toi_45s():
    lines = _hold_lines(12, 5.0)
    base = HB.media_holds(lines, {1})
    assert base[0] == 3          # 22 s mặc định: dừng ở câu 4
    listen = HB.media_holds(lines, {1}, listen_from=0.0)
    assert listen[0] == 8        # 45 s: tới câu 9
    late = HB.media_holds(lines, {1}, listen_from=200.0)
    assert late == base          # chưa tới mốc listen: như cũ


def test_listen_prune_bo_broll_va_canh_bao_thieu_hero():
    script = [f"câu {k}" for k in range(1, 21)]
    starts = {k: 280.0 + (k - 1) * 6.0 for k in range(1, 21)}   # câu 5 bắt đầu 304 s
    row = {"pace_profile": "listen", "script": script, "media": {
        "1": {"kind": "local", "path": "a/ai_b001.png"},
        "4": {"kind": "image", "provider": "pexels", "query": "candle", "mix_auto": True},   # trước phút 5: giữ
        "6": {"kind": "local", "path": "a/ai_b002.png"},
        "8": {"kind": "video", "provider": "pexels", "query": "brick wall"},                 # b-roll sau phút 5: bỏ
        "9": {"kind": "image", "query": "lotus", "lock": True},                              # khoá tay: giữ
    }}
    dropped, warns = HPP.listen_prune(row, starts)
    assert dropped == [8] and "4" in row["media"] and "9" in row["media"]
    assert any("câu 9" in w and "thiếu ảnh hero" in w for w in warns)   # câu 9 giữ 9..20 = 72 s > 45 s
    assert HPP.listen_prune({"script": script, "media": {"8": {"provider": "pexels"}}}, starts) == ([], [])


def _listen_row(listen=True):
    script = [f"Câu số {k} có vừa đủ chữ để đọc chừng năm giây cho bài thử nhịp nghe này." for k in range(1, 81)]
    row = {"id": "L_t", "series": "bud", "style": "ember_long", "lane": "long", "script": script,
           "media": {"70": {"kind": "local", "path": "a/ai_b070.png"}}}
    if listen:
        row["pace_profile"] = "listen"
    return row


def test_visual_mix_scenes_listen_giu_hero():
    """Vùng hero 22–45 s sau phút 5 vẫn là ảnh (không bị tính chữ khoá rồi visual_mix ERROR chặn render)."""
    segs = [{"start": 300.0 + (k - 70) * 5.0 if k >= 70 else k * 4.0, "end": 0.0} for k in range(1, 81)]
    for s_ in segs:
        s_["end"] = s_["start"] + 4.8
    on = HBR.visual_mix_scenes(_listen_row(True), segs)
    off = HBR.visual_mix_scenes(_listen_row(False), segs)
    hero = lambda sc: max((x["t1"] - x["t0"] for x in sc if x.get("image")), default=0.0)
    assert hero(on) == pytest.approx(45.0) and hero(off) < 25.0


def test_media_plan_hold_owner_listen():
    from tools.long import media_plan as MP
    on, off = MP.hold_owner(_listen_row(True)), MP.hold_owner(_listen_row(False))
    assert max(on) > max(off)          # listen: câu 70 giữ xa hơn -> không bị báo câu trần / fill không lấp
    assert set(off) <= set(on)


def test_long_hold_ok_chi_khi_listen_va_sau_phut_5():
    assert HPP.long_hold_ok({"pace_profile": "listen"}, 320, 40)
    assert not HPP.long_hold_ok({"pace_profile": "listen"}, 320, 50)
    assert not HPP.long_hold_ok({"pace_profile": "listen"}, 100, 30)
    assert not HPP.long_hold_ok({}, 320, 30)


# ---------- realm_beds ----------
def test_realm_spec_plan_cu_nguyen_ven():
    spec = {"music_gap": 15}
    assert hf_foley.realm_spec({"id": "x"}, spec) is spec
    assert hf_foley.realm_layer([], spec, -20.0, 10.0) is None


def test_realm_segments_theo_chuong():
    lines = _lines()
    spec = hf_foley.realm_spec({"realm_beds": {"chapters": {"8": "still"}}, "realm_axis": AXIS}, {})
    segs = hf_foley.realm_segments(lines, spec, 40.0)
    assert [s[2] for s in segs] == ["earth", "pad", "ember", "still"]
    assert segs[0][0] == 0.0 and abs(segs[1][0] - 7.7) < 1e-6 and segs[-1][1] == 40.0
    # chương không khai báo (câu 8) giữ nền chương trước, không cắt về im lặng
    keep = hf_foley.realm_segments(lines, hf_foley.realm_spec({"realm_beds": {"gap": 26}, "realm_axis": AXIS}, {}), 40.0)
    assert [s[2] for s in keep] == ["earth", "pad", "ember"] and keep[-1][1] == 40.0


@pytest.mark.parametrize("kind", hf_foley.REALM_BED_KINDS)
def test_nen_tat_dinh_va_khong_don_bass(kind):
    a = hf_foley.realm_bed(kind, 6.0, np.random.default_rng(3), block=2.5)   # nhiều khối: bộ lọc nối không vỡ
    b = hf_foley.realm_bed(kind, 6.0, np.random.default_rng(3), block=2.5)
    assert np.array_equal(a, b) and np.isfinite(a).all() and a.dtype == np.float32
    x = hf_foley._hp(a)
    spec = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1 / hf_foley.SR)
    assert spec[f < 100].sum() / spec.sum() < 0.05   # lọc 120 Hz: không dồn bass như nhạc cũ


def test_realm_layer_tron_duoc(monkeypatch):
    monkeypatch.setattr(hf_foley, "lufs", lambda x: -30.0)   # khỏi gọi ffmpeg
    lines = _lines()
    spec = hf_foley.realm_spec({"realm_beds": {"gap": 26}, "realm_axis": AXIS}, {})
    out = hf_foley.realm_layer(lines, spec, -18.0, 40.0, seed=5)
    assert out.shape == (int(40.0 * hf_foley.SR), 2) and np.abs(out).max() > 0
    assert np.array_equal(out, hf_foley.realm_layer(lines, spec, -18.0, 40.0, seed=5))
    # chuông bát mặc định TẮT (kênh đã gõ chuông ở tiêu đề chương); bật thì có thêm năng lượng ở thẻ chương
    bell = hf_foley.realm_layer(lines, hf_foley.realm_spec({"realm_beds": {"bell": True}, "realm_axis": AXIS}, {}),
                                -18.0, 40.0, seed=5)
    i = int(8.0 * hf_foley.SR)
    assert np.abs(bell[i:i + 4800]).sum() > np.abs(out[i:i + 4800]).sum()


def test_media_plan_listen_pass_opt_in():
    from tools.long import media_plan as MP
    row = {"script": ["a"] * 3, "media": {"2": {"provider": "pexels", "query": "x"}}}
    assert MP.listen_pass(row) is False and "2" in row["media"]
