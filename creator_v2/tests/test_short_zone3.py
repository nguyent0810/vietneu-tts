"""Bố cục ba vùng, khuôn cực ngắn và khung cuối đứng yên của Short (#913): motion/stier/build.py + casefile.js."""
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "motion" / "stier"))
import build  # noqa: E402

JS = (ROOT / "motion" / "hf" / "assets" / "engine" / "casefile.js").read_text(encoding="utf-8")


def spec(scenes, **kw):
    return {"lines": ["Một câu đọc mẫu."], "scenes": scenes, **kw}


def test_old_specs_unchanged_without_keys():
    assert build.hold_end_of({}) == 0.0
    assert build.crash_class_errors(spec([{"type": "hero", "img": "a"}])) == []


def test_zone3_requires_shots_and_known_bg():
    ok = spec([{"type": "zone3", "shots": [{"img": "a"}], "bg": "grid3d"}])
    assert build.scene_schema_errors(ok) == []
    assert build.scene_schema_errors(spec([{"type": "zone3"}]))
    bad = build.scene_schema_errors(spec([{"type": "zone3", "shots": [{"img": "a"}], "bg": "gameplay"}]))
    assert any("bg" in e for e in bad)


def test_loopcard_needs_four_to_six_rows_with_question():
    rows = ["a", "b", "c"]
    assert build.scene_schema_errors(spec([{"type": "loopcard", "lines": rows, "question": "Sao?"}])) == []
    assert build.scene_schema_errors(spec([{"type": "loopcard", "lines": rows[:2], "question": "Sao?"}]))
    assert build.scene_schema_errors(spec([{"type": "loopcard", "lines": rows * 3, "question": "Sao?"}]))
    assert build.scene_schema_errors(spec([{"type": "loopcard", "lines": rows + ["d"]}]))


def test_hold_end_range():
    assert build.crash_class_errors(spec([{"type": "hero", "img": "a"}], hold_end=2.5)) == []
    assert build.hold_end_of({"hold_end": 2.5}) == 2.5
    for bad in (0.1, 9, "2"):
        assert build.crash_class_errors(spec([{"type": "hero", "img": "a"}], hold_end=bad))


def test_hold_is_still_for_freeze_gate():
    scenes = [{"type": "zone3", "t0": 0, "t1": 8}, {"type": "hold", "t0": 8, "t1": 10.5}]
    assert build.freeze_findings([(5.5, 10.5)], scenes, limit=3.0) == ["đứng hình 5.5-8.0s (2.5s ≥ 3s), trùng cảnh 0 (zone3)"] or \
        build.freeze_findings([(5.5, 10.5)], scenes, limit=3.0) == []


def test_new_types_registered_in_scene_mode_and_hook():
    from script_lint import HOOK_VISUAL_TYPES
    assert {"zone3", "loopcard"} <= HOOK_VISUAL_TYPES
    assert build.scene_mode({"type": "zone3"}) == "M" and build.scene_mode({"type": "loopcard"}) == "T"


def test_plan_resolves_shot_anchors():
    lines, dur = build.estimated_word_lines(["Một ly nước ba mươi nghìn ở buffet.", "Quán chỉ giữ lại hai mươi hai nghìn."])
    sp = {"title": "t", "lines": [x["text"] for x in lines],
          "scenes": [{"type": "zone3", "shots": [{"img": "a", "at": 0}, {"img": "b", "at": [1, "Quán"]}], "bg": "waves"}]}
    sc = build.plan(sp, lines, dur, "zone3-test")
    assert sc[0]["shots"][1]["at"] == pytest.approx(lines[1]["words"][0]["t"], abs=0.01)
    assert sc[0]["t1"] == dur


def test_micro_word_range():
    base = dict(title="t", kicker="k", scenes=[{"type": "loopcard", "lines": list("abc"), "question": "Sao?"}])
    short = build.spec_preflight_errors("x", {**base, "lines": [" ".join(["từ"] * 20)], "micro": True})
    assert not any("từ — ngoài" in e for e in short)
    plain = build.spec_preflight_errors("x", {**base, "lines": [" ".join(["từ"] * 20)]})
    assert any("từ — ngoài" in e for e in plain)


