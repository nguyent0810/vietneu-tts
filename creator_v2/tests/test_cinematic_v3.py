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
