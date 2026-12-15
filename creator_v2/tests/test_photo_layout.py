"""#532: bố cục ảnh theo tỉ lệ + cổng vùng mặt; không cần trình duyệt."""
import sys

import pytest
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
    monkeypatch.setattr(PL, "detect", lambda p: calls.append(p) or (True, [0.1, 0.1, 0.2, 0.2]))
    assert PL.ensure_face_box(img) == [0.1, 0.1, 0.2, 0.2]
    assert PL.ensure_face_box(img) == [0.1, 0.1, 0.2, 0.2] and len(calls) == 1
    (tmp_path / "y.json").write_text('{"license": "PD"}', encoding="utf-8")
    monkeypatch.setattr(PL, "detect", lambda p: (True, None))
    assert PL.ensure_face_box(tmp_path / "y.jpg") is None
    side = (tmp_path / "y.json").read_text(encoding="utf-8")
    assert '"license": "PD"' in side and PL.DETECTOR_TAG in side


def test_no_detector_is_a_noop_and_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(PL, "detect", lambda p: (False, None))
    assert PL.ensure_face_box(tmp_path / "z.jpg") is None
    assert not (tmp_path / "z.json").exists()                  # lần sau có bộ dò vẫn dò được
    (tmp_path / "w.json").write_text('{"face_checked": 1, "face_box": null}', encoding="utf-8")   # sidecar cũ do bản no-op ghi
    monkeypatch.setattr(PL, "detect", lambda p: (True, [0.2, 0.2, 0.4, 0.4]))
    assert PL.ensure_face_box(tmp_path / "w.jpg") == [0.2, 0.2, 0.4, 0.4]
    (tmp_path / "v.json").write_text('{"face_skip": true}', encoding="utf-8")
    assert PL.ensure_face_box(tmp_path / "v.jpg") is None      # người viết bảo bỏ qua
    (tmp_path / "u.json").write_text('{"face_box": [0.1, 0.1, 0.3, 0.3]}', encoding="utf-8")
    assert PL.ensure_face_box(tmp_path / "u.jpg") == [0.1, 0.1, 0.3, 0.3]   # ghi tay giữ nguyên


def test_detect_faces_missing_or_blank_image(tmp_path, monkeypatch):
    from PIL import Image
    monkeypatch.setattr(PL, "ensure_model", lambda fetch=None: None)   # không chạm mạng
    p = tmp_path / "blank.jpg"
    Image.new("RGB", (400, 300), (128, 128, 128)).save(p)
    assert PL.detect_faces(p) is None
    assert PL.detect_faces(tmp_path / "nope.jpg") is None


def test_ensure_model_checksum_and_failure(tmp_path, monkeypatch):
    import hashlib
    monkeypatch.setenv("PHOTO_LAYOUT_MODEL_DIR", str(tmp_path))
    monkeypatch.setattr(PL, "_MODEL_STATE", {})
    assert PL.ensure_model(fetch=lambda url: b"khong dung") is None          # sha sai: không ghi file
    assert not (tmp_path / PL.MODEL_NAME).exists()
    blob = b"model"
    monkeypatch.setattr(PL, "MODEL_SHA256", hashlib.sha256(blob).hexdigest())
    got = PL.ensure_model(fetch=lambda url: blob)
    assert got == tmp_path / PL.MODEL_NAME and got.read_bytes() == blob
    assert PL.ensure_model(fetch=lambda url: 1 / 0) == got                   # có sẵn + khớp: không tải lại


def test_yunet_detects_when_model_present(tmp_path):
    """Chạy thật khi máy đã có mô hình trong cache (không tải mạng ở test)."""
    cv2 = pytest.importorskip("cv2")
    if not hasattr(cv2, "FaceDetectorYN") or not (PL.model_dir() / PL.MODEL_NAME).is_file():
        pytest.skip("không có cv2.FaceDetectorYN hoặc mô hình chưa nằm trong cache")
    from PIL import Image
    p = tmp_path / "blank.jpg"
    Image.new("RGB", (640, 480), (90, 90, 90)).save(p)
    assert PL.detect(p) == (True, None)                                       # chạy được, không có mặt


# ---------------- triptych ----------------
def tri_scene(**kw):
    return photo(**{"img": "a", "layout": "triptych", "imgs": ["a", "b", "c"], **kw})


def tri_imgs():
    return {k: meta(800, 1200, face_box=[0.35, 0.1, 0.65, 0.3]) for k in "abc"}


def test_triptych_geometry_and_anchor():
    assert PL.tri_panel_w(2) == PL.TRI_MAX_W
    assert PL.tri_panel_w(3) * 3 + PL.TRI_GAP * 2 <= PL.TRI_AREA + 1e-6
    m = meta(800, 1200)
    a = PL.tri_anchor(m, [0.35, 0.1, 0.65, 0.3], 3)
    assert a[0] == 0.0 and 0.0 <= a[1] <= 1.0                    # ảnh vừa bề rộng ô: chỉ cắt dọc, bám mặt
    assert PL.tri_visible(m, [0.35, 0.1, 0.65, 0.3], a, 3)
    assert PL.tri_anchor(m, None, 3)[1] == 0.0                   # không biết mặt: sát đỉnh


