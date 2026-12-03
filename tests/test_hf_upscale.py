"""Phóng to 2× ảnh công cộng nhỏ (PO 04/12): bộ phóng giả (không torch/trọng số), luật vai/cỡ, chốt nhoè, bằng chứng
`edits`, mô tả "đã phóng to", AIC chỉ vào thứ tự nguồn khi phóng được, chủ đề đa ngôn ngữ, chặn Science Museum Group."""
import json
import random
from pathlib import Path

import pytest
from PIL import Image

import hf_evidence
import hf_upscale
import hyperframes_bridge as HB
from tools.long import media_plan as M
from tools.long import rebalance_config as RC


def noisy(p: Path, size, seed="x") -> Path:
    rnd = random.Random(seed)
    small = Image.new("L", (64, 48))
    small.putdata([rnd.randrange(256) for _ in range(64 * 48)])
    small.resize(size, Image.NEAREST).convert("RGB").save(p)
    return p


def sharp_up(im):
    return im.resize((im.size[0] * 2, im.size[1] * 2), Image.NEAREST)


def flat_up(im):
    return Image.new("RGB", (im.size[0] * 2, im.size[1] * 2), (128, 128, 128))


def test_khong_san_sang_thi_bo_qua(tmp_path):
    src = noisy(tmp_path / "a.jpg", (1000, 700))
    assert not hf_upscale.available()
    assert hf_upscale.upscale(src) is None
    with pytest.raises(hf_upscale.UpscaleMissing):              # plan đòi bản phóng: không lặng lẽ render ảnh nhỏ
        hf_upscale.for_render(src, "c", {"upscale": "2x"})
    with pytest.raises(HB.HyperFramesError):
        HB._upscaled_media(src, "c", {"upscale": "2x"}, 7)
    assert hf_upscale.for_render(src, "c", {}) == (src, "c")
    big = noisy(tmp_path / "big.jpg", (1600, 900))
    assert hf_upscale.for_render(big, "c", {"upscale": "2x"}) == (big, "c")   # gốc đã đủ lớn: không cần phóng
    tiny = noisy(tmp_path / "tiny.jpg", (700, 500))
    with pytest.raises(hf_upscale.UpscaleMissing, match="ngoài khoảng"):
        hf_upscale.for_render(tiny, "c", {"upscale": "2x"})


def test_phong_dung_2x_cache_va_chot_nhoe(tmp_path, monkeypatch):
    src = noisy(tmp_path / "a.jpg", (1000, 700))
    monkeypatch.setattr(hf_upscale, "UPSCALER", sharp_up)
    out = hf_upscale.upscale(src, min_sharpness=20)
    assert out == tmp_path / "a_up2x.jpg"
    with Image.open(out) as im:
        assert im.size == (2000, 1400)
    meta = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    assert meta["edit"] == "upscale_2x_realesrgan" and meta["scale"] == 2 and meta["sharpness"] >= 20
    monkeypatch.setattr(hf_upscale, "UPSCALER", lambda im: (_ for _ in ()).throw(AssertionError("không gọi lại")))
    assert hf_upscale.upscale(src, min_sharpness=20) == out       # cache theo sha256 nguồn
    src2 = noisy(tmp_path / "b.jpg", (1000, 700), "y")
    monkeypatch.setattr(hf_upscale, "UPSCALER", flat_up)
    assert hf_upscale.upscale(src2, min_sharpness=20) is None       # nhoè -> bỏ
    assert hf_upscale.sharpness(Image.new("RGB", (50, 50))) == 0.0


def test_bang_chung_va_mo_ta_da_phong_to(tmp_path, monkeypatch):
    src = noisy(tmp_path / "a.jpg", (1000, 700))
    monkeypatch.setattr(hf_upscale, "UPSCALER", sharp_up)
    base = {"source": "europeana", "asset_id": "europeana:/1/a", "page_url": "https://p", "title": "Chùa", "author": "X",
            "licence": hf_evidence.licence("CC BY 4.0"), "modifications": ["resize"], "credit": "c"}
    path, credit = hf_upscale.for_render(src, hf_evidence.Credit("c", base), {"upscale": "2x"})
    assert path.name == "a_up2x.jpg" and str(credit) == "c"
    ev = credit.evidence
    assert ev["edits"] == ["upscale_2x_realesrgan"] and "upscale_2x_realesrgan" in ev["modifications"]
    assert ev["file"]["upscaled"]["w"] == 2000 and base["modifications"] == ["resize"]   # bản gốc không bị sửa
    assert hf_evidence.description_lines([ev])[0].endswith("— đã phóng to")
    sa = {**ev, "licence": hf_evidence.licence("CC BY-SA 4.0")}
    assert "đã thu nhỏ, phóng to; phần đã chỉnh phát hành theo CC BY-SA 4.0" in hf_evidence.description_lines([sa])[0]
    # cũ không đổi: BY có cắt khung -> "đã chỉnh sửa"
    old = {**base, "modifications": ["resize", "crop"]}
    assert hf_evidence.description_lines([old])[0].endswith("— đã chỉnh sửa")
    # bridge: plan không có khoá upscale -> y nguyên
    assert HB._upscaled_media(src, "c", {"kind": "ext"}) == (src, "c")


