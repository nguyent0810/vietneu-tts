"""Cảnh `canvas` (ghi tay): ba cảnh canvas 2D nhận dữ liệu. Tham số, kit, neo mốc, nạp script theo chương, ảnh của cảnh hồ sơ."""
import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT)]
import anchors  # noqa: E402
import autosplit  # noqa: E402
import build_long as b  # noqa: E402
import canvas_scene as cv  # noqa: E402
import factcheck_lint  # noqa: E402
import floor  # noqa: E402
import preflight  # noqa: E402
import scene_kit as kit  # noqa: E402
import scene_params as sp  # noqa: E402
from tools import casewide_showreel as sr  # noqa: E402
from tools import visual_mix  # noqa: E402

ENGINE = ROOT / "motion" / "hf" / "assets" / "engine"


def sample(canh: str, name: str) -> dict:
    """Data mẫu đi kèm cảnh, bỏ phần chỉ dành cho demo (ảnh giữ chỗ)."""
    d = json.loads((ENGINE / "canh" / canh / "data" / f"{name}.json").read_text(encoding="utf-8"))
    for key in ("kho",):
        d.pop(key, None)
    for key in ("src", "giu_cho"):
        d.get("anh", {}).pop(key, None)
    return d


def ck(**kw) -> dict:
    return kit.canvas(cv.CK, sample(cv.CK, "a_luong_ngang"), at=0, **kw)


def cl() -> dict:
    return kit.canvas(cv.CL, sample(cv.CL, "a_nguoi_ngang"), at=0, img="a")


def mim() -> dict:
    return kit.canvas(cv.MIM, sample(cv.MIM, "a_ma_vach_ngang"), at=0)


def errors(scene, imgs=None) -> list[str]:
    return sp.validate_topic([("ch00", [scene])], imgs, None)["errors"]


@pytest.mark.parametrize("make", [ck, cl, mim])
def test_contract(make):
    s = make()
    assert kit.check([s], {"a": {}}) in ([], ["spec.imgs: ảnh 'a' không có cảnh nào dùng"])
    m = visual_mix.measure(floor.visual_mix_scenes([("ch00", {"lines": ["một hai ba bốn năm sáu bảy tám"], "scenes": [s]})]))
    assert m["text_seconds"] == 0
    assert "canvas" in b.FRAME_TYPES and "canvas" not in b.SCENE_VARIANTS


def test_every_shipped_sample_is_valid_in_landscape():
    for canh in cv.CANVAS_SCENES:
        for f in sorted((ENGINE / "canh" / canh / "data").glob("*.json")):
            img = "a" if canh in cv.PHOTO_SCENES else None
            kit.canvas(canh, sample(canh, f.stem), img=img)


def test_engine_knows_canvas():
    assert "canvas" in preflight.engine_scene_types(b)
    assert any(t == "canvas" for t, _, _ in sr.sample_catalog()) and sr.group_of("canvas") == "du-lieu"


@pytest.mark.skipif(not shutil.which("node"), reason="cần node")
@pytest.mark.parametrize("path", ["casewide.js", *[f"canh/{c}/scene.js" for c in cv.CANVAS_SCENES]])
def test_js_syntax(path):
    assert subprocess.run(["node", "--check", str(ENGINE / path)], capture_output=True).returncode == 0


def test_unknown_canh():
    bad = {"type": "canvas", "canh": "khong-co", "data": {}}
    assert any("khong-co" in e for e in errors(bad))
    with pytest.raises(ValueError):
        kit.canvas("khong-co", {})


def test_ck_total_tolerance():
    data = sample(cv.CK, "a_luong_ngang")   # 8.6 + 4.2 + 1.53 + 34.27 = 48.6
    data["con_lai"]["so"] = 34.27 + 48.6 * 0.0019
    kit.canvas(cv.CK, data)
    data["con_lai"]["so"] = 34.27 + 48.6 * 0.0021
    with pytest.raises(ValueError, match="0,2%"):
        kit.canvas(cv.CK, data)
    assert any("0,2%" in e for e in errors({"type": "canvas", "canh": cv.CK, "data": data}))


@pytest.mark.parametrize("change,word", [
    (lambda d: d.update(kho="doc"), "khổ ngang"),
    (lambda d: d.update(da="am"), "data.da"),
    (lambda d: d["phan"][0].pop("at"), "at"),
    (lambda d: d["phan"][1].update(at=2.0), "tăng dần"),
])
def test_ck_rejects(change, word):
    data = sample(cv.CK, "a_luong_ngang")
    change(data)
    with pytest.raises(ValueError, match=word):
        kit.canvas(cv.CK, data)


def test_mim_rejects_wire_to_missing_block():
    data = sample(cv.MIM, "a_ma_vach_ngang")
    data["day"][0]["toi"] = "nhầm"
    with pytest.raises(ValueError, match="nhầm"):
        kit.canvas(cv.MIM, data)


@pytest.mark.parametrize("seconds,ok", [(3.9, False), (4.0, True), (19.6, True), (19.7, False)])
def test_duration(seconds, ok):
    data = sample(cv.CK, "c_lon_bia_ngang")
    data["phan"][0]["at"], data["con_lai"]["at"] = 1.0, 2.0
    s = {"type": "canvas", "canh": cv.CK, "data": data, "t0": 10.0, "t1": 10.0 + seconds}
    assert (not [e for e in errors(s) if "thời lượng" in e]) is ok


def test_not_autosplit():
    s = ck()
    out, counts = autosplit.apply([s], [], 19.0, lambda v: v)
    assert len(out) == 1 and not counts


