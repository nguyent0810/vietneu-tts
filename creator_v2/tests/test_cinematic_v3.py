"""Nghệ thuật hoá Long v3 (#674 P1/P2/P3/P8): chọn mode, tỉ lệ 2.5D, bỏ qua mask hỏng, HUD ẩn có ở v3 và vắng ở v1."""
import json
import re
from pathlib import Path

import pytest
from PIL import Image

from motion.long import build_long, cinematic_v3

ENGINE = Path(__file__).resolve().parents[1] / "motion" / "hf" / "assets" / "engine"


@pytest.fixture
def new_topic(tmp_path, monkeypatch):
    """Topic mới giả (không thuộc legacy), output trong thư mục tạm."""
    monkeypatch.setattr(build_long, "is_legacy_topic", lambda t: t.startswith("legacy"))
    monkeypatch.setattr(build_long, "paths", lambda t: (tmp_path / "data" / t, tmp_path / "out" / t))
    return tmp_path


def test_mode_selection(new_topic):
    assert build_long.cinematic_mode("legacy-x", {}) == "v1"
    assert build_long.cinematic_mode("legacy-x", {"cinematic": "v3"}) == "v3"      # ghim qua spec
    assert build_long.cinematic_mode("moi", {"cinematic": "v1"}) == "v1"
    assert build_long.cinematic_mode("moi", {}) == "v1"                            # mặc định TẮT, kể cả Long mới
    assert not (new_topic / "out" / "moi").exists()                                # và không ghi tệp nào
    assert build_long.cinematic_mode("moi", {"transitions": "v2"}) == "v1"
    assert build_long.cinematic_mode("moi", {"cinematic": "v3"}) == "v3"
    (new_topic / "out" / "moi").mkdir(parents=True)
    (new_topic / "out" / "moi" / "cinematic.mode").write_text("v3", encoding="utf-8")
    assert build_long.cinematic_mode("moi", {}) == "v3"                            # tệp mode ghi tay
    assert build_long.cinematic_mode("moi", {"cinematic": "v1"}) == "v1"           # spec thắng tệp
    (new_topic / "out" / "moi" / "cinematic.mode").write_text("v1", encoding="utf-8")
    assert build_long.cinematic_mode("moi", {}) == "v1"


def test_defaults_write_only_for_v3(new_topic):
    assert "cinematic" not in build_long.apply_long_defaults("moi", {"channel": "CL"})
    spec = build_long.apply_long_defaults("moi", {"channel": "CL", "cinematic": "v3"})
    assert spec["cinematic"] == "v3"
    old = {"channel": "CL"}
    assert "cinematic" not in build_long.apply_long_defaults("legacy-a", old)


def test_hud_hide_present_in_v3_html_absent_in_v1():
    v1 = build_long.html_for()
    assert v1 == build_long.HTML and "cine_v3" not in v1
    v3 = build_long.html_for(cv3=True)
    assert v3.index("casewide.js") < v3.index("cine_v3.js")
    js = (ENGINE / "cine_v3.js").read_text(encoding="utf-8")
    assert '"#hud", "#prog"' in js and "cv.hud" in js and "scaleY" in js
    assert not re.search(r"Math\.random|Date\.now|fetch\(|setTimeout|requestAnimationFrame", js)


def photo(i, img="a", **kw):
    return {"type": "photo", "img": img, "t0": i * 6.0, "t1": (i + 1) * 6.0, **kw}


IMGS = {k: {"src": f"assets/long/t/img/{k}.jpg", "w": 1920, "h": 1080} for k in "abcdefgh"}


def fake_cut(ok_keys=None):
    def cutter(path):
        return Path(f"{path.stem}.png") if ok_keys is None or path.stem in ok_keys else None
    return cutter


def run_plan(scenes, cutter, ratio=0.15):
    return cinematic_v3.plan_depth("t", "ch01", scenes, IMGS, lambda src: Path(src).relative_to("assets/long/t"), cutter, ratio)