@pytest.fixture
def still(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "ROOT", tmp_path)
    monkeypatch.setenv("SOURCE_CAPACITY", str(tmp_path / "cap.json"))
    bl = tmp_path / "bl.json"
    bl.write_text(json.dumps({"entries": []}), encoding="utf-8")
    monkeypatch.setenv("MEDIA_BLOCKLIST", str(bl))
    M._DOWN.clear()
    pool, files = {}, {}
    monkeypatch.setattr(M, "STILL_ADAPTERS", {s: (lambda s: lambda q, limit=6: pool.get(s, []))(s) for s in M.STILL_ADAPTERS})
    monkeypatch.setattr(M, "PREFETCH", lambda spec: files.get(spec["ref"]))
    ups = []

    def up(p):
        ups.append(p)
        out = p.with_name(p.stem + "_up2x.jpg")
        with Image.open(p) as im:
            sharp_up(im).save(out)
        return out
    monkeypatch.setattr(M, "UPSCALE", up)

    def cand(src, ref, size, w=None, h=None):
        files[ref] = noisy(tmp_path / f"{ref.replace(':', '_')}.jpg", size, ref)
        pool.setdefault(src, []).append({"ref": ref, "spec": {"kind": "museum", "ref": ref}, "title": ref, "caption": ref,
                                         "license": "CC0", "w": w, "h": h})
    return cand, ups


def bt(role, b=5):
    return {"b": b, "lines": [b], "role": role, "hold_s": 6.0}


def test_dao_dien_phong_anh_nho_dung_vai(still):
    cand, ups = still
    cand("met", "met:small", (1000, 700))
    got = M._public_still(bt("INSERT"), "đồ gốm", "bud", set(), {})
    assert got == {"kind": "museum", "ref": "met:small", "upscale": "2x", "_tall": False} and len(ups) == 1
    # CHAR (mặt người): không phóng -> ứng viên nhỏ bị bỏ
    M._DOWN.clear()
    assert M._public_still(bt("CHAR", 9), "Đức Phật", "bud", set(), {}) is None and len(ups) == 1


def test_duoi_800_hoac_tat_thi_khong_phong(still, monkeypatch):
    cand, ups = still
    cand("met", "met:tiny", (700, 500))
    cand("met", "met:known", (1000, 700), w=600, h=400)     # biết trước cỡ < 800: không tải thử
    assert M._public_still(bt("INSERT"), "đồ gốm", "bud", set(), {}) is None and ups == []
    monkeypatch.setattr(RC, "PUBLIC_UPSCALE", False)
    cand("met", "met:mid", (1000, 700))
    assert M._public_still(bt("INSERT", 7), "đồ gốm", "bud", set(), {}) is None and ups == []


def test_aic_chi_vao_thu_tu_khi_phong_duoc(monkeypatch):
    monkeypatch.setattr(M, "UPSCALE", None)
    assert "aic" not in M._still_order("bud", "INSERT", {})          # không có bộ phóng (CI): như trước
    monkeypatch.setattr(M, "UPSCALE", lambda p: p)
    assert "aic" in M._still_order("bud", "INSERT", {})
    assert "aic" not in M._still_order("bud", "CHAR", {})
    monkeypatch.setattr(RC, "PUBLIC_UPSCALE", False)
    assert "aic" not in M._still_order("bud", "INSERT", {})
    assert RC.SOURCE_REGISTRY["aic"]["kind"] == "community_image" and "aic" in M.STILL_ADAPTERS


