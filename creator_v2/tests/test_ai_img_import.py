"""ai_img_import: chỉ nhận ai_NN, cắt viền đen (01/12/2026, Trãi: fail_ai_11.png ghi đè ảnh thật; ảnh Pro có dải đen)."""
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import ai_img_import as A  # noqa: E402


def test_name_filter():
    assert A.NAME.match("ai_11") and A.NAME.match("ai11")
    assert not A.NAME.match("fail_ai_11") and not A.NAME.match("ai_11_old")


def test_trim_bottom_band():
    im = Image.new("RGB", (2400, 1350), (120, 100, 80))
    im.paste((0, 0, 0), (0, 1150, 2400, 1350))
    out = A.trim_bands(im)
    assert out.size[1] <= 1155 and out.size[0] == 2400


def test_no_band_untouched():
    im = Image.new("RGB", (2400, 1350), (120, 100, 80))
    assert A.trim_bands(im).size == im.size


def test_all_black_untouched():
    im = Image.new("RGB", (400, 300), (0, 0, 0))
    assert A.trim_bands(im).size == im.size