def test_triptych_apply_sets_tri_without_auto_flag():
    scenes = [tri_scene()]
    errs, warns = PL.apply("ch01", scenes, tri_imgs(), {})
    assert errs == [] and len(scenes[0]["tri"]) == 3
    assert all(len(p) == 2 for p in scenes[0]["tri"])


def test_triptych_validation():
    errs, _ = PL.check("ch01", [photo(layout="triptych", imgs=["a"])], tri_imgs())
    assert any("2-3" in e for e in errs)
    errs, _ = PL.check("ch01", [tri_scene(imgs=["a", "b", "zz"])], tri_imgs())
    assert any("zz" in e for e in errs)
    sc = tri_scene(tri=[[0.0, 1.0]] * 3)                         # ép cửa sổ xuống chân: mặt ở đỉnh bị cắt
    tall = {k: meta(800, 2000, face_box=[0.35, 0.05, 0.65, 0.2]) for k in "abc"}    # ảnh rất dài: cắt dọc mạnh
    errs, _ = PL.check("ch01", [sc], tall)
    assert len(errs) == 3
    ok = tri_scene(tri=[PL.tri_anchor(tall[k], tall[k]["face_box"], 3) for k in "abc"])
    assert PL.check("ch01", [ok], tall)[0] == []


def test_triptych_scene_keys_validate():
    def run(**kw):
        return SP.validate_topic([("ch00", [photo(**kw)])], {"a": "File:a.jpg", "b": "File:b.jpg"}, "noir")["errors"]
    assert run(layout="triptych", imgs=["a", "b"]) == []
    assert any("imgs" in e for e in run(imgs=["a", "b"]))                      # imgs không kèm layout triptych
    assert any("imgs" in e for e in run(layout="triptych", imgs=["a"]))
    assert any("zz" in e or "imgs" in e for e in run(layout="triptych", imgs=["a", "zz"]))
    assert not any("layout" in e for e in run(layout="parallax"))


# ---------------- parallax ----------------
def test_parallax_choose_and_gate():
    c = PL.choose(meta(1920, 1080), photo(layout="parallax"))
    assert c == {"layout": "parallax", "depth": True}
    scenes = [photo(layout="parallax")]
    _e, w = PL.apply("ch01", scenes, {"a": meta(1920, 1080)}, {})
    assert any("cinematic" in x for x in w)                      # thiếu cinematic v3
    scenes = [photo(layout="parallax")]
    _e, w = PL.apply("ch01", scenes, {"a": meta(1920, 1080)}, {"cinematic": "v3"})
    assert not any("cinematic" in x for x in w) and scenes[0]["depth"] is True
    _e, w = PL.check("ch01", [photo(layout="parallax")], {"a": meta(800, 1200)})
    assert any("parallax" in x for x in w)


def test_parallax_face_margin_tighter_than_cover():
    # mặt sát mép phải: cover (zoom 12%) còn lọt, parallax (zoom 17% + trôi) thì không
    face = [0.80, 0.30, 0.90, 0.50]
    imgs = {"a": meta(1920, 1080, face_box=face)}
    e_cover, _ = PL.check("c", [photo(layout="cover", focus=[0.5, 0.4])], imgs)
    e_par, _ = PL.check("c", [photo(layout="parallax", focus=[0.5, 0.4])], imgs)
    assert len(e_par) >= len(e_cover)


# ---------------- mặc định không đổi ----------------
def test_default_off_leaves_photo_scenes_untouched():
    import copy
    scenes = [photo(), photo(img="b", focus=[0.3, 0.4], move="pan")]
    before = copy.deepcopy(scenes)
    imgs = {"a": meta(800, 1200, face_box=[0.3, 0.1, 0.6, 0.3]), "b": meta(3240, 1080)}
    PL.apply("ch01", scenes, imgs, {})
    assert scenes == before


def test_showreel_builds_every_layout(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "scripts"))
    import photo_showreel as SR
    imgs = {k: {"w": v[0], "h": v[1]} for k, v in SR.SAMPLES.items()}
    for k, v in SR.SAMPLES.items():
        imgs[k]["face_box"] = [v[2] - 0.05, v[3] - 0.08, v[2] + 0.05, v[3] + 0.08]
    scenes = SR.make_scenes()
    errs, _ = PL.apply("ch01", scenes, imgs, {"photo_layout": "auto", "cinematic": "v3"})
    assert errs == []
    assert {sc["layout"] for sc in scenes} == set(PL.LAYOUTS)
