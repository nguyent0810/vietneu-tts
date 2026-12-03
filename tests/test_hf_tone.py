"""hf_tone (thiết kế 04/12 §4.1, §5.2, test 1–9): hàm màu LAB thuần numpy, file dẫn xuất tất định, LUT 3D cho clip, bằng chứng."""
import builtins
import os
from pathlib import Path
import hashlib
import math
import shutil

import numpy as np
import pytest
from PIL import Image

import hf_evidence
import hf_tone as T
from hf_evidence import Credit

FFMPEG = shutil.which("ffmpeg")


def _img(path, rgb, size=(480, 270), noise=0.0, seed=1):
    a = np.zeros((size[1], size[0], 3), np.float32) + np.asarray(rgb, np.float32)
    if noise:
        a += np.random.default_rng(seed).normal(0, noise, a.shape)
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(path, quality=95)
    return path


def test_lab_khu_hoi_4096_mau():
    """Test 1: rgb_to_lab / lab_to_rgb khứ hồi trên 4096 màu: sai ≤ 1/255."""
    g = np.arange(16) * 17
    rgb = np.stack(np.meshgrid(g, g, g, indexing="ij"), -1).reshape(-1, 3).astype(np.uint8)
    back = T.lab_to_rgb(T.rgb_to_lab(rgb))
    assert np.abs(back - rgb).max() <= 1.0
    lab = T.rgb_to_lab(np.array([[255, 255, 255], [0, 0, 0]], np.uint8))
    assert abs(lab[0, 0] - 100) < .05 and abs(lab[1, 0]) < .05


def test_anh_dung_tham_chieu_gan_nhu_khong_doi():
    """Test 2: ảnh đã đúng tham chiếu -> shift ≈ 0, scale ≈ 1; kết quả lệch gốc ≤ 3 × sigma hạt."""
    prof = T.profile("fs.1")
    st = {"mean": prof["ref"]["mean"], "std": prof["ref"]["std"], "chroma_mean": 12.0, "chroma_p95": 25.0, "sharp": 300}
    p = T.params(st, prof, "std", "local")
    assert max(abs(x) for x in p["shift"]) < 1e-6 and max(abs(x - 1) for x in p["scale"]) < 1e-6
    rgb = (np.random.default_rng(3).random((64, 64, 3)) * 255).astype(np.uint8)
    out = T._grain(T.apply_array(rgb, p), p["grain"], 7)
    assert np.abs(out.astype(int) - rgb.astype(int)).max() <= 3 * p["grain"] + 2


def test_anh_lanh_sang_keo_50_phan_tram_va_kep():
    """Test 3: ảnh lệch vừa: mean a/b tiến đúng 50 % về tham chiếu (chưa chạm kẹp); ảnh lệch xa: chạm kẹp ±6."""
    prof = T.profile("fs.1")
    ref = prof["ref"]["mean"]
    near = {"mean": [30.0, 1.0, 2.0], "std": [20.0, 5.0, 8.0], "chroma_mean": 9.0, "chroma_p95": 20.0, "sharp": 100}
    p = T.params(near, prof, "std", "pexels")
    assert p["shift"][1] == pytest.approx(.5 * (ref[1] - 1.0), abs=1e-3)
    assert p["shift"][2] == pytest.approx(.5 * (ref[2] - 2.0), abs=1e-3)
    assert p["shift"][0] == pytest.approx(.3 * (ref[0] - 30.0), abs=1e-3)
    far = {"mean": [70.0, -12.0, -25.0], "std": [20.0, 5.0, 8.0], "chroma_mean": 30.0, "chroma_p95": 40.0, "sharp": 100}
    q = T.params(far, prof, "std", "pexels")
    assert q["shift"] == [-6.0, 6.0, 6.0]
    # đo thật trên ảnh: mean a/b sau ≈ mean trước + shift (±0,5)
    rgb = np.zeros((32, 32, 3), np.uint8) + np.array([150, 160, 175], np.uint8)   # xanh lạnh, sáng
    st = T._stats(rgb)
    st["sharp"] = 100
    pp = T.params(st, prof, "std", "pexels")
    after = T._stats(T.apply_array(rgb, pp))
    for c in (1, 2):
        assert after["mean"][c] == pytest.approx(st["mean"][c] + pp["shift"][c], abs=.5)