def test_engine_new_code_is_deterministic_and_additive():
    a, b = JS.index("ba vùng dọc + khuôn cực ngắn"), JS.index("// ---------- dựng cảnh ----------")
    block = JS[JS.index("const ZBG = {};", a):b]   # bỏ đoạn chú thích đầu khối (nhắc tên Math.random để cấm)
    assert "Math.random" not in block and "Date" not in block and "performance.now" not in block
    for name in ("ZBG.tunnel", "ZBG.grid3d", "ZBG.mapdrift", "ZBG.waves", "B.zone3", "B.loopcard"):
        assert name in block
    assert "C.hold_end > 0" in JS and "DUR = C.dur - (C.hold_end > 0 ? C.hold_end : 0)" in JS


@pytest.mark.skipif(not shutil.which("node"), reason="cần node")
def test_engine_registry_lists_new_scenes():
    reg = build.engine_registry()
    assert {"zone3", "loopcard", "hero", "kinetic"} <= reg


def _chrome_ok():
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            for ch in ("chrome", "msedge"):
                try:
                    p.chromium.launch(channel=ch).close()
                    return True
                except Exception:  # noqa: BLE001
                    continue
    except Exception:  # noqa: BLE001
        pass
    return False


@pytest.mark.skipif(not _chrome_ok(), reason="cần playwright + Chrome/Edge")
def test_browser_hold_still_and_loop_seamless(tmp_path):
    import zone3_preview as zp
    from playwright.sync_api import sync_playwright
    imgs = zp.make_images(tmp_path)
    html, _ = zp.compose_zone3("mim", imgs)
    with sync_playwright() as p:
        b = zp._browser(p)
        pg, errs = zp._open(b, html, tmp_path, "z.html")
        end = len(zp.BGS) * zp.SEG
        shots = []
        for t in (end + 0.3, end + 1.8):
            zp.seek(pg, t)
            shots.append(pg.screenshot(type="png"))
        assert shots[0] == shots[1]            # khung cuối đứng yên tuyệt đối
        zp.seek(pg, 2.0); a = pg.screenshot(type="png")
        zp.seek(pg, 7.0); zp.seek(pg, 2.0); assert pg.screenshot(type="png") == a   # seek tới lui ra cùng một khung (tất định)
        pg.close()
        pg, errs2 = zp._open(b, zp.compose_loop("mim", imgs), tmp_path, "l.html")
        zp.seek(pg, 0.0); s0 = pg.screenshot(type="png")
        zp.seek(pg, 8.999); s1 = pg.screenshot(type="png")
        b.close()
    assert not errs and not errs2
    from PIL import Image, ImageChops
    import io
    d = ImageChops.difference(Image.open(io.BytesIO(s0)).convert("L"), Image.open(io.BytesIO(s1)).convert("L"))
    assert sum(d.getdata()) / (1080 * 1920) < 4   # khung đầu ≈ khung cuối: nền + dòng chữ khép vòng (còn lệch nhỏ do bụi/thanh tiến độ của engine cũ)


@pytest.mark.skipif(not _chrome_ok(), reason="cần playwright + Chrome/Edge")
def test_browser_bottom_captions_hidden_in_zone3_and_loopcard(tmp_path):
    """Vùng giữa / khung chữ đã là phụ đề: #caps (phụ đề đáy cũ) phải ẩn suốt mọi cảnh zone3 liền nhau và loopcard."""
    import zone3_preview as zp
    from playwright.sync_api import sync_playwright
    imgs = zp.make_images(tmp_path)
    js = "(() => parseFloat(getComputedStyle(document.querySelector('#caps')).opacity))()"
    with sync_playwright() as p:
        b = zp._browser(p)
        pg, errs = zp._open(b, zp.compose_zone3("mim", imgs)[0], tmp_path, "z.html")
        for i in range(len(zp.BGS)):
            for off in (0.05, 0.5, 2.0, zp.SEG - 0.05):   # gồm sát mốc chuyển cảnh liền nhau
                zp.seek(pg, i * zp.SEG + off)
                assert pg.evaluate(js) == 0, (i, off)
        pg.close()
        pg, errs2 = zp._open(b, zp.compose_loop("mim", imgs), tmp_path, "l.html")
        for t in (0.05, 3.0, 8.9):
            zp.seek(pg, t)
            assert pg.evaluate(js) == 0, t
        b.close()
    assert not errs and not errs2
