"""Theme chart/lab có --paper tối: chữ sáng không được lấy var(--paper), giấy thật phải qua realPaper (Long Bách Hoá Xanh 19/12/2026)."""
import re
from pathlib import Path

from motion import variety

JS = (Path(__file__).resolve().parents[1] / "motion/hf/assets/engine/casewide.js").read_text(encoding="utf-8")


def test_no_foreground_uses_paper_var():
    assert not re.findall(r'(?:color|stroke): "var\(--paper\)"', JS)


def test_dark_ink_on_paper_goes_through_real_paper():
    for line in JS.splitlines():
        if 'background: "var(--paper)"' in line and 'color: "#1' in line:
            assert "realPaper(" in line, line[:120]


def test_every_look_loads_theme_serif():
    assert all("Be+Vietnam+Pro" in variety.fonts_url(k) for k in variety.LOOKS)
