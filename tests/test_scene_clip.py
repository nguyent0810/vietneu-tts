"""Cảnh explainer chèn vào Long như một clip (tools/long/scene_clip.py, #1069)."""
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

import hf_batch_render as R
import hyperframes_bridge as HB
from tools.long import scene_clip as S

SR = 48000
SCRIPT = ["Câu mở.", "Mười hai chi chia **bốn nhóm**.", "Mỗi nhóm ba năm.", "Còn lại là Mùi.", "Câu sau cảnh.", "**Chương kế**", "Hết."]


def _segs(shift=0):
    out, t = [], shift
    for _ in SCRIPT:
        out.append({"start": round(t / SR, 3), "end": round((t + 2 * SR) / SR, 3), "s0": t, "s1": t + 2 * SR})
        t += 2 * SR + 24000
    return out


def _wav(path, segs):
    """Mỗi câu 2 giây: từng cụm tiếng 0,2 s cách nhau 0,05 s."""
    y = np.zeros(segs[-1]["s1"] + SR, dtype="float32")
    for s in segs:
        k = np.arange(2 * SR)
        y[s["s0"]:s["s1"]] = np.sin(k * .05) * .4 * ((k / SR) % .25 < .2)
    sf.write(path, y, SR)
    path.with_suffix(".json").write_text(json.dumps({"segments": segs, "duration_s": len(y) / SR}), encoding="utf-8")
    return len(y) / SR


@pytest.fixture
def row(tmp_path):
    js = tmp_path / "canh.js"
    js.write_text("export async function init(st) { return t => st.captions(t); }", encoding="utf-8")
    return {"id": "thu", "lane": "long", "series": "fs", "style": "studio_long", "chapters": True, "script": list(SCRIPT),
            "media": {"1": {"kind": "image", "query": "núi"}, "2": {"kind": "explainer", "scene": str(js), "until": 4,
                      "sfx": [{"at": 4, "word": "Mùi", "s": "chime"}]}}, "visuals": {}}


@pytest.fixture
def shots(monkeypatch):
    """capture giả: ghi mp4 và sổ chữ, nhớ số lần gọi."""
    calls = []

    def fake(job, out):
        calls.append(json.loads((job / "timing.json").read_text(encoding="utf-8")))
        out.write_bytes(b"mp4")
        (job / "texts.json").write_text('{"1.00": [["NHỎ", 900, 300, 990, 320, 20, 1]]}', encoding="utf-8")
    monkeypatch.setattr(S, "capture", fake)
    return calls


def test_plan_without_scene_is_untouched(tmp_path):
    row = {"id": "cu", "script": SCRIPT, "media": {"1": {"kind": "image", "query": "núi"}}, "sound": {"fx": []}}
    assert S.declare(row) is row
    assert S.render(row, tmp_path, tmp_path / "khong_co.wav") is row
    assert list(tmp_path.iterdir()) == []


def test_plan_without_scene_keeps_holds_and_chapter_key():
    lines = [{"sentence_id": i + 1, "start": 50 + i * 5, "end": 55 + i * 5} for i in range(6)]
    specs = {"1": {"kind": "local", "path": "a.mp4", "until": 2}}          # until chỉ có nghĩa với cảnh explainer
    assert HB.media_holds(lines, {1}, media_specs=specs) == HB.media_holds(lines, {1})


def test_declare_moves_sfx_and_fills_frame(row):
    row["sound"] = {"preset_long": "C", "fx": [{"at": 1, "s": "bell"}]}
    out = S.declare(row)
    assert out["media"]["2"]["layout"] == "full" and "sfx" not in out["media"]["2"]
    assert [x["s"] for x in out["sound"]["fx"]] == ["bell", "chime"]
    assert "sfx" in row["media"]["2"] and len(row["sound"]["fx"]) == 1     # plan gốc không bị sửa


@pytest.mark.parametrize("change, why", [
    (lambda r: r["media"]["2"].update(scene="khong/co.js"), "không thấy file"),
    (lambda r: r["media"]["2"].update(until=9), "ngoài kịch bản"),
    (lambda r: r["media"]["2"].update(until=6), "tiêu đề chương"),
    (lambda r: r["media"].update({"3": {"kind": "image", "query": "sông"}}), "câu 3 đã khai"),
    (lambda r: r["visuals"].update({"2": {"type": "word", "text": "x"}}), "câu 2 đã khai"),
])
def test_declare_reports_bad_ranges(row, change, why):
    change(row)
    with pytest.raises(ValueError, match=why):
        S.declare(row)


