"""Cổng clip tối: clip gần đen bị chặn trước render (Mars/Sorge 07/12: blackdetect bắt 3-14 s đen ở final)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motion" / "long"))
import clip_sheet as CS  # noqa: E402


def _topic(tmp_path, scenes, spec=None):
    data, out = tmp_path / "data", tmp_path / "out"
    (out / "broll").mkdir(parents=True)
    data.mkdir()
    (data / "ch00.json").write_text(json.dumps({"scenes": scenes}), encoding="utf-8")
    (data / "spec.json").write_text(json.dumps(spec or {}), encoding="utf-8")
    for s in scenes:
        if s.get("vid"):
            (out / "broll" / f"{s['vid']}.mp4").write_bytes(b"v")
    return data, out


LUMA = {"1.mp4": 10.0, "2.mp4": 90.0, "3.mp4": 5.0}


def _measure(p):
    return LUMA[p.name]


def test_flags_dark_scene_and_names_it(tmp_path):
    data, out = _topic(tmp_path, [{"type": "broll", "vid": "2"}, {"type": "broll", "vid": "1"}])
    bad = CS.dark_clips(data, out, measure=_measure)
    assert len(bad) == 1 and "ch00 cảnh 1" in bad[0] and "clip 1" in bad[0]


def test_chapter_card_and_whitelist_exempt(tmp_path):
    data, out = _topic(tmp_path, [{"type": "chapter", "vid": "3"}, {"type": "broll", "vid": "1"}], {"dark_ok": ["1"]})
    assert CS.dark_clips(data, out, measure=_measure) == []


def test_cache_avoids_remeasure(tmp_path):
    data, out = _topic(tmp_path, [{"type": "broll", "vid": "1"}])
    calls = []
    CS.dark_clips(data, out, measure=lambda p: calls.append(p) or 10.0)
    CS.dark_clips(data, out, measure=lambda p: calls.append(p) or 10.0)
    assert len(calls) == 1


def test_mark_ok_refuses_dark(tmp_path, monkeypatch):
    data, out = _topic(tmp_path, [{"type": "broll", "vid": "1"}])
    (out / "qa_clips.jpg").write_bytes(b"x")
    monkeypatch.setattr(CS, "clip_luma", lambda p: 10.0)
    try:
        CS.mark_ok("t", data=data, out=out)
        assert False
    except SystemExit as e:
        assert "gần đen" in str(e) and "clip 1" in str(e)
