"""#532: bố cục ảnh theo tỉ lệ + cổng vùng mặt; không cần trình duyệt."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "motion"), str(ROOT)]
import photo_layout as PL  # noqa: E402
import scene_params as SP  # noqa: E402


def meta(w, h, **kw):
    return {"w": w, "h": h, **kw}


def photo(img="a", **kw):
    return {"type": "photo", "t0": 0.0, "t1": 6.0, "img": img, **kw}


def test_ratio_classes():
    assert [PL.ratio_class(*wh) for wh in ((3240, 1080), (1920, 1080), (1600, 1200), (1000, 1000), (800, 1200), (1080, 1920))] == \
        ["superwide", "landscape", "classic", "square", "portrait", "portrait"]


def test_choose_table():
    assert PL.choose(meta(1920, 1080), photo()) == {"layout": "cover"}
    assert PL.choose(meta(1000, 1000), photo())["layout"] == "framed"
    assert PL.choose(meta(800, 1200), photo())["layout"] == "tilt"
    c = PL.choose(meta(3240, 1080), photo(focus=[0.8, 0.5]))
    assert c["layout"] == "wide" and c["glide"][0] > c["glide"][1] - 1e-6 + 0 or c["glide"][0] != c["glide"][1]
    assert PL.choose(meta(1600, 1200), photo())["zmax"] == 0.06


def test_explicit_layout_and_legacy_frame_win():
    assert PL.choose(meta(800, 1200), photo(layout="cover"))["layout"] == "cover"
    assert PL.choose(meta(1920, 1080), photo(frame=True))["layout"] == "framed"
    assert PL.choose(meta(800, 1200), photo(frame=False))["layout"] == "cover"


def test_classic_falls_back_to_frame_when_crop_would_cut_the_face():
    # 4:3 ảnh với mặt sát đỉnh: cover 16:9 cắt mất 25% chiều cao (phần trên) -> khung
    face_top = [0.4, 0.0, 0.6, 0.2]
    assert PL.choose(meta(1600, 1200), photo(focus=[0.5, 0.8]), face_top)["layout"] == "framed"
    face_mid = [0.4, 0.35, 0.6, 0.55]
    assert PL.choose(meta(1600, 1200), photo(focus=[0.5, 0.45]), face_mid)["layout"] == "cover"


def test_tilt_range_keeps_face_in_window_at_both_ends():
    m = meta(800, 1200)       # cửa sổ 620x760, ảnh cao 930 -> vis ~0.817
    face = [0.35, 0.08, 0.65, 0.3]
    t = PL.tilt_range(m, face)
    assert t[1] == 0.0 and 0.0 <= t[0] <= 1.0
    sc = photo(layout="tilt", tilt=t)
    assert PL._visible_ok(face, m, sc)
    bad = photo(layout="tilt", tilt=[1.0, 0.0])      # trượt từ chân: đầu cảnh mất mặt
    assert not PL._visible_ok(face, m, bad)
    assert PL.tilt_range(m, None) == [0.4, 0.0]


def test_check_flags_face_cut_by_focus_zoom_and_cam():
    m = meta(1920, 1080, face_box=[0.45, 0.05, 0.55, 0.2])
    ok, _ = PL.check("ch00", [photo(focus=[0.5, 0.15])], {"a": m})
    assert ok == []
    cut, _ = PL.check("ch00", [photo(focus=[0.5, 0.15], zoom={"x": 0.5, "y": 0.9, "z": 2.0, "at": 3})], {"a": m})
    assert cut and "mặt" in cut[0]
    cam, _ = PL.check("ch00", [photo(focus=[0.5, 0.9], cam="push_in")], {"a": m})
    assert cam      # tiêu điểm thấp: cover 16:9 trên ảnh 16:9 vẫn đủ mặt nhưng zoom về chân làm rơi đầu


def test_framed_is_always_safe_unless_cam_zooms_into_edge():
    face = [0.4, 0.0, 0.6, 0.12]
    m = meta(800, 1200, face_box=face)
    assert PL.check("c", [photo(layout="framed")], {"a": m})[0] == []
    assert PL.check("c", [photo(layout="framed", cam="push_in")], {"a": m})[0]


def test_low_resolution_upscale_warning():
    _, warn = PL.check("c", [photo()], {"a": meta(640, 360)})
    assert warn and "640x360" in warn[0]
    assert PL.check("c", [photo()], {"a": meta(1920, 1080)}) == ([], [])


def test_apply_is_a_noop_without_auto_or_layout():
    sc = photo()
    scenes = [sc, {"type": "pano", "img": "a"}]
    before = [dict(x) for x in scenes]
    PL.apply("c", scenes, {"a": meta(800, 1200)}, {})
    assert scenes == before                     # mặc định: cảnh không đổi một khoá nào
    PL.apply("c", scenes, {"a": meta(800, 1200)}, {"photo_layout": "auto"})
    assert scenes[0]["layout"] == "tilt" and len(scenes[0]["tilt"]) == 2 and "layout" not in scenes[1]


def test_apply_is_deterministic():
    imgs = {"a": meta(800, 1200, face_box=[0.35, 0.08, 0.65, 0.3])}
    runs = []
    for _ in range(2):
        scenes = [photo()]
        PL.apply("c", scenes, imgs, {"photo_layout": "auto"})
        runs.append(scenes)
    assert runs[0] == runs[1]


def test_scene_params_accepts_and_validates_layout_keys():
    def errs(**kw):
        return SP.validate_topic([("ch00", [photo(**kw)])], {"a": "File:a.jpg"}, "noir")["errors"]
    assert errs(layout="tilt", tilt=[0.4, 0.0]) == []
    assert errs(layout="wide", glide=[-300, -100], zmax=0.06) == []
    assert errs(layout="spiral") and errs(tilt=[2, 0], layout="tilt") and errs(zmax=0.9)


def test_wide_glide_speed_cap_and_direction():
    m = meta(3240, 1080)
    g0, g1 = PL.wide_glide(m, photo(focus=[0.2, 0.5]))
    assert g0 > g1 or g0 == g1
    assert abs(g0 - g1) <= PL.WIDE_SPEED * 6.3 + 1
    left, right = PL.wide_glide(m, photo(focus=[0.8, 0.5]))
    assert left >= PL.W - 3240 and right >= PL.W - 3240


def test_ensure_face_box_caches_in_sidecar(tmp_path, monkeypatch):
    img = tmp_path / "x.jpg"
    img.write_bytes(b"x")
    calls = []
    monkeypatch.setattr(PL, "detect_faces", lambda p: calls.append(p) or [0.1, 0.1, 0.2, 0.2])
    assert PL.ensure_face_box(img) == [0.1, 0.1, 0.2, 0.2]
    assert PL.ensure_face_box(img) == [0.1, 0.1, 0.2, 0.2] and len(calls) == 1
    (tmp_path / "y.json").write_text('{"license": "PD"}', encoding="utf-8")
    monkeypatch.setattr(PL, "detect_faces", lambda p: None)
    assert PL.ensure_face_box(tmp_path / "y.jpg") is None
    assert '"license": "PD"' in (tmp_path / "y.json").read_text(encoding="utf-8")


def test_detect_faces_missing_or_blank_image(tmp_path):
    from PIL import Image
    p = tmp_path / "blank.jpg"
    Image.new("RGB", (400, 300), (128, 128, 128)).save(p)
    assert PL.detect_faces(p) is None
    assert PL.detect_faces(tmp_path / "nope.jpg") is None
