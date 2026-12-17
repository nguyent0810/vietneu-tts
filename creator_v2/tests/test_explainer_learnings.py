"""#901: biến thể ghi tay (bars gap, map arrows/packets/clock): khoá hợp lệ, không vào vòng xoay tự động, JS còn hợp lệ."""
import shutil
import subprocess
from pathlib import Path

import pytest

from motion.long import build_long as b
from motion.long import scene_kit as kit
from motion.long import scene_params as sp

JS = Path(__file__).resolve().parents[1] / "motion" / "hf" / "assets" / "engine" / "casewide.js"


def test_new_keys_allowed():
    assert {"base", "yearA", "yearB"} <= sp.SCENE_KEYS["bars"]
    assert {"arrows", "packets", "clock"} <= sp.SCENE_KEYS["map"]


def test_gap_not_in_auto_rotation():
    assert "gap" not in b.BARS_VARIANTS   # chỉ ghi tay: không đổi chọn biến thể của Long đang làm dở


def test_kit_passes_extras_through():
    m = kit.map_("main", [("A", 1.0)], arrows=True, packets=True, clock=[{"at": 1, "text": "NGÀY 1"}])
    assert m["arrows"] and m["packets"] and m["clock"][0]["text"] == "NGÀY 1"
    bs = kit.bars("T", "U", [("A", 3), ("B", 1)], variant="gap", base=100, yearA="2015", yearB="2025")
    assert bs["variant"] == "gap" and bs["base"] == 100


def test_engine_has_variant_and_no_nondeterminism():
    src = JS.read_text(encoding="utf-8")
    assert "BRV.gap" in src and "mapFlow" in src and "mapClock" in src
    block = src[src.index("const mapFlow"):src.index("B.map = (s, d)")] + src[src.index("BRV.gap"):src.index("B.ledger = ")]
    assert "Math.random" not in block and "Date.now" not in block


@pytest.mark.skipif(not shutil.which("node"), reason="cần node")
def test_js_syntax():
    assert subprocess.run(["node", "--check", str(JS)], capture_output=True).returncode == 0