def test_timing_follows_voice_and_covers_the_range(row, tmp_path):
    segs = _segs()
    total = _wav(tmp_path / "a.wav", segs)
    tm = S.timing(SCRIPT, segs, 2, 4, total, tmp_path / "a.wav", tmp_path)
    assert [ln["text"] for ln in tm["lines"]] == ["Mười hai chi chia bốn nhóm.", "Mỗi nhóm ba năm.", "Còn lại là Mùi."]
    assert tm["lines"][0]["start"] == 0 and tm["lines"][1]["start"] == 2.5
    words = [w["t"] for ln in tm["lines"] for w in ln["words"]]
    assert words == sorted(words) and all(ln["start"] <= w["t"] < ln["end"] for ln in tm["lines"] for w in ln["words"])
    # clip của bridge dài tới đầu câu kế + 0,6 s: phim phải dài hơn thế, tròn khung
    assert tm["duration"] >= segs[4]["start"] - segs[1]["start"] + .6
    assert abs(tm["duration"] * 30 - round(tm["duration"] * 30)) < .01
    assert tm["ngoai"] and tm["kho"] == "ngang"


def test_timing_ignores_position_in_the_video(tmp_path):
    a, b = _segs(), _segs(shift=7 * SR + 1234)
    ta, tb = _wav(tmp_path / "a.wav", a), _wav(tmp_path / "b.wav", b)
    assert S.timing(SCRIPT, a, 2, 4, ta, tmp_path / "a.wav", tmp_path) == S.timing(SCRIPT, b, 2, 4, tb, tmp_path / "b.wav", tmp_path)


def test_render_caches_by_scene_and_voice(row, tmp_path, shots, capsys):
    wav = tmp_path / "thu.wav"
    _wav(wav, _segs())
    out = S.render(S.declare(row), tmp_path, wav)
    spec = out["media"]["2"]
    assert Path(spec["path"]).parent.parent.name == "thu_chapters" and spec["sig"]
    assert "20px" in capsys.readouterr().out                               # sổ chữ in thành cảnh báo, không chặn
    job = Path(spec["path"]).parent
    assert "LongStage.prototype.captions" in (job / "scene.js").read_text(encoding="utf-8")
    assert S.render(S.declare(row), tmp_path, wav)["media"]["2"] == spec and len(shots) == 1
    (job / "texts.json").unlink()                                          # sổ chữ mất: dựng lại, không làm dừng cả lô
    assert S.render(S.declare(row), tmp_path, wav)["media"]["2"] == spec and len(shots) == 2
    (tmp_path / "canh.js").write_text("export async function init(st) { return () => {}; }", encoding="utf-8")
    assert S.render(S.declare(row), tmp_path, wav)["media"]["2"]["sig"] != spec["sig"] and len(shots) == 3


def test_extra_line_before_the_scene_keeps_the_clip(row, tmp_path, shots):
    wav, later = tmp_path / "thu.wav", tmp_path / "sau.wav"
    segs = _segs()
    _wav(wav, segs)
    first = S.render(S.declare(row), tmp_path, wav)["media"]["2"]
    first_seg, step = segs[0], segs[1]["s0"] - segs[0]["s0"]
    moved = [first_seg] + [{**x, "s0": x["s0"] + step, "s1": x["s1"] + step, "start": (x["s0"] + step) / SR,
                            "end": (x["s1"] + step) / SR} for x in segs]
    _wav(later, moved)
    spec = {**row["media"]["2"], "until": 5, "sfx": []}
    out = S.render(S.declare({**row, "script": [SCRIPT[0], *SCRIPT], "media": {"3": spec}}), tmp_path, later)["media"]["3"]
    assert (out["path"], out["sig"]) == (first["path"], first["sig"]) and len(shots) == 1


def test_stock_mix_stays_out_of_the_scene():
    from tools.long_media_mix import enrich_stock
    script = ["Mở bài một câu dài vừa phải thôi nhé."] + [f"Dòng sông và núi rừng trong mưa đêm số {i} chảy mãi." for i in range(2, 30)]
    scene = {"kind": "explainer", "scene": "s.js", "until": 22}
    plan = {"id": "x", "series": "fs", "lane": "long", "style": "studio_long", "script": script, "visuals": {},
            "media_mix": {"stock_video_share": .4, "stock_image_share": .4}, "media": {"16": dict(scene)}}
    beats = [{"b": 1, "role": "BREATH", "source": "pexels", "lines": [16, 17]}, {"b": 2, "role": "PLACE", "source": "pexels", "lines": [19, 20]}]
    enrich_stock(plan, "fs", [(i * 8., i * 8. + 7.5) for i in range(len(script))], {}, beats=beats, bible={})
    assert plan["media"]["16"] == scene and not any(str(k) in plan["media"] for k in range(17, 23))