def test_tat_dinh_qua_lan_xoa_cache(tmp_path):
    """Test 4: hai lần ensure (xoá cache giữa chừng) cho cùng sha256; trúng cache thì không tính lại."""
    src = _img(tmp_path / "a.jpg", (180, 140, 90), noise=12)
    out1 = T.ensure(src, "fs.1")
    sha1 = hashlib.sha256(out1.read_bytes()).hexdigest()
    assert out1.parent.parent == T.CACHE / "fs.1" and out1.name.endswith("_std.jpg")
    shutil.rmtree(T.CACHE)
    T._MEASURE.clear()
    out2 = T.ensure(src, "fs.1")
    assert hashlib.sha256(out2.read_bytes()).hexdigest() == sha1
    meta = T._read_meta(out2)
    assert meta["src_sha256"] == hashlib.sha256(src.read_bytes()).hexdigest() and meta["stats_after"]["mean"]
    assert T.ensure(src, "fs.1") == out2


def test_xam_la_mono_sepia_memory(tmp_path):
    """Test 5: ảnh xám -> mono; sepia cho b > 0 ở vùng trung tính, điểm đen/trắng lệch < 2; memory chroma nhỏ hơn sepia."""
    grad = np.tile(np.linspace(0, 255, 256, dtype=np.float32)[None, :, None], (32, 1, 3)).astype(np.uint8)
    p0 = tmp_path / "g.png"
    Image.fromarray(grad).save(p0)
    st = T.measure(p0)
    assert st["mono"] is True
    prof = T.profile("bud.1")
    sep = T.params(st, prof, "sepia", "museum")
    mem = T.params(st, prof, "memory", "museum")
    a_sep, a_mem = T.apply_array(grad, sep), T.apply_array(grad, mem)
    lab_sep, lab_mem = T.rgb_to_lab(a_sep), T.rgb_to_lab(a_mem)
    mid = slice(110, 150)
    assert lab_sep[:, mid, 2].mean() > 3
    # đen và trắng sạch (không tính phần dịch L)
    nos = {**sep, "shift": [0.0, 0.0, 0.0]}
    out = T.apply_array(grad, nos)
    assert np.abs(out[:, 0].astype(int) - grad[:, 0]).max() < 2 and np.abs(out[:, -1].astype(int) - grad[:, -1]).max() < 2
    chroma = lambda lab: float(np.hypot(lab[..., 1], lab[..., 2]).mean())  # noqa: E731
    assert chroma(lab_mem) < chroma(lab_sep)
    assert mem["grain"] > sep["grain"]


def test_gentle_vang_dong_bat_bien():
    """Test 6 (§4.3): ảnh vàng đồng (L 55, a 8, b 45) qua bud.1 gentle: góc sắc độ lệch < 6°, chroma giảm < 10 %."""
    lab = np.array([[[55.0, 8.0, 45.0]]], np.float32)
    rgb = np.clip(np.rint(T.lab_to_rgb(lab)), 0, 255).astype(np.uint8)
    st = T._stats(np.tile(rgb, (8, 8, 1)))
    st.update(sharp=300, mono=False)
    p = T.params(st, T.profile("bud.1"), "gentle", "museum")
    assert p["soften"] == 0 and max(abs(x) for x in p["shift"]) <= 3.0 and all(.95 <= s <= 1.05 for s in p["scale"])
    a, b = T.rgb_to_lab(rgb)[0, 0, 1:], T.rgb_to_lab(T.apply_array(rgb, p))[0, 0, 1:]
    hue = lambda v: math.degrees(math.atan2(v[1], v[0]))  # noqa: E731
    assert abs(hue(a) - hue(b)) < 6
    assert math.hypot(*b) > .9 * math.hypot(*a)


def test_gentle_khong_bao_gio_don_sac_tru_tuong_den_trang():
    prof = T.profile("bud.1")
    color = {"mean": [40.0, 10.0, 30.0], "std": [15.0, 5.0, 8.0], "chroma_mean": 30.0, "chroma_p95": 40.0, "sharp": 100,
             "mono": False}
    assert T.params(color, prof, "gentle", "museum")["tint"] is None
    bw = {**color, "mean": [40.0, 0.5, 1.0], "chroma_mean": 1.0, "chroma_p95": 2.0, "mono": True}
    t = T.params(bw, prof, "gentle", "museum")["tint"]
    assert t and t[2] == pytest.approx(prof["sepia"]["amount"] * .5)   # tượng đen trắng: nửa sepia