def test_chu_de_da_ngon_ngu_va_la_ban_toi_wellcome():
    q = M._still_queries
    assert q("commons", bt("SYMBOL"), "chiếc la bàn của thầy", "fs")[:3] == ["feng shui compass", "luopan", "geomantic compass"]
    assert M._still_order("fs", "SYMBOL", {}, "chiếc la bàn của thầy")[0] == "wellcome"
    assert M._still_order("fs", "INSERT", {}, "chiếc la bàn")[0] == "wellcome"
    assert M._still_order("fs", "SYMBOL", {}, "phong thủy nhà ở")[0] != "wellcome"
    assert q("japansearch", bt("SYMBOL"), "la bàn", "fs") == []           # 羅盤 không tự động (ColBase 0)
    assert q("japansearch", bt("SYMBOL"), "phong thủy", "fs") == ["風水"]
    ja = q("japansearch", bt("CHAR"), "Quán Thế Âm Bồ Tát", "bud")
    assert {"観音", "觀音", "菩薩"} <= set(ja)
    en = q("smithsonian", bt("CHAR"), "Quán Thế Âm", "bud")
    assert en[:2] == ["Guanyin", "Avalokiteshvara"]
    assert "佛經" in q("japansearch", bt("SYMBOL"), "chép kinh", "bud")


def test_chan_science_museum_group():
    import hf_commons
    import hf_extmedia
    assert RC.provider_denied("Science Museum Group") and RC.provider_denied("sciencemuseum")
    assert not RC.provider_denied("Wellcome Collection", "Rijksmuseum")
    assert hf_extmedia._europeana({"id": "/1/a", "rights": ["http://creativecommons.org/licenses/by/4.0/"],
                                   "edmIsShownBy": ["https://x.jpg"], "dataProvider": ["Science Museum Group"]}) is None
    assert hf_extmedia._europeana({"id": "/1/a", "rights": ["http://creativecommons.org/licenses/by/4.0/"],
                                   "edmIsShownBy": ["https://x.jpg"], "dataProvider": ["Tropenmuseum"]})["license"] == "CC BY 4.0"
    doc = {"id": "a", "rights": "http://creativecommons.org/publicdomain/zero/1.0/", "rightsCategory": "Unlimited Re-Use",
           "object": "https://x.jpg", "dataProvider": {"name": "Science Museum Group"}, "provider": {"name": "Hub"},
           "sourceResource": {"title": ["Compass"]}}
    assert hf_extmedia._dpla(doc) is None
    assert hf_commons._ii_denied({"extmetadata": {"Credit": {"value": "Science Museum Group Collection"}}})
    assert not hf_commons._ii_denied({"extmetadata": {"Credit": {"value": "Wellcome Collection"}}})


def test_chan_science_museum_openverse(monkeypatch):
    import hf_openverse
    body = {"results": [{"id": "1", "license": "by", "source": "sciencemuseum", "title": "Compass"},
                        {"id": "3", "license": "by", "source": "science_museum", "title": "Luopan"},
                        {"id": "2", "license": "by", "source": "flickr", "title": "Pagoda"}]}
    monkeypatch.setattr(hf_openverse, "_get", lambda url: json.dumps(body).encode())
    assert [r["ref"] for r in hf_openverse.search("compass")] == ["ov:2"]


REAL_WEIGHTS_PATH = hf_upscale.weights_path   # bản thật (conftest thay bằng "không có trọng số" cho mọi test)


def test_render_dung_ban_phong_tu_fill_khong_can_mo_hinh(tmp_path, monkeypatch):
    src = noisy(tmp_path / "a.jpg", (843, 1053))
    monkeypatch.setattr(hf_upscale, "UPSCALER", sharp_up)
    up = hf_upscale.upscale(src)                     # lúc fill (máy có mô hình)
    monkeypatch.setattr(hf_upscale, "UPSCALER", None)  # máy render không có mô hình
    path, _ = hf_upscale.for_render(src, "c", {"upscale": "2x"})
    assert path == up
    up.write_bytes(up.read_bytes() + b"x")           # bản phóng bị sửa -> không tin, phải phóng lại -> không được -> to
    with pytest.raises(hf_upscale.UpscaleMissing):
        hf_upscale.for_render(src, "c", {"upscale": "2x"})


def test_trong_so_sai_sha_va_available_khong_tai(tmp_path, monkeypatch):
    monkeypatch.setattr(hf_upscale, "weights_path", REAL_WEIGHTS_PATH)
    monkeypatch.setattr(hf_upscale.urllib.request, "urlopen",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("không được gọi mạng")))
    assert hf_upscale.weights_path() is None and not hf_upscale.available()
    (tmp_path / "models_none").mkdir()
    bad = tmp_path / "models_none" / hf_upscale.WEIGHTS["name"]
    bad.write_bytes(b"khong phai trong so")
    assert hf_upscale.weights_path() is None and not bad.exists() and bad.with_suffix(".bad").exists()


