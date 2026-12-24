"""Ảnh AI không được mang nhãn "TƯ LIỆU · PHẠM VI CÔNG CỘNG"; ảnh tư liệu thật giữ nguyên ghi công."""
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motion" / "long"))
import build_long as B  # noqa: E402


def _img(tmp_path, name, meta):
    dst = tmp_path / f"{name}.jpg"
    Image.new("RGB", (64, 36)).save(dst)
    dst.with_suffix(".json").write_text(json.dumps(meta), encoding="utf-8")
    return dst


@pytest.mark.parametrize("lic", ["no restrictions", "AI Generated (Internal License)"])
def test_ai_image_has_no_credit_line(tmp_path, lic):
    dst = _img(tmp_path, "ai01", {"file": "EXT:ai:ai01", "license": lic, "artist": "kho nội bộ"})
    r = B.fetch_img("EXT:ai:ai01", dst, {})
    assert (r["lic"], r["by"], r["pd"]) == ("", "", False)      # engine chỉ vẽ dòng ghi công khi có `lic`
    assert (r["w"], r["h"]) == (64, 36)


def test_archive_image_keeps_credit(tmp_path):
    dst = _img(tmp_path, "p1", {"file": "File:X.jpg", "license": "Public domain", "artist": "A"})
    r = B.fetch_img("File:X.jpg", dst, {})
    assert (r["lic"], r["by"], r["pd"]) == ("Public domain", "A", True)