def test_depth_ratio_and_determinism():
    a = [photo(i, "abcdefgh"[i % 8]) for i in range(100)]
    b = [photo(i, "abcdefgh"[i % 8]) for i in range(100)]
    sa = run_plan(a, fake_cut())
    sb = run_plan(b, fake_cut())
    assert a == b and sa == sb                                   # tất định
    assert sa["done"] == 15 and 10 <= sa["done"] <= 20
    assert 0 < sa["rack"] < sa["done"]                           # rack focus chỉ một phần cảnh 2.5D
    assert all(s["depth"]["cut"].startswith("assets/long/t/depth/") for s in a if "depth" in s)


def test_skip_when_mask_bad_and_backfill():
    sc = [photo(i, "abcdefgh"[i % 8]) for i in range(100)]
    stats = run_plan(sc, fake_cut({"a", "b"}))                   # chỉ ảnh a, b tách tốt
    assert stats["skipped"] > 0 and stats["done"] <= 15
    assert all(s["img"] in "ab" for s in sc if "depth" in s)
    none = [photo(i) for i in range(20)]
    stats = run_plan(none, fake_cut(set()))
    assert stats["done"] == 0 and not any("depth" in s for s in none)
    assert stats["skipped"] <= 2 * stats["quota"] + 2            # không thử vô hạn (tốn CPU)


def test_candidates_exclude_unsuitable():
    sc = [photo(0, frame=True), photo(1, depth=False), photo(2, zoom={"x": .5, "y": .5, "at": 1}), photo(3, circles=[{}]), photo(4),
          {"type": "kinetic", "t0": 0, "t1": 1}]
    imgs = dict(IMGS, a={"src": "x", "w": 800, "h": 1000})
    assert cinematic_v3.depth_candidates(sc, IMGS) == [4]
    assert cinematic_v3.depth_candidates([photo(0, "a")], imgs) == []   # ảnh dọc đã vào khung giấy, không 2.5D


def test_mask_thresholds(tmp_path):
    assert not cinematic_v3.mask_ok(0.01) and not cinematic_v3.mask_ok(0.9) and cinematic_v3.mask_ok(0.2, 0.6)
    assert not cinematic_v3.mask_ok(0.2, 0.1)
    src = tmp_path / "s.jpg"
    Image.new("RGB", (100, 100), "gray").save(src)

    def runner(frac):
        def run(s, dst):
            im = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
            side = int(100 * frac ** .5)
            im.paste((255, 0, 0, 255), (10, 10, 10 + side, 10 + side))
            im.save(dst)
            return True
        return run
    assert cinematic_v3.cutout(src, tmp_path / "c", runner(0.3)) is not None
    src2 = tmp_path / "t.jpg"
    Image.new("RGB", (100, 100), "white").save(src2)
    assert cinematic_v3.cutout(src2, tmp_path / "c", runner(0.005)) is None          # mask quá nhỏ
    src3 = tmp_path / "u.jpg"
    Image.new("RGB", (100, 100), "black").save(src3)
    assert cinematic_v3.cutout(src3, tmp_path / "c", runner(0.95)) is None           # mask quá lớn
    assert cinematic_v3.cutout(src3, tmp_path / "c", lambda *_: pytest.fail("phải dùng cache")) is None   # kết quả hỏng cũng được nhớ
    assert cinematic_v3.cutout(src, tmp_path / "c", lambda *_: pytest.fail("phải dùng cache")) is not None


def test_letterbox_only_for_reenactment():
    assert cinematic_v3.is_reenactment({"type": "photo", "illus": "PHỎNG DỰNG"})
    assert not cinematic_v3.is_reenactment({"type": "photo"})
    assert not cinematic_v3.is_reenactment({"type": "photo", "illus": "ẢNH MINH HỌA"})
    assert not cinematic_v3.is_reenactment({"type": "kinetic", "illus": "PHỎNG DỰNG"})
    assert cinematic_v3.is_reenactment({"type": "photo", "letterbox": True})
    assert not cinematic_v3.is_reenactment({"type": "photo", "illus": "PHỎNG DỰNG", "letterbox": False})
    assert cinematic_v3.LETTERBOX_BAR == 138


