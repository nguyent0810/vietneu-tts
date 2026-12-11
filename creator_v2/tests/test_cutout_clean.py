"""#733: cutout_clean.drop_fragments giữ chủ thể, xoá mảnh vụn tách rời."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motion" / "long"))
from tests._needs import needs_module  # noqa: E402

import cutout_clean as cc  # noqa: E402


def test_label_components_counts_areas():
    # 4x3: hai mảnh (3 điểm + 1 điểm)
    mask = bytes([1, 1, 0, 0,
                  1, 0, 0, 1,
                  0, 0, 0, 0])
    lab, areas = cc.label_components(mask, 4, 3)
    assert areas[1:] == [3, 1]
    assert lab[0] == lab[1] == lab[4] == 1 and lab[7] == 2 and lab[2] == 0


def test_kept_labels_threshold():
    assert cc.kept_labels([0, 100, 12, 9], 0.10) == {1, 2}
    assert cc.kept_labels([0], 0.10) == set()


@needs_module("PIL")
def test_drop_fragments_removes_far_speck_keeps_subject():
    from PIL import Image
    im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    im.paste((200, 30, 30, 255), (20, 20, 120, 160))     # chủ thể
    im.paste((30, 200, 30, 255), (170, 170, 176, 176))   # mảnh vụn xa
    out = cc.drop_fragments(im, keep_frac=0.10, grow=3)
    a = out.getchannel("A")
    assert a.getpixel((60, 60)) == 255
    assert a.getpixel((173, 173)) == 0


@needs_module("PIL")
def test_drop_fragments_empty_image_unchanged():
    from PIL import Image
    im = Image.new("RGBA", (50, 50), (0, 0, 0, 0))
    assert cc.drop_fragments(im).getchannel("A").getbbox() is None