def test_remix_does_not_need_the_scene_file(row):
    row["media"]["2"]["scene"] = "da/doi/cho.js"
    assert S.declare(row, need_file=False)["sound"]["fx"]


def test_failed_capture_leaves_no_stale_clip(row, tmp_path, monkeypatch):
    wav = tmp_path / "thu.wav"
    _wav(wav, _segs())

    def boom(job, out):
        raise ValueError('cue: không thấy "Tuất"')
    monkeypatch.setattr(S, "capture", boom)
    with pytest.raises(ValueError, match="cảnh câu 2.*Tuất"):
        S.render(S.declare(row), tmp_path, wav)
    assert not list(tmp_path.rglob("khoa.txt"))


def test_scene_holds_exactly_its_range():
    lines = [{"sentence_id": i + 1, "start": 100 + i * 9, "end": 108 + i * 9} for i in range(7)]
    media = {"2": {"kind": "explainer", "until": 5}}                       # 36 giây: quá trần giữ ảnh 22 giây
    assert HB.media_holds(lines, {2}, media_specs=media) == {1: 4}


def test_lines_under_a_scene_are_not_bare(row):
    long_row = {**row, "script": ["Mở."] + [f"Câu {i}." for i in range(2, 14)] + ["Câu trơ."],
                "media": {"1": {"kind": "image", "query": "núi"}, "2": {"kind": "explainer", "until": 13}}}
    assert R.bare_lines(long_row) == [14]


def test_text_warnings_name_the_problem():
    box = {"1.00": [["được", 900, 300, 1100, 350, 46, 1], ["mép", 1800, 300, 1900, 350, 46, 1], ["dưới", 800, 900, 1000, 950, 46, 1],
                    ["nhãn", 100, 60, 300, 100, 32, 1], ["ẩn", 1800, 300, 1990, 350, 10, .1]]}
    got = S.text_warnings(box)
    assert len(got) == 3
    assert "vùng an toàn" in got[0] and "phụ đề" in got[1] and "nhãn kênh" in got[2]


def test_bridge_builds_one_still_clip_for_the_range(tmp_path, monkeypatch):
    """HTML thật của bridge: một thẻ video phủ trọn dải, không phóng to, đúng một lớp phụ đề của Long."""
    import re
    import uuid
    monkeypatch.setattr(HB, "HF_ASSETS", tmp_path / "assets")
    script = SCRIPT[:5]
    segs = _segs()[:5]
    wav = tmp_path / "thu.wav"
    total = _wav(wav, segs)
    (tmp_path / "thu.txt").write_text("\n".join(script) + "\n", encoding="utf-8")
    (tmp_path / "canh.mp4").write_bytes(uuid.uuid4().bytes)
    media = {"2": {"kind": "explainer", "scene": "canh.js", "until": 4, "layout": "full", "path": str(tmp_path / "canh.mp4")}}
    res = HB.render(tmp_path / "thu.txt", wav, "fs", tmp_path / "thu.mp4", lane="long", style="laban_long", media=media,
                    opts={"prepare_only": True})
    html, var = (tmp_path.__class__(res[k]) for k in ("composition", "variables"))
    try:
        tag, = re.findall(r"<video[^>]*>", html.read_text(encoding="utf-8"))
        lines = json.loads(json.loads(var.read_text(encoding="utf-8"))["lines"])
    finally:
        html.unlink()
        var.unlink()
    assert 'data-start="2.5"' in tag and 'data-duration="8.1"' in tag and "loop" not in tag     # 3 câu + mờ sang câu kế
    assert lines[1]["media_end"] == segs[4]["start"] and [ln.get("media_cont") for ln in lines] == [None, None, 2, 2, None]
    assert lines[1]["media"]["shots"] == [{"at": 2, "preset": "slow_zoom", "scale_from": 1.0, "scale_to": 1.0, "pan": 0.0}]
    assert S.timing(script, segs, 2, 4, total, wav, tmp_path)["duration"] >= 8.1