def test_chapter_card_gets_cutout():
    sc = [{"type": "chapter", "bg": "a", "t0": 0, "t1": 5}, {"type": "chapter", "vid": "v1", "bg": "b", "t0": 5, "t1": 9}]
    n = cinematic_v3.plan_chapter_card("t", sc, IMGS, lambda s: Path(s), fake_cut())
    assert n == 1 and sc[0]["depth"]["chapter"] and "depth" not in sc[1]


def test_general_model_fallback(tmp_path):
    src = tmp_path / "s.jpg"
    Image.new("RGB", (100, 100), "gray").save(src)

    def run(frac):
        def f(s, dst):
            im = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
            side = int(100 * frac ** .5)
            im.paste((255, 0, 0, 255), (10, 10, 10 + side, 10 + side))
            im.save(dst)
            return True
        return f
    got = cinematic_v3.cutout(src, tmp_path / "c", run(0.001), fallback=run(0.3))   # model người mask nhỏ -> dùng model vật thể
    assert got is not None
    assert json.loads(next((tmp_path / "c").glob("*.json")).read_text())["model"] == "general"
    src2 = tmp_path / "t.jpg"
    Image.new("RGB", (100, 100), "white").save(src2)
    assert cinematic_v3.cutout(src2, tmp_path / "c", run(0.001), fallback=run(0.002)) is None   # cả hai hỏng thì bỏ


# ---------------- P5-P9 (#674) ----------------
def candles(t0=0.0, t1=10.0, **kw):
    return {"type": "candles", "t0": t0, "t1": t1, "bars": [[f"2026-01-{i:02d}", 1, 2, 0, 1, 5] for i in range(1, 81)], **kw}


def test_chartcam_channels_and_windows():
    sc = [candles(), {"type": "race", "t0": 10, "t1": 20}, candles(0, 2.0), candles(0, 10, chartcam=False)]
    assert cinematic_v3.plan_chartcam(sc, "CL") == 0 and "chartcam" not in sc[0]
    assert cinematic_v3.plan_chartcam(sc, "CK") == 2                      # candles + race; cảnh 2 s thiếu thời gian vẽ; chartcam:false tắt
    cc = sc[0]["chartcam"]
    assert cc["a0"] == 0.3 and cc["a1"] == pytest.approx(3.1, abs=0.01) and cc["zoom"] == cinematic_v3.CHARTCAM_ZOOM
    assert "chartcam" not in sc[2] and sc[3]["chartcam"] is False
    forced = [{"type": "race", "t0": 0, "t1": 12, "chartcam": True}]
    assert cinematic_v3.plan_chartcam(forced, "CL") == 1                  # true ép bật ở kênh khác
    again = [{"type": "race", "t0": 0, "t1": 12, "drawAt": 1, "until": 6}]
    assert cinematic_v3.plan_chartcam(again, "MIM") == 1 and again[0]["chartcam"]["a1"] == 6.0
    assert cinematic_v3.plan_chartcam([{"type": "race", "t0": 0, "t1": 12, "drawAt": [3, "x"]}], "CK") == 0   # mốc chưa ra giây


def test_cardfill_picks_blur_image_or_desk():
    sc = [photo(0, "a"), {"type": "ledger", "t0": 6, "t1": 12, "rows": []}, {"type": "source", "t0": 12, "t1": 18},
          {"type": "ledger", "t0": 18, "t1": 20, "bg": "b"}, {"type": "ledger", "t0": 20, "t1": 22, "cardfill": False}]
    far = [{"type": "ledger", "t0": 0, "t1": 5}]
    stats = cinematic_v3.plan_cardfill(sc, IMGS)
    assert sc[1]["cardfill"] == {"target": 0.6, "img": "a"} and sc[2]["cardfill"]["img"] == "a"
    assert "img" not in sc[3]["cardfill"] and sc[4]["cardfill"] is False
    assert stats == {"photo": 2, "desk": 0, "keep": 1}
    assert cinematic_v3.plan_cardfill(far, IMGS)["desk"] == 1 and "img" not in far[0]["cardfill"]


