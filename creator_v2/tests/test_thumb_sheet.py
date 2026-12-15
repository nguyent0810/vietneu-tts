"""thumb_sheet.py (tờ so thumbnail opt-in) và ba mẫu góc _angle_*.html cho thí nghiệm 4."""
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "motion"), str(ROOT)]
import thumb as T  # noqa: E402
import thumb_sheet as S  # noqa: E402


def _jpg(path: Path, size=(1280, 720), color=(200, 40, 40)):
    Image.new("RGB", size, color).save(path)


def test_variants_prefer_tiny_and_fall_back(tmp_path):
    _jpg(tmp_path / "t1.jpg")
    _jpg(tmp_path / "t1_tiny.jpg", S.TINY)
    _jpg(tmp_path / "t2.jpg")                       # không có tiny: thu từ jpg gốc
    _jpg(tmp_path / "t1_small.jpg", (320, 180))     # không phải biến thể
    _jpg(tmp_path / "t10.jpg")
    got = S.variants(tmp_path)
    assert [k for k, _ in got] == ["t1", "t2", "t10"]
    assert got[0][1].name == "t1_tiny.jpg" and got[1][1].name == "t2.jpg"


def test_cli_writes_sheet_with_references(tmp_path, monkeypatch):
    for n in ("t1", "t2", "t3"):
        _jpg(tmp_path / f"{n}.jpg")
        _jpg(tmp_path / f"{n}_tiny.jpg", S.TINY)
    refs = tmp_path / "refs"
    refs.mkdir()
    _jpg(refs / "top1.jpg", (640, 360))
    out = tmp_path / "sheet.jpg"
    assert S.main([str(tmp_path), "--vs", str(refs), "--out", str(out), "--cols", "3", "--scale", "2"]) == 0
    w, h = Image.open(out).size
    assert w == S.PAD * 2 + 3 * S.TINY[0] * 2 + 2 * S.GAP
    assert h > 2 * S.TINY[1] * 2                    # hai hàng khối: biến thể + tham chiếu
    assert not list(tmp_path.glob("thumb_sheet.jpg"))   # không ghi bậy vào thư mục thumb


def test_cli_empty_dir_returns_1(tmp_path):
    assert S.main([str(tmp_path)]) == 1


def test_angle_templates_are_valid_examples():
    names = ["_angle_a_number", "_angle_b_benefit", "_angle_c_beforeafter"]
    for n in names:
        html = (ROOT / "motion" / "long" / "thumbs" / f"{n}.html").read_text(encoding="utf-8")
        warns, errs = T.lint_html(html)
        assert not errs, (n, errs)
        words = sum(len(i["text"].split()) for i in T.big_texts(html))
        assert 1 <= words <= 5, (n, words)
        assert "<img" not in html and "http" not in html.replace("https://fonts.googleapis.com", "").replace("https://cdn.jsdelivr.net", "")
