"""Ba loại cảnh ghi tay ruler | flow | lanes (cách dựng 2, 3, 5 của ticket explainer 30/12): tham số, kit, engine, gói phụ trợ.
Chỉ thêm: Long cũ không có các type này nên khung không đổi (test_*_only_added)."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT)]
import autosplit  # noqa: E402
import build_long as b  # noqa: E402
import floor  # noqa: E402
import scene_kit as kit  # noqa: E402
import scene_params as sp  # noqa: E402
from tools import casewide_showreel as sr  # noqa: E402
from tools import visual_mix  # noqa: E402

ENGINE = Path(__file__).resolve().parents[1] / "motion" / "hf" / "assets" / "engine"
JS = (ENGINE / "casewide.js").read_text(encoding="utf-8")


def block(name: str) -> str:
    start = JS.index(f"/* ---------- {name}:")
    return JS[start:JS.index(f"/* ---------- hết {name} ---------- */")]


def common_checks(name: str, scene: dict):
    assert name in sp.SCENE_KEYS
    assert kit.check([scene], {"a": {}}) in ([], ["spec.imgs: ảnh 'a' không có cảnh nào dùng"])
    # chỉ ghi tay: không vào vòng xoay biến thể, Long cũ không bị chèn
    assert name not in b.SCENE_VARIANTS
    src = block(name)
    assert f"B.{name} = " in src and JS.count(f"B.{name} = ") == 1
    assert "Math.random" not in src and "Date." not in src and "rnd()" not in src
    # đồ hoạ dữ liệu, không tính là thẻ chữ
    m = visual_mix.measure(floor.visual_mix_scenes([("ch00", {"lines": ["một hai ba bốn năm sáu bảy tám"], "scenes": [scene]})]))
    assert m["text_seconds"] == 0
    assert name in b.FRAME_TYPES
    assert any(t == name for t, _, _ in sr.sample_catalog()) and sr.group_of(name) == "du-lieu"
    # cảnh đồ hoạ nhiều bậc được giữ tới 20 s và không bị autosplit chạy lại hoạt cảnh
    long_one = dict(scene, t0=0.0, t1=18.0)
    assert not [e for e in sp.validate_topic([("x", [long_one])], None)["errors"] if "thời lượng" in e]
    out, counts = autosplit.apply([dict(scene, at=0, bg="a")], [], 18.0, lambda v: v)
    assert len(out) == 1 and not counts


@pytest.mark.skipif(not shutil.which("node"), reason="cần node")
def test_js_syntax():
    assert subprocess.run(["node", "--check", str(ENGINE / "casewide.js")], capture_output=True).returncode == 0


def test_css_only_added():
    """Luật CSS của ba cảnh mới chỉ nhắm class riêng (.rl- .fl- .ln-): không đổi khung Long cũ."""
    css = (ENGINE / "casewide.css").read_text(encoding="utf-8")
    tail = css[css.index("/* ---------- ruler / flow / lanes"):css.index('/* ================= LOOK "collage"')]
    assert ".rl-" in tail and ".fl-" in tail and ".ln-" in tail
    tail = re.sub(r"/\*.*?\*/", "", tail, flags=re.S)
    for selector in re.findall(r"([^{}]+)\{", tail):
        assert all(re.match(r"(\.th-\w+ )?\.(rl|fl|ln)-", s.strip()) for s in selector.split(",")), selector


# ---------------- ruler ----------------
def ruler_scene(**k):
    return kit.ruler([("Sợi tóc", 80000, 0.5), ("Hồng cầu", 7000, 3.0), ("Nguyên tử", 0.2, 6.0)], unit="nm", **k)


def test_ruler_contract():
    s = ruler_scene(note="minh hoạ")
    assert s["type"] == "ruler" and s["dir"] == "in" and s["steps"][1] == {"t": "Hồng cầu", "v": 7000, "at": 3.0}
    common_checks("ruler", s)


def test_ruler_image_step_is_tracked():
    s = kit.ruler([{"t": "A", "v": 10, "at": 0.5, "img": "a"}, {"t": "B", "v": 1, "at": 2.0, "shape": "virus"}])
    assert kit.check([s], {"a": {}}) == []
    assert kit.check([s], {})   # ảnh chưa khai báo -> lỗi


@pytest.mark.parametrize("steps,direction", [
    ([("A", 1, 0.5)], "in"),                       # một bậc
    ([("A", 1, 0.5), ("B", 10, 2.0)], "in"),       # in: phải nhỏ dần
    ([("A", 10, 0.5), ("B", 1, 2.0)], "out"),      # out: phải lớn dần
    ([("A", 10, 0.5), ("B", 0, 2.0)], "in"),       # v > 0
])
def test_ruler_rejects(steps, direction):
    with pytest.raises(ValueError):
        kit.ruler(steps, direction=direction)
    bad = {"type": "ruler", "dir": direction, "steps": [{"t": t, "v": v, "at": a} for t, v, a in steps]}
    assert kit.check([bad])


def test_ruler_rejects_unknown_shape():
    s = ruler_scene()
    s["steps"][0]["shape"] = "blob"
    assert kit.check([s])


# ---------------- hết ruler ----------------


# ---------------- flow ----------------
def flow_scene(**k):
    return kit.flow(("Bạn trả", 100, 0.5), [("Tiền nhập hàng", 76.6, 2.0), ("Chi phí và thuế", 20.8, 4.0), {"t": "Lãi sau thuế", "v": 2.6, "at": 6.0, "acc": True}], unit="đồng", **k)


def test_flow_contract():
    s = flow_scene(title="100 đồng bạn trả", note="tính từ báo cáo")
    assert s["type"] == "flow" and s["source"] == {"t": "Bạn trả", "v": 100, "at": 0.5}
    assert s["out"][0] == {"t": "Tiền nhập hàng", "v": 76.6, "at": 2.0} and s["out"][2]["acc"]
    common_checks("flow", s)


@pytest.mark.parametrize("branches", [
    [("A", 76.6, 1.0), ("B", 20.8, 2.0)],                 # tổng hụt
    [("A", 90, 1.0), ("B", 20, 2.0)],                     # tổng lố
    [("A", 100, 1.0)],                                    # một nhánh
    [("A", 110, 1.0), ("B", -10, 2.0)],                   # số âm
    [(str(i), 100 / 7, 1.0) for i in range(7)],           # quá 6 nhánh
])
def test_flow_rejects(branches):
    with pytest.raises(ValueError):
        kit.flow(("N", 100, 0.5), branches)
    bad = {"type": "flow", "source": {"t": "N", "v": 100, "at": 0.5}, "out": [{"t": t, "v": v, "at": a} for t, v, a in branches]}
    assert kit.check([bad])


def test_flow_float_sum_ok():
    assert kit.check([kit.flow(("N", 0.3, 0.5), [("A", 0.1, 1.0), ("B", 0.2, 2.0)])]) == []


def test_flow_engine_guards_sum_and_reuses_dots():
    src = block("flow")
    assert "flowDots(" in src and "flow: tổng nhánh" in src


# ---------------- hết flow ----------------


# ---------------- lanes ----------------
def lanes_scene(**k):
    return kit.lanes(("2011", "2027"), ("Siri", [("2011", "Ra mắt", 0.5), ("2015", "Thêm 10 tiếng", 2.0)]),
                     ("Tiếng Việt", [("9/2026", "iOS 27.3", 4.0)]), meet_at=6.0, **k)


def test_lanes_contract():
    s = lanes_scene(title="Hai tuyến", meet_text="Gặp nhau")
    assert s["type"] == "lanes" and s["clock"] == {"from": "2011", "to": "2027"} and s["meetAt"] == 6.0
    assert s["a"]["ev"][0] == {"x": "2011", "text": "Ra mắt", "at": 0.5}
    s2 = kit.lanes(("2011", "2027"), ("A", [("2011", "a", 0.5)]), ("B", [("2026", "b", 1.0)]))
    assert kit.check([s2]) == []
    common_checks("lanes", s2)


def test_lanes_meet_anchor_resolved():
    assert "meetAt" in b.BLD.ANCHORS
    assert b.resolve({"meetAt": [2, "gặp"]}, lambda v: 7.5) == {"meetAt": 7.5}


@pytest.mark.parametrize("date,value", [("1955", 1955.0), ("7/1955", 1955.5), ("1955-07", 1955.5)])
def test_lanes_date_formats(date, value):
    assert abs(sp.lane_year(date) - value) < 0.01


def test_lanes_day_dates_and_bad_dates():
    assert sp.lane_year("28/3/1955") < sp.lane_year("29/3/1955") < sp.lane_year("4/1955")
    for bad in ("", "tháng ba", "13/1955", None):
        assert sp.lane_year(bad) is None


@pytest.mark.parametrize("change", [
    {"clock": {"from": "2026", "to": "2011"}},
    {"a": {"t": "A", "ev": []}},
    {"a": {"t": "A", "ev": [{"x": "2012", "text": "x", "at": 1}] * 5}},          # quá 4 sự kiện mỗi tuyến
    {"a": {"t": "A", "ev": [{"x": "1999", "text": "x", "at": 1}]}},              # ngoài trục
    {"breaks": [["2014", "2020"]]},                                              # sự kiện 2015 nằm trong đoạn ngắt
    {"breaks": [["2020", "2040"]]},                                              # ngắt ngoài trục
    {"meet": {"x": "2012"}},                                                     # sự kiện sau điểm gặp
])
def test_lanes_rejects(change):
    s = lanes_scene()
    s.update(change)
    assert kit.check([s])


def test_lanes_kit_raises_and_break_ok():
    with pytest.raises(ValueError):
        kit.lanes(("2011", "2026"), ("A", []), ("B", [("2020", "b", 1.0)]))
    assert kit.check([lanes_scene(breaks=[("2016", "2024")])]) == []


def test_lanes_engine_draws_break_mark():
    assert "ln-brk" in block("lanes")


# ---------------- hết lanes ----------------


def test_ruler_names_and_note_come_from_writer():
    """Tên bậc do người viết ghi (không rỗng); dòng ghi chú chỉ có khi khai note."""
    assert "note" not in ruler_scene() and "if (s.note)" in block("ruler") and "minh hoạ" not in block("ruler")
    s = ruler_scene()
    s["steps"][0]["t"] = "  "
    assert kit.check([s])


def test_lanes_break_tick_labels_point_outward():
    """Hai nhãn hai bên dấu ngắt trục canh ra ngoài, không dính nhau."""
    src = block("lanes")
    assert '? "end"' in src and '? "start"' in src
