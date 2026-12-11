"""#734: PNG cắt rời của cảnh escape được kiểm sớm (Short: preflight, Long: bước html) và cắt được bằng collage.py."""
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "motion" / "stier"), str(ROOT / "motion")]
import build  # noqa: E402
import collage  # noqa: E402


def test_short_cut_errors_before_tts(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "ROOT", tmp_path)
    (tmp_path / "ok.png").write_bytes(b"x")
    spec = {"imgs": {"a": "local:a.jpg"}, "cuts": {"a": "local:ok.png"}}
    assert build.cut_errors(spec) == []
    assert build.cut_errors({"imgs": {"a": "local:a.jpg"}}) == []                      # không có spec.cuts: không chạm gì
    assert "không thấy file" in build.cut_errors({"imgs": {"a": "x"}, "cuts": {"a": "local:missing.png"}})[0]
    assert "local:<png>" in build.cut_errors({"imgs": {"a": "x"}, "cuts": {"a": "File:Foo.png"}})[0]
    assert "imgs" in build.cut_errors({"imgs": {}, "cuts": {"a": "local:ok.png"}})[0]


def test_long_missing_escape_cuts():
    chs = [("ch00", {"scenes": [{"type": "photo", "img": "p"}, {"type": "escape", "img": "a"}]}),
           ("ch01", {"scenes": [{"type": "escape", "img": "b"}, {"type": "glass", "text": "x"}]})]
    imgs = {"a": {"src": "s", "cut": "c"}, "b": {"src": "s"}, "p": {"src": "s"}}
    assert collage.missing_escape_cuts(chs, imgs) == ["ch01 cảnh 0: escape cần img/b_cut.png"]
    imgs["b"]["cut"] = "c"
    assert collage.missing_escape_cuts(chs, imgs) == []


def test_pick_keys_escape_first_and_hand_picked():
    sc = [{"type": "photo", "img": "x"}, {"type": "escape", "img": "e"}, {"type": "photo", "img": "e"},
          {"type": "photo", "img": "y"}, {"type": "escape", "img": "e"}]
    assert collage.escape_keys(sc) == ["e"]
    assert collage.pick_keys(sc, cap=1) == ["e", "x"]          # escape không tính vào cap
    assert collage.pick_keys(sc, cap=9) == ["e", "x", "y"]
    assert collage.pick_keys(sc, cap=9, keys=["y", "y", "z"]) == ["y", "z"]   # chọn tay: đúng các khoá đó


def test_cut_many_clean_drops_fragments_and_recuts(tmp_path):
    (tmp_path / "img").mkdir()
    Image.new("RGB", (64, 64), (200, 10, 10)).save(tmp_path / "img" / "k.jpg")

    def fake(src, dst, model):   # chủ thể lớn + một mảnh vụn nhỏ tách rời
        im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        im.paste((255, 0, 0, 255), (4, 4, 40, 40))
        im.paste((0, 255, 0, 255), (58, 58, 61, 61))
        im.save(dst)

    assert collage.cut_many(tmp_path, ["k"], "m1", fake) == (["k"], [])
    with Image.open(tmp_path / "img" / "k_cut.png") as im:
        assert im.getchannel("A").getpixel((59, 59)) > 200          # không clean: mảnh vụn còn
    assert collage.cut_many(tmp_path, ["k"], "m1", fake, clean=True) == (["k"], [])   # bật clean: cắt lại
    with Image.open(tmp_path / "img" / "k_cut.png") as im:
        a = im.getchannel("A")
        assert a.getpixel((59, 59)) == 0 and a.getpixel((20, 20)) > 200
    assert collage.cut_many(tmp_path, ["k"], "m1", fake, clean=True) == ([], ["k"])   # cache khớp