class _FakeNet:
    """Mô hình giả 2× (nearest): ném lỗi nếu cạnh lẻ (như pixel_unshuffle) hoặc chạy trên thiết bị 'meta' (giả lỗi MPS)."""
    def __init__(self):
        self.moves = []

    def __call__(self, x):
        import torch
        if x.device.type == "meta":
            raise RuntimeError("op chưa hỗ trợ trên thiết bị này")
        assert x.shape[2] % 2 == 0 and x.shape[3] % 2 == 0
        return torch.nn.functional.interpolate(x, scale_factor=2, mode="nearest")

    def to(self, dev):
        self.moves.append(dev)
        return self


def test_canh_le_duoc_dem_va_khong_ha_cpu_vinh_vien(monkeypatch):
    torch = pytest.importorskip("torch")
    from unittest import mock
    nn = getattr(torch, "nn", None)
    if any(isinstance(o, mock.NonCallableMock) for o in (torch, nn, getattr(nn, "functional", None))) \
            or not isinstance(getattr(torch, "Tensor", None), type):   # test khác để lại torch/torch.nn giả
        pytest.skip("torch giả trong sys.modules")
    net = _FakeNet()
    monkeypatch.setattr(hf_upscale, "_STATE", {"model": net, "device": "cpu"})
    out = hf_upscale._run_model(Image.new("RGB", (843, 601), (10, 200, 30)))
    assert out.size == (1686, 1202)
    monkeypatch.setattr(hf_upscale, "_STATE", {"model": net, "device": "meta"})
    assert hf_upscale._run_model(Image.new("RGB", (9, 7))).size == (18, 14)
    assert net.moves == ["cpu", "meta"] and hf_upscale._STATE["device"] == "meta"


@pytest.mark.parametrize("edge,expect", [(799, None), (800, "2x"), (1599, "2x"), (1600, "plain")])
def test_bien_800_1600(still, edge, expect):
    cand, ups = still
    cand("met", f"met:e{edge}", (edge, int(edge * .6)))
    got = M._public_still(bt("INSERT"), "đồ gốm", "bud", set(), {})
    if expect is None:
        assert got is None and ups == []
    elif expect == "plain":
        assert got == {"kind": "museum", "ref": f"met:e{edge}", "_tall": False} and ups == []
    else:
        assert got["upscale"] == "2x" and len(ups) == 1


def test_react_khong_phong_va_khong_dpla(still):
    cand, ups = still
    cand("smithsonian", "si:r", (1000, 700))
    assert M._public_still(bt("REACT"), "khuôn mặt", "bud", set(), {}) is None and ups == []
    assert "dpla" not in M._still_order("bud", "REACT", {}) and "dpla" not in M._still_order("fs", "REACT", {})
    assert "dpla" in M._still_order("bud", "PLACE", {})


def test_anh_doc_nho_o_beat_dong_khong_phong_va_de_danh(still):
    cand, ups = still
    cand("met", "met:tall", (600, 1000))
    ctx = {"moving": True}
    assert M._public_still(bt("INSERT"), "đồ gốm", "bud", set(), ctx) is None and ups == []
    assert "met:tall" not in ctx["rejected"]
    ctx["moving"] = False
    got = M._public_still(bt("INSERT", 30), "đồ gốm", "bud", set(), ctx)
    assert got["ref"] == "met:tall" and got["upscale"] == "2x" and got["_tall"] is True


def test_chan_science_museum_bien_the():
    for t in ("science_museum", "science_museum_group", "Science-Museum Group", "sciencemuseum", "Science Museum"):
        assert RC.provider_denied(t), t


def test_commons_cache_chan_science_museum(tmp_path, monkeypatch):
    import hf_commons
    monkeypatch.setattr(hf_commons, "CACHE", tmp_path / "commons")
    (tmp_path / "commons").mkdir()
    noisy(tmp_path / "commons" / "Compass.jpg", (2000, 1500))
    meta = {"file": "File:Compass.jpg", "license": "Public domain", "credit": "Compass — Unknown, Public domain, Wikimedia Commons",
            "source_credit": "Science Museum Group Collection | Unknown"}
    (tmp_path / "commons" / "Compass.json").write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(ValueError, match="PROVIDER_DENY"):
        hf_commons.fetch("File:Compass.jpg")
    meta["source_credit"] = "Wellcome Collection"
    (tmp_path / "commons" / "Compass.json").write_text(json.dumps(meta), encoding="utf-8")
    assert hf_commons.fetch("File:Compass.jpg")[0].name == "Compass.jpg"
    meta["evidence"] = {"institution": "science_museum"}
    (tmp_path / "commons" / "Compass.json").write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(ValueError, match="PROVIDER_DENY"):
        hf_commons.fetch("File:Compass.jpg")