def lines():
    words = lambda start, text: [{"w": w, "t": start + i * 0.5, "d": 0.4} for i, w in enumerate(text.split())]  # noqa: E731
    return [{"start": 0.2, "end": 3.0, "text": "mở đầu câu chuyện", "words": words(0.2, "mở đầu câu chuyện")},
            {"start": 6.0, "end": 12.0, "text": "công ty đóng rồi thuế", "words": words(6.0, "công ty đóng rồi thuế")}]


def chapter():
    data = sample(cv.CK, "a_luong_ngang")
    data["dai"] = 99
    data["phan"][0]["at"] = 3                     # số nguyên trong data = GIÂY, không phải chỉ số câu
    data["phan"][1]["at"] = [1, "đóng"]           # neo lời: 7.0 s của chương
    data["phan"][2]["at"] = [1, "thuế", 0, 0.5]
    data["con_lai"]["at"] = 9.5
    return {"lines": [x["text"] for x in lines()], "scenes": [
        {"type": "photo", "at": 0, "img": "a"},
        {"type": "canvas", "canh": cv.CK, "data": data, "at": [0, "câu"]}]}


def test_plan_turns_cues_into_seconds_from_scene_start():
    ch = chapter()
    raw = copy.deepcopy(ch["scenes"])
    s = b.plan(ch, lines(), 15.0)[1]
    t0 = 0.2 + 2 * 0.5
    assert s["t0"] == pytest.approx(t0) and s["data"]["dai"] == pytest.approx(15.0 - t0)
    assert [q["at"] for q in s["data"]["phan"]] == pytest.approx([3, 7.0 - t0, 8.5 - t0], abs=1e-3)
    assert s["data"]["con_lai"]["at"] == 9.5
    assert ch["scenes"] == raw                     # spec gốc không bị sửa
    assert not b.unresolved_cues(s) and not errors(s)


def test_plan_reports_missing_word_and_cue_outside_scene():
    ch = chapter()
    ch["scenes"][1]["data"]["phan"][1]["at"] = [1, "vắng"]
    with pytest.raises(ValueError, match="vắng"):
        b.plan(ch, lines(), 15.0)
    ch = chapter()
    ch["scenes"][1]["data"]["con_lai"]["at"] = 30
    assert any("ngoài cảnh" in e for e in errors(b.plan(ch, lines(), 15.0)[1]))


def test_anchor_lint_reads_word_cues_only():
    ch = chapter()
    assert anchors.check(ch["lines"], ch["scenes"]) == []
    ch["scenes"][1]["data"]["phan"][1]["at"] = [1, "vắng"]
    assert any("vắng" in e for e in anchors.check(ch["lines"], ch["scenes"]))


def test_factcheck_reads_visible_text_not_technical_keys():
    text = " ".join(factcheck_lint._display_strings([mim()]))
    assert "Dãy số" in text and "ma_vach" not in text and cv.MIM not in text and "quet" not in text
    assert factcheck_lint._display_strings([ck()]) == []      # ví dụ giả định ghi trong gia_dinh


def test_script_loaded_only_in_chapters_that_use_it():
    plain = b.html_for()
    assert "engine/canh/" not in plain and plain == b.HTML
    assert cv.used([{"type": "photo"}]) == ()
    used = cv.used([mim(), mim(), {"type": "photo"}])
    assert used == (cv.MIM,)
    html = b.html_for(canh=used)
    assert html.count(f'<script src="assets/engine/canh/{cv.MIM}/scene.js"></script>') == 1
    assert html.index(cv.MIM) < html.index('engine/casewide.js')
    assert cv.CK not in html and cv.CL not in html
    assert (ROOT / "motion" / "hf" / "assets" / "engine" / "canh" / cv.MIM / "scene.js").is_file()


def test_photo_scene_needs_a_topic_image():
    data = sample(cv.CL, "a_nguoi_ngang")
    with pytest.raises(ValueError, match="img="):
        kit.canvas(cv.CL, data)
    assert errors(cl(), {})                                              # khoá chưa khai trong spec.imgs
    assert any("thiếu ảnh" in e for e in cv.attach("ch00", [cl()], {}))
    for extra in ({"giu_cho": "nguoi"}, {"src": "data:image/png;base64,AA"}):
        bad = copy.deepcopy(data)
        bad["anh"].update(extra)
        with pytest.raises(ValueError):
            kit.canvas(cv.CL, bad, img="a")


def test_photo_is_injected_credited_and_counted():
    s = cl()
    s["data"].pop("ghi_cong")
    s["data"].pop("anh")
    imgs = {"a": {"src": "assets/long/t/img/a.jpg", "w": 800, "h": 1000, "lic": "CC BY-SA 3.0", "by": "Ai Đó", "pd": False}}
    assert cv.attach("ch00", [s], imgs) == []
    assert s["data"]["anh"] == {"mat": [0.5, 0.4], "src": "assets/long/t/img/a.jpg"}
    assert s["data"]["ghi_cong"] == "ẢNH: AI ĐÓ · CC BY-SA 3.0" and s["credit"] is False
    assert not errors(s, imgs)                                           # sau khi gắn src vẫn qua cổng
    assert floor._imgs(s) == ["a"] and list(sp._image_refs(s)) == ["a"]
    assert "a" in list(b._scene_image_keys(s))
    assert floor.measure([("ch00", {"lines": [], "scenes": [s]})])["imgs"] == 1


@pytest.mark.parametrize("make", [ck, cl, mim])
def test_sfx_follows_cues(tmp_path, make):
    import sfx_long
    s = dict(make(), t0=0.0, t1=14.0)
    if s["canh"] == cv.CL:
        s["img"] = "a"
    sfx_long.build({"dur": 14.0, "seed": 7, "scenes": [s], "lines": [], "theme": None}, tmp_path / "sfx.wav")
    assert (tmp_path / "sfx.wav").stat().st_size > 1000
