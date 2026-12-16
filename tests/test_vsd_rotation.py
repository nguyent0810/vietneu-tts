"""Xoay cách kể + kho thiết bị + cổng trùng dãy cảnh Short VSD (16/12/2026), biến thể pan_tour / hook_slam."""
import copy
import json
import re
from pathlib import Path

import pytest

import studio
from pipelines.vsd.auto import agy, rotation as RT

ROOT = Path(__file__).resolve().parents[1]
IMG = "output/x/a.jpg"


def _scenes():
    """Dãy kiểu lo6_thienmu (cảnh thật của lô 6, rút gọn)."""
    pan = lambda ln, note: {"device": "pan_tour", "line": ln, "img": IMG, "w": 1080, "h": 1920, "label": "", "ghost": "",  # noqa: E731
                            "stops": [{"x": .5, "y": .5, "z": 1.0, "at": [ln, 0.0], "note": note}, {"x": .5, "y": .45, "z": 1.4, "at": [ln, 1.0]}]}
    return [
        {"device": "hook_slam", "line": 0, "kick": "HUẾ · BỜ SÔNG HƯƠNG", "groups": [{"text": "TÊN CHÙA"}, {"text": "MỘT BÀ LÃO", "big": True, "at": [0, "bà"]}],
         "markAt": [0, "bà"], "allAtStart": True, "ghost": "", "img": IMG, "imgPos": "50% 40%"},
        {"device": "time_spine", "line": 1, "kick": "THUẬN HÓA", "ghost": "", "items": [{"yr": "1558", "label": "Trấn thủ", "at": [1, "trấn"]},
                                                                                    {"yr": "1601", "label": "Xem núi sông", "at": [1, "xem"]}]},
        pan(2, "GÒ CAO NHƯ ĐẦU RỒNG"),
        {"device": "source_card", "line": 3, "source": "ĐẠI NAM THỰC LỤC", "ref": "Lời dân kể", "snippet": "Bà già [[áo đỏ]].", "hlAt": [3, "áo"],
         "seal": "DÂN KỂ", "sealAt": [3, "dân"], "ghost": ""},
        pan(4, "LỜI BÀ LÃO"),
        {"device": "window", "line": 5, "word": "THIÊN MỤ", "fill": "solid", "lab": "NÚI THIÊN MỤ", "sub": "BÀ GIÀ NHÀ TRỜI", "subAt": [5, "bà"], "ghost": "", "size": 230},
        pan(6, "DỰNG CHÙA"),
        {"device": "stamp", "line": 7, "kick": "", "big": "CHÚA", "han": "阮潢", "ghost": "", "stamps": [{"text": "NGUYỄN HOÀNG", "at": [7, "nguyễn"], "x": 520, "y": 1080, "rot": -6}]},
        pan(8, "CHÙA HÔM NAY"),
        {"device": "split", "line": 9, "ghost": "", "a": {"lab": "TÊN CŨ", "val": "THIÊN MỤ", "at": [9, "chùa"]}, "b": {"lab": "TỰ ĐỨC", "val": "LINH MỤ", "at": [9, "linh"]}},
        {"device": "close", "line": 10, "q": "Mang tên **một bà lão**.", "markSpan": 2, "ghost": "", "fade": True, "lh": 1.55},
    ]


def _strings(node):
    """Mọi chuỗi chữ có thể hiện trên hình (bỏ đường dẫn ảnh, tên thiết bị/biến thể, vị trí)."""
    out = set()
    if isinstance(node, dict):
        for k, v in node.items():
            if k in ("device", "variant", "img", "imgPos", "fill", "mode", "motion", "seam", "sfx"):
                continue
            out |= _strings(v)
    elif isinstance(node, list):
        for v in node:
            out |= _strings(v)
    elif isinstance(node, str) and node.strip():
        out.add(re.sub(r"\*\*|\[\[|\]\]", "", node).strip().upper())
    return out


# ---------------------------------------------------------------- biến thể: mặc định = kiểu cũ
def test_bien_the_js_khop_bang_python_va_chi_pan_tour_hook_slam():
    js = (ROOT / "hyperframes_short/studio/devices/variants.js").read_text(encoding="utf-8")
    reg = re.findall(r'HFS\.variant\("(\w+)", "(\w+)"', js)
    assert sorted(reg) == sorted((d, v) for d, vs in studio.VARIANTS.items() for v in vs)
    assert set(studio.VARIANTS) == {"pan_tour", "hook_slam"} and all(len(v) == 2 for v in studio.VARIANTS.values())


