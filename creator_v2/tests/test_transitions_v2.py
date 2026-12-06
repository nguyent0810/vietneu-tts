"""Kỷ luật chuyển cảnh v2 (#674 P4): bộ chọn cine_auto, Long cũ giữ nguyên, HTML chỉ nạp file bọc khi dùng."""
import copy
import json
import re
from pathlib import Path

from motion.long import build_long, cine_auto, scene_params

ENGINE = Path(__file__).resolve().parents[1] / "motion" / "hf" / "assets" / "engine"
IMGS = {k: {"w": 1920, "h": 1080} for k in "abcdefgh"}


def photos(n=150, step=6.0, **extra):
    return [{"type": "photo", "img": "abcdefgh"[i % 8], "t0": i * step, "t1": (i + 1) * step, **extra} for i in range(n)]


def legacy_old(scenes, topic="t"):
    """Bản sao logic chọn cũ: xoay vòng theo (index + seed) trên mọi cảnh ảnh."""
    seed = int(__import__("hashlib").sha256(topic.encode()).hexdigest()[:8], 16)
    return [cine_auto.TRANSITIONS[(i + seed) % 3] for i, s in enumerate(scenes) if s["type"] in cine_auto.IMAGE_TYPES]


def test_v1_identical_to_old_rotation():
    sc = photos()
    cine_auto.Director("t").apply(sc, IMGS)
    assert [s["transition_in"] for s in sc] == legacy_old(photos())


def test_v2_frequency_and_flash_budget():
    sc = photos(150)  # 900 s
    for i in range(10, 150, 12):          # câu đỉnh đều đặn: slam đứng trước ảnh
        sc[i] = {"type": "slam", "text": "x", "t0": sc[i]["t0"], "t1": sc[i]["t1"]}
    cine_auto.Director("t", transitions="v2").apply(sc, IMGS)
    stats = cine_auto.transition_stats(sc)
    assert stats["seconds"] == 900
    assert stats["seconds_per_effect"] >= 20
    flashes = [s["t0"] for s in sc if s.get("transition_in") == "flash_white"]
    assert flashes and all(b - a >= 180 for a, b in zip(flashes, flashes[1:]))
    # không có cú sốc thì không có flash
    plain = photos(150)
    cine_auto.Director("t", transitions="v2").apply(plain, IMGS)
    assert not any(s.get("transition_in") == "flash_white" for s in plain)
    assert sum(1 for s in plain if not s.get("transition_in")) > 100   # đa số là cắt thẳng


def test_v2_light_leak_on_year_change_and_dissolve_same_layout():
    sc = [{"type": "photo", "img": "a", "caption": "Năm 1995", "t0": 0, "t1": 40},
          {"type": "photo", "img": "b", "caption": "Năm 2003", "t0": 40, "t1": 80},
          {"type": "photo", "img": "c", "t0": 80, "t1": 120}]
    cine_auto.Director("t", transitions="v2").apply(sc, IMGS)
    assert sc[1]["transition_in"] == "light_leak"
    assert sc[2]["transition_in"] == "match_dissolve"
    assert {s["transition_in"] for s in sc[1:]} <= scene_params.CINE_TRANSITIONS


def test_v2_respects_manual_and_is_deterministic():
    manual = {"type": "photo", "img": "a", "transition_in": "whip", "t0": 0, "t1": 30}
    cine_auto.Director("t", transitions="v2").apply([manual], IMGS)
    assert manual["transition_in"] == "whip"
    a, b = photos(60), photos(60)
    cine_auto.Director("t", transitions="v2").apply(a, IMGS)
    cine_auto.Director("t", transitions="v2").apply(b, IMGS)
    assert a == b


def test_legacy_topic_stays_v1(tmp_path):
    assert build_long.transitions_mode("khong-ton-tai", {}) == "v1"          # topic giả = cũ
    assert build_long.transitions_mode("khong-ton-tai", {"transitions": "v2"}) == "v2"
    spec = {}
    build_long.apply_long_defaults("khong-ton-tai", spec)
    assert "transitions" not in spec and "autoTr" not in spec


def test_html_loads_wrapper_only_when_used():
    assert build_long.html_for() == build_long.HTML
    h = build_long.html_for(False, True)
    assert h.index("hf_transitions.js") < h.index("casewide.js")
    assert "hf_transitions.js" not in build_long.html_for(True)


def test_wrapper_file_is_deterministic():
    js = (ENGINE / "hf_transitions.js").read_text(encoding="utf-8")
    assert not re.search(r"Math\.random|Date\.now|fetch\(|setTimeout|requestAnimationFrame", js)
    assert "light_leak" in js and "match_dissolve" in js
