"""tone_long: opt-in `tone` cho Long MIM/CK/CL (ảnh AI nguyên, ảnh công cộng được chỉnh, cache, ghi công)."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "motion" / "long"))
sys.path.insert(0, str(HERE.parent))
import hf_tone  # noqa: E402
import tone_long  # noqa: E402
import describe  # noqa: E402


@pytest.fixture
def od(tmp_path, monkeypatch):
    monkeypatch.setattr(hf_tone, "CACHE", tmp_path / "cache")
    d = tmp_path / "out"
    (d / "img").mkdir(parents=True)
    rng = np.random.default_rng(1)
    for k, rgb in (("ai01", (40, 30, 20)), ("p1", (120, 150, 190)), ("p2", (100, 100, 100))):
        a = np.clip(np.array(rgb, np.float32) + rng.normal(0, 8, (90, 160, 3)), 0, 255).astype(np.uint8)
        Image.fromarray(a).save(d / "img" / f"{k}.jpg")
        (d / "img" / f"{k}.json").write_text(json.dumps({"file": "x", "license": "CC BY-SA 4.0", "artist": "A"}), encoding="utf-8")
    return d


SPEC = {"tone": True, "look": "amber"}


def test_tat_mac_dinh_duong_dan_khong_doi(tmp_path):
    assert not tone_long.enabled({}) and not tone_long.enabled({"tone": False})
    assert tone_long.rel_src(tmp_path, "t", tmp_path / "pd" / "a.mp4", "pd") == "assets/long/t/pd/a.mp4"
    assert tone_long.rel_src(tmp_path, "t", tmp_path / "broll" / "9fit.mp4", "broll") == "assets/long/t/broll/9fit.mp4"
    assert tone_long.tone_id(SPEC) == "cv2.amber" and tone_long.tone_id({"tone": True}) == "cv2.classic"


def test_anh_ai_khong_dung_anh_cong_cong_duoc_chinh(od):
    before = (od / "img" / "ai01.jpg").read_bytes()
    assert tone_long.tone_image(od, "ai01", "EXT:ai:abc", SPEC) is None
    assert (od / "img" / "ai01.jpg").read_bytes() == before and not (od / "tone" / "ai01.jpg").exists()
    src = (od / "img" / "p1.jpg").read_bytes()
    out = tone_long.tone_image(od, "p1", "File:A.jpg", SPEC)
    assert out == od / "tone" / "p1.jpg" and out.is_file()
    assert (od / "img" / "p1.jpg").read_bytes() == src          # gốc nguyên
    assert out.read_bytes() != src
    assert json.loads((od / "img" / "p1.json").read_text(encoding="utf-8"))["toned"] is True


def test_cache_lan_hai_khong_tinh_lai(od, monkeypatch):
    tone_long.tone_image(od, "p1", "EXT:met:1", SPEC)
    calls = []
    monkeypatch.setattr(hf_tone, "_tone_image", lambda *a, **k: calls.append(1))
    assert tone_long.tone_image(od, "p1", "EXT:met:1", SPEC) is not None
    assert calls == []


def test_mo_bai_khong_sepia_va_nguon_bi_loai(od):
    assert tone_long.image_source("EXT:sentinel2:x") is None and tone_long.image_source("EXT:ai:x") is None
    assert tone_long.image_source("File:A.jpg") == "commons" and tone_long.image_source("EXT:dpla:1") == "museum"
    assert tone_long._mode(hf_tone, od / "img" / "p2.jpg", "cv2.amber", "commons", opening=True) == "std"
    assert tone_long._mode(hf_tone, od / "img" / "p2.jpg", "cv2.amber", "commons", opening=False) == "sepia"


def test_stock_chi_khi_co_trong_index(od):
    (od / "broll").mkdir()
    (od / "broll" / "index.json").write_text(json.dumps({"1": {"src": "pixabay"}, "2": {"user": "u"}}), encoding="utf-8")
    assert tone_long.stock_source(od, "1") == "pixabay" and tone_long.stock_source(od, "2") == "pexels"
    assert tone_long.stock_source(od, "99") is None      # clip Flow không có trong index


def test_ghi_cong_da_chinh_mau():
    m = {"toned": True}
    assert describe.toned_note({"tone": True}, m) == " · đã chỉnh màu"
    assert describe.toned_note({}, m) == "" and describe.toned_note({"tone": True}, {}) == ""


def test_profile_moi_look_hop_le():
    sys.path.insert(0, str(HERE / "motion"))
    import variety
    for k in variety.LOOKS:
        assert hf_tone.profile(f"cv2.{k}")["channel"] == "cv2"
