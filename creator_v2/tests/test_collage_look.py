"""Look collage (#732): đăng ký trong variety, gắn PNG cắt rời, chọn ảnh chủ thể, cache cắt."""
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "motion" / "long"))
sys.path.insert(0, str(HERE / "motion"))
import collage  # noqa: E402
import variety  # noqa: E402


def test_collage_registered_and_default_unchanged():
    L = variety.look("collage")
    assert L["name"] == "collage" and L["vars"]["--serif"] == "'Bitter'" and L["vars"]["--sans"] == "'Archivo'"
    assert "--bed1" not in L["vars"]   # nền giấy do CSS vẽ, không bị JS phủ gradient tối
    assert "Bitter" in variety.fonts_url("collage") and "Archivo" in variety.fonts_url("collage")
    assert variety.look(None)["name"] == "classic" and "collage" in variety.LOOKS
    assert variety.look("classic")["vars"] == {"--serif": "'Playfair Display'", "--sans": "'Be Vietnam Pro'"}


def test_engine_scopes_collage_behind_flag():
    js = (HERE / "motion/hf/assets/engine/casewide.js").read_text(encoding="utf-8")
    css = (HERE / "motion/hf/assets/engine/casewide.css").read_text(encoding="utf-8")
    assert 'C.look.name === "collage"' in js and "if (COLLAGE) return collagePhoto" in js
    block = css[css.index('LOOK "collage"'):]
    rules = [l for l in block.splitlines() if l and l[0] not in " /}" and "{" in l]
    assert rules and all(l.startswith(("#root.lk-collage", ".cj")) for l in rules)   # không rò sang look khác


def test_attach_cuts_only_existing(tmp_path):
    (tmp_path / "img").mkdir()
    (tmp_path / "img" / "a_cut.png").write_bytes(b"x")
    imgs = {"a": {"src": "s"}, "b": {"src": "s"}}
    assert collage.attach_cuts(imgs, tmp_path, "t1") == 1
    assert imgs["a"]["cut"] == "assets/long/t1/img/a_cut.png" and "cut" not in imgs["b"]


def test_hero_keys_order_dedupe_cap_and_frame():
    sc = [{"type": "chapter"}, {"type": "photo", "img": "x"}, {"type": "photo", "img": "x"}, {"type": "broll"},
          {"type": "photo", "img": "y", "frame": True}, {"type": "photo", "img": "z"}, {"type": "photo", "img": "w"}]
    assert collage.hero_keys(sc, 2) == ["x", "z"]
    assert collage.hero_keys(sc, 9) == ["x", "z", "w"]


def test_cut_many_caches_by_hash(tmp_path):
    (tmp_path / "img").mkdir()
    Image.new("RGB", (8, 8), (200, 10, 10)).save(tmp_path / "img" / "k.jpg")
    calls = []
    def fake(src, dst, model):
        calls.append(model)
        Image.new("RGBA", (8, 8), (0, 0, 0, 0)).save(dst)
    assert collage.cut_many(tmp_path, ["k", "missing"], "m1", fake) == (["k"], [])
    assert collage.cut_many(tmp_path, ["k"], "m1", fake) == ([], ["k"])   # cache khớp: không cắt lại
    assert collage.cut_many(tmp_path, ["k"], "m2", fake) == (["k"], [])   # đổi mô hình: cắt lại
    Image.new("RGB", (8, 8), (1, 2, 3)).save(tmp_path / "img" / "k.jpg")
    assert collage.cut_many(tmp_path, ["k"], "m2", fake)[0] == ["k"]       # đổi ảnh nguồn: cắt lại
    assert len(calls) == 3


def test_harden_alpha_removes_ghost_and_keeps_subject():
    im = Image.new("RGBA", (10, 1), (10, 20, 30, 0))
    for x, a in enumerate((0, 60, 100, 127, 128, 200, 255, 255, 255, 255)):
        im.putpixel((x, 0), (10, 20, 30, a))
    out = collage.harden_alpha(im).getchannel("A")
    assert out.getpixel((1, 0)) < 40 and out.getpixel((8, 0)) > 215   # ma 60/255 biến mất, chủ thể còn nguyên


def test_collage_not_auto_suggested(monkeypatch):
    import motion.variety as V
    monkeypatch.setattr(V, "ledger", lambda: [])
    for ch in ("CL", "MIM", "CK"):
        assert V.next_look(ch) != "collage"
