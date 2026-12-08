"""Cổng html cũ: render không được dùng lại composition sinh từ chNN.json/spec.json đã đổi (sự cố 07/12)."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "motion"), str(ROOT / "motion" / "stier"), str(ROOT)]
import build_long as BL  # noqa: E402


@pytest.fixture
def topic(tmp_path, monkeypatch):
    sd, hf = tmp_path / "data", tmp_path / "hf"
    (hf / "compositions" / "long").mkdir(parents=True)
    sd.mkdir()
    (sd / "ch01.json").write_text('{"scenes": [{"vid": "1"}]}', encoding="utf-8")
    (sd / "spec.json").write_text('{"chapters": ["ch01"]}', encoding="utf-8")
    monkeypatch.setattr(BL, "paths", lambda t: (sd, tmp_path / "out"))
    monkeypatch.setattr(BL, "HF", hf)
    return sd, hf / "compositions" / "long" / "t_ch01.html"


def _write_html(comp, with_hash=True):
    tail = f"\n<!-- {BL.SRC_HASH_TAG} {BL.chapter_src_hash('t', 'ch01')} -->\n" if with_hash else "\n"
    comp.write_text("<html></html>" + tail, encoding="utf-8")


def test_fresh_html_passes(topic):
    _write_html(topic[1])
    assert BL.stale_html_problems("t", ["ch01"]) == ([], [])
    BL._refuse_stale_html("t", [("ch01", {})])


def test_changed_scene_json_blocks_with_html_command(topic):
    sd, comp = topic
    _write_html(comp)
    (sd / "ch01.json").write_text('{"scenes": [{"vid": "2"}]}', encoding="utf-8")
    with pytest.raises(SystemExit, match="build_long.py t html ch01"):
        BL._refuse_stale_html("t", [("ch01", {})])


def test_changed_spec_blocks_and_only_filters(topic):
    sd, comp = topic
    _write_html(comp)
    (sd / "spec.json").write_text('{"chapters": ["ch01"], "dark_ok": ["1"]}', encoding="utf-8")
    with pytest.raises(SystemExit):
        BL._refuse_stale_html("t", [("ch01", {})])
    BL._refuse_stale_html("t", [("ch01", {})], only=["ch02"])   # chương không được render thì bỏ qua


def test_old_html_without_hash_warns_only(topic, capsys):
    sd, comp = topic
    _write_html(comp, with_hash=False)
    os.utime(comp, (1_000_000, 1_000_000))   # html cũ hơn json
    BL._refuse_stale_html("t", [("ch01", {})])
    assert "src-hash" in capsys.readouterr().out