def test_clip_lut3d_va_seed(tmp_path, monkeypatch):
    """Test 7: lệnh ffmpeg có lut3d= và all_seed=; .cube có 33³ dòng; dòng (0.5, 0.5, 0.5) khớp apply_array trong 1/255."""
    seen = []

    def fake(cmd):
        seen.append(cmd)
        open(cmd[-1], "wb").write(b"mp4")
        return 0
    monkeypatch.setattr(T, "RUN_FFMPEG", fake)
    clip = tmp_path / "c.mp4"
    clip.write_bytes(b"fake clip bytes")
    out = T.ensure(clip, "fs.1", source="pexels")
    assert out is not None and out.suffix == ".mp4" and out.read_bytes() == b"mp4"
    vf = seen[0][seen[0].index("-vf") + 1]
    assert vf.startswith("lut3d=file=") and "all_seed=" in vf and "noise=c0s=5" in vf
    cube = out.with_suffix(".cube")
    rows = [r for r in cube.read_text().splitlines() if r and r[0].isdigit()]
    assert len(rows) == 33 ** 3
    p = T._read_meta(out)["params"]
    k = 16 + 16 * 33 + 16 * 33 * 33
    got = np.array([float(x) for x in rows[k].split()]) * 255
    want = T.apply_array(np.array([[128, 128, 128]], np.uint8), p)[0].astype(float)
    assert np.abs(got - T._apply_float(np.array([[127.5, 127.5, 127.5]], np.float32), p)[0]).max() <= 1.0
    assert np.abs(got - want).max() <= 2.0


@pytest.mark.skipif(not FFMPEG, reason="cần ffmpeg thật")
def test_clip_ffmpeg_that(tmp_path, monkeypatch):
    import subprocess
    monkeypatch.setattr(T, "RUN_FFMPEG", None)
    monkeypatch.setattr(T, "FRAMES", None)
    clip = tmp_path / "c.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x8090b0:s=320x180:d=1", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", str(clip)], check=True)
    out = T.ensure(clip, "fs.1", source="pexels")
    assert out is not None and out.stat().st_size > 1000
    st = T._read_meta(out)["stats_after"]
    assert st and st["mean"][2] > T._read_meta(out)["stats_before"]["mean"][2]   # kéo về ấm


