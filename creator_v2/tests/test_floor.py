"""Sàn sản xuất của Long: 6 video đã đăng phải qua, 4 video hỏng ngày 11/10/2026 phải bị chặn."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "motion" / "long"))

import floor
import scenes_from


def _load(topic):
    d = ROOT / "data" / "long" / topic
    # Skip có lý do nếu thiếu BẤT KỲ file nào test thật sự đọc (spec + từng chương của topic này).
    if not (d / "spec.json").exists():
        pytest.skip(f"thiếu data/long/{topic}/spec.json: kịch bản Long chưa chuyển vào repo")
    spec = json.loads((d / "spec.json").read_text(encoding="utf-8"))
    absent = [f"{n}.json" for n in spec["chapters"] if not (d / f"{n}.json").exists()]
    if absent:
        pytest.skip(f"thiếu data/long/{topic}/: {', '.join(absent)}")
    return [(n, json.loads((d / f"{n}.json").read_text(encoding="utf-8"))) for n in spec["chapters"]]


@pytest.mark.parametrize("topic", ["yakuza", "mafia", "shanghai", "ripper", "kowloon", "golden"])
def test_published_longs_pass_the_floor(topic):
    assert floor.problems(_load(topic)) == []


def _text_only_video(n_lines=200, words=10):
    lines = [" ".join(["chữ"] * words) for _ in range(n_lines)]
    return [(f"ch{i:02d}", {"lines": lines[i::10], "scenes": scenes_from.scenes_from(lines[i::10], [])}) for i in range(10)]


def test_auto_kinetic_draft_is_refused():
    bad = floor.problems(_text_only_video())
    assert any("auto" in x for x in bad)
    assert any("ảnh khác nhau" in x and "stock, AI" in x for x in bad)   # sàn 40 đếm mọi ảnh tĩnh, không riêng ảnh tư liệu
    assert any("b-roll" in x for x in bad)
    assert any("nền trống" in x for x in bad)


def test_short_script_is_refused():
    chs = _load("golden")
    short = [(n, {**c, "lines": c["lines"][:5]}) for n, c in chs]
    assert any("âm tiết" in x for x in floor.problems(short))


def test_scenes_from_marks_unmarked_lines_as_draft():
    sc = scenes_from.scenes_from(["Câu không dấu đứng riêng một mình."], [])
    assert sc[0]["type"] == "kinetic" and sc[0]["auto"] is True


def test_so_chuong_khong_con_la_san():
    """23/12/2026, chủ kênh: "bao nhiêu chương hay hồi k quan trọng". Long CL ít chương không bị chặn VÌ số chương;
    độ dày vẫn do sàn âm tiết giữ, các sàn khác vẫn chặn bài toàn chữ."""
    lines = [" ".join(["chữ"] * 10) for _ in range(700)]                       # 7.000 âm tiết, trên sàn 5.000
    seven = [(f"ch{i:02d}", {"lines": lines[i::7], "scenes": scenes_from.scenes_from(lines[i::7], [])}) for i in range(7)]
    assert floor.measure(seven)["chapters"] == 7
    bad = floor.problems(seven)
    assert not any("chương" in x for x in bad)
    assert not any("âm tiết" in x for x in bad)
    assert any("b-roll" in x for x in bad)
    thin = [(n, {**c, "lines": c["lines"][:10]}) for n, c in seven]              # 700 âm tiết: mỏng thì vẫn bị chặn
    assert any("âm tiết" in x for x in floor.problems(thin))


def test_long_chuan_gop_con_7_chuong_van_qua():
    """Giữ nguyên nội dung của `golden`, chỉ gộp các chương thành 7: trước 23/12 cổng chặn đúng một lỗi "7 chương, sàn 10"."""
    chs = _load("golden")
    groups = [chs[i * len(chs) // 7:(i + 1) * len(chs) // 7] for i in range(7)]
    merged = [(g[0][0], {"lines": [ln for _, c in g for ln in c.get("lines", [])],
                         "scenes": [s for _, c in g for s in c.get("scenes", [])]}) for g in groups]
    assert floor.measure(merged)["chapters"] == 7
    assert floor.problems(merged) == []
