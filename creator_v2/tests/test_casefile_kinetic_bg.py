"""B.kinetic bg phai nam duoi chu bang thu tu DOM, khong dung zIndex:-1.

#root/#stage/.scene khong tao stacking context, nen zIndex:-1 day anh ra sau lop #bed
va chi hien khi GSAP ghi transform len #stage (fx pop)."""
import re
from pathlib import Path

SRC = (Path(__file__).resolve().parents[1] / "motion" / "hf" / "assets" / "engine" / "casefile.js").read_text(encoding="utf-8")


def _builder(name):
    start = SRC.index(f"B.{name} = ")
    end = SRC.index("\n  B.", start + 1)
    return SRC[start:end]


def test_kinetic_bg_has_no_negative_zindex():
    body = _builder("kinetic")
    assert "s.bg" in body
    assert not re.search(r"zIndex\s*:\s*-1", body)


def test_kinetic_bg_inserted_first_child():
    assert "d.insertBefore(im, d.firstChild)" in _builder("kinetic")


def test_casefile_has_no_negative_zindex_anywhere():
    assert not re.search(r"zIndex\s*:\s*-1", SRC)