def test_canh_khong_variant_di_duong_cu():
    for d in studio.DEVICES:
        assert studio.device_meta({"device": d}) is studio.DEVICES[d]
        assert studio.device_meta({"device": d, "variant": ""}) is studio.DEVICES[d]
    core = (ROOT / "hyperframes_short/studio/core.js").read_text(encoding="utf-8")
    assert "if (s.variant)" in core                       # chỉ cảnh CÓ variant mới đổi def
    tour = (ROOT / "hyperframes_short/studio/devices/tour.js").read_text(encoding="utf-8")
    assert 'G ? G.vp : c.el("div", "pt-vp", null, st)' in tour and "W = G ? G.W : (c.L.wide ? 1620 : 1080)" in tour
    old = _scenes()
    assert studio.variety(old, "vsd", False) == studio.variety(copy.deepcopy(old), "vsd", False)


def test_variant_la_bi_chan_va_meta_bien_the_vao_luat_da_dang():
    with pytest.raises(SystemExit):
        studio.variety([{"device": "pan_tour", "variant": "khong_co"}], "vsd", False)
    s = [{"device": "hook_slam"}, {"device": "pan_tour", "variant": "frame"}, {"device": "source_card"}]
    assert any("card-on-field" in w for w in studio.variety(s, "vsd", False))


# ---------------------------------------------------------------- cách kể
def test_cach_ke_it_dung_nhat_va_tat_dinh():
    assert len(RT.CACH_KE) >= 5
    recent = [{"look_rotation": {"cach_ke": {"id": c}}} for c in ("khoanh_khac", "ba_chi_tiet", "xua_nay", "giai_ma", "ban_do")]
    assert RT.pick_cach_ke("al_a", recent)["id"] == "nghich_ly"
    seen = [RT.pick_cach_ke("al_a", [])["id"] for _ in range(3)]
    assert len(set(seen)) == 1
    # chuỗi 6 bài liên tiếp: không lặp cách kể
    rec, got = [], []
    for k in range(6):
        ck = RT.pick_cach_ke(f"al_{k}", rec)
        got.append(ck["id"])
        rec.insert(0, {"look_rotation": {"cach_ke": {"id": ck["id"]}}})
    assert len(set(got)) == 6


def test_goi_y_cach_ke_vao_loi_giao_viet_khong_phai_luat():
    t = json.loads((ROOT / "pipelines/vsd/topics/examples/vidu_3_de.json").read_text(encoding="utf-8"))
    topic = (t["topics"] if isinstance(t, dict) else t)[0]
    insp = {"short": "S", "pack": "P", "profile": "H"}
    ck = RT.CACH_KE[1]
    p = agy.write_prompt(topic, insp, hint=RT.write_hint(ck))
    assert ck["name"] in p and ck["example"] in p and "không bắt buộc" in p
    assert ck["name"] not in agy.write_prompt(topic, insp)


# ---------------------------------------------------------------- xoay kho
def test_xoay_khong_them_chu_va_tat_dinh():
    sc = _scenes()
    a = RT.rotate(sc, "lo6_x", [])
    assert a == RT.rotate(_scenes(), "lo6_x", [])
    assert [s["line"] for s in a] == [s["line"] for s in sc]
    for x, y in zip(sc, a):
        assert _strings(y) <= _strings(x), (x["device"], y["device"])
    assert studio.variety(a, "vsd", False) == [] or len(studio.variety(a, "vsd", False)) <= len(studio.variety(sc, "vsd", False))


def test_xoay_uu_tien_thiet_bi_it_dung():
    sc = _scenes()
    recent = [{"id": f"r{k}", "scenes": _scenes()} for k in range(6)]      # 6 bài trước toàn kiểu cũ
    a = RT.rotate(sc, "lo6_x", recent)
    assert sum(RT.tok(x) != RT.tok(y) for x, y in zip(sc, a)) >= 5
    assert len({RT.tok(s) for s in a} - {RT.tok(s) for s in sc}) >= 4
    pool = {t.split(" ")[0] for ts in RT.POOL.values() for t in ts}
    assert len({t.split(":")[0] for t in pool}) >= 12