def test_file_hong_va_thieu_numpy_tra_none(tmp_path, monkeypatch):
    """Test 8: file hỏng / thiếu numpy -> None, không ném."""
    bad = tmp_path / "bad.jpg"
    bad.write_bytes(b"not an image")
    assert T.ensure(bad, "fs.1") is None
    assert T.ensure(tmp_path / "khong_co.jpg", "fs.1") is None
    assert T.ensure(_img(tmp_path / "ok.jpg", (100, 100, 100)), "khong_co_id") is None
    real = builtins.__import__

    def no_numpy(name, *a, **k):
        if name == "numpy":
            raise ImportError("không có numpy")
        return real(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", no_numpy)
    T._MEASURE.clear()
    assert T.ensure(_img(tmp_path / "ok2.jpg", (100, 120, 140)), "fs.1") is None


def test_with_edit_mo_ta_by_sa_va_chong_phong_to(tmp_path):
    """Test 9: BY-SA -> mô tả có "đã chỉnh màu"; Credit không evidence -> y nguyên; chồng với phóng to -> cả hai, đúng thứ tự."""
    src = _img(tmp_path / "m.jpg", (200, 180, 150), noise=8)
    out = T.ensure(src, "fs.1", source="commons")
    ev = {"source": "commons", "asset_id": "commons:File:X.jpg", "page_url": "https://commons.wikimedia.org/wiki/File:X.jpg",
          "title": "X", "author": "Y", "licence": {"name": "CC BY-SA 4.0", "url": "https://creativecommons.org/licenses/by-sa/4.0/",
                                                     "family": "by-sa"},
          "modifications": [hf_evidence.UPSCALE_EDIT], "edits": [hf_evidence.UPSCALE_EDIT], "file": {}}
    c = T.with_edit(Credit("X — Y, CC BY-SA 4.0", ev), out)
    assert c.evidence["modifications"][:3] == [hf_evidence.UPSCALE_EDIT, "color", "grain"]
    assert c.evidence["edits"] == [hf_evidence.UPSCALE_EDIT, "tone:fs.1:std"]
    line = hf_evidence.description_lines([c.evidence])[0]
    assert "đã phóng to, chỉnh màu, thêm hạt phim" in line and "phát hành theo CC BY-SA 4.0" in line
    plain = "Ảnh AI"
    assert T.with_edit(plain, out) is plain
    by = {**ev, "licence": {**ev["licence"], "name": "CC BY 4.0", "family": "by"}, "modifications": [], "edits": []}
    assert hf_evidence.description_lines([T.with_edit(Credit("X", by), out).evidence])[0].endswith("— đã chỉnh sửa")


def test_for_render_khong_tone_y_nguyen(tmp_path):
    src = _img(tmp_path / "a.jpg", (100, 100, 100))
    assert T.for_render(src, "c", {"kind": "local"}) == (src, "c")
    assert T.for_render(src, "c", {"kind": "local", "tone": False}) == (src, "c")
    out, _ = T.for_render(src, "c", {"kind": "local", "tone": "bud.1", "tone_mode": "gentle"})
    assert out.name.endswith("_gentle.jpg")


def test_hat_tat_dinh_theo_luoi_1080():
    a = np.full((2160, 64, 3), 128, np.uint8)
    g1, g2 = T._grain(a, 2.5, 42), T._grain(a, 2.5, 42)
    assert (g1 == g2).all() and (g1[0] == g1[1]).all()   # 4K: ô 2×2 -> hai dòng đầu cùng hạt
    assert not (T._grain(a, 2.5, 43) == g1).all()


def test_lam_mem_chi_stock_qua_net():
    prof = T.profile("fs.1")
    st = {"mean": [40.0, 2.0, 4.0], "std": [20.0, 5.0, 8.0], "chroma_mean": 10.0, "chroma_p95": 20.0, "sharp": 3000}
    assert 0 < T.params(st, prof, "std", "pexels")["soften"] <= 1.2
    assert T.params(st, prof, "std", "museum")["soften"] == 0
    assert T.params({**st, "sharp": 900}, prof, "std", "pexels")["soften"] == 0


def test_duong_dan_tuong_doi_va_part_theo_pid(tmp_path, monkeypatch):
    """ffmpeg chạy với cwd = thư mục .cube: nguồn/đích trong lệnh phải tuyệt đối; .part mang pid."""
    seen = []

    def fake(cmd):
        seen.append(cmd)
        open(cmd[-1], "wb").write(b"mp4")
        return 0
    monkeypatch.setattr(T, "RUN_FFMPEG", fake)
    (tmp_path / "c.mp4").write_bytes(b"clip")
    monkeypatch.chdir(tmp_path)
    assert T.ensure(Path("c.mp4"), "fs.1") is not None
    cmd = seen[0]
    assert Path(cmd[cmd.index("-i") + 1]).is_absolute() and Path(cmd[-1]).is_absolute()
    assert f".part{os.getpid()}." in cmd[-1]


def test_cache_theo_nguon(tmp_path):
    """Cùng file, nguồn khác (CLI '' -> pexels) -> tính lại (làm mềm chỉ cho stock); trúng cache chạm cả .cube/.json."""
    a = (np.random.default_rng(5).random((540, 960, 3)) * 255).astype(np.uint8)   # nhiễu: rất nét
    src = tmp_path / "s.jpg"
    Image.fromarray(a).save(src, quality=95)
    out = T.ensure(src, "fs.1")
    assert T._read_meta(out)["params"]["soften"] == 0
    out2 = T.ensure(src, "fs.1", source="pexels")
    m = T._read_meta(out2)
    assert m["source"] == "pexels" and m["params"]["soften"] > 0
    assert "soften" in T.with_edit(Credit("x", {"modifications": []}), out2).evidence["modifications"]


# ---------------- fs.2 / bud.2 (docs/research/2026-12-04-look-strength-research.md "Chốt") ----------------
_COOL = {"mean": [70.0, -12.0, -25.0], "std": [20.0, 5.0, 8.0], "chroma_mean": 30.0, "chroma_p95": 40.0, "sharp": 100,
         "mono": False}


def test_lop_nguon():
    assert [T.source_class(s) for s in ("pexels", "pixabay", "coverr", "museum", "commons", "ext", "openverse", "dpla",
                                         "pdvideo", "local", "")] == ["stock"] * 3 + ["still"] * 5 + ["archival", "ai", "ai"]
    assert T.spec_source({"provider": "pexels", "stock_source": {"provider": "coverr"}}) == "coverr"
    assert T.spec_source({"kind": "museum"}) == "museum" and T.spec_source(None) == ""


def test_fs2_tham_so_theo_lop():
    fs1, fs2, bud2 = T.profile("fs.1"), T.profile("fs.2"), T.profile("bud.2")
    ref = fs2["ref"]["mean"]
    # stock: L 50 % kẹp ±12, màu 50 % kẹp ±6 (fs.2) / 35 % kẹp ±4 (bud.2)
    assert T.params(_COOL, fs2, "std", "pexels")["shift"] == [-12.0, 6.0, 6.0]
    assert T.params(_COOL, bud2, "std", "pixabay")["shift"] == [-12.0, 4.0, 4.0]
    near = {**_COOL, "mean": [35.0, 2.0, 4.0]}
    p = T.params(near, fs2, "std", "coverr")
    assert p["shift"][0] == pytest.approx(.5 * (ref[0] - 35.0), abs=1e-3)
    assert p["shift"][1] == pytest.approx(.5 * (ref[1] - 2.0), abs=1e-3)
    q = T.params(near, bud2, "std", "pexels")
    assert q["shift"][1] == pytest.approx(.35 * (bud2["ref"]["mean"][1] - 2.0), abs=1e-3)
    wide = {**_COOL, "std": [60.0, 30.0, 40.0]}
    assert T.params(wide, fs2, "std", "pexels")["scale"][0] == .8 and T.params(wide, fs1, "std", "pexels")["scale"][0] == .85
    # ảnh màu cộng đồng: L 40 % ±10, màu 35 % kẹp ±3
    assert T.params(_COOL, fs2, "std", "commons")["shift"] == [-10.0, 3.0, 3.0]
    assert T.params(_COOL, bud2, "std", "museum")["shift"] == [-10.0, 3.0, 3.0]
    s = T.params(near, fs2, "std", "commons")   # chưa chạm kẹp: L 40 %, màu 35 %
    assert s["shift"][0] == pytest.approx(.40 * (ref[0] - 35.0), abs=1e-3)
    assert s["shift"][1] == pytest.approx(.35 * (ref[1] - 2.0), abs=1e-3)
    assert s["shift"][2] == pytest.approx(.35 * (ref[2] - 4.0), abs=1e-3)
    # AI, phim tư liệu, ảnh cộng đồng đen trắng: như fs.1
    for src in ("local", "pdvideo", ""):
        assert T.params(_COOL, fs2, "std", src)["shift"] == T.params(_COOL, fs1, "std", src)["shift"] == [-6.0, 6.0, 6.0]
    bw = {**_COOL, "mean": [60.0, 0.5, 1.0], "chroma_mean": 1.0, "chroma_p95": 2.0, "mono": True}
    assert T.params(bw, fs2, "std", "museum") == T.params(bw, fs1, "std", "museum")
    # sepia lẻ như .1; ký ức M3 (fs.2) / M2 (bud.2)
    assert T.params(bw, fs2, "sepia", "pdvideo") == T.params(bw, fs1, "sepia", "pdvideo")
    assert T.params(bw, fs2, "memory", "pdvideo")["tint"][:2] == [6.0, 16.0]
    assert T.params(bw, bud2, "memory", "pdvideo")["tint"][:2] == [3.0, 9.0]
    assert T.params(bw, fs1, "memory", "pdvideo")["tint"][:2] == [1.5, 4.5]


def test_ban_1_dong_bang():
    """fs.1/bud.1 giữ nguyên số (plan đã bật look trỏ id cố định); .2 chỉ khác ở classes, memory, _doc."""
    for a, b in (("fs.1", "fs.2"), ("bud.1", "bud.2")):
        p1, p2 = T.profile(a), T.profile(b)
        assert "classes" not in p1
        assert {k: v for k, v in p2.items() if k not in ("classes", "memory", "_doc")} == {k: v for k, v in p1.items()
                                                                                         if k != "memory"}
        assert {k: v for k, v in p2["memory"].items() if k != "ab"} == {k: v for k, v in p1["memory"].items() if k != "ab"}
    assert T.profile("fs.1")["strength"] == {"L": .30, "ab": .50} and T.profile("fs.1")["clamp"]["shift"] == 6.0


@pytest.mark.parametrize("src", ["museum", "commons", "local", "pexels", "pdvideo"])
def test_gentle_2_giong_het_1_tung_byte(tmp_path, src):
    """An toàn ảnh Phật: gentle của fs.2/bud.2 KHÔNG BAO GIỜ mạnh hơn .1 -> cùng ảnh, cùng byte ra."""
    img = _img(tmp_path / "phat.jpg", (150, 120, 70), noise=14)
    for a, b in (("fs.1", "fs.2"), ("bud.1", "bud.2")):
        o1, o2 = T.ensure(img, a, mode="gentle", source=src), T.ensure(img, b, mode="gentle", source=src)
        assert o1 != o2 and o1.read_bytes() == o2.read_bytes()


# sha256 bản dẫn xuất fs.1/std/pexels của ảnh test dưới đây, tính bằng hf_tone origin/main 8221d79 (#631), Pillow 11.3.0.
FS1_PEXELS_SHA = "c4a02a09e92b9793d87406c9bf60b24351da5df50ae75fa97eda7a9ec8ff6b03"


def test_fs1_tham_so_nhu_truoc():
    """fs.1 (shotlist cũ): tham số hàm màu đúng như #631 (số ghim, không phụ thuộc phiên bản Pillow)."""
    st = {**_COOL, "sharp": 3000}
    assert T.params(st, T.profile("fs.1"), "std", "pexels", seed=7) == {
        "algo": 1, "mode": "std", "shift": [-6.0, 6.0, 6.0], "scale": [1.033, 1.15, 1.15], "mu": [70.0, -12.0, -25.0],
        "tint": None, "soften": 1.1, "grain": 2.5, "clip_grain": 5, "seed": 7}


def test_fs1_byte_nhu_truoc_va_khoa_cache(tmp_path):
    """fs.1: đường dẫn cũ `<sha>_std.jpg` + byte không đổi (sha256 ghim từ #631); fs.2 khoá có lớp, không đụng fs.1."""
    import PIL
    img = _img(tmp_path / "a.jpg", (180, 140, 90), noise=12)
    o1 = T.ensure(img, "fs.1", source="pexels")
    assert o1.name.endswith("_std.jpg") and o1.parent.parent == T.CACHE / "fs.1"
    if PIL.__version__ == "11.3.0":   # mã hoá JPEG phụ thuộc libjpeg của Pillow
        assert hashlib.sha256(o1.read_bytes()).hexdigest() == FS1_PEXELS_SHA
    o2 = T.ensure(img, "fs.2", source="pexels")
    assert o2.name.endswith("_std_stock.jpg") and o2.parent.parent == T.CACHE / "fs.2"
    assert T._read_meta(o2)["class"] == "stock" and o1.read_bytes() != o2.read_bytes()
    o3 = T.ensure(img, "fs.2", source="museum")
    assert o3.name.endswith("_std_still.jpg") and o3 != o2 and o2.is_file()
    assert T.sidecar(img, "fs.2", "std", "pexels")["class"] == "stock" and T.sidecar(img, "fs.2", "std", "local") is None
    assert T.sidecar(img, "fs.1", "std")["tone"] == "fs.1"


def test_vignette_theo_lop():
    assert [T.vignette("fs.2", "std", s) for s in ("local", "pexels", "museum", "pdvideo")] == [.22, .30, .30, .30]
    assert [T.vignette("bud.2", "std", s) for s in ("local", "pexels", "museum", "pdvideo")] == [.22] * 4
    assert [T.vignette("fs.1", "std", s) for s in ("local", "pexels", "museum")] == [.22] * 3
    assert T.vignette("fs.2", "memory", "pdvideo") == .34 and T.vignette("khong_co") == 0.0
    for a, b in (("fs.1", "fs.2"), ("bud.1", "bud.2")):   # gentle (ảnh Phật) + sepia lẻ: .2 y hệt .1, không theo lớp
        for mode in ("gentle", "sepia", "memory"):
            for s in ("museum", "pexels", "local", "pdvideo", "dpla"):
                assert T.vignette(b, mode, s) == T.vignette(a, mode, s)
    assert T.vignette("fs.2", "gentle", "museum") == T.vignette("fs.1", "gentle", "museum") == .22


def test_dpla_la_tu_lieu_nhu_museum():
    """dpla (ảnh tĩnh cộng đồng) cư xử như museum: ảnh đen trắng -> gentle nửa sepia, std lớp archival giữ scale ab."""
    assert "dpla" in T.ARCHIVAL and set(T.STILL_SOURCES) <= set(T.ARCHIVAL)
    bw = {"mean": [40.0, 0.5, 1.0], "std": [15.0, 1.0, 1.5], "chroma_mean": 1.0, "chroma_p95": 2.0, "sharp": 100,
          "mono": True}
    for tone in ("fs.1", "fs.2", "bud.1", "bud.2"):
        prof = T.profile(tone)
        for mode in ("gentle", "std"):
            assert T.params(bw, prof, mode, "dpla") == T.params(bw, prof, mode, "museum")
        assert T.params(bw, prof, "gentle", "dpla")["tint"]