def test_hires_cap_and_report():
    imgs = {"lo": {"src": "x", "w": 1920, "h": 1080}, "hi": {"src": "y", "w": 3200, "h": 1800}}
    sc = [photo(0, "lo"), photo(1, "hi"), photo(2, "lo", cam="push_in"), photo(3, "lo", zmax=0.12), photo(4, "lo", layout="tilt")]
    assert cinematic_v3.cap_lowres_zoom(sc, imgs) == 1 and sc[0]["zmax"] == cinematic_v3.LOWRES_ZMAX
    assert "zmax" not in sc[1] and "zmax" not in sc[2] and sc[3]["zmax"] == 0.12 and "zmax" not in sc[4]
    assert cinematic_v3.lowres_camera(sc, imgs) == [("lo", 1920)]          # chỉ cảnh có cam preset mà ảnh < 2560


def test_apply_reports_new_features_and_respects_flags():
    sc = [photo(0, "a"), {"type": "ledger", "t0": 6, "t1": 12}, candles(12, 24)]
    run = cinematic_v3.apply("t", "ch01", sc, IMGS, lambda src: Path(src).relative_to("assets/long/t"), fake_cut(set()), channel="CK")
    st = run["stats"]
    assert st["chartcam"] == 1 and st["cardfill"]["photo"] == 1 and st["desk"] == 0 and "lowres_capped" in st
    sc2 = [photo(0, "a"), {"type": "ledger", "t0": 6, "t1": 12}, candles(12, 24)]
    run2 = cinematic_v3.apply("t", "ch01", sc2, IMGS, lambda src: Path(src).relative_to("assets/long/t"), fake_cut(set()), channel="CK", features=())
    assert "chartcam" not in run2["stats"] and "chartcam" not in sc2[2] and "cardfill" not in sc2[1]


def test_p5_p6_js_and_pre_js_static():
    js = (ENGINE / "cine_v3.js").read_text(encoding="utf-8")
    pre = (ENGINE / "cine_v3_pre.js").read_text(encoding="utf-8")
    for src in (js, pre):
        assert not re.search(r"Math\.random|Date\.now|fetch\(|setTimeout|requestAnimationFrame", src)
    assert "chartcam" in js and "cardfill" in js and "transformOrigin" in js
    assert "window.chartScenes" in pre and "B.desk" in pre and "marker" in pre and "cursor" in pre
    v3 = build_long.html_for(cv3=True)
    assert v3.index("cine_v3_pre.js") < v3.index("casewide.js") < v3.index("cine_v3.js")
    assert v3.index("chart.js") < v3.index("cine_v3_pre.js")             # bọc chartScenes SAU khi chart.js đã định nghĩa
    assert "cine_v3_pre" not in build_long.html_for() and "cine_v3_pre" not in build_long.html_for(styles=True)


def test_desk_scene_contract_and_images_counted():
    from motion.long import floor, scene_params
    desk = {"type": "desk", "t0": 0, "t1": 8, "title": "HỒ SƠ", "items": [{"img": "a", "cap": "Biên bản"}, {"img": "b"}],
            "marks": [{"item": 0, "kind": "marker", "at": 2}, {"item": 1, "kind": "cursor", "at": 3, "text": "chữ ký"}]}
    errors: list = []
    scene_params._validate_types("ch01", 0, desk, errors)
    assert errors == []
    bad = dict(desk, marks=[{"item": 1, "kind": "marker", "at": 2}, {"item": 5, "kind": "circle", "at": 1}, {"item": 0, "kind": "zap", "at": 1}])
    errors = []
    scene_params._validate_types("ch01", 0, bad, errors)
    assert len(errors) == 3
    assert floor._imgs(desk) == ["a", "b"]
    assert list(build_long._scene_image_keys(desk))[-2:] == ["a", "b"]
    assert "desk" in build_long.FRAME_TYPES
    assert "desk" in scene_params.SCENE_KEYS and "cardfill" in scene_params.SCENE_KEYS["ledger"]


def test_cine_ab_summary():
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import cine_ab
    case = {"cv3": {}, "scenes": [{"type": "photo", "depth": {}}, {"type": "ledger", "cardfill": {}}, {"type": "desk"}, {"type": "photo", "lb": True}]}
    s = cine_ab.summarize(case)
    assert s["scenes"] == 4 and s["types"]["photo"] == 2 and s["features"] == {"depth": 1, "lb": 1, "chartcam": 0, "cardfill": 1, "desk": 1}