# ---------------------------------------------------------------- cổng trùng
def test_cong_trung_day_canh():
    assert RT.similarity(["a", "b", "c"], ["a", "b", "c"]) == 1.0
    recent = [{"id": "lo6_thienmu", "scenes": _scenes()}]
    sc, rec = RT.gate(_scenes(), "lo6_new", recent)
    assert rec["sim_before"] == 1.0 and rec["sim_max"] <= RT.SIM_MAX and rec["ok"]
    assert rec["seq"] == [RT.tok(s) for s in sc]
    assert RT.gate(_scenes(), "lo6_new", recent) == (sc, rec)                # tất định


def test_cong_trung_chuoi_bai_lien_tiep_deu_duoi_nguong():
    done = []
    for k in range(8):
        recent = list(reversed(done))[:RT.WINDOW]
        ck = RT.pick_cach_ke(f"b{k}", recent, key="khuon")
        sc, rec = RT.gate(_scenes(), f"b{k}", recent, ck["prefer"])
        done.append({"id": f"b{k}", "scenes": sc, "look_rotation": {"khuon": ck["id"]}})
        assert rec["sim_max"] <= rec["sim_before"]
    assert len({tuple(RT.seq(s)) for s in done}) == len(done)


# ---------------------------------------------------------------- phần nhìn/nghe: SFX, máy quay ảnh, chuyển cảnh
def test_xoay_sfx_may_quay_chuyen_canh_khong_doi_chu_va_moc():
    for fx in RT.SFX_SETS.values():
        assert set(fx) <= set(studio.SFX_NAMES)
    core = (ROOT / "hyperframes_short/studio/core.js").read_text(encoding="utf-8")
    for ss in RT.SEAM_SETS.values():
        for x in ss:
            assert re.search(rf"\b{x}\(", core), x
    sc = _scenes()
    cues = [{"at": [0, "bà"], "sfx": "drum", "gain": .8}, {"at": [5, "bà"], "sfx": "paper", "gain": .7}]
    rec, got = [], []
    for k in range(4):
        lk = RT.pick_look(f"c{k}", rec)
        got.append(tuple(lk[x] for x in RT.LOOK_KEYS[2:]))
        rec.insert(0, {"look_rotation": lk})
        a, c = RT.apply_look(sc, cues, lk)
        assert [x["at"] for x in c] == [x["at"] for x in cues] and [x["gain"] for x in c] == [x["gain"] for x in cues]
        assert all(x["sfx"] in RT.SFX_SETS[lk["sfx_set"]] for x in c)
        for x, y in zip(sc, a):
            assert _strings(y) == _strings(x)
            if x["device"] == "pan_tour":
                assert [p["at"] for p in y["stops"]] == [p["at"] for p in x["stops"]] and y["motion"] in RT.MOTIONS
        assert all(y.get("seam") in RT.SEAM_SETS[lk["seam_set"]] for y in a[1:]) and "seam" not in a[0]
    assert len({g[0] for g in got}) == 4 and len({g[1] for g in got}) == 4 and len({g[2] for g in got}) == 3
    assert RT.pick_look("c0", []) == RT.pick_look("c0", [])                    # tất định


def test_cong_trung_tinh_ca_nhin_nghe():
    look = {"theme": "son-mai", "bgm": "a.mp3", "sfx_set": "giay_co", "image_motion": "lia", "seam_set": "mem"}
    old = {"id": "r", "scenes": _scenes(), "theme": "son-mai", "audio": {"bgm": "a.mp3"},
           "look_rotation": {"sfx_set": "giay_co", "image_motion": "lia", "seam_set": "mem"}}
    same = RT.max_sim(RT.full_seq({"scenes": _scenes()}, look), [old])[0]
    other = RT.max_sim(RT.full_seq({"scenes": _scenes()}, {**look, "theme": "archive", "bgm": "b.mp3", "sfx_set": "mo_go",
                                                          "image_motion": "tron", "seam_set": "dap"}), [old])[0]
    assert same == 1.0 and other < same
