import json
import subprocess
from pathlib import Path

import pytest

from tools.long import media_plan as M, qa_gate as Q


def test_clips_ref_normalizes_keyword_markup_and_whitespace():
    assert M._line_of({"script": ["Một **Thiên Hà Thủy**   hiện lên."]}, "Một Thiên Hà Thủy hiện lên.") == 1


def test_clips_returns_failure_for_unresolved_ref(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(M, "load", lambda _pid: ({}, {"script": ["Câu A."], "clip_todo": {"Câu B.": "clip_01"}}))
    assert M.cmd_clips("L_x", False) == 1
    assert "không thấy câu" in capsys.readouterr().out


def test_mix_keeps_existing_media_mix(monkeypatch):
    row = {"script": [], "media": {}, "visuals": {}, "media_mix": {"enabled": True, "stock_video_share": .2, "owner": "Lead"}}
    monkeypatch.setattr(M, "load", lambda _pid: ({}, row))
    monkeypatch.setattr(M, "_mix_data_visuals", lambda *_: 0)
    monkeypatch.setattr("library.tools.plan_enrich.line_spans", lambda _r: ([], {}))
    import tools.long_media_mix
    monkeypatch.setattr(tools.long_media_mix, "enrich_stock", lambda *_: None)
    monkeypatch.setattr("hf_batch_render.visual_mix_scenes", lambda _r: [])
    M.cmd_mix("L_x", False)
    assert row["media_mix"]["stock_video_share"] == .2
    assert row["media_mix"]["owner"] == "Lead"


def test_mix_does_not_touch_script_after_render(tmp_path, monkeypatch):
    import tools.long_media_mix as stock
    import hf_batch_render
    filler = " ".join(["lời"] * 130)
    script = [filler, "Chúng ta cùng xem Thiên Hà Thủy trong trường hợp này."]
    row = {"script": script.copy(), "media": {}, "visuals": {}, "series": "fs"}
    monkeypatch.setattr(M, "DATA", tmp_path)
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "L_x.script.sha1").write_text("rendered")
    monkeypatch.setattr(M, "load", lambda _pid: ({}, row))
    monkeypatch.setattr(M, "_mix_data_visuals", lambda *_: 0)
    monkeypatch.setattr(M, "_factpack", lambda _pid: "Thiên Hà Thủy")
    monkeypatch.setattr("library.tools.plan_enrich.line_spans", lambda _r: ([], {}))
    monkeypatch.setattr(stock, "enrich_stock", lambda *_: None)
    monkeypatch.setattr(hf_batch_render, "visual_mix_scenes", lambda _r: [])
    M.cmd_mix("L_x", False)
    assert row["script"] == script


def test_mix_does_not_make_keyword_only_line_a_heading(monkeypatch):
    assert M._mark_keyword("Tam Tai", 0, 7) == "Tam Tai"


def test_todo_includes_missing_flow_first_frame(tmp_path, monkeypatch):
    grok = tmp_path / "grok" / "x"
    grok.mkdir(parents=True)
    (grok / "prompt.md").write_text("## ai_001.png — câu 1\n- Prompt (EN): first frame\n")
    (grok / "clips.md").write_text("Khung đầu `ai_001.png`\n")
    monkeypatch.setattr(M, "GROK", tmp_path / "grok")
    monkeypatch.setattr(M, "ROOT", tmp_path)
    monkeypatch.setattr(M, "bare_lines", lambda _r: [])
    monkeypatch.setattr(M, "media_rel", lambda _pid: "media/x/")
    row = {"script": ["Câu."], "media": {"1": {"kind": "local", "path": "media/x/clip_01.mp4"}}, "clip_todo": {"Câu.": "clip_01"}}
    assert M.todo_lines("L_x", row) == ["x/ai_001 | first frame"]


def test_qa_blocks_plan_change_after_approval(tmp_path, monkeypatch):
    monkeypatch.setattr(Q, "DATA", tmp_path)
    (tmp_path / "out").mkdir()
    plan = tmp_path / "plan_L_x.json"
    plan.write_text(json.dumps({"id": "L_x", "script": ["before"], "media": {}, "visuals": {}, "title": "x"}))
    approved_hash = Q.plan_digest("L_x")
    plan.write_text(json.dumps({"id": "L_x", "script": ["after"], "media": {}, "visuals": {}, "title": "x"}))
    mp4 = tmp_path / "out" / "L_x.mp4"
    mp4.write_bytes(b"render")
    qa = tmp_path / "out" / "L_x.qa_gate.json"
    qa.write_text(json.dumps({"approved": True, "mp4_sha256": Q.mp4_digest(mp4), "plan_sha256": approved_hash}))
    assert "plan" in Q.upload_block_reason("L_x", mp4)


def test_upload_only_is_exact_and_hold_needs_flag():
    from tools.publish.upload_long import filter_only_ids, skip_held
    rows = [{"id": "L_fs_t11_ty"}, {"id": "L_fs_t11_ty2"}]
    assert filter_only_ids(rows, "L_fs_t11_ty,L_fs_other") == rows[:1]
    assert skip_held({"hold": "lead review"})
    assert not skip_held({"hold": "lead review"}, include_hold=True)
    source = Path("tools/publish/upload_long.py").read_text()
    assert "--include-hold" in source


def test_hf_batch_only_exact_with_explicit_prefix_mode():
    from hf_batch_render import select_rows
    rows = [{"id": "L_fs_01"}, {"id": "L_fs_01b"}]
    assert select_rows(rows, "L_fs_01") == rows[:1]
    assert select_rows(rows, "L_fs_01", prefix=True) == rows
    source = Path("hf_batch_render.py").read_text()
    assert "--prefix" in source
    assert "r.get(\"id\") == only" in source


def test_render_runner_recognizes_localized_disk_error(tmp_path):
    source = Path("tools/long/render_long.sh").read_text()
    assert "disk_error_gate.sh" in source
    assert "đĩa không đủ chỗ" in Path("tools/long/disk_error_gate.sh").read_text()
    log = tmp_path / "disk.log"
    log.write_text("đĩa không đủ chỗ: còn 1 GB, cần ~8 GB")
    result = subprocess.run(["bash", "tools/long/disk_error_gate.sh", str(log)], check=False)
    assert result.returncode == 3


def test_render_runner_is_bash_safe_and_deterministic_errors_do_not_retry():
    source = Path("tools/long/render_long.sh").read_text()
    assert 'exec zsh "$0" "$@"' in source
    assert "HyperFramesError" in source and "câu [0-9]+:" in source


def test_fixture_dan_mui_relation_is_corrected():
    source = Path("tests/test_media_plan.py").read_text()
    assert "| tam hợp |" not in source


def test_c4_silent_gap_measurement_reproducible():
    from hf_sound import build_sfx_layer
    lines = [{"text": "a", "start": 0.0, "end": .2}, {"text": "b", "start": .66, "end": .86}]
    words = [{"word": "a", "start": 0.0, "end": .2}, {"word": "b", "start": .66, "end": .86}]
    _, events = build_sfx_layer(lines, "fs", 2.0, {"sfx_events": [{"time": .3, "name": "bell", "gain": .01}], "sfx_density_per_min": 99}, 1.0, words)
    assert sum(.2 < e["time"] < .66 for e in events) == 1
